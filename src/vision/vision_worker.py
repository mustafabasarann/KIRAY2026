import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from ..common.interfaces import IVisionProvider
import time
import torch


class VisionWorker(QThread):
    # Signals to update the UI
    detections_ready = Signal(list)

    def __init__(self, vision_provider: IVisionProvider, mjpeg_server=None):
        super().__init__()
        self.vision_provider = vision_provider
        self.mjpeg_server = mjpeg_server
        self._running = True
        # Performans: GPU varsa daha sık detection, CPU'da daha seyrek
        has_gpu = torch.cuda.is_available() or (hasattr(torch.backends, 'mps') and torch.backends.mps.is_available())
        self._detection_interval_ms = 100 if has_gpu else 300  # GPU: ~10 FPS, CPU: ~3 FPS
        print(f"[VisionWorker] Detection interval: {self._detection_interval_ms}ms ({'GPU' if has_gpu else 'CPU'} modu)")
        self._last_detection_ts = 0.0
        # Frame skip: her N frame'de bir detection yap (video akıcılığı için)
        self._frame_counter = 0
        self._frame_skip = 0  # Her 3 frame'de bir detection yap (0=her frame, 2=her 3 frame)

    def run(self):
        """Main loop for the vision thread."""
        try:
            while self._running:
                try:
                    # Frame skip: her N frame'de bir detection yap
                    self._frame_counter += 1
                    should_process_detection = (self._frame_counter % (self._frame_skip + 1)) == 0

                    # 1. Get the latest frame
                    frame = self.vision_provider.get_latest_frame()
                    if frame is not None:
                        # MJPEG sunucusuna BGR frame gönder (RGB->BGR dönüşümü)
                        if self.mjpeg_server is not None:
                            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                            self.mjpeg_server.update_frame(frame_bgr)

                    # 2. Get detections (throttled + frame skip)
                    now = time.time()
                    if should_process_detection and (now - self._last_detection_ts) * 1000.0 >= self._detection_interval_ms:
                        detections = self.vision_provider.get_detections()
                        self.detections_ready.emit(detections)
                        self._last_detection_ts = now

                except Exception as e:
                    # Tek bir hatada thread'i öldürmeyelim; logla ve devam et.
                    print(f"[VisionWorker] loop error: {e}")
                    import traceback
                    traceback.print_exc()

                # WINDOWS FIX: Balanced frame rate (25 FPS = 40ms)
                self.msleep(40)  # ~25 FPS

        finally:
            print(f"[VisionWorker] Thread Exiting. Running Flag: {self._running}")
            if not self._running:
                print("[VisionWorker] Normal shutdown requested.")
            else:
                print("[VisionWorker] Unexpected exit! (Possibly uncaught exception or external kill)")

    def stop(self):
        self._running = False
        # Deadlock önlemek için kısa bir süre bekle, bitmezse zorlama
        if not self.wait(500):
            print("[VisionWorker] Thread did not finish cleanly, terminating...")
            self.terminate()
