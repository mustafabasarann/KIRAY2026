
from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QLabel, QHBoxLayout, QPushButton, QStackedWidget, QTextEdit
from PySide6.QtCore import Qt, Slot, QTimer
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QFont
import datetime

from ..backend.controller import Controller  # Use Real Controller
from ..vision.camera_vision import CameraVisionProvider
from ..vision.vision_worker import VisionWorker
from ..common.types import SystemMode, Detection

# Import Mode Widgets
from .modes.standby_mode import StandbyModeWidget
from .modes.manual_mode import ManualModeWidget
from .modes.tracking_mode import TrackingModeWidget
from .modes.scanning_mode import ScanningModeWidget

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("KIRAY 2026 - Hava Savunma Sistemi Arayüzü")
        self.resize(1200, 850)

        # 1. Initialize System Components
        self.vision_provider = CameraVisionProvider()
        self.controller = Controller(vision_provider=self.vision_provider) # Real Controller
        self.vision_worker = VisionWorker(self.vision_provider)


        # 2. Setup UI
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        self._setup_video_panel()
        self._setup_control_panel()

        # 3. Connect Signals
        self.vision_worker.frame_ready.connect(self.update_video_label)
        self.vision_worker.detections_ready.connect(self.handle_detections)

        # Timer for polling system state (every 100ms)
        self.state_timer = QTimer()
        self.state_timer.timeout.connect(self.update_system_state)
        self.state_timer.start(100)

        # 4. Start camera in MAIN thread first (macOS camera permission prompt needs this)
        try:
            self.vision_provider.start_stream(0)
        except Exception as e:
            self.log(f"Kamera başlatma hatası (main thread): {e}")

        # 5. Start Vision Thread
        self.vision_worker.start()
        
        self.log("Sistem Başlatıldı (BACKEND AKTİF).")
        
        # Klavye Durumu (Çapraz hareket için)
        self.pressed_keys = set()
        # Son tespitler (overlay çizimi için)
        self._last_detections: list[Detection] = []
        self._last_detection_summary: str = ""

    def _setup_video_panel(self):
        # Video Display Area
        self.video_container = QWidget()
        self.video_layout = QVBoxLayout(self.video_container)
        
        self.video_label = QLabel("Kamera Başlatılıyor...")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("background-color: black; color: white;")
        self.video_label.setMinimumSize(640, 480)
        
        self.video_layout.addWidget(self.video_label)
        
        # --- LOG CONSOLE (Bottom of Video Panel) ---
        self.log_label = QLabel("SİSTEM LOGLARI / VERİ AKIŞI")
        self.log_label.setStyleSheet("font-weight: bold; color: gray; margin-top: 10px;")
        self.video_layout.addWidget(self.log_label)
        
        self.log_console = QTextEdit()
        self.log_console.setReadOnly(True)
        self.log_console.setMaximumHeight(200)
        self.log_console.setStyleSheet("background-color: #1E1E1E; color: #00FF00; font-family: Courier;")
        self.video_layout.addWidget(self.log_console)

        self.main_layout.addWidget(self.video_container, stretch=2)

    def _setup_control_panel(self):
        # Side Panel: Contains a StackedWidget for Mode-Specific UIs
        self.control_panel = QWidget()
        self.control_layout = QVBoxLayout(self.control_panel)
        
        # --- Common Info Header ---
        self.info_container = QWidget()
        self.info_layout = QVBoxLayout(self.info_container)
        self.lbl_mode_status = QLabel("Mod: ---")
        self.lbl_mode_status.setStyleSheet("font-size: 16px; font-weight: bold; color: #FFD700; background-color: #333; padding: 10px; border-radius: 5px;")
        self.lbl_telemetry = QLabel("Az: 0.0 | El: 0.0 | Dist: 0.0m")
        self.lbl_telemetry.setStyleSheet("font-size: 12px; color: white; margin-top: 5px;")
        
        self.info_layout.addWidget(self.lbl_mode_status)
        self.info_layout.addWidget(self.lbl_telemetry)
        self.control_layout.addWidget(self.info_container)

        # --- Mode Stack ---
        self.mode_stack = QStackedWidget()
        
        # 0. IDLE Page (Standby)
        self.page_standby = StandbyModeWidget()
        self.mode_stack.addWidget(self.page_standby)
        
        # 1. MANUAL Page
        self.page_manual = ManualModeWidget(self.controller)
        self.page_manual.log_signal.connect(self.log) # Bağlantı eklendi
        self.mode_stack.addWidget(self.page_manual)
        
        # 2. TRACKING Page
        self.page_tracking = TrackingModeWidget(self.controller)
        self.page_tracking.log_signal.connect(self.log) # Bağlantı eklendi
        self.mode_stack.addWidget(self.page_tracking)
        
        # 3. SCANNING Page
        self.page_scanning = ScanningModeWidget(self.controller)
        self.page_scanning.log_signal.connect(self.log) # Bağlantı eklendi
        self.mode_stack.addWidget(self.page_scanning)

        self.control_layout.addWidget(self.mode_stack)
        
        # --- Global Controls (Always visible) ---
        self.global_controls = QWidget()
        layout_global = QHBoxLayout(self.global_controls)
        
        btn_manual = QPushButton("AŞAMA 1")
        btn_manual.setFocusPolicy(Qt.NoFocus) # Prevent stealing arrow keys
        btn_manual.clicked.connect(lambda: self._change_mode(SystemMode.ASAMA_1))
        
        btn_track = QPushButton("AŞAMA 2")
        btn_track.setFocusPolicy(Qt.NoFocus)
        btn_track.clicked.connect(lambda: self._change_mode(SystemMode.ASAMA_2))

        btn_scan = QPushButton("AŞAMA 3")
        btn_scan.setFocusPolicy(Qt.NoFocus)
        btn_scan.clicked.connect(lambda: self._change_mode(SystemMode.ASAMA_3))

        layout_global.addWidget(btn_manual)
        layout_global.addWidget(btn_track)
        layout_global.addWidget(btn_scan)
        
        self.control_layout.addWidget(self.global_controls)

        self.main_layout.addWidget(self.control_panel, stretch=1)
        
        # Force Focus to Window
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFocus()

    def _change_mode(self, mode: SystemMode):
        self.controller.set_mode(mode)
        self.log(f"Mod Değiştirildi -> {mode.value}")

    @Slot(QImage)
    def update_video_label(self, frame: QImage):
        pixmap = QPixmap.fromImage(frame)

        # --- Overlay: YOLO tespit kutularını çiz ---
        if self._last_detections:
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setFont(QFont("Arial", 10))

            pen = QPen(QColor(0, 255, 0))
            pen.setWidth(2)
            painter.setPen(pen)

            for det in self._last_detections:
                try:
                    x1, y1, x2, y2 = det.bbox
                    painter.drawRect(x1, y1, max(1, x2 - x1), max(1, y2 - y1))
                    label = f"{det.class_name.value} ({det.confidence:.2f}) id:{det.id}"
                    painter.drawText(x1 + 4, max(12, y1 - 4), label)
                except Exception:
                    # Tespit formatı beklenmedikse UI çökmemeli
                    continue

            painter.end()

        self.video_label.setPixmap(pixmap.scaled(
            self.video_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        ))

    @Slot(list)
    def handle_detections(self, detections: list):
        # UI overlay için sakla
        self._last_detections = detections or []

        # Çalıştığını anlamak için: sadece özet değişince logla
        if self._last_detections:
            summary = f"{len(self._last_detections)} hedef: " + ", ".join(
                [f"{d.class_name.value}({d.id})" for d in self._last_detections[:5]]
            )
        else:
            summary = "0 hedef"
        if summary != self._last_detection_summary:
            self._last_detection_summary = summary
            self.log(f"[YOLO] {summary}")

        # 1. Pass detections to Controller Logic
        self.controller.update(detections)
        
        if detections:
            # Opsiyonel: Log detected classes
            pass

    @Slot()
    def update_system_state(self):
        state = self.controller.get_state()
        
        # Update Header
        self.lbl_mode_status.setText(f"SİSTEM MODU: {state.mode.value}")
        self.lbl_telemetry.setText(f"Az: {state.current_azimuth:.1f}° | El: {state.current_elevation:.1f}° | Dist: {state.distance_measure:.1f}m")

        # Switch Stack Page based on Mode
        if state.mode == SystemMode.IDLE:
            self.mode_stack.setCurrentWidget(self.page_standby)
        elif state.mode == SystemMode.ASAMA_1:
            self.mode_stack.setCurrentWidget(self.page_manual)
        elif state.mode == SystemMode.ASAMA_2:
            self.mode_stack.setCurrentWidget(self.page_tracking)
        elif state.mode == SystemMode.ASAMA_3:
            self.mode_stack.setCurrentWidget(self.page_scanning)

    def log(self, message: str):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_console.append(f"[{timestamp}] {message}")

    # --- KEYBOARD HANDLING (Arrow Keys for Manual Mode) ---
    def keyPressEvent(self, event):
        # Sadece ASAMA_1 (Manuel) modunda yön tuşlarını yakala
        # VE ManualMode sayfasında "Klavye" sekmesi açık olmalı
        if self.controller.get_state().mode != SystemMode.ASAMA_1:
            super().keyPressEvent(event)
            return
            
        if not self.page_manual.is_keyboard_tab_active():
            super().keyPressEvent(event)
            return
            
        key = event.key()
        if key == Qt.Key_Up:
            self.pressed_keys.add("UP")
        elif key == Qt.Key_Down:
            self.pressed_keys.add("DOWN")
        elif key == Qt.Key_Left:
            self.pressed_keys.add("LEFT")
        elif key == Qt.Key_Right:
            self.pressed_keys.add("RIGHT")
        elif key == Qt.Key_Space:
            self.log("ATEŞLENDİ! (Klavye)")
            self.controller.fire()
        else:
            super().keyPressEvent(event)
            return
        
        self._update_movement_from_keys()

    def keyReleaseEvent(self, event):
        if self.controller.get_state().mode != SystemMode.ASAMA_1:
            super().keyReleaseEvent(event)
            return

        if not self.page_manual.is_keyboard_tab_active():
            super().keyReleaseEvent(event)
            return
            
        key = event.key()
        if key == Qt.Key_Up:
            self.pressed_keys.discard("UP")
        elif key == Qt.Key_Down:
            self.pressed_keys.discard("DOWN")
        elif key == Qt.Key_Left:
            self.pressed_keys.discard("LEFT")
        elif key == Qt.Key_Right:
            self.pressed_keys.discard("RIGHT")
        else:
            super().keyReleaseEvent(event)
            return
        
        self._update_movement_from_keys()

    def _update_movement_from_keys(self):
        az = 0.0
        el = 0.0
        
        direction_name = []
        if "UP" in self.pressed_keys: 
            el += 1.0
            direction_name.append("YUKARI")
        if "DOWN" in self.pressed_keys: 
            el -= 1.0
            direction_name.append("AŞAĞI")
        if "LEFT" in self.pressed_keys: 
            az -= 1.0
            direction_name.append("SOL")
        if "RIGHT" in self.pressed_keys: 
            az += 1.0
            direction_name.append("SAĞ")
        
        self.controller.set_manual_velocity(az, el)
        
        # Log Logic: Sadece durum değiştiğinde log at
        current_dir_str = "+".join(direction_name) if direction_name else "DUR"
        
        if not hasattr(self, '_last_dir_str'):
            self._last_dir_str = "DUR"
            
        if current_dir_str != self._last_dir_str:
            if current_dir_str != "DUR":
                self.log(f"Manuel Hareket: {current_dir_str}")
            self._last_dir_str = current_dir_str

    def closeEvent(self, event):
        self.vision_worker.stop()
        event.accept()