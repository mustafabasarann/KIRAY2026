from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PySide6.QtCore import Qt

class StandbyModeWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        
        # Logo or Welcome Text
        lbl_welcome = QLabel("KIRAY 2026\nHAVA SAVUNMA SİSTEMİ")
        lbl_welcome.setAlignment(Qt.AlignCenter)
        lbl_welcome.setStyleSheet("font-size: 24px; font-weight: bold; color: #4CAF50; margin-bottom: 20px;")
        
        lbl_info = QLabel("Sistem Hazır.\nLütfen aşağıdan bir mod (Aşama) seçiniz.")
        lbl_info.setAlignment(Qt.AlignCenter)
        lbl_info.setStyleSheet("font-size: 14px; color: gray;")
        
        layout.addWidget(lbl_welcome)
        layout.addWidget(lbl_info)
