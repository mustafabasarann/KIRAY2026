from typing import List, Tuple, Optional
from ...common.types import Detection, SystemState, TargetType
from .base_strategy import BaseStrategy
from ...config import Config

class ScanningStrategy(BaseStrategy):
    """
    Aşama 3 Strategiesi: Seçicili Otonom Mod.
    - Dost hedefleri vurma.
    - Düşman hedefleri menzile girince vur.
    - Tekil hedef odaklanma.
    """
    def __init__(self):
        self.locked_target_id: Optional[int] = None
        self.last_fire_time = 0.0
        
        # Hedef Tipine göre Vurulma Mesafeleri (Features.txt ve PDF Bazlı)
        # (Min Metre, Max Metre)
        self.ENGAGEMENT_RULES = {
            TargetType.BALON: (0.0, 15.0),
            TargetType.BALISTIK: (5.0, 15.0),
            TargetType.HELIKOPTER: (5.0, 15.0),
            TargetType.SAVAS_UCAGI: (10.0, 15.0),
            TargetType.DRONE: (0.0, 15.0)
        }
        
        # Hangi hedeflerin vurulacağı (Dinamik)
        self.enabled_targets = {
            TargetType.BALON, 
            TargetType.BALISTIK,
            TargetType.HELIKOPTER,
            TargetType.SAVAS_UCAGI,
            TargetType.DRONE
        }
        
        # --- Workflow Controls ---
        self.is_tracking_active = False # Start/Stop Tracking
        self.is_auto_fire = True        # Auto/Manual Fire Toggle

    def update_rule(self, target_type: TargetType, min_dist: float, max_dist: float):
        if target_type in self.ENGAGEMENT_RULES:
            self.ENGAGEMENT_RULES[target_type] = (min_dist, max_dist)
            print(f"[Strategy] Updated Rule for {target_type.name}: {min_dist}-{max_dist}m")

    def set_target_enabled(self, target_type: TargetType, enabled: bool):
        if enabled:
            self.enabled_targets.add(target_type)
            print(f"[Strategy] Enabled: {target_type.name}")
        else:
            self.enabled_targets.discard(target_type)
            print(f"[Strategy] Disabled: {target_type.name}")
    
    def set_tracking_active(self, active: bool):
        self.is_tracking_active = active
        if not active:
            self.locked_target_id = None # Stop tracking immediately
        print(f"[Strategy] Tracking Active: {active}")

    def set_auto_fire(self, auto: bool):
        self.is_auto_fire = auto
        print(f"[Strategy] Auto Fire: {auto}")

    def process(self, detections: List[Detection], state: SystemState) -> Tuple[float, float, bool, Optional[int]]:
        """
        Döndürür: (az_speed, el_speed, should_fire, locked_target_id)
        """
        # Eğer Tracking Aktif değilse, sadece tespitleri (logları) izleriz ama motor oynatmayız ve ateş etmeyiz
        if not self.is_tracking_active:
             return 0.0, 0.0, False, None

        # 1. Mevcut kilitli hedef hala listede mi ve hala enabled mı?
        target = None
        
        # Eğer kilitliysek önce onu bulmaya çalışalım
        if self.locked_target_id is not None:
            for d in detections:
                if d.id == self.locked_target_id:
                    # Hedef hala enabled, dost değil (sınıf VEYA renk-IFF) mi kontrol et
                    if (d.class_name in self.enabled_targets
                            and d.class_name != TargetType.ALLY_PLANE
                            and not d.is_ally):
                        target = d
                        break
                    else:
                        # Hedef disabled oldu veya dost, kilidi bırak
                        self.locked_target_id = None
                        break
            # Bulamadıysak kilidi bırak
            if target is None and self.locked_target_id is not None:
                self.locked_target_id = None
        
        # 2. Eğer hedef yoksa yeni hedef seç (Dost OLMAYAN ve EN YAKIN)
        if target is None:
            potential_targets = []
            for d in detections:
                # Dost hedefleri hariç tut (sınıf VEYA renk-IFF ile dost)
                if (d.class_name != TargetType.ALLY_PLANE
                        and not d.is_ally
                        and d.class_name in self.enabled_targets):
                    potential_targets.append(d)
            
            if potential_targets:
                # Merkeze en yakın olanı seç - frame boyutunu detection'dan al
                frame_w, frame_h = potential_targets[0].frame_size
                FRAME_CX = frame_w / 2
                FRAME_CY = frame_h / 2
                best_target = None
                min_dist_sq = float('inf')
                
                for d in potential_targets:
                    cx, cy = d.center
                    dist_sq = (cx - FRAME_CX)**2 + (cy - FRAME_CY)**2
                    if dist_sq < min_dist_sq:
                        min_dist_sq = dist_sq
                        best_target = d
                
                if best_target:
                    target = best_target
                    self.locked_target_id = target.id
                    print(f"[Strategy] New Target Locked: {target.class_name} (ID: {target.id})")

        # 3. Hala hedef yoksa dur
        if target is None:
            return 0.0, 0.0, False, None

        # 4. Hedefe yönelme (Basit P Kontrol)
        # Frame boyutunu detection'dan dinamik al
        frame_w, frame_h = target.frame_size
        FRAME_CX = frame_w / 2
        FRAME_CY = frame_h / 2
        
        # H-02 FIX: Y-OFFSET — balon nişan kaydırması (tracking_strategy ile aynı mantık)
        bbox_h = target.bbox[3] - target.bbox[1]
        y_ratio = Config.Y_OFFSET_RATIOS.get(target.class_name.value, 0.0)
        aim_cy = target.center[1] + (bbox_h * y_ratio)
        
        dx = target.center[0] - FRAME_CX
        dy = aim_cy - FRAME_CY
        
        # Deadzone
        if abs(dx) < 20: dx = 0
        if abs(dy) < 20: dy = 0
        
        # Hız hesapla (Oransal P-kontrol)
        # kp: 1 piksel hata = MAX_SPEED / (frame_w/2) steps/s
        # Örnek: 1500 / 480 ≈ 3.1 → frame kenarında tam max hız
        MAX_SPEED = Config.SCANNING_MAX_SPEED  # 1500 steps/s
        half_w = frame_w / 2
        kp = MAX_SPEED / half_w if half_w > 0 else 3.0
        az_speed = dx * kp
        el_speed = dy * kp * -1
        
        # Sınırla
        az_speed = max(-MAX_SPEED, min(MAX_SPEED, az_speed))
        el_speed = max(-MAX_SPEED, min(MAX_SPEED, el_speed))

        # 5. Ateşleme Kontrolü
        should_fire = False
        dist = state.distance_measure
        
        # Sadece hedefe hizalıysak mesafeye bak (Deadzone içinde)
        # H-06 FIX: conf < FIRE_CONF_THRESHOLD ise ateş kilidi (KTR gereği)
        if dx == 0 and dy == 0 and target.confidence >= Config.FIRE_CONF_THRESHOLD:
            min_dist, max_dist = self.ENGAGEMENT_RULES.get(target.class_name, (999, 999))
            
            # Mesafe kuralı (dist <= 0 → geçersiz LiDAR, ateş yok)
            if dist > 0 and min_dist <= dist <= max_dist:
                if self.is_auto_fire:
                    should_fire = True

        return az_speed, el_speed, should_fire, self.locked_target_id
