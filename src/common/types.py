from enum import Enum
from dataclasses import dataclass
from typing import Tuple, Optional

class SystemMode(Enum):
    IDLE = "IDLE"           # System starting / waiting
    ASAMA_1 = "AŞAMA 1"      # User controls motors via GUI/Joystick
    ASAMA_2 = "AŞAMA 2"    # Auto-tracking locked target
    ASAMA_3 = "AŞAMA 3"    # Auto-scanning area (optional)

class TargetType(Enum):
    # Dost (Friend)
    ALLY_PLANE = "ALLY_PLANE"
    
    # Düşman (Enemy)
    BALON = "BALON"
    BALISTIK = "BALISTIK"
    HELIKOPTER = "HELIKOPTER"
    SAVAS_UCAGI = "SAVAS_UCAGI"
    DRONE = "DRONE"
    
    UNKNOWN = "UNKNOWN"

@dataclass
class Detection:
    id: int                 # Tracking ID from ByteTrack
    class_name: TargetType  # Detected class
    confidence: float       # 0.0 to 1.0
    bbox: Tuple[int, int, int, int] # (x1, y1, x2, y2)
    center: Tuple[int, int] # (cx, cy)
    timestamp: float        # Time of capture
    frame_size: Tuple[int, int] = (960, 600) # (width, height) used for centering
    distance: Optional[float] = None # Mock/Lidar distance (Optional)
    is_ally: bool = False   # Renk-IFF sonucu (True=dost). Aşama 3 dost/düşman ayrımı.

@dataclass
class SystemState:
    mode: SystemMode
    current_azimuth: float  # Current motor angle (Yaw)
    current_elevation: float # Current motor angle (Pitch)
    distance_measure: float # From TF02 Pro (meters)
    locked_target_id: Optional[int]
    is_armed: bool
    fps: float
