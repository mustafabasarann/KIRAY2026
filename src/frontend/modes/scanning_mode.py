from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout, QListWidget, QListWidgetItem
from PySide6.QtCore import Qt

class ScanningModeWidget(QWidget):
    """MOD 3: Seçmeli Otonom Mod Arayüzü"""
    
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        layout = QVBoxLayout(self)
        
        # Header
        header = QLabel("MOD 3: SEÇMELİ OTONOM")
        header.setStyleSheet("font-size: 18px; font-weight: bold; color: #2196F3; margin-bottom: 10px;")
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        # Status Label
        self.status_label = QLabel("Düşman Taranıyor...")
        self.status_label.setStyleSheet("font-size: 14px; color: white;")
        layout.addWidget(self.status_label, alignment=Qt.AlignCenter)
        
        layout.addSpacing(15)
        
        # --- Priority List Section ---
        priority_container = QWidget()
        priority_container.setStyleSheet("background-color: #333; border-radius: 5px; padding: 10px;")
        priority_layout = QVBoxLayout(priority_container)
        
        lbl_priority = QLabel("🎯 HEDEF ÖNCELİK SIRASI")
        lbl_priority.setStyleSheet("font-weight: bold; color: orange;")
        priority_layout.addWidget(lbl_priority)
        
        self.priority_list = QListWidget()
        self.priority_list.setStyleSheet("""
            QListWidget { background-color: #1E1E1E; color: white; border: none; }
            QListWidget::item { padding: 8px; border-bottom: 1px solid #444; }
            QListWidget::item:selected { background-color: #4CAF50; }
        """)
        self._populate_priority_list()
        priority_layout.addWidget(self.priority_list)
        
        layout.addWidget(priority_container)
        
        layout.addSpacing(15)
        
        # --- Info Section ---
        info_container = QWidget()
        info_layout = QVBoxLayout(info_container)
        
        lbl_info_title = QLabel("ℹ️ MOD BİLGİSİ")
        lbl_info_title.setStyleSheet("font-weight: bold; color: gray;")
        info_layout.addWidget(lbl_info_title)
        
        info_text = QLabel(
            "• DOST hedefler (ALLY_PLANE) vurulmaz.\n"
            "• En yüksek öncelikli DÜŞMAN seçilir.\n"
            "• Menzil kurallarına göre ateş edilir."
        )
        info_text.setStyleSheet("color: #AAA; font-size: 12px;")
        info_layout.addWidget(info_text)
        
        layout.addWidget(info_container)
        
        layout.addStretch()

    def _populate_priority_list(self):
        priorities = [
            ("🚀 FÜZE (ROCKET)", "En Yüksek - Puan: 10"),
            ("✈️ F16", "Yüksek - Puan: 8"),
            ("🚁 HELİKOPTER", "Orta - Puan: 6"),
            ("🛸 İHA (UAV)", "Düşük - Puan: 4"),
            ("🪁 Mini İHA", "En Düşük - Puan: 2"),
        ]
        for name, desc in priorities:
            item = QListWidgetItem(f"{name}\n   {desc}")
            self.priority_list.addItem(item)

