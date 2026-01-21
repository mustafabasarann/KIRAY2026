from typing import List, Tuple
from ...common.types import Detection, SystemState, TargetType
from .base_strategy import BaseStrategy

class ScanningStrategy(BaseStrategy):
    """
    MOD 3: Seçmeli Otonom Mod.
    Sadece düşmanları, belirli öncelik sırasına göre vurur.
    """
    
    def process(self, detections: List[Detection], state: SystemState) -> Tuple[float, float, bool, int]:
        if not detections:
            return 0.0, 0.0, False, None

        # 1. Filtrele: Dostları (ALLY_PLANE) çıkar
        enemies = [d for d in detections if d.class_name != TargetType.ALLY_PLANE]
        
        if not enemies:
            return 0.0, 0.0, False, None

        # 2. Öncelik Sıralaması
        priority_order = {
            TargetType.ROCKET: 10,
            TargetType.F16: 8,
            TargetType.HELICOPTER: 6,
            TargetType.UAV: 4,
            TargetType.MINI_UAV: 2,
            TargetType.UNKNOWN: 0
        }
        
        # Puanı en yüksek olanı seç
        enemies.sort(key=lambda x: priority_order.get(x.class_name, 0), reverse=True)
        chosen_target = enemies[0]
        
        # Hedefleme
        az_speed, el_speed = self._calculate_aim(chosen_target)
        
        # Ateşleme Kararı - Menzil Kuralları
        should_fire = self._should_fire(chosen_target.class_name, state.distance_measure)
        
        return az_speed, el_speed, should_fire, chosen_target.id

    def _calculate_aim(self, target: Detection) -> Tuple[float, float]:
        cx, cy = target.center
        frame_center_x = 320
        frame_center_y = 240
        
        error_x = cx - frame_center_x
        error_y = cy - frame_center_y
        
        kp = 2.0
        az_speed = error_x * kp
        el_speed = -error_y * kp
        
        max_speed = 1000.0
        az_speed = max(min(az_speed, max_speed), -max_speed)
        el_speed = max(min(el_speed, max_speed), -max_speed)
        
        return az_speed, el_speed

    def _should_fire(self, target_type: TargetType, distance: float) -> bool:
        """
        Mod 3 için spesifik menzil kuralları (Features.txt v1'den)
        """
        ranges = {
            TargetType.F16:         (10.0, 15.0),
            TargetType.HELICOPTER:  (5.0, 15.0),
            TargetType.ROCKET:      (5.0, 15.0),
            TargetType.UAV:         (0.0, 15.0),
            TargetType.MINI_UAV:    (0.0, 15.0),
        }
        
        if target_type in ranges:
            min_dist, max_dist = ranges[target_type]
            return min_dist <= distance <= max_dist
            
        return False
