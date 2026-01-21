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
        try:
            self.vision_provider.start_stream()
            
            while self._running:
                # 1. Get the latest frame
                frame = self.vision_provider.get_latest_frame()
                if frame is not None:
                    h, w, ch = frame.shape
                    bytes_per_line = ch * w
                    qt_frame = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
                    self.frame_ready.emit(qt_frame.copy())

                if self._running:
                    # 2. Get detections
                    detections = self.vision_provider.get_detections()
                    if detections:
                        self.detections_ready.emit(detections)

                # Cap frame rate slightly to avoid 100% CPU on simple loop
                self.msleep(30) # ~30 FPS
                
        except Exception as e:
            print(f"[VisionWorker] CRITICAL ERROR: {e}")
            import traceback
            traceback.print_exc()
        finally:
            print("[VisionWorker] Thread Exiting.")

    def stop(self):
        self._running = False
        # Deadlock önlemek için kısa bir süre bekle, bitmezse zorlama
        if not self.wait(500):
            print("[VisionWorker] Thread did not finish cleanly, terminating...")
            self.terminate()
