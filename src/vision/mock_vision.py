import numpy as np
import time
import random
from typing import List
from ..common.interfaces import IVisionProvider
from ..common.types import Detection, TargetType

class MockVisionProvider(IVisionProvider):
    def __init__(self):
        self._running = False
        
    def start_stream(self, source: int = 0) -> None:
        self._running = True
        print(f"Mock Vision Stream Started on source {source}")

    def get_latest_frame(self) -> np.ndarray:
        # Generate a random noise image or a solid color with text potentially
        # For now, just a black image with random noise to simulate "static"
        frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        return frame

    def get_detections(self) -> List[Detection]:
        # Simulate detections occasionally
        detections = []
        if self._running and random.random() > 0.7:  # 30% chance of detection
            det = Detection(
                id=random.randint(1, 100),
                class_name=random.choice(list(TargetType)),
                confidence=random.uniform(0.5, 0.99),
                bbox=(100, 100, 300, 300),
                center=(200, 200),
                timestamp=time.time()
            )
            detections.append(det)
        return detections
