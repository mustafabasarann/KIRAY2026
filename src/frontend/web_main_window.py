"""
Web-based MainWindow - QWebEngineView ile HTML arayüzü
KIRAY2026 HTML Frontend ile son2 Backend entegrasyonu.
"""

import os
import base64
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget
from PySide6.QtCore import QUrl, Slot, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebChannel import QWebChannel

from .web_bridge import WebBridge
from ..backend.controller import Controller
from ..vision.camera_vision import CameraVisionProvider
from ..vision.vision_worker import VisionWorker
from ..common.types import Detection


class WebMainWindow(QMainWindow):
    """
    QWebEngineView kullanarak KIRAY2026 HTML arayüzünü gösteren ana pencere.
    QWebChannel aracılığıyla JavaScript ile Python backend arasında iletişim kurar.
    """
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("KIRAY 2026 - Hava Savunma Sistemi")
        self.resize(1400, 900)
        self.showFullScreen()

        
        # 1. Initialize System Components
        self.vision_provider = CameraVisionProvider()
        self.controller = Controller(vision_provider=self.vision_provider)
        self.vision_worker = VisionWorker(self.vision_provider)
        
        # 1.5 Setup Controller Callbacks
        self.controller.on_fire_callback = self._on_fire_callback
        
        # 2. Setup UI with QWebEngineView
        self._setup_web_view()
        
        # 3. Setup QWebChannel Bridge
        self._setup_web_channel()
        
        # 4. Connect Vision Signals
        self.vision_worker.frame_ready.connect(self._on_frame_ready)
        self.vision_worker.detections_ready.connect(self._on_detections_ready)
        
        # 5. Telemetry Timer (update JS every 100ms)
        self.telemetry_timer = QTimer()
        self.telemetry_timer.timeout.connect(self._send_telemetry_to_js)
        self.telemetry_timer.start(100)
        

        # 6. Start camera
        try:
            # Kullanıcı Index 1'in dahili kamera olduğunu belirtti.
            # Index 0'ı (Diğer kamera) deniyoruz.
            self.vision_provider.start_stream(0)
            print("[WebMainWindow] Kamera (Index 0) başlatılıyor...")
        except Exception as e:
            print(f"Kamera başlatma hatası: {e}")
        
        # 7. Start Vision Thread
        self.vision_worker.start()
        
        print("[WebMainWindow] Sistem başlatıldı.")
    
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
        
        layout.addWidget(self.web_view)
        
        # index.html dosyasının yolunu bul
        frontend_dir = os.path.dirname(os.path.abspath(__file__))
        index_path = os.path.join(frontend_dir, 'index.html')
        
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
    
    @Slot(QImage)
    def _on_frame_ready(self, frame: QImage):
        """VisionWorker'dan gelen frame'i JavaScript'e base64 olarak gönder"""
        # Windows-specific throttling: Skip frames if previous one is still processing
        if hasattr(self, '_frame_processing') and self._frame_processing:
            return  # Skip this frame - previous frame still being sent
        
        self._frame_processing = True
        
        try:
            # QImage'i JPEG formatında byte array'e dönüştür
            from PySide6.QtCore import QBuffer, QByteArray, QIODevice
            
            buffer = QByteArray()
            buf = QBuffer(buffer)
            buf.open(QIODevice.WriteOnly)
            
            # RGB formatına dönüştür (gerekirse)
            if frame.format() != QImage.Format_RGB888:
                frame = frame.convertToFormat(QImage.Format_RGB888)
            
            # WINDOWS FIX: Lower quality for faster encoding (reduces tearing)
            frame.save(buf, "JPEG", 60)  # 60% quality (was 80%)
            
            # Base64 encode
            b64_data = base64.b64encode(buffer.data()).decode('utf-8')
            
            # JavaScript'e gönder - async to avoid blocking
            js_code = f"if(window.updateVideoFrame) window.updateVideoFrame('{b64_data}');"
            self.web_view.page().runJavaScript(js_code, lambda _: self._on_frame_sent())
        except Exception as e:
            print(f"[Frame Update Error] {e}")
            self._frame_processing = False
    
    def _on_frame_sent(self):
        """Called when JavaScript finishes processing the frame"""
        self._frame_processing = False
    
    @Slot(list)
    def _on_detections_ready(self, detections: list):
        """YOLO tespitlerini controller'a ilet"""
        self.controller.update(detections)
        
        # Opsiyonel: Tespitleri JavaScript'e de gönderebiliriz
        if detections:
            detection_data = []
            for det in detections[:10]:  # Max 10 detection
                # Normalize BBox (0.0 - 1.0) -> Frontend için çözünürlük bağımsız hale getir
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
                    'bbox': norm_bbox, # Normalized sent
                    'distance': det.distance or 0
                })
            
            import json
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
