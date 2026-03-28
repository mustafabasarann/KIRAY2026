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
        self.DEADZONE_PX = 40 # Piksel cinsinden olu bolge (Titreme onleyici)
        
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
        if not detections:
            self.locked_target_id = None
            self.integral_x = 0
            self.integral_y = 0
            return 0.0, 0.0, False, None
            
        target = self._select_target(detections)
        if not target:
             self.locked_target_id = None
             return 0.0, 0.0, False, None

        self.locked_target_id = target.id
        az_speed, el_speed = self._calculate_aim(target)
        should_fire = self._should_fire(state.distance_measure)
        
        return az_speed, el_speed, should_fire, target.id

    def _select_target(self, detections: List[Detection]) -> Optional[Detection]:
        # Dost hedefleri filtrele (ALLY_PLANE vurulmaz)
        enemy_detections = [d for d in detections if d.class_name != TargetType.ALLY_PLANE]
        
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

    def _calculate_aim(self, target: Detection) -> Tuple[float, float]:
        cx, cy = target.center
        frame_w, frame_h = target.frame_size
        frame_center_x = frame_w / 2
        frame_center_y = frame_h / 2
        
        error_x = cx - frame_center_x
        error_y = cy - frame_center_y
        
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
        
        return az_speed, el_speed

    def _should_fire(self, distance: float) -> bool:
        # Kural: Belirlenen mesafeden büyükse vur
        return distance > self.MIN_ENGAGEMENT_DISTANCE