import time
from typing import Optional
from ..common.interfaces import IController
from ..common.types import SystemMode, SystemState

class MockController(IController):
    def __init__(self):
        self._mode = SystemMode.IDLE
        self._azimuth = 0.0
        self._elevation = 0.0
        self._locked_target_id: Optional[int] = None
        self._start_time = time.time()

    def set_mode(self, mode: SystemMode) -> None:
        self._mode = mode
        print(f"System Mode set to: {self._mode}")

    def set_manual_velocity(self, az_speed: float, el_speed: float) -> None:
        if self._mode == SystemMode.ASAMA_1:
            # Simulate movement (simple integration for mock)
            self._azimuth += az_speed * 0.1 # assuming called every 100ms
            self._elevation += el_speed * 0.1
            # print(f"Manual Move: Spd({az_speed}, {el_speed}) -> Pos({self._azimuth:.1f}, {self._elevation:.1f})")

    def select_target(self, target_id: int) -> None:
        self._locked_target_id = target_id
        self._mode = SystemMode.ASAMA_2
        print(f"Target {target_id} selected. Mode switched to TRACKING.")

    def get_state(self) -> SystemState:
        # Simulate some sensor data
        return SystemState(
            mode=self._mode,
            current_azimuth=self._azimuth,
            current_elevation=self._elevation,
            distance_measure=120.5 + (time.time() % 10), # Fake distance varying
            locked_target_id=self._locked_target_id,
            is_armed=False,
            fps=30.0
        )
