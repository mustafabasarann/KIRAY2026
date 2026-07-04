"""
QWebChannel Bridge - JavaScript ile Python Controller arasındaki köprü
KIRAY2026 HTML Frontend ile son2 Backend entegrasyonu için.
"""

from PySide6.QtCore import QObject, Slot, Signal
from ..backend.controller import Controller
from ..common.types import SystemMode, TargetType


class WebBridge(QObject):
    """
    JavaScript tarafından çağrılabilecek metodları içeren bridge sınıfı.
    QWebChannel aracılığıyla HTML frontend ile iletişim kurar.
    """
    
    # Signals to send data to JavaScript
    telemetry_updated = Signal(float, float, float)  # az, el, dist
    log_message = Signal(str, str)  # message, type
    
    def __init__(self, controller: Controller, vision_provider=None, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.vision_provider = vision_provider
        self._system_running = False
    
    @Slot(bool)
    def toggle_system(self, state: bool):
        """Sistemi başlat/durdur"""
        self._system_running = state
        if state:
            # Default olarak ASAMA_1 ile başla
            self.controller.set_mode(SystemMode.ASAMA_1)
            print("[WebBridge] Sistem BAŞLATILDI")
        else:
            self.controller.set_mode(SystemMode.IDLE)
            print("[WebBridge] Sistem DURDURULDU")
    
    @Slot(str)
    def set_mode(self, mode: str):
        """Mod değiştir - MANUAL/AUTONOMOUS veya ASAMA_1/ASAMA_2/ASAMA_3"""
        mode_upper = mode.upper()
        
        if mode_upper in ('MANUAL', 'ASAMA_1', 'A1'):
            self.controller.set_mode(SystemMode.ASAMA_1)
        elif mode_upper in ('AUTONOMOUS', 'ASAMA_2', 'A2', 'TRACKING'):
            self.controller.set_mode(SystemMode.ASAMA_2)
        elif mode_upper in ('ASAMA_3', 'A3', 'SCANNING'):
            self.controller.set_mode(SystemMode.ASAMA_3)
        elif mode_upper == 'IDLE':
            self.controller.set_mode(SystemMode.IDLE)
        
        print(f"[WebBridge] Mod değiştirildi: {mode}")
    
    @Slot(float, float)
    def move_manual(self, az_speed: float, el_speed: float):
        """Manuel hareket komutu gönder"""
        if self.controller.get_state().mode == SystemMode.ASAMA_1:
            self.controller.set_manual_velocity(az_speed, el_speed)
    
    @Slot()
    def stop_manual_move(self):
        """Manuel hareketi durdur"""
        self.controller.set_manual_velocity(0.0, 0.0)
    
    @Slot()
    def fire(self):
        """Ateş komutu gönder"""
        self.controller.fire()
        print("[WebBridge] ATEŞ!")
    
    @Slot()
    def stop_fire(self):
        """Ateşi kes - motorları durdur"""
        self.controller.set_manual_velocity(0.0, 0.0)
        print("[WebBridge] ATEŞİ KES!")
    
    @Slot(str)
    def set_stage(self, stage: str):
        """Aşama değiştir - A1, A2, A3"""
        stage_upper = stage.upper()
        if stage_upper in ('A1', 'ASAMA_1', '1'):
            self.controller.set_mode(SystemMode.ASAMA_1)
        elif stage_upper in ('A2', 'ASAMA_2', '2'):
            self.controller.set_mode(SystemMode.ASAMA_2)
        elif stage_upper in ('A3', 'ASAMA_3', '3'):
            self.controller.set_mode(SystemMode.ASAMA_3)
        print(f"[WebBridge] Aşama değiştirildi: {stage}")
    
    @Slot(int)
    def select_target(self, target_id: int):
        """Hedef seç"""
        self.controller.select_target(target_id)
        print(f"[WebBridge] Hedef seçildi: {target_id}")
    
    @Slot()
    def arm_system(self):
        """Sistemi arm et — JS: backend.arm_system()"""
        self.controller._is_armed = True
        print("[WebBridge] Sistem ARMED")
    
    @Slot()
    def disarm_system(self):
        """Sistemi disarm et — JS: backend.disarm_system()"""
        self.controller._is_armed = False
        print("[WebBridge] Sistem DISARMED")
    
    @Slot()
    def arm(self):
        """arm_system alias — JS bazı yerlerde backend.arm() çağırıyor (uyumsuzluk fix)"""
        self.arm_system()
    
    @Slot()
    def disarm(self):
        """disarm_system alias — JS bazı yerlerde backend.disarm() çağırıyor (uyumsuzluk fix)"""
        self.disarm_system()
    
    @Slot(float)
    def set_min_fire_distance(self, distance: float):
        """Minimum ateş mesafesini ayarla"""
        self.controller.set_tracking_min_distance(distance)
        print(f"[WebBridge] Min ateş mesafesi: {distance}m")
    
    @Slot(str)
    def set_pid_settings(self, settings_json: str):
        """PID motor ayarlarını güncelle - JSON formatında"""
        import json
        try:
            settings = json.loads(settings_json)
            self.controller.set_pid_settings(settings)
            print(f"[WebBridge] PID ayarları güncellendi: Az(Kp:{settings['azimuth']['kp']}) El(Kp:{settings['elevation']['kp']})")
        except Exception as e:
            print(f"[WebBridge] PID ayarları parse hatası: {e}")
    
    @Slot(str)
    def set_camera_transform(self, settings_json: str):
        """Kamera dönüşüm ayarlarını güncelle - JSON formatında"""
        import json
        try:
            settings = json.loads(settings_json)
            rotation = int(settings.get('rotation', 0))
            flip_h = bool(settings.get('flipHorizontal', False))
            flip_v = bool(settings.get('flipVertical', False))
            if self.vision_provider:
                self.vision_provider.set_camera_transform(rotation, flip_h, flip_v)
            print(f"[WebBridge] Kamera dönüşüm ayarları: Rot={rotation}°, FlipH={flip_h}, FlipV={flip_v}")
        except Exception as e:
            print(f"[WebBridge] Kamera dönüşüm parse hatası: {e}")

    # ============================================
    # AŞAMA 3 (Scanning Strategy) KONTROL SLOT'LARI
    # ============================================
    
    @Slot(bool)
    def set_stage3_tracking(self, active: bool):
        """Aşama 3 takip başlat/durdur"""
        self.controller.set_stage3_tracking(active)
        print(f"[WebBridge] A3 Takip: {'AKTİF' if active else 'DURDURULDU'}")
    
    @Slot(bool)
    def set_stage3_auto_fire(self, auto: bool):
        """Aşama 3 otonom/manuel ateş modu"""
        self.controller.set_stage3_auto_fire(auto)
        print(f"[WebBridge] A3 Ateş Modu: {'OTONOM' if auto else 'MANUEL'}")
    
    @Slot(str, float, float)
    def update_stage3_rule(self, target_type_str: str, min_dist: float, max_dist: float):
        """Aşama 3 hedef kuralı güncelle"""
        try:
            target_type = TargetType[target_type_str]
            self.controller.update_stage3_rule(target_type, min_dist, max_dist)
            print(f"[WebBridge] A3 Kural: {target_type_str} → {min_dist}-{max_dist}m")
        except KeyError:
            print(f"[WebBridge] Bilinmeyen hedef tipi: {target_type_str}")
    
    @Slot(str, bool)
    def set_stage3_target_enabled(self, target_type_str: str, enabled: bool):
        """Aşama 3 hedef tipini aktif/pasif yap"""
        try:
            target_type = TargetType[target_type_str]
            self.controller.set_stage3_target_enabled(target_type, enabled)
            print(f"[WebBridge] A3 Hedef: {target_type_str} → {'AKTİF' if enabled else 'PASİF'}")
        except KeyError:
            print(f"[WebBridge] Bilinmeyen hedef tipi: {target_type_str}")
    
    @Slot()
    def manual_fire(self):
        """Manuel ateş komutu (Aşama 3)"""
        self.controller.fire()
        print("[WebBridge] A3 MANUEL ATEŞ!")

    # ============================================
    # YASAK BÖLGE KONTROL SLOT'LARI
    # ============================================
    
    @Slot(str)
    def set_movement_restriction(self, settings_json: str):
        """Harekete yasak bölge ayarlarını güncelle - motorların giremeyeceği alan"""
        import json
        try:
            settings = json.loads(settings_json)
            self.controller.set_movement_restriction(settings)
            print(f"[WebBridge] Harekete Yasak Bölge: {'AKTİF' if settings.get('active') else 'PASİF'} "
                  f"Pan: {settings.get('minPan')}° / {settings.get('maxPan')}°, "
                  f"Tilt: {settings.get('minTilt')}° / {settings.get('maxTilt')}°")
        except Exception as e:
            print(f"[WebBridge] Hareket yasak bölge parse hatası: {e}")
    
    @Slot(str)
    def set_fire_restriction(self, settings_json: str):
        """Atışa yasak bölge ayarlarını güncelle - motorlar girebilir ama ateş açılamaz"""
        import json
        try:
            settings = json.loads(settings_json)
            self.controller.set_fire_restriction(settings)
            print(f"[WebBridge] Atışa Yasak Bölge: {'AKTİF' if settings.get('active') else 'PASİF'} "
                  f"Pan: {settings.get('minPan')}° / {settings.get('maxPan')}°, "
                  f"Tilt: {settings.get('minTilt')}° / {settings.get('maxTilt')}°")
        except Exception as e:
            print(f"[WebBridge] Ateş yasak bölge parse hatası: {e}")

    def get_current_state(self) -> dict:
        """Mevcut sistem durumunu döndür"""
        state = self.controller.get_state()
        return {
            'mode': state.mode.value,
            'azimuth': state.current_azimuth,
            'elevation': state.current_elevation,
            'distance': state.distance_measure,
            'locked_target': state.locked_target_id,
            'is_armed': state.is_armed,
            'fps': state.fps
        }

