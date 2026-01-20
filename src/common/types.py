from enum import Enum
from dataclasses import dataclass
from typing import Tuple, Optional

class SystemMode(Enum):
    IDLE = "IDLE"           # No motor movement, video only
    MANUAL = "MANUAL"       # User controls motors via GUI/Joystick
    TRACKING = "TRACKING"   # Auto-tracking locked target
    SCANNING = "SCANNING"   # Auto-scanning area (optional)

class TargetType(Enum):
    DRONE = "DRONE"
    PLANE = "PLANE"
    UNKNOWN = "UNKNOWN"

@dataclass
class Detection:
    id: int                 # Tracking ID from ByteTrack
    class_name: TargetType  # Detected class
    confidence: float       # 0.0 to 1.0
    bbox: Tuple[int, int, int, int] # (x1, y1, x2, y2)
    center: Tuple[int, int] # (cx, cy)
    timestamp: float        # Time of capture

@dataclass
class SystemState:
    mode: SystemMode
    current_azimuth: float  # Current motor angle (Yaw)
    current_elevation: float # Current motor angle (Pitch)
    distance_measure: float # From TF02 Pro (meters)
    locked_target_id: Optional[int]
    is_armed: bool
    fps: float
