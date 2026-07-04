"""
MJPEG HTTP Stream Server
Yerel bir HTTP sunucusu üzerinden kamera frame'lerini MJPEG stream olarak frontend'e aktarır.
QWebEngineView IPC darboğazını bypass eder, Base64 encode/decode maliyetini ortadan kaldırır.
"""

import threading
import time
import cv2
import numpy as np
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn


class MJPEGStreamHandler(BaseHTTPRequestHandler):
    """MJPEG stream endpoint handler."""

    def _send_cors_headers(self):
        """Ortak CORS header'larını gönder."""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        """CORS preflight isteklerini yanıtla."""
        self.send_response(200)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == '/video_feed':
            self._stream_video()
        elif self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(b'OK')
        else:
            self.send_error(404)

    def _stream_video(self):
        """Multipart MJPEG stream gönder."""
        self.send_response(200)
        self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()

        server = self.server
        last_frame_id = -1

        try:
            while server.running:
                with server.frame_lock:
                    frame_bytes = server.latest_frame_bytes
                    frame_id = server.frame_id

                # Yeni frame gelmediyse kısa bekle
                if frame_id == last_frame_id or frame_bytes is None:
                    time.sleep(0.005)  # 5ms
                    continue

                last_frame_id = frame_id

                try:
                    self.wfile.write(b'--frame\r\n')
                    self.wfile.write(b'Content-Type: image/jpeg\r\n')
                    self.wfile.write(f'Content-Length: {len(frame_bytes)}\r\n'.encode())
                    self.wfile.write(b'\r\n')
                    self.wfile.write(frame_bytes)
                    self.wfile.write(b'\r\n')
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    break

                # O-9: Sabit 30 FPS sleep kaldırıldı. Pacing zaten frame_id değişimine
                # dayalı (yalnızca yeni kare geldikçe gönderilir). Böylece sim/gerçek
                # kamera 80 FPS üretiyorsa akış da 80'e kadar çıkabilir.

        except Exception:
            pass

    def log_message(self, format, *args):
        """HTTP log'ları sustur (konsol spam önleme)."""
        pass


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    """Thread-safe HTTP server."""
    daemon_threads = True
    allow_reuse_address = True


class MJPEGServer:
    """
    MJPEG stream sunucusu yöneticisi.
    VisionWorker'dan gelen frame'leri JPEG olarak encode edip
    HTTP üzerinden frontend'e stream eder.
    """

    def __init__(self, host='127.0.0.1', port=8765, jpeg_quality=70):
        self.host = host
        self.port = port
        self.jpeg_quality = jpeg_quality
        self._server = None
        self._thread = None

    def start(self):
        """Sunucuyu başlat."""
        self._server = ThreadedHTTPServer((self.host, self.port), MJPEGStreamHandler)
        self._server.running = True
        self._server.frame_lock = threading.Lock()
        self._server.latest_frame_bytes = None
        self._server.frame_id = 0

        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        print(f"[MJPEGServer] Stream sunucusu başlatıldı: http://{self.host}:{self.port}/video_feed")

    def update_frame(self, frame_bgr: np.ndarray):
        """
        OpenCV BGR frame'i alır, JPEG'e encode eder ve stream buffer'ını günceller.
        VisionWorker thread'inden çağrılır.
        """
        if self._server is None:
            return

        try:
            # JPEG encode (OpenCV ile — çok hızlı, C++ tabanlı)
            encode_params = [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
            ret, jpeg_bytes = cv2.imencode('.jpg', frame_bgr, encode_params)
            if not ret:
                return

            with self._server.frame_lock:
                self._server.latest_frame_bytes = jpeg_bytes.tobytes()
                self._server.frame_id += 1

        except Exception as e:
            print(f"[MJPEGServer] Frame encode hatası: {e}")

    def stop(self):
        """Sunucuyu durdur."""
        if self._server:
            self._server.running = False
            self._server.shutdown()
            print("[MJPEGServer] Sunucu durduruldu.")

    @property
    def url(self) -> str:
        """Stream URL'ini döndür."""
        return f"http://{self.host}:{self.port}/video_feed"
