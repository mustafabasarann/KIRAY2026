"""
Web-based MainWindow - QWebEngineView ile HTML arayüzü
KIRAY2026 HTML Frontend ile son2 Backend entegrasyonu.
MJPEG Stream ile performans optimizasyonu.
"""

import os
import json
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget
from PySide6.QtCore import QUrl, Slot, QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebChannel import QWebChannel

from .web_bridge import WebBridge
from ..backend.controller import Controller
from ..vision.camera_vision import CameraVisionProvider
from ..vision.vision_worker import VisionWorker
from ..vision.mjpeg_server import MJPEGServer
from ..common.types import Detection
from ..config import Config


class WebMainWindow(QMainWindow):
    """
    QWebEngineView kullanarak KIRAY2026 HTML arayüzünü gösteren ana pencere.
    MJPEG stream ile video akışı, QWebChannel ile kontrol iletişimi.
    """
    
    def __init__(self, use_sim: bool = False):
        super().__init__()
        self.setWindowTitle("KIRAY 2026 - Hava Savunma Sistemi" + (" [SİM]" if use_sim else ""))
        self.resize(1400, 900)
        self.show()  # Windowed mode (showFullScreen() yerine)


        # 1. Initialize System Components
        # --sim: Gazebo MJPEG akışı; aksi halde gerçek USB/endüstriyel kamera.
        if use_sim:
            from ..vision.gazebo_vision import GazeboVisionProvider
            self.vision_provider = GazeboVisionProvider()
        else:
            self.vision_provider = CameraVisionProvider()
        self.controller = Controller(vision_provider=self.vision_provider)
        
        # 2. MJPEG Stream Server: motionJPG (her kare kendi başına JPEG resmidir)
        self.mjpeg_server = MJPEGServer(
            host=Config.MJPEG_HOST,
            port=Config.MJPEG_PORT,
            jpeg_quality=Config.MJPEG_JPEG_QUALITY
        )
        self.mjpeg_server.start()
        
        # 3. Vision Worker (MJPEG sunucusu ile entegre)
        self.vision_worker = VisionWorker(self.vision_provider, mjpeg_server=self.mjpeg_server)
        
        # 4. Setup Controller Callbacks
        self.controller.on_fire_callback = self._on_fire_callback
        
        # 5. Setup UI with QWebEngineView
        self._setup_web_view()
        
        # 6. Setup QWebChannel Bridge
        self._setup_web_channel()
        
        # 7. Connect Vision Signals (sadece detections — frame artık MJPEG ile gider)
        self.vision_worker.detections_ready.connect(self._on_detections_ready)
        # O-6: gerçek FPS'i controller'a ilet (HUD telemetride doğru değer)
        self.vision_worker.fps_updated.connect(self.controller.set_fps)
        
        # 8. Telemetry Timer (update JS every 100ms)
        self.telemetry_timer = QTimer()
        self.telemetry_timer.timeout.connect(self._send_telemetry_to_js)
        self.telemetry_timer.start(100)
        
        # 9. MJPEG stream URL'ini JS'e gönder (sayfa YÜKLENDIKTEN sonra)
        # ÖNCEKİ: 2s sabit timer → race condition (sayfa yüklenmeden JS çağrılıyordu)
        # YENİ: loadFinished sinyali → sayfa kesinlikle hazır olduğunda çağrılır
        self.web_view.loadFinished.connect(self._on_page_loaded)

        # 10. Start camera (index .env'deki CAMERA_INDEX ile ayarlanır)
        try:
            self.vision_provider.start_stream(Config.CAMERA_INDEX)
            print(f"[WebMainWindow] Kamera (Index {Config.CAMERA_INDEX}) başlatılıyor...")
        except Exception as e:
            print(f"Kamera başlatma hatası: {e}")
        
        # 11. Start Vision Thread
        self.vision_worker.start()
        
        print("[WebMainWindow] Sistem başlatıldı (MJPEG stream aktif).")
    
    def _setup_web_view(self):
        """QWebEngineView oluştur ve index.html yükle"""
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        layout = QVBoxLayout(self.central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # WINDOWS FIX: Enable hardware acceleration and optimize rendering
        from PySide6.QtWebEngineCore import QWebEngineSettings
        
        self.web_view = QWebEngineView()
        
        # Enable hardware acceleration for smoother rendering
        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        
        # CRITICAL: file:// → http:// MJPEG stream erişimi için gerekli
        # Bu olmadan QWebEngineView, file:// origin'den http://127.0.0.1 sunucusuna
        # yapılan istekleri cross-origin güvenlik politikası nedeniyle engeller.
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        
        layout.addWidget(self.web_view)
        
        # index.html dosyasının yolunu bul
        frontend_dir = os.path.dirname(os.path.abspath(__file__))
        index_path = os.path.join(frontend_dir, 'static', 'index.html')
        
        if os.path.exists(index_path):
            self.web_view.setUrl(QUrl.fromLocalFile(index_path))
            print(f"[WebMainWindow] index.html yüklendi: {index_path}")
        else:
            print(f"[WebMainWindow] HATA: index.html bulunamadı: {index_path}")
            self.web_view.setHtml("<h1>index.html bulunamadı!</h1>")
    
    def _setup_web_channel(self):
        """QWebChannel oluştur ve bridge bağla"""
        self.channel = QWebChannel()
        self.bridge = WebBridge(self.controller, vision_provider=self.vision_provider, parent=self)
        self.channel.registerObject('backend', self.bridge)
        self.web_view.page().setWebChannel(self.channel)
        print("[WebMainWindow] QWebChannel kuruldu.")
    
    def _on_page_loaded(self, ok: bool):
        """Sayfa yüklendikten sonra MJPEG stream başlat."""
        if ok:
            print("[WebMainWindow] ✅ Sayfa yüklendi, MJPEG stream başlatılıyor...")
            # Kısa gecikme: QWebChannel ve app.js'in tamamen initialize olmasını bekle
            QTimer.singleShot(500, self._init_mjpeg_in_js)
        else:
            print("[WebMainWindow] ❌ HATA: Sayfa yüklenemedi!")

    def _init_mjpeg_in_js(self):
        """MJPEG stream URL'ini JavaScript'e gönder."""
        port = Config.MJPEG_PORT
        js_code = f"if(window.startMJPEGStream) window.startMJPEGStream({port});"
        self.web_view.page().runJavaScript(js_code)
        print(f"[WebMainWindow] MJPEG stream JS'e bildirildi (port: {port})")
    
    @Slot(list)
    def _on_detections_ready(self, detections: list):
        """YOLO tespitlerini controller'a ilet ve JS'e gönder."""
        self.controller.update(detections)
        
        # Tespitleri JavaScript'e HER FRAME gönder (boş liste dahil).
        # Böylece JS tarafındaki clearCanvasTimeout her seferinde sıfırlanır
        # ve timeout kaynaklı blinking tamamen ortadan kalkar.
        detection_data = []
        for det in (detections or [])[:10]:  # Max 10 detection
            # Normalize BBox (0.0 - 1.0) -> Frontend için çözünürlük bağımsız
            frame_w, frame_h = det.frame_size
            if frame_w > 0 and frame_h > 0:
                norm_bbox = (
                    det.bbox[0] / frame_w,
                    det.bbox[1] / frame_h,
                    det.bbox[2] / frame_w,
                    det.bbox[3] / frame_h
                )
            else:
                norm_bbox = (0, 0, 0, 0)

            detection_data.append({
                'id': det.id,
                'class_name': det.class_name.value,
                'confidence': det.confidence,
                'bbox': norm_bbox,
                'distance': det.distance or 0
            })
        
        js_data = json.dumps(detection_data)
        js_code = f"if(window.updateDetections) window.updateDetections({js_data});"
        self.web_view.page().runJavaScript(js_code)
    
    def _send_telemetry_to_js(self):
        """Telemetry verilerini periyodik olarak JavaScript'e gönder"""
        state = self.controller.get_state()
        
        js_code = f"""
            if(window.updateTelemetry) {{
                window.updateTelemetry({state.current_azimuth}, {state.current_elevation}, {state.distance_measure});
            }}
        """
        self.web_view.page().runJavaScript(js_code)
    
    def closeEvent(self, event):
        """Pencere kapatılırken temizlik yap"""
        self.telemetry_timer.stop()
        self.vision_worker.stop()
        self.mjpeg_server.stop()
        event.accept()

    def _on_fire_callback(self, target_id: int):
        """Controller'dan ateşleme sinyali geldiğinde arayüze bildir"""
        state = self.controller.get_state()
        from ..common.types import SystemMode
        
        # Sadece Aşama 2 (Otonom) modda görsel bildirim gösterelim
        if state.mode == SystemMode.ASAMA_2:
            distance = state.distance_measure
            print(f"[WebMainWindow] Aşama 2 Vuruşu! Hedef: {target_id}, Mesafe: {distance}m")
            
            js_code = f"if(window.showHitNotification) window.showHitNotification({target_id if target_id else -1}, {distance});"
            self.web_view.page().runJavaScript(js_code)
