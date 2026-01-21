import cv2
import numpy as np
from typing import List
from ..common.interfaces import IVisionProvider
from ..common.types import Detection

class CameraVisionProvider(IVisionProvider):
    def __init__(self):
        self.cap = None
        self._latest_frame = None

    def start_stream(self, source: int = 0) -> None:
        """Starts the camera stream."""
        if self.cap is not None:
            self.cap.release()
        
        # Initialize capture
        self.cap = cv2.VideoCapture(source)
        
        if not self.cap.isOpened():
            print(f"Error: Could not open camera source {source}")
        else:
            print(f"Camera started on source {source}")

    def get_latest_frame(self) -> np.ndarray:
        """Reads a frame from the camera, converts to RGB."""
        if self.cap is None or not self.cap.isOpened():
            return None
        
        ret, frame = self.cap.read()
        if not ret:
            print("Failed to grab frame")
            return None
            
        # OpenCV uses BGR, Qt/PySide expects RGB usually (or we handle it)
        # We will convert to RGB here for consistency with the MockProvider
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return frame_rgb

    def get_detections(self) -> List[Detection]:
        """
        Placeholder for real Object Detection.
        For now, returns empty list.
        """
        return []

    def stop(self):
        if self.cap:
            self.cap.release()
