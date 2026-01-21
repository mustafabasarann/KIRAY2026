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
        
        # DEBUG/TEST: Eğer gerçek lidar yoksa ve test ediyorsak,
        # mesafeyi hedef bbox boyutuna göre "tahmin" (mock) edebiliriz.
        # Örn: Ne kadar büyükse o kadar yakındır (ters orantı).
        if current_distance == 0.0:
            # Lidar çalışmıyorsa mock veri üret
            area = (target.bbox[2] - target.bbox[0]) * (target.bbox[3] - target.bbox[1])
            # Basit formül: Area 10000 -> 10m, Area 50000 -> 2m
            current_distance = max(1.0, 100000.0 / (area + 1))

        should_fire = self._should_fire(current_distance)
        
        return az_speed, el_speed, should_fire, target.id

    def _select_target(self, detections: List[Detection]) -> Optional[Detection]:
        # 1. Sticky Logic: Eski hedef hala görünürde mi?
        if self.locked_target_id is not None:
            for d in detections:
                if d.id == self.locked_target_id:
                    return d
        
        # 2. Yeni Hedef Seçimi: Merkeze en yakın olanı seç (En kolay kilitlenebilir)
        frame_center_x = 320
        frame_center_y = 240
        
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

    def _should_fire(self, distance: float) -> bool:
        # Kural: Belirlenen mesafeden büyükse vur
        return distance > self.MIN_ENGAGEMENT_DISTANCE