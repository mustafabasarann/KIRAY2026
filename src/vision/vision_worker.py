import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from ..common.interfaces import IVisionProvider
import time
import torch
from ..config import Config


class VisionWorker(QThread):
    # Signals to update the UI
    detections_ready = Signal(list)

    def __init__(self, vision_provider: IVisionProvider, mjpeg_server=None):
        super().__init__()
        self.vision_provider = vision_provider
        self.mjpeg_server = mjpeg_server
        self._running = True
        # Performans: Tespiti dinamik Config üzerinden yap
        self._detection_interval_ms = Config.VISION_THROTTLE_MS
        print(f"[VisionWorker] Detection interval: {self._detection_interval_ms}ms (Config tabanlı)")
        self._last_detection_ts = 0.0
        # Frame skip isteğe veya donanıma göre azaltılabilir (Yeni kamera testlerinden sonra 0 yapılabilir)
        self._frame_counter = 0
        self._frame_skip = 0  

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

                # Dinamik Bekleme: Kameranın okuma karesine (fps) uygun şekilde frenler
                self.msleep(Config.VISION_THROTTLE_MS)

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
