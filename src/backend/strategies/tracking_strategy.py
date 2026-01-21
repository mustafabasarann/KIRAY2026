from typing import List, Tuple
from ...common.types import Detection, SystemState, TargetType
from .base_strategy import BaseStrategy

class TrackingStrategy(BaseStrategy):
    """
    MOD 2: Gördüğü her şeyi vuran tam otonom mod.
    Kural: Hedef 5 metreden uzaktaysa vurulabilir.
    """
    
    def process(self, detections: List[Detection], state: SystemState) -> Tuple[float, float, bool, int]:
        if not detections:
            return 0.0, 0.0, False, None
            
        # Basit mantık: İlk gördüğüne odaklan
        target = detections[0]
        
        # Hedefleme (Aiming)
        az_speed, el_speed = self._calculate_aim(target)
        
        # Ateşleme Kararı (Firing Logic)
        should_fire = self._should_fire(target, state.distance_measure)
        
        return az_speed, el_speed, should_fire, target.id

    def _calculate_aim(self, target: Detection) -> Tuple[float, float]:
        cx, cy = target.center
        frame_center_x = 320
        frame_center_y = 240
        
        error_x = cx - frame_center_x
        error_y = cy - frame_center_y
        
        kp = 2.0
        az_speed = error_x * kp
        el_speed = -error_y * kp
        
        # Saturasyon
        max_speed = 1000.0
        az_speed = max(min(az_speed, max_speed), -max_speed)
        el_speed = max(min(el_speed, max_speed), -max_speed)
        
        return az_speed, el_speed

    def _should_fire(self, target: Detection, distance: float) -> bool:
        # Kural: 5 metreden büyükse vur
        # features.txt: "örneğin 5 metre girildiği zaman tespit edilen hedefin 5 metreden büyük olduğu durumlarda hedefi vurulabilir."
        MIN_ENGAGEMENT_DISTANCE = 5.0
        
        if distance > MIN_ENGAGEMENT_DISTANCE:
            # Ayrıca maksimum menzil kontrolü de yapılabilir (150m) ama şimdilik sadece >5
            return True
            
        return False
