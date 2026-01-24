from typing import List, Tuple, Optional
from ...common.types import Detection, SystemState, TargetType
from .base_strategy import BaseStrategy
import math

class TrackingStrategy(BaseStrategy):
    """
    MOD 2: Gördüğü her şeyi vuran tam otonom mod.
    Kural: Hedef belirlenen (örn: 5m) mesafeden uzaktaysa vurulabilir.
    """
    def __init__(self):
        self.locked_target_id: Optional[int] = None
        self.MIN_ENGAGEMENT_DISTANCE = 5.0 # Varsayılan, kod içinden değiştirilebilir

    def process(self, detections: List[Detection], state: SystemState) -> Tuple[float, float, bool, int]:
        if not detections:
            self.locked_target_id = None
            return 0.0, 0.0, False, None
            
        target = self._select_target(detections)
        
        if not target:
             self.locked_target_id = None
             return 0.0, 0.0, False, None

        # Kilitlenen hedefi güncelle
        self.locked_target_id = target.id
        
        # Hedefleme (Aiming)
        az_speed, el_speed = self._calculate_aim(target)
        
        # Ateşleme Kararı (Firing Logic)
        # Mocking için: state.distance_measure yerine testi kolaylaştırmak için sabit bir değer de kullanabiliriz
        # ama şimdilik sistemden geleni kullanıyoruz. Testlerde elle state.distance_measure 
        # set edilebilmeli veya buradan override edilmeli.
        current_distance = state.distance_measure
        



        should_fire = self._should_fire(current_distance)
        
        # DEBUG: Ateşleme mantığını izle
        # Çok sık log atmamak için sadece hedef kilitliyse atabiliriz
        if self.locked_target_id is not None:
             print(f"[Strategy DEBUG] Target Locked. Dist: {current_distance:.2f}m | Threshold: {self.MIN_ENGAGEMENT_DISTANCE:.2f}m | Should Fire: {should_fire}")
        
        return az_speed, el_speed, should_fire, target.id

    def _select_target(self, detections: List[Detection]) -> Optional[Detection]:
        # 1. Sticky Logic: Eski hedef hala görünürde mi?
        if self.locked_target_id is not None:
            for d in detections:
                if d.id == self.locked_target_id:
                    return d
        
        # 2. Yeni Hedef Seçimi: Merkeze en yakın olanı seç (En kolay kilitlenebilir)
        if not detections:
            return None

        # Dinamik merkez hesaplama
        frame_w, frame_h = detections[0].frame_size
        frame_center_x = frame_w / 2
        frame_center_y = frame_h / 2
        
        best_target = None
        min_dist_sq = float('inf')
        
        for d in detections:
            cx, cy = d.center
            dist_sq = (cx - frame_center_x)**2 + (cy - frame_center_y)**2
            if dist_sq < min_dist_sq:
                min_dist_sq = dist_sq
                best_target = d
                
        return best_target

    def _calculate_aim(self, target: Detection) -> Tuple[float, float]:
        cx, cy = target.center
        # Dinamik merkez hesaplama
        frame_w, frame_h = target.frame_size
        frame_center_x = frame_w / 2
        frame_center_y = frame_h / 2
        
        error_x = cx - frame_center_x
        error_y = cy - frame_center_y
        
        kp = 2.0
        az_speed = error_x * kp
        el_speed = -error_y * kp
        
        # Saturasyon
        max_speed = 1000.0
        az_speed = max(min(az_speed, max_speed), -max_speed)
        el_speed = max(min(el_speed, max_speed), -max_speed)
        
        # Debug Log (Sık sık basmamak için sadece hata büyükse vs. yapılabilir ama şimdilik her adımda)
        if abs(error_x) > 10 or abs(error_y) > 10:
             print(f"[Tracking] Error: X={error_x}, Y={error_y} | Speed: Az={az_speed:.1f}, El={el_speed:.1f}")
        
        return az_speed, el_speed

    def _should_fire(self, distance: float) -> bool:
        # Kural: Belirlenen mesafeden büyükse vur
        return distance > self.MIN_ENGAGEMENT_DISTANCE