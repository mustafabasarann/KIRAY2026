
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QGridLayout, QCheckBox, QDoubleSpinBox, QGroupBox, QPushButton, QHBoxLayout, QRadioButton, QButtonGroup
from PySide6.QtCore import Qt, Signal
from ...common.types import TargetType

class ScanningModeWidget(QWidget):
    # Log mesajlarını ana pencereye göndermek için sinyal
    log_signal = Signal(str)

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        
        main_layout = QVBoxLayout(self)
        
        # Header
        header = QLabel("AŞAMA 3: SEÇİCİ OTONOM KONFİGÜRASYONU")
        header.setStyleSheet("font-size: 18px; font-weight: bold; color: #00FF00; margin-bottom: 10px;")
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)
        
        # --- OPERATION PANEL (New) ---
        self.op_group = QGroupBox("Operasyon Kontrolü")
        self.op_group.setStyleSheet("QGroupBox { border: 1px solid #00AAFF; margin-top: 10px; color: #00AAFF; font-weight: bold; }")
        op_layout = QVBoxLayout(self.op_group)
        
        # 1. Tracking Toggle
        self.btn_tracking = QPushButton("TAKİBİ BAŞLAT (START TRACKING)")
        self.btn_tracking.setCheckable(True)
        self.btn_tracking.setStyleSheet("background-color: #333; color: white; padding: 10px; font-weight: bold;")
        self.btn_tracking.toggled.connect(self._on_tracking_toggled)
        op_layout.addWidget(self.btn_tracking)
        
        # 2. Fire Mode
        fire_mode_layout = QHBoxLayout()
        self.radio_auto = QRadioButton("OTONOM ATIŞ (AUTO)")
        self.radio_manual = QRadioButton("MANUEL ATIŞ")
        self.radio_auto.setChecked(True) # Default
        
        self.btn_group_fire = QButtonGroup(self)
        self.btn_group_fire.addButton(self.radio_auto)
        self.btn_group_fire.addButton(self.radio_manual)
        
        self.radio_auto.toggled.connect(self._on_fire_mode_changed)
        
        fire_mode_layout.addWidget(self.radio_auto)
        fire_mode_layout.addWidget(self.radio_manual)
        op_layout.addLayout(fire_mode_layout)
        
        # 3. Manual Fire Button
        self.btn_manual_fire = QPushButton("ATEŞ ET (MANUEL)")
        self.btn_manual_fire.setStyleSheet("background-color: #AA0000; color: white; font-weight: bold; padding: 10px;")
        self.btn_manual_fire.setEnabled(False) # Default disabled (Auto mode)
        self.btn_manual_fire.clicked.connect(self._on_manual_fire_clicked)
        op_layout.addWidget(self.btn_manual_fire)
        
        main_layout.addWidget(self.op_group)

        # Configuration Grid
        self.config_group = QGroupBox("Hedef Kuralları")
        self.config_group.setStyleSheet("QGroupBox { border: 1px solid gray; margin-top: 10px; }")
        grid_layout = QGridLayout(self.config_group)
        
        # Column Headers
        grid_layout.addWidget(QLabel("Hedef Tipi"), 0, 0)
        grid_layout.addWidget(QLabel("Aktif"), 0, 1)
        grid_layout.addWidget(QLabel("Min (m)"), 0, 2)
        grid_layout.addWidget(QLabel("Max (m)"), 0, 3)
        
        # Rows for each Enemy Type
        self.controls = {}
        row = 1
        
        # List of enemies to configure
        enemies = [
            TargetType.F16,
            TargetType.HELICOPTER,
            TargetType.ROCKET,
            TargetType.UAV,
            TargetType.MINI_UAV
        ]
        
        # Default defaults
        defaults = {
            TargetType.F16: (10.0, 15.0),
            TargetType.HELICOPTER: (5.0, 15.0),
            TargetType.ROCKET: (5.0, 15.0),
            TargetType.UAV: (0.0, 15.0),
            TargetType.MINI_UAV: (0.0, 15.0)
        }

        for t_type in enemies:
            # Label
            lbl = QLabel(t_type.value)
            lbl.setStyleSheet("font-weight: bold;")
            grid_layout.addWidget(lbl, row, 0)
            
            # Checkbox (Enabled)
            chk = QCheckBox()
            chk.setChecked(True)
            # chk.stateChanged.connect(...) # Canlı güncelleme kaldırıldı
            grid_layout.addWidget(chk, row, 1)
            
            # Min Spin
            spin_min = QDoubleSpinBox()
            spin_min.setRange(0.0, 200.0)
            spin_min.setValue(defaults[t_type][0])
            spin_min.setSingleStep(0.5)
            # spin_min.valueChanged.connect(...) # Canlı güncelleme kaldırıldı
            grid_layout.addWidget(spin_min, row, 2)
            
            # Max Spin
            spin_max = QDoubleSpinBox()
            spin_max.setRange(0.0, 200.0)
            spin_max.setValue(defaults[t_type][1])
            spin_max.setSingleStep(0.5)
            # spin_max.valueChanged.connect(...) # Canlı güncelleme kaldırıldı
            grid_layout.addWidget(spin_max, row, 3)
            
            self.controls[t_type] = {
                "chk": chk,
                "min": spin_min,
                "max": spin_max
            }
            row += 1
            
        main_layout.addWidget(self.config_group)
        
        # --- SAVE BUTTON ---
        btn_save = QPushButton("AYARLARI KAYDET VE UYGULA")
        btn_save.setStyleSheet("background-color: #00AA00; color: white; font-weight: bold; padding: 10px; margin-top: 10px;")
        btn_save.clicked.connect(self._on_save_clicked)
        main_layout.addWidget(btn_save)
        
        main_layout.addStretch()

    def _on_tracking_toggled(self, checked):
        if checked:
            self.btn_tracking.setText("TAKİBİ DURDUR (STOP TRACKING)")
            self.btn_tracking.setStyleSheet("background-color: #AA0000; color: white; padding: 10px; font-weight: bold;")
            self.log_signal.emit("TAKİP BAŞLATILDI. Motorlar aktif.")
        else:
            self.btn_tracking.setText("TAKİBİ BAŞLAT (START TRACKING)")
            self.btn_tracking.setStyleSheet("background-color: #333; color: white; padding: 10px; font-weight: bold;")
            self.log_signal.emit("Takip DURDURULDU. Pasif izleme modu.")
            
        self.controller.set_stage3_tracking(checked)

    def _on_fire_mode_changed(self):
        is_auto = self.radio_auto.isChecked()
        self.controller.set_stage3_auto_fire(is_auto)
        
        if is_auto:
            self.btn_manual_fire.setEnabled(False)
            self.btn_manual_fire.setStyleSheet("background-color: #550000; color: gray; font-weight: bold; padding: 10px;")
            self.log_signal.emit("Mod: OTONOM ATIŞ (Sistem karar verir)")
        else:
            self.btn_manual_fire.setEnabled(True)
            self.btn_manual_fire.setStyleSheet("background-color: #FF0000; color: white; font-weight: bold; padding: 10px;")
            self.log_signal.emit("Mod: MANUEL ATIŞ (Sadece butona basınca)")

    def _on_manual_fire_clicked(self):
        self.log_signal.emit("MANUEL ATEŞ EMRİ GÖNDERİLDİ!")
        self.controller.fire()

    def _on_save_clicked(self):
        self.log_signal.emit("Ayarlar kaydediliyor...")
        count = 0
        
        for t_type, widgets in self.controls.items():
            # 1. Update Enabled Status
            is_enabled = widgets["chk"].isChecked()
            self.controller.set_stage3_target_enabled(t_type, is_enabled)
            
            # 2. Update Range Rules
            min_val = widgets["min"].value()
            max_val = widgets["max"].value()
            
            # Validation (Simple swap if wrong)
            if min_val > max_val:
                min_val, max_val = max_val, min_val
                widgets["min"].setValue(min_val)
                widgets["max"].setValue(max_val)
                
            self.controller.update_stage3_rule(t_type, min_val, max_val)
            
            status_str = "AKTİF" if is_enabled else "PASİF"
            self.log_signal.emit(f" > {t_type.name}: {status_str} | Menzil: {min_val}-{max_val}m")
            count += 1
            
        self.log_signal.emit(f"Toplam {count} kural güncellendi.")

