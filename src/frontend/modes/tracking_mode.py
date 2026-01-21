from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QDoubleSpinBox, QHBoxLayout, QPushButton
from PySide6.QtCore import Qt, Signal

class CustomSpinBox(QDoubleSpinBox):
    """Sadece Enter'a basıldığında sinyal gönderen özelleştirilmiş SpinBox"""
    enterPressed = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.enterPressed.emit()
        else:
            super().keyPressEvent(event)

class TrackingModeWidget(QWidget):
    log_signal = Signal(str)

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        layout = QVBoxLayout(self)
        
        # Header
        header = QLabel("MOD 2: TAKİP VE İMHA")
        header.setStyleSheet("font-size: 18px; font-weight: bold; color: #FFEB3B; margin-bottom: 20px;")
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        # Status Label
        self.status_label = QLabel("Hedef Aranıyor...")
        self.status_label.setStyleSheet("font-size: 14px; color: white;")
        layout.addWidget(self.status_label, alignment=Qt.AlignCenter)
        
        layout.addSpacing(20)
        
        # --- Config Section ---
        config_container = QWidget()
        config_container.setStyleSheet("background-color: #333; border-radius: 5px; padding: 10px;")
        config_layout = QVBoxLayout(config_container)
        
        lbl_cfg = QLabel("PARAMETRELER")
        lbl_cfg.setStyleSheet("font-weight: bold; color: orange;")
        config_layout.addWidget(lbl_cfg)
        
        # Min Engagement Distance Input
        dist_layout = QHBoxLayout()
        lbl_dist = QLabel("Min Ateş Mesafesi (m):")
        lbl_dist.setStyleSheet("color: white;")
        
        # Using Custom SpinBox
        self.spin_dist = CustomSpinBox()
        self.spin_dist.setRange(0.0, 150.0)
        self.spin_dist.setValue(5.0) # Varsayılan
        self.spin_dist.setSingleStep(0.5)
        self.spin_dist.setKeyboardTracking(False)
        self.spin_dist.setDecimals(1)
        self.spin_dist.setSuffix(" m")
        self.spin_dist.setAlignment(Qt.AlignCenter)
        
        # Modern Styling
        self.spin_dist.setStyleSheet("""
            QDoubleSpinBox {
                background-color: #222;
                color: #00FF00;
                font-size: 24px;
                font-weight: bold;
                border: 2px solid #555;
                border-radius: 10px;
                padding: 10px;
                min-height: 50px;
            }
            QDoubleSpinBox:hover {
                border: 2px solid #00FF00;
            }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 40px;
                background-color: #444;
                border-radius: 5px;
                margin: 2px;
            }
            QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
                background-color: #666;
            }
        """)
        
        # editingFinished yerine kendi enterPressed sinyalimizi kullanıyoruz
        self.spin_dist.enterPressed.connect(self._on_editing_finished)
        
        # Enter Button
        self.btn_enter = QPushButton("ENTER")
        self.btn_enter.setFixedSize(100, 74) # Spinbox ile aynı yükseklikte
        self.btn_enter.setFocusPolicy(Qt.NoFocus)
        self.btn_enter.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                font-weight: bold;
                font-size: 16px;
                border-radius: 10px;
                border: 2px solid #1976D2;
            }
            QPushButton:pressed {
                background-color: #1976D2;
            }
        """)
        self.btn_enter.clicked.connect(self._on_editing_finished)
        
        dist_layout.addWidget(lbl_dist)
        dist_layout.addWidget(self.spin_dist)
        dist_layout.addWidget(self.btn_enter) # Butonu ekle
        config_layout.addLayout(dist_layout)
        
        layout.addWidget(config_container)
        
        layout.addStretch()

    def _on_editing_finished(self):
        val = self.spin_dist.value()
        self.controller.set_tracking_min_distance(val)
        self.log_signal.emit(f"Parametre Güncellendi: Min Mesafe -> {val}m")
        # SpinBox focus'u bırakmasını sağla (görsel olarak işlem bittiğini göstermek için)
        self.spin_dist.clearFocus()

