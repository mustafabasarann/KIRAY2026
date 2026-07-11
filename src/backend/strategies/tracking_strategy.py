from typing import List, Tuple, Optional
from ...common.types import Detection, SystemState, TargetType
from ...config import Config
from .base_strategy import BaseStrategy
import math

class TrackingStrategy(BaseStrategy):
    """
    MOD 2: Gördüğü her şeyi vuran tam otonom mod.
    Kural: Hedef belirlenen (örn: 5m) mesafeden uzaktaysa vurulabilir.
    
    Oklüzyon Dayanıklılığı:
        Hedef detection listesinden düştüğünde hemen kilidi bırakmaz.
        GRACE_PERIOD_FRAMES kadar frame boyunca son hesaplanan hız 
        korunarak "coast" (sürükleme) yapılır. Bu süre içinde tracker
        (BoT-SORT, track_buffer=Config.get_track_buffer()) hedefi 
        yeniden eşleştirirse kesintisiz devam edilir.
    """
    def __init__(self):
        self.locked_target_id: Optional[int] = None

        # Angajman mesafe penceresi — yarışma günü .env'den güncellenir
        # ASAMA 2: Tüm hedefler düşman, 5-15m arası ateş (şartname gereği)
        self.MIN_ENGAGEMENT_DISTANCE = Config.TRACKING_MIN_ENGAGEMENT_DISTANCE
        self.MAX_ENGAGEMENT_DISTANCE = Config.TRACKING_MAX_ENGAGEMENT_DISTANCE

        self.DEADZONE_PX = 40  # Piksel cinsinden ölü bölge (titreme önleyici)
        
        # --- OCCLUSION GRACE PERIOD ---
        # Config'deki fiziksel parametrelerden otomatik hesaplanır
        self.GRACE_PERIOD_FRAMES = Config.get_grace_period_frames()
        self._frames_without_target = 0
        self._last_az_speed = 0.0
        self._last_el_speed = 0.0
        
        # PID Constants (Default)
        self.kp_x = 1.0; self.ki_x = 0.05; self.kd_x = 0.1
        self.kp_y = 1.0; self.ki_y = 0.05; self.kd_y = 0.1
        
        # PID State
        self.prev_error_x = 0
        self.prev_error_y = 0
        self.integral_x = 0
        self.integral_y = 0

    def set_pid_params(self, az_kp, az_ki, az_kd, el_kp, el_ki, el_kd):
        self.kp_x = az_kp; self.ki_x = az_ki; self.kd_x = az_kd
        self.kp_y = el_kp; self.ki_y = el_ki; self.kd_y = el_kd
        
        # Reset integral on parameter change/tuning
        self.integral_x = 0
        self.integral_y = 0
        print(f"[Strategy] PID Params Updated: Az(P={az_kp}, I={az_ki}, D={az_kd}) El(P={el_kp}, I={el_ki}, D={el_kd})")

    def process(self, detections: List[Detection], state: SystemState) -> Tuple[float, float, bool, int]:
        target = self._select_target(detections)
        
        # --- HEDEF BULUNDU ---
        if target is not None:
            self._frames_without_target = 0  # Grace counter sıfırla
            self.locked_target_id = target.id
            az_speed, el_speed, is_aligned = self._calculate_aim(target)
            # H-04 FIX: Ateş için hizalama (deadzone içi) + mesafe + conf şartı birlikte aranır.
            # LiDAR tek nokta ölçer; hizalanmadan mesafeye güvenilmez.
            # H-06 FIX: KTR gereği conf < FIRE_CONF_THRESHOLD ise ateş kilidi.
            should_fire = (
                is_aligned
                and target.confidence >= Config.FIRE_CONF_THRESHOLD
                and self._should_fire(state.distance_measure)
            )
            
            # Son hesaplanan hızları sakla (coast için)
            self._last_az_speed = az_speed
            self._last_el_speed = el_speed
            
            return az_speed, el_speed, should_fire, target.id
        
        # --- HEDEF GÖRÜNMEDİ (Oklüzyon olabilir) ---
        if self.locked_target_id is not None:
            self._frames_without_target += 1
            
            if self._frames_without_target <= self.GRACE_PERIOD_FRAMES:
                # Grace period: Son hız ile coast yap, kilidi kırma
                # Hızı kademeli olarak azalt (doğal yavaşlama)
                decay = 1.0 - (self._frames_without_target / self.GRACE_PERIOD_FRAMES) * 0.5
                coast_az = self._last_az_speed * decay
                coast_el = self._last_el_speed * decay
                
                if self._frames_without_target % 10 == 1:
                    print(f"[Tracking] ⚠️ COAST: ID={self.locked_target_id}, frame {self._frames_without_target}/{self.GRACE_PERIOD_FRAMES}")
                
                # Grace sırasında ateş etme (hedefi görmüyoruz)
                return coast_az, coast_el, False, self.locked_target_id
            else:
                # Grace süresi doldu → kilidi bırak
                print(f"[Tracking] ❌ LOCK LOST: ID={self.locked_target_id} ({self.GRACE_PERIOD_FRAMES} frame sonra)")
                self.locked_target_id = None
                self._frames_without_target = 0
                self._last_az_speed = 0.0
                self._last_el_speed = 0.0
                self.integral_x = 0
                self.integral_y = 0
        
        return 0.0, 0.0, False, None

    def _select_target(self, detections: List[Detection]) -> Optional[Detection]:
        # Dost hedefleri filtrele (ALLY_PLANE vurulmaz)
        # H-06 FIX: UNKNOWN sınıfı da hedef alınmaz (kimliği belirsiz nesneye ateş riski)
        # Renk-IFF: is_ally=True olanlar da dost sayılıp filtrelenir.
        enemy_detections = [
            d for d in detections
            if d.class_name not in (TargetType.ALLY_PLANE, TargetType.UNKNOWN)
            and not d.is_ally
        ]
        
        if self.locked_target_id is not None:
            for d in enemy_detections:
                if d.id == self.locked_target_id:
                    return d
        if not enemy_detections:
            return None
        frame_w, frame_h = enemy_detections[0].frame_size
        frame_center_x = frame_w / 2
        frame_center_y = frame_h / 2
        best_target = None
        min_dist_sq = float('inf')
        for d in enemy_detections:
            cx, cy = d.center
            dist_sq = (cx - frame_center_x)**2 + (cy - frame_center_y)**2
            if dist_sq < min_dist_sq:
                min_dist_sq = dist_sq
                best_target = d
        return best_target

    def _calculate_aim(self, target: Detection) -> Tuple[float, float, bool]:
        cx, cy = target.center
        frame_w, frame_h = target.frame_size
        frame_center_x = frame_w / 2
        frame_center_y = frame_h / 2
        
        # H-02 FIX: Y-OFFSET — nişan noktası bbox merkezinden balon konumuna kaydırılır.
        # KTR: "sınıflandırılan aracın fiziksel ebatlarına göre hesaplanan balon koordinatı"
        bbox_h = target.bbox[3] - target.bbox[1]
        y_ratio = Config.Y_OFFSET_RATIOS.get(target.class_name.value, 0.0)
        aim_cy = cy + (bbox_h * y_ratio)
        
        error_x = cx - frame_center_x
        error_y = aim_cy - frame_center_y
        
        # Deadzone
        if abs(error_x) < self.DEADZONE_PX:
            error_x = 0
            self.integral_x = 0
        if abs(error_y) < self.DEADZONE_PX:
            error_y = 0
            self.integral_y = 0
        
        # PID Calculation
        # P Term (Separate gains)
        p_x = error_x * self.kp_x
        p_y = error_y * self.kp_y
        
        # I Term
        self.integral_x += error_x
        self.integral_y += error_y
        max_integral = 1000
        self.integral_x = max(min(self.integral_x, max_integral), -max_integral)
        self.integral_y = max(min(self.integral_y, max_integral), -max_integral)
        
        i_x = self.integral_x * self.ki_x
        i_y = self.integral_y * self.ki_y
        
        # D Term
        d_x = (error_x - self.prev_error_x) * self.kd_x
        d_y = (error_y - self.prev_error_y) * self.kd_y
        
        self.prev_error_x = error_x
        self.prev_error_y = error_y
        
        # Total Output
        az_speed = p_x + i_x + d_x
        el_speed = -(p_y + i_y + d_y)
        
        # Saturasyon
        max_speed = 4000.0 
        az_speed = max(min(az_speed, max_speed), -max_speed)
        el_speed = max(min(el_speed, max_speed), -max_speed)
        
        # Debug Log (Detaylı PID İzleme)
        if abs(error_x) > 10 or abs(error_y) > 10:
             print(f"[Tracking] Err: X={error_x:.1f}, Y={error_y:.1f} | PID_X: P={p_x:.1f} I={i_x:.1f} D={d_x:.1f} -> {az_speed:.1f}")
        
        # H-04: Hizalama durumu — her iki eksen de deadzone içindeyse True
        is_aligned = (error_x == 0 and error_y == 0)
        return az_speed, el_speed, is_aligned

    def _should_fire(self, distance: float) -> bool:
        """
        Angajman mesafe penceresi kontrolü.
        Şartname gereği:
          - 0 veya negatif mesafe  → LiDAR geçersiz veri, ateş etme
          - distance < MIN_DIST    → Çok yakın, ateş etme (güvenlik)
          - MIN_DIST <= distance <= MAX_DIST → Angajman penceresi, ateş
          - distance > MAX_DIST    → Çok uzak, ateş etme
        """
        if distance <= 0:
            return False  # Geçersiz LiDAR ölçümü
        return self.MIN_ENGAGEMENT_DISTANCE <= distance <= self.MAX_ENGAGEMENT_DISTANCE