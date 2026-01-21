from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

class ScanningModeWidget(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("TARAMA MODU ARAYÜZÜ"))
        layout.addWidget(QLabel("Radar Taraması Yapılıyor..."))
