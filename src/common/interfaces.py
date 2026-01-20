from abc import ABC, abstractmethod
from typing import List
import numpy as np
from .types import Detection, SystemMode, SystemState

class IVisionProvider(ABC):
    @abstractmethod
    def start_stream(self, source: int = 0) -> None:
        """Initialize camera stream."""
        pass

    @abstractmethod
    def get_latest_frame(self) -> np.ndarray:
        """Returns the raw image frame for GUI display."""
        pass

    @abstractmethod
    def get_detections(self) -> List[Detection]:
        """Returns list of current tracked objects."""
        pass

class IController(ABC):
    @abstractmethod
    def set_mode(self, mode: SystemMode) -> None:
        """Change system operation mode."""
        pass

    @abstractmethod
    def set_manual_velocity(self, az_speed: float, el_speed: float) -> None:
        """Direct motor control for Manual Mode."""
        pass

    @abstractmethod
    def select_target(self, target_id: int) -> None:
        """Manually select a target to lock on."""
        pass

    @abstractmethod
    def get_state(self) -> SystemState:
        """Poll current system state for UI update."""
        pass
