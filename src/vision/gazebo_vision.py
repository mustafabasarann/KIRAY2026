#!/usr/bin/env python3
"""
gazebo_vision.py — Gazebo simülasyon görüntü sağlayıcısı (Windows tarafı).

CameraVisionProvider'dan MİRAS alır: tüm YOLO + BoT-SORT + renk-IFF mantığı
aynen paylaşılır. TEK fark, kare kaynağıdır — gerçek USB kamera yerine
WSL2'deki gz_camera_bridge.py'nin yayınladığı MJPEG akışını okur.

Böylece Controller/VisionWorker hiçbir değişiklik olmadan simülasyonda çalışır:
    provider = GazeboVisionProvider()   # CameraVisionProvider yerine
    provider.start_stream()

Akış URL'si Config.SIM_STREAM_URL veya SIM_STREAM_HOST:PORT'tan kurulur.
"""
import time
import cv2
import numpy as np

from .camera_vision import CameraVisionProvider
from ..config import Config


class GazeboVisionProvider(CameraVisionProvider):
    """Gazebo MJPEG akışını kaynak alan görüntü sağlayıcı."""

    def __init__(self):
        super().__init__()  # model, tracker, IFF, sınıf haritası aynen yüklenir
        self._stream_url = self._resolve_url()
        print(f"[GazeboVision] Simülasyon kaynağı: {self._stream_url}")

    def _resolve_url(self) -> str:
        if Config.SIM_STREAM_URL:
            return Config.SIM_STREAM_URL
        return f"http://{Config.SIM_STREAM_HOST}:{Config.SIM_STREAM_PORT}/"

    def start_stream(self, source: int = 0) -> None:
        """USB indeksi yerine MJPEG URL'sini açar (FFMPEG backend)."""
        if self.cap is not None:
            self.cap.release()
        try:
            # MJPEG HTTP akışı: OpenCV FFMPEG backend ile okunur
            self.cap = cv2.VideoCapture(self._stream_url, cv2.CAP_FFMPEG)
            # Gecikmeyi düşük tut: iç buffer'ı küçült (destekleyen backend'lerde)
            try:
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass
            if not self.cap.isOpened():
                print(f"[GazeboVision] HATA: Akış açılamadı: {self._stream_url}")
                print("  - WSL2'de gz_camera_bridge.py çalışıyor mu?")
                print("  - Gazebo 'Play' modunda mı?")
                print(f"  - Windows'tan erişim: tarayıcıda {self._stream_url} dene.")
                self.cap = None
            else:
                print(f"[GazeboVision] Akış bağlandı: {self._stream_url}")
        except Exception as e:
            print(f"[GazeboVision] Akış hatası: {e}")
            self.cap = None

    def get_latest_frame(self) -> np.ndarray:
        """
        MJPEG akışından son kareyi okur. Bağlantı koparsa tek sefer yeniden dener.
        Dönüş: RGB (arayüz için); self.last_frame BGR olarak saklanır (YOLO için).
        """
        if self.cap is None or not self.cap.isOpened():
            return None

        ret, frame = self.cap.read()
        if not ret or frame is None:
            # Akış tıkandıysa hafif bekleyip bir kez daha dene
            time.sleep(0.01)
            ret, frame = self.cap.read()
            if not ret or frame is None:
                return None

        # Kamera transform (döndürme/ayna) — taban sınıftaki mantık
        frame = self._apply_transform(frame)
        self.last_frame = frame  # BGR (YOLO/IFF bunu kullanır)
        return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
