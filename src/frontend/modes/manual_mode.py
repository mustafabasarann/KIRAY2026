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

    def is_keyboard_tab_active(self) -> bool:
        """Returns True if the Keyboard tab is currently selected."""
        return self.tabs.currentIndex() == 0

    # ... (setup methods same until Connect Signals) ...

    def _setup_keyboard_tab(self):
        layout = QVBoxLayout(self.tab_keyboard)
        layout.setAlignment(Qt.AlignCenter)
        
        # Helper to create a styled key label
        def create_key(text, width=60):
            lbl = QLabel(text)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setFixedSize(width, 60)
            lbl.setStyleSheet("""
                background-color: #444; 
                color: white; 
                border: 2px solid #666; 
                border-radius: 8px; 
                font-size: 20px; 
                font-weight: bold;
            """)
            return lbl

        # Grid for Arrow Keys
        key_container = QWidget()
        k_layout = QGridLayout(key_container)
        
        #   ^
        # < v >
        k_layout.addWidget(create_key("↑"), 0, 1)
        k_layout.addWidget(create_key("←"), 1, 0)
        k_layout.addWidget(create_key("↓"), 1, 1)
        k_layout.addWidget(create_key("→"), 1, 2)
        
        layout.addWidget(key_container, alignment=Qt.AlignCenter)
        
        layout.addSpacing(20)
        
        # Space Key
        space_key = create_key("SPACE (ATEŞ)", width=200)
        space_key.setStyleSheet("""
            background-color: #D32F2F; 
            color: white; 
            border: 2px solid #B71C1C; 
            border-radius: 8px; 
            font-size: 18px; 
            font-weight: bold;
        """)
        layout.addWidget(space_key, alignment=Qt.AlignCenter)
        
        layout.addStretch()

    def _setup_buttons_tab(self):
        layout = QVBoxLayout(self.tab_buttons)
        
        dpad_container = QWidget()
        dpad_layout = QGridLayout(dpad_container)
        dpad_layout.setSpacing(10) # Butonlar arası boşluk
        layout.addWidget(dpad_container, alignment=Qt.AlignCenter)
        
        # Helper to create styled buttons
        def create_btn(text):
            btn = QPushButton(text)
            btn.setStyleSheet("""
                QPushButton {
                    font-weight: bold; 
                    padding: 15px; 
                    font-size: 14px;
                    background-color: #444;
                    color: white;
                    border: 2px solid #555;
                    border-radius: 8px;
                }
                QPushButton:pressed {
                    background-color: #666;
                }
            """)
            btn.setFocusPolicy(Qt.NoFocus)
            return btn

        # Create 8 Directional Buttons
        self.btn_up_left    = create_btn("↖")
        self.btn_up         = create_btn("↑")
        self.btn_up_right   = create_btn("↗")
        self.btn_left       = create_btn("←")
        # Center is empty or can be a dot
        self.btn_right      = create_btn("→")
        self.btn_down_left  = create_btn("↙")
        self.btn_down       = create_btn("↓")
        self.btn_down_right = create_btn("↘")

        # Layout 3x3
        # Row 0
        dpad_layout.addWidget(self.btn_up_left, 0, 0)
        dpad_layout.addWidget(self.btn_up, 0, 1)
        dpad_layout.addWidget(self.btn_up_right, 0, 2)
        # Row 1
        dpad_layout.addWidget(self.btn_left, 1, 0)
        # Center (1,1) empty
        dpad_layout.addWidget(self.btn_right, 1, 2)
        # Row 2
        dpad_layout.addWidget(self.btn_down_left, 2, 0)
        dpad_layout.addWidget(self.btn_down, 2, 1)
        dpad_layout.addWidget(self.btn_down_right, 2, 2)
        
        layout.addSpacing(20)
        
        # Fire Button
        self.btn_fire = QPushButton("ATEŞ")
        self.btn_fire.setStyleSheet("""
            QPushButton {
                background-color: #D32F2F; 
                color: white; 
                font-weight: bold; 
                padding: 10px; 
                border-radius: 50%;
                font-size: 18px;
            }
            QPushButton:pressed {
                background-color: #B71C1C;
            }
        """)
        self.btn_fire.setFixedSize(120, 120)
        self.btn_fire.setFocusPolicy(Qt.NoFocus)
        layout.addWidget(self.btn_fire, alignment=Qt.AlignCenter)

        # Connect Signals (8 Directions)
        # Up (0, +1)
        self.btn_up.pressed.connect(lambda: self._manual_move(0.0, 1.0, "YUKARI"))
        self.btn_up.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
        # Down (0, -1)
        self.btn_down.pressed.connect(lambda: self._manual_move(0.0, -1.0, "AŞAĞI"))
        self.btn_down.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
        # Left (-1, 0)
        self.btn_left.pressed.connect(lambda: self._manual_move(-1.0, 0.0, "SOL"))
        self.btn_left.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
        # Right (+1, 0)
        self.btn_right.pressed.connect(lambda: self._manual_move(1.0, 0.0, "SAĞ"))
        self.btn_right.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
        # Up-Left (-1, +1)
        self.btn_up_left.pressed.connect(lambda: self._manual_move(-1.0, 1.0, "SOL+YUKARI"))
        self.btn_up_left.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
        # Up-Right (+1, +1)
        self.btn_up_right.pressed.connect(lambda: self._manual_move(1.0, 1.0, "SAĞ+YUKARI"))
        self.btn_up_right.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
        # Down-Left (-1, -1)
        self.btn_down_left.pressed.connect(lambda: self._manual_move(-1.0, -1.0, "SOL+AŞAĞI"))
        self.btn_down_left.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
        # Down-Right (+1, -1)
        self.btn_down_right.pressed.connect(lambda: self._manual_move(1.0, -1.0, "SAĞ+AŞAĞI"))
        self.btn_down_right.released.connect(lambda: self._manual_move(0.0, 0.0, None))
        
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