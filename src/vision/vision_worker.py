import numpy as np
from PySide6.QtCore import QThread, Signal, QObject, Slot
from PySide6.QtGui import QImage
from ..common.interfaces import IVisionProvider
import time

class VisionWorker(QThread):
    # Signals to update the UI
    frame_ready = Signal(QImage)
    detections_ready = Signal(list)

    def __init__(self, vision_provider: IVisionProvider):
        super().__init__()
        self.vision_provider = vision_provider
        self._running = True
        # Performans: tespiti her frame yapma. Video akıcı kalsın diye tespiti daha seyrek çalıştır.
        # GPU varsa (MPS/CUDA) daha sık çalıştırabiliriz, CPU'da daha seyrek
        self._detection_interval_ms = 300  # ~3 FPS detection (GPU varsa yeterli, CPU'da da makul)
        self._last_detection_ts = 0.0
        # Frame skip: her N frame'de bir detection yap (video akıcılığı için)
        self._frame_counter = 0
        self._frame_skip = 2  # Her 3 frame'de bir detection yap (0=her frame, 2=her 3 frame)

    def run(self):
        """Main loop for the vision thread."""
        # Not: macOS'ta kamera izin penceresi background thread'den çıkınca OpenCV hata verebiliyor.
        # Bu yüzden start_stream tercihen ana thread'de çağrılmalı. Yine de burada güvenli şekilde deneriz.
        try:
            # MAIN THREAD already started the stream (with correct index).
            # Do not restart it here, or it resets to default index (0).
            # try:
            #     self.vision_provider.start_stream()
            # except Exception as e:
            #     print(f"[VisionWorker] start_stream failed: {e}")

            while self._running:
                try:
                    # Frame skip: her N frame'de bir detection yap
                    self._frame_counter += 1
                    should_process_detection = (self._frame_counter % (self._frame_skip + 1)) == 0
                    
                    # 1. Get the latest frame (her zaman oku ve emit et - video akıcılığı için)
                    frame = self.vision_provider.get_latest_frame()
                    if frame is not None:
                        h, w, ch = frame.shape
                        bytes_per_line = ch * w
                        qt_frame = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
                        self.frame_ready.emit(qt_frame.copy())

                    # 2. Get detections (throttled + frame skip)
                    # Sadece belirli frame'lerde ve belirli interval'da detection yap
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
                self.msleep(40) # ~25 FPS - balanced: smoother than 20, safer than 30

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
