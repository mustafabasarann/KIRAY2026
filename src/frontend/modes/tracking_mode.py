from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

class TrackingModeWidget(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("TAKİP MODU ARAYÜZÜ"))
        layout.addWidget(QLabel("Hedef Kilitlendi. Veriler akıyor..."))
