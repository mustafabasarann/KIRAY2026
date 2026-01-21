import numpy as np
from PySide6.QtCore import QThread, Signal, QObject, Slot
from PySide6.QtGui import QImage
from ..common.interfaces import IVisionProvider

class VisionWorker(QThread):
    # Signals to update the UI
    frame_ready = Signal(QImage)
    detections_ready = Signal(list)

    def __init__(self, vision_provider: IVisionProvider):
        super().__init__()
        self.vision_provider = vision_provider
        self._running = True

    def run(self):
        """Main loop for the vision thread."""
        self.vision_provider.start_stream()
        
        while self._running:
            # 1. Get the latest frame
            frame = self.vision_provider.get_latest_frame()
            if frame is not None:
                # Convert numpy array (Height, Width, Channels) to QImage
                # Assuming simple RGB or BGR. Mock is RGB-like noise.
                # If using OpenCV (BGR), would need cvtColor. Mock is just random, assume RGB.
                h, w, ch = frame.shape
                bytes_per_line = ch * w
                
                # Create QImage from data. 
                # Note: We must make a copy or ensure data persists if QImage references it.
                qt_frame = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
                
                # Copy is important because frame.data might change in next loop
                self.frame_ready.emit(qt_frame.copy())

            # 2. Get detections
            detections = self.vision_provider.get_detections()
            if detections:
                self.detections_ready.emit(detections)

            # Cap frame rate slightly to avoid 100% CPU on simple loop
            self.msleep(30) # ~30 FPS

    def stop(self):
        self._running = False
        self.wait()
