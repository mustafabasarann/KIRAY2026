from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QGridLayout, QTabWidget
from PySide6.QtCore import Qt, Signal
from ...common.types import SystemMode

class ManualModeWidget(QWidget):
    log_signal = Signal(str) # Log sinyali tanımla

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        
        # ... (rest of init) ...
        self.layout = QVBoxLayout(self)
        
        # 1. Header
        self.header = QLabel("MANUEL KONTROL MERKEZİ")
        self.header.setAlignment(Qt.AlignCenter)
        self.header.setStyleSheet("font-size: 20px; font-weight: bold; margin: 10px; color: #4CAF50;")
        self.layout.addWidget(self.header)

        # 2. Tabs for 3 sub-sections
        self.tabs = QTabWidget()
        self.layout.addWidget(self.tabs)
        
        # --- TAB 1: Klavye ile Vurma ---
        self.tab_keyboard = QWidget()
        self._setup_keyboard_tab()
        self.tabs.addTab(self.tab_keyboard, "🎹 Klavye Kontrol")

        # --- TAB 2: Ekran Butonları ---
        self.tab_buttons = QWidget()
        self._setup_buttons_tab()
        self.tabs.addTab(self.tab_buttons, "🎛️ Ekran Butonları")

        # --- TAB 3: Joystick / PS5 ---
        self.tab_joystick = QWidget()
        self._setup_joystick_tab()
        self.tabs.addTab(self.tab_joystick, "🎮 Joystick / PS5")

        # Keyboard focus needed globally for the widget
        self.setFocusPolicy(Qt.StrongFocus)

    # ... (setup methods same until Connect Signals) ...

    def _setup_keyboard_tab(self):
        layout = QVBoxLayout(self.tab_keyboard)
        layout.setAlignment(Qt.AlignCenter)
        
        info_label = QLabel(
            "KLAVYE KONTROLÜ AKTİF\n\n"
            "W : Yukarı\n"
            "S : Aşağı\n"
            "A : Sol\n"
            "D : Sağ\n\n"
            "❌ (X Tuşu) : ATEŞ"
        )
        info_label.setAlignment(Qt.AlignCenter)
        info_label.setStyleSheet("font-size: 16px; font-weight: bold; color: white;")
        layout.addWidget(info_label)

    def _setup_buttons_tab(self):
        layout = QVBoxLayout(self.tab_buttons)
        
        dpad_container = QWidget()
        dpad_layout = QGridLayout(dpad_container)
        layout.addWidget(dpad_container, alignment=Qt.AlignCenter)
        
        self.btn_up = QPushButton("YUKARI")
        self.btn_down = QPushButton("AŞAĞI")
        self.btn_left = QPushButton("SOL")
        self.btn_right = QPushButton("SAĞ")
        self.btn_fire = QPushButton("ATEŞ")
        
        btn_style = "font-weight: bold; padding: 20px; font-size: 14px;"
        fire_style = "background-color: #D32F2F; color: white; font-weight: bold; padding: 20px; border-radius: 50%;"
        
        for btn in [self.btn_up, self.btn_down, self.btn_left, self.btn_right]:
            btn.setStyleSheet(btn_style)
            btn.setFocusPolicy(Qt.NoFocus) # Prevent stealing arrows
            
        self.btn_fire.setStyleSheet(fire_style)
        self.btn_fire.setFixedSize(100, 100)
        self.btn_fire.setFocusPolicy(Qt.NoFocus)

        dpad_layout.addWidget(self.btn_up, 0, 1)
        dpad_layout.addWidget(self.btn_left, 1, 0)
        dpad_layout.addWidget(self.btn_right, 1, 2)
        dpad_layout.addWidget(self.btn_down, 2, 1)
        
        layout.addSpacing(20)
        layout.addWidget(self.btn_fire, alignment=Qt.AlignCenter)

        # Connect Signals with Logging
        self.btn_up.pressed.connect(lambda: self._manual_move(0, 1.0, "YUKARI"))
        self.btn_up.released.connect(lambda: self._manual_move(0, 0.0, None))
        
        self.btn_down.pressed.connect(lambda: self._manual_move(0, -1.0, "AŞAĞI"))
        self.btn_down.released.connect(lambda: self._manual_move(0, 0.0, None))
        
        self.btn_left.pressed.connect(lambda: self._manual_move(-1.0, 0.0, "SOL"))
        self.btn_left.released.connect(lambda: self._manual_move(0, 0.0, None))
        
        self.btn_right.pressed.connect(lambda: self._manual_move(1.0, 0.0, "SAĞ"))
        self.btn_right.released.connect(lambda: self._manual_move(0, 0.0, None))
        
        self.btn_fire.clicked.connect(self._fire_action)

    def _setup_joystick_tab(self):
        layout = QVBoxLayout(self.tab_joystick)
        layout.setAlignment(Qt.AlignCenter)
        
        status_label = QLabel("JOYSTICK / PS5 KOLU ARANIYOR...")
        status_label.setStyleSheet("font-size: 16px; color: orange; font-weight: bold;")
        icon_label = QLabel("🎮")
        icon_label.setStyleSheet("font-size: 64px;")
        desc_label = QLabel("Lütfen kolu USB üzerinden bağlayın.\nSistem otomatik olarak algılayacaktır.")
        desc_label.setAlignment(Qt.AlignCenter)
        
        layout.addWidget(icon_label, alignment=Qt.AlignCenter)
        layout.addWidget(status_label, alignment=Qt.AlignCenter)
        layout.addWidget(desc_label, alignment=Qt.AlignCenter)

    def _manual_move(self, az, el, name):
        self.controller.set_manual_velocity(az, el)
        if name:
            self.log_signal.emit(f"Manuel Hareket: {name}")

    def _fire_action(self):
        print("ATEŞLENDİ! (MANUEL)")
        self.log_signal.emit("ATEŞLENDİ! (MANUEL)")
        # self.controller.fire() # Mock fire call if needed