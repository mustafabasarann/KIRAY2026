import time
import serial
import serial.tools.list_ports
import threading
from typing import Optional, List
from ..common.interfaces import IController
from ..common.types import SystemMode, SystemState, Detection, TargetType

from .strategies.tracking_strategy import TrackingStrategy
from .strategies.scanning_strategy import ScanningStrategy

class Controller(IController):
    def __init__(self, vision_provider=None):
        self.vision_provider = vision_provider
        self._mode = SystemMode.IDLE
        # Taretin anlık açıları (Telementry'den gelecek)
        self._azimuth = 0.0
        self._elevation = 0.0
        
        # Manuel Hız İstekleri
        self._cmd_az_speed = 0.0
        self._cmd_el_speed = 0.0
        
        # Hedefleme
        self._locked_target_id: Optional[int] = None
        self._last_detections: List[Detection] = []
        
        # Silah Durumu
        self._is_armed = True 
        
        # Sensör Verileri
        self._last_distance_measure = 0.0 # Telemetry ile güncellenecek
        
        # Callback for visual feedback (simülasyon için)
        self.on_fire_callback = None

        # Ayarlar (Config)
        self.MAX_RANGE_M = 150.0 
        self.CENTER_THRESHOLD = 20
        
        # Manuel Kontrol Limitleri (Arduino ile uyumlu)
        self.MAX_MANUAL_SPEED = 4000.0  # steps/s
        self.MIN_MANUAL_SPEED = -4000.0 # steps/s
        
        # --- STRATEGIES ---
        self.strategy_tracking = TrackingStrategy()
        self.strategy_scanning = ScanningStrategy()

        # --- SERIAL CONNECTION CONFIG ---
        # Eğer manuel port belirtilirse otomatik tarama devre dışı kalır.
        # Örn: "/dev/tty.usbmodem14201" veya "COM3"
        self.SERIAL_PORT_MANUAL = "/dev/cu.usbmodem53946001"  # teensy portu
        
        # --- SERIAL CONNECTION ---
        self.serial_port = None
        self._connect_serial()
        
        # Start Serial Reader Thread
        self.running = True
        self.read_thread = threading.Thread(target=self._serial_read_loop, daemon=True)
        self.read_thread.start()

    def _connect_serial(self):
        """Otomatik veya manuel olarak portu bul ve bağlan"""
        target_port = None
        
        # 1. Manuel Port Kontrolü
        if self.SERIAL_PORT_MANUAL:
            print(f"[Controller] Manuel Port Ayarlı: {self.SERIAL_PORT_MANUAL}")
            target_port = self.SERIAL_PORT_MANUAL
            
        else:
            # 2. Otomatik Port Arama
            ports = list(serial.tools.list_ports.comports())
            
            # Mac için genelde /dev/tty.usbmodem, /dev/ttyUSB veya /dev/cu.usbmodem
            possible_patterns = [
                "usbmodem", "usbserial", "USB", "Teensy", "Arduino", "Serial", 
                "tty.", "cu."
            ]
            
            print("Mevcut Portlar:")
            for p in ports:
                print(f" - {p.device} | {p.description}")
                # Check both device name and description
                for pattern in possible_patterns:
                    if pattern in p.device or pattern in p.description:
                        # Bluetooth ve Debug portlarını filtrele
                        if any(x in p.device or x in p.description for x in ["Bluetooth", "debug-console", "wlan-debug"]):
                            continue
                            
                        target_port = p.device
                        break
                if target_port:
                    break
        
        if target_port:
            try:
                # Mac/Linux: dsrdtr=True, rtscts=False genellikle Arduino ile daha stabil çalışır
                self.serial_port = serial.Serial(target_port, 115200, timeout=1, dsrdtr=True)
                print(f"[Controller] Bağlandı: {target_port}")
                time.sleep(2) # Arduino reset beklemesi
            except Exception as e:
                print(f"[Controller] Bağlantı Hatası ({target_port}): {e}")
                self.serial_port = None
        else:
            print("[Controller] UYGUN CİHAZ BULUNAMADI! (Mock Serial Kaldırıldı)")
            self.serial_port = None

    def _serial_read_loop(self):
        """Sürekli olarak seri porttan veri okur (STS:az,el,dist;)"""
        while self.running:
            if self.serial_port and self.serial_port.is_open:
                try:
                    if self.serial_port.in_waiting > 0:
                        # Hata toleranslı okuma (errors='replace')
                        line = self.serial_port.readline().decode('utf-8', errors='replace').strip()
                        if line:
                            # Debug: Gelen veriyi gör (Telemetri çok sıksa yorum satırı yapılabilir)
                            # print(f"[Serial RX] {line}")
                            self._parse_telemetry(line)
                except Exception as e:
                    print(f"Serial Read Error: {e}")
                    time.sleep(1) # Hata durumunda bekle
            time.sleep(0.01)

    def _parse_telemetry(self, line: str):
        # Format: STS:az,el,dist;
        if line.startswith("STS:") and line.endswith(";"):
            content = line[4:-1] # STS: ve ; at
            try:
                parts = content.split(',')
                if len(parts) == 3:
                    self._azimuth = float(parts[0])
                    self._elevation = float(parts[1])
                    self._last_distance_measure = float(parts[2])
            except ValueError:
                pass

    def _send_command(self, cmd: str):
        """Seri porta komut gönderir"""
        if self.serial_port and self.serial_port.is_open:
            try:
                full_cmd = f"{cmd}\n"
                self.serial_port.write(full_cmd.encode('utf-8'))
                # Debug: Giden komutu gör
                # print(f"[Serial TX] {cmd}")
            except Exception as e:
                print(f"Serial Write Error: {e}")

    def set_mode(self, mode: SystemMode) -> None:
        old_mode = self._mode
        self._mode = mode
        print(f"[Controller] Mode changed to {mode.value}")
        
        # Vision Provider'a mod değişikliğini bildir (Görselleştirme için)
        if self.vision_provider and hasattr(self.vision_provider, 'set_system_mode'):
            self.vision_provider.set_system_mode(mode)
            
        if old_mode != mode:
            # Mod değişiminde reset gerekebilir
            self._locked_target_id = None
            self._last_detections = []
        # Mod değişince hızları sıfırla
        self._cmd_az_speed = 0.0
        self._cmd_el_speed = 0.0
        self._send_command("SPD:0.0,0.0;")
        
        if mode == SystemMode.IDLE:
            self._locked_target_id = None

    def set_manual_velocity(self, az_speed: float, el_speed: float) -> None:
        """Manuel mod hız kontrolü - hız limitleri ile
        
        Args:
            az_speed: Azimuth hızı (steps/s, ±4000 arası)
            el_speed: Elevation hızı (steps/s, ±4000 arası)
        """
        # Hız limitlerini uygula (Clamp to valid range)
        az_speed = max(self.MIN_MANUAL_SPEED, min(self.MAX_MANUAL_SPEED, az_speed))
        el_speed = max(self.MIN_MANUAL_SPEED, min(self.MAX_MANUAL_SPEED, el_speed))
        
        self._cmd_az_speed = az_speed
        self._cmd_el_speed = el_speed
        
        # Serial'a iletme
        cmd = f"SPD:{az_speed:.2f},{el_speed:.2f};"
        self._send_command(cmd)

    def select_target(self, target_id: int) -> None:
        self._locked_target_id = target_id
        # Hedef seçilince otomatik takibe geçelim mi?
        # self.set_mode(SystemMode.TRACKING)

    def update_stage3_rule(self, target_type: TargetType, min_m: float, max_m: float):
        self.strategy_scanning.update_rule(target_type, min_m, max_m)
        
    def set_stage3_target_enabled(self, target_type: TargetType, enabled: bool):
        self.strategy_scanning.set_target_enabled(target_type, enabled)

    def set_stage3_tracking(self, active: bool):
        self.strategy_scanning.set_tracking_active(active)

    def set_stage3_auto_fire(self, auto: bool):
        self.strategy_scanning.set_auto_fire(auto)

    def update(self, detections: List[Detection]):
        """
        Vision Worker tarafından her karede çağrılır.
        Karar verme mekanizması (Beyin) burasıdır.
        """
        self._last_detections = detections
        state = self.get_state()
        
        az_speed = 0.0
        el_speed = 0.0
        should_fire = False
        target_id = None

        # --- 1. MANUEL MOD ---
        if self._mode == SystemMode.ASAMA_1:
            # Manuel modda kullanıcı direkt motor kontrolü yapar
            # Hızlar zaten set_manual_velocity ile gönderildi
            pass

        # --- 2. TAM OTONOM (TRACKING / ASAMA 2) ---
        elif self._mode == SystemMode.ASAMA_2:
            az_speed, el_speed, should_fire, target_id = self.strategy_tracking.process(detections, state)
            self._apply_strategy_outputs(az_speed, el_speed, should_fire, target_id)

        # --- 3. SEÇMELİ OTONOM (SCANNING / ASAMA 3) ---
        elif self._mode == SystemMode.ASAMA_3:
            az_speed, el_speed, should_fire, target_id = self.strategy_scanning.process(detections, state)
            self._apply_strategy_outputs(az_speed, el_speed, should_fire, target_id)

        # --- 4. IDLE ---
        else:
            # Hiçbir şey yapma
            pass

    def _apply_strategy_outputs(self, az_speed, el_speed, should_fire, target_id):
        # 1. Motor Hızı Gönder
        if target_id is not None:
            self._locked_target_id = target_id
            cmd = f"SPD:{az_speed:.1f},{el_speed:.1f};"
            self._send_command(cmd)
        else:
            self._send_command("SPD:0.0,0.0;")

        # 2. Ateş Et
        if should_fire:
            self.fire()

    def set_tracking_min_distance(self, distance: float) -> None:
        """Tracking stratejisi için minimum angajman mesafesini ayarla"""
        if hasattr(self, 'strategy_tracking'):
            self.strategy_tracking.MIN_ENGAGEMENT_DISTANCE = distance
            print(f"[Controller] Tracking Min Distance Set to: {distance}m")

    def fire(self):
        """Ateş komutu gönder"""
        if self._is_armed:
            target_id = self._locked_target_id
            
            print(f"[Controller] FIRE! Target: {target_id}")
            # API_CONTRACT.md'ye göre FIRE:1; formatı
            self._send_command("FIRE:1;") 
            
            # Simülasyon için Visual Feedback
            if self.on_fire_callback and target_id is not None:
                self.on_fire_callback(target_id) 

    def get_state(self) -> SystemState:
        return SystemState(
            mode=self._mode,
            current_azimuth=self._azimuth,
            current_elevation=self._elevation,
            distance_measure=self._last_distance_measure,
            locked_target_id=self._locked_target_id,
            is_armed=self._is_armed,
            fps=30.0
        )
