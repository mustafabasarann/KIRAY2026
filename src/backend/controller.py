import sys
import time
import serial
import serial.tools.list_ports
import threading
from typing import Optional, List
from ..common.interfaces import IController
from ..common.types import SystemMode, SystemState, Detection, TargetType
from ..config import Config
from ..utils.logger import get_logger

from .strategies.tracking_strategy import TrackingStrategy
from .strategies.scanning_strategy import ScanningStrategy

# Setup logger
logger = get_logger(__name__)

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
        
        # Silah Durumu (Güvenlik: Varsayılan kapalı)
        self._is_armed = False
        
        # Sensör Verileri
        self._last_distance_measure = 0.0 # Telemetry ile güncellenecek
        
        # Callback for visual feedback (simülasyon için)
        self.on_fire_callback = None
        
        # O-4: Son gönderilen SPD komutu (tekrar eden dur komutu spam'ini önler)
        self._last_spd_sent = None
        # O-6: VisionWorker'dan güncellenen gerçek FPS (HUD/telemetri için)
        self._current_fps = 0.0

        # Ayarlar (Config)
        self.MAX_RANGE_M = 150.0 
        self.CENTER_THRESHOLD = 20
        
        # PID Ayarları (Frontend'den güncellenebilir)
        self.pid_settings = {
            'azimuth': {'kp': 1.0, 'ki': 0.05, 'kd': 0.1, 'maxSpeed': 90},
            'elevation': {'kp': 1.2, 'ki': 0.03, 'kd': 0.08, 'maxSpeed': 60},
            'general': {'deadzone': 0.5, 'smoothing': 0.3, 'accelLimit': 50, 'brakeForce': 0.8}
        }
        
        # Yasak Bölge Ayarları
        self.movement_restriction = {
            'active': False,
            'minPan': -90.0, 'maxPan': 90.0,
            'minTilt': -10.0, 'maxTilt': 45.0
        }
        self.fire_restriction = {
            'active': False,
            'minPan': -30.0, 'maxPan': 30.0,
            'minTilt': -5.0, 'maxTilt': 30.0
        }
        
        # Manuel Kontrol Limitleri (Config'den)
        self.MAX_MANUAL_SPEED = Config.MAX_MANUAL_SPEED
        self.MIN_MANUAL_SPEED = -Config.MAX_MANUAL_SPEED
        
        # --- STRATEGIES ---
        self.strategy_tracking = TrackingStrategy()
        self.strategy_scanning = ScanningStrategy()

        # --- SERIAL CONNECTION CONFIG ---
        # Config'den port ayarını oku ("AUTO" veya "/dev/tty.usbmodem..." veya "COM7")
        self.SERIAL_PORT_MANUAL = Config.SERIAL_PORT if Config.SERIAL_PORT != "AUTO" else None
        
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
            # 2. Otomatik Port Arama (Platform-aware)
            ports = list(serial.tools.list_ports.comports())

            if sys.platform == "win32":
                # Windows: COM portları. Açıklamada Arduino, USB Serial,
                # CH340 (klon kartlar), CP210x, FTDI gibi ifadeler geçer.
                possible_patterns = [
                    "Arduino", "Teensy", "USB Serial", "USB-SERIAL",
                    "CH340", "CH9102", "CP210", "FTDI", "USB", "Serial"
                ]
            else:
                # macOS/Linux: /dev/tty.usbmodem, /dev/cu.usbserial, /dev/ttyUSB vb.
                possible_patterns = [
                    "usbmodem", "usbserial", "USB", "Teensy", "Arduino", "Serial",
                    "tty.", "cu.", "ttyUSB", "ttyACM"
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
                if sys.platform == "win32":
                    # Windows: dsrdtr bazı sürücülerde (özellikle CH340 klonlar)
                    # yazma hatalarına yol açar; varsayılan ayarlarla aç.
                    self.serial_port = serial.Serial(target_port, Config.SERIAL_BAUD, timeout=Config.SERIAL_TIMEOUT)
                else:
                    # Mac/Linux: dsrdtr=True genellikle Arduino ile daha stabil çalışır
                    self.serial_port = serial.Serial(target_port, Config.SERIAL_BAUD, timeout=Config.SERIAL_TIMEOUT, dsrdtr=True)
                print(f"[Controller] Bağlandı: {target_port}")
                time.sleep(2) # Arduino/Teensy reset beklemesi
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
                    # H-01 FIX: Firmware currentPosition() ADIM gönderiyor.
                    # Yasak bölge kontrolleri DERECE ile çalıştığı için burada çevrilir.
                    self._azimuth = float(parts[0]) / Config.STEPS_PER_DEGREE
                    self._elevation = float(parts[1]) / Config.STEPS_PER_DEGREE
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
        
        # Harekete yasak bölge kontrolü
        if self._is_in_movement_restricted_zone(az_speed, el_speed):
            az_speed = 0.0
            el_speed = 0.0
            logger.warning("Harekete yasak bölge! Motor komutu engellendi.")
        
        self._cmd_az_speed = az_speed
        self._cmd_el_speed = el_speed
        
        # Serial'a iletme
        cmd = f"SPD:{az_speed:.2f},{el_speed:.2f};"
        self._send_command(cmd)
        # O-4: manuel komutu da hafızaya al (mod geçişinde tutarlılık)
        self._last_spd_sent = (round(az_speed, 1), round(el_speed, 1))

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
            
            # Harekete yasak bölge kontrolü (otonom modlar için de geçerli)
            if self._is_in_movement_restricted_zone(az_speed, el_speed):
                az_speed = 0.0
                el_speed = 0.0
                logger.warning("Otonom mod: Harekete yasak bölge! Motor komutu engellendi.")
            
            self._send_spd(az_speed, el_speed)
        else:
            # O-4: Hedef yok → dur. Ama zaten durduysak tekrar gönderme (spam önle).
            self._send_spd(0.0, 0.0)

        # 2. Ateş Et (fire() içinde atışa yasak bölge kontrolü zaten var)
        if should_fire:
            self.fire()

    def _send_spd(self, az_speed: float, el_speed: float):
        """O-4: SPD komutunu yalnızca değiştiyse gönderir (seri hat spam'ini önler).
        Hareketli hızlar her zaman gönderilir; tekrarlanan '0.0,0.0' bir kez gider."""
        key = (round(az_speed, 1), round(el_speed, 1))
        # Sıfır olmayan komutları her zaman gönder (motorun güncel hız alması için);
        # sadece tekrarlanan dur komutunu (0,0) bir kez gönder.
        if key == (0.0, 0.0) and self._last_spd_sent == (0.0, 0.0):
            return
        self._send_command(f"SPD:{az_speed:.1f},{el_speed:.1f};")
        self._last_spd_sent = key

    def set_tracking_min_distance(self, distance: float) -> None:
        """Tracking stratejisi için minimum angajman mesafesini ayarla"""
        if hasattr(self, 'strategy_tracking'):
            self.strategy_tracking.MIN_ENGAGEMENT_DISTANCE = distance
            print(f"[Controller] Tracking Min Distance Set to: {distance}m")

    def set_pid_settings(self, settings: dict) -> None:
        """PID motor ayarlarını güncelle ve Arduino'ya gönder
        
        Args:
            settings: {
                'azimuth': {'kp': float, 'ki': float, 'kd': float, 'maxSpeed': int},
                'elevation': {'kp': float, 'ki': float, 'kd': float, 'maxSpeed': int},
                'general': {'deadzone': float, 'smoothing': float, 'accelLimit': float, 'brakeForce': float}
            }
        """
        # Ayarları sakla
        self.pid_settings = settings
        
        # Azimut PID değerlerini al
        az_kp = settings.get('azimuth', {}).get('kp', 1.0)
        az_ki = settings.get('azimuth', {}).get('ki', 0.05)
        az_kd = settings.get('azimuth', {}).get('kd', 0.1)
        az_max = settings.get('azimuth', {}).get('maxSpeed', 90)
        
        # Elevasyon PID değerlerini al
        el_kp = settings.get('elevation', {}).get('kp', 1.2)
        el_ki = settings.get('elevation', {}).get('ki', 0.03)
        el_kd = settings.get('elevation', {}).get('kd', 0.08)
        el_max = settings.get('elevation', {}).get('maxSpeed', 60)
        
        # Genel ayarlar
        deadzone = settings.get('general', {}).get('deadzone', 0.5)
        smoothing = settings.get('general', {}).get('smoothing', 0.3)
        accel = settings.get('general', {}).get('accelLimit', 50)
        brake = settings.get('general', {}).get('brakeForce', 0.8)
        
        # Arduino'ya PID değerlerini gönder
        # Format: PID:az_kp,az_ki,az_kd,el_kp,el_ki,el_kd;
        pid_cmd = f"PID:{az_kp:.2f},{az_ki:.3f},{az_kd:.2f},{el_kp:.2f},{el_ki:.3f},{el_kd:.2f};"
        self._send_command(pid_cmd)
        
        # Motor ayarlarını gönder
        # Format: MTR:az_max,el_max,deadzone,smoothing,accel,brake;
        motor_cmd = f"MTR:{az_max},{el_max},{deadzone:.2f},{smoothing:.2f},{accel:.1f},{brake:.2f};"
        self._send_command(motor_cmd)
        
        # Tracking Stratejisine PID değerlerini ilet (ÖNEMLİ: Hesaplamada kullanılması için)
        if hasattr(self, 'strategy_tracking'):
            self.strategy_tracking.set_pid_params(az_kp, az_ki, az_kd, el_kp, el_ki, el_kd)
        
        print(f"[Controller] PID Ayarları Güncellendi: Az(Kp:{az_kp}, Ki:{az_ki}, Kd:{az_kd}) El(Kp:{el_kp}, Ki:{el_ki}, Kd:{el_kd})")

    # ============================================
    # YASAK BÖLGE KONTROL FONKSİYONLARI
    # ============================================
    
    def set_movement_restriction(self, settings: dict) -> None:
        """Harekete yasak bölge ayarlarını güncelle"""
        self.movement_restriction = {
            'active': bool(settings.get('active', False)),
            'minPan': float(settings.get('minPan', -90)),
            'maxPan': float(settings.get('maxPan', 90)),
            'minTilt': float(settings.get('minTilt', -10)),
            'maxTilt': float(settings.get('maxTilt', 45))
        }
        logger.info(f"Harekete Yasak Bölge: {'AKTİF' if self.movement_restriction['active'] else 'PASİF'}")
    
    def set_fire_restriction(self, settings: dict) -> None:
        """Atışa yasak bölge ayarlarını güncelle"""
        self.fire_restriction = {
            'active': bool(settings.get('active', False)),
            'minPan': float(settings.get('minPan', -30)),
            'maxPan': float(settings.get('maxPan', 30)),
            'minTilt': float(settings.get('minTilt', -5)),
            'maxTilt': float(settings.get('maxTilt', 30))
        }
        logger.info(f"Atışa Yasak Bölge: {'AKTİF' if self.fire_restriction['active'] else 'PASİF'}")
    
    def _is_in_movement_restricted_zone(self, az_speed: float, el_speed: float) -> bool:
        """Mevcut açı + hareket yönü yasak bölgeye giriyorsa True döner"""
        if not self.movement_restriction['active']:
            return False
        
        az = self._azimuth
        el = self._elevation
        r = self.movement_restriction
        
        # Mevcut açı zaten izin verilen aralık dışındaysa engelle
        # Aralık DIŞI = yasak bölge mantığı:
        # Motorun izin verilen alanı: minPan..maxPan, minTilt..maxTilt
        # Bu aralığın dışına çıkmaya çalışıyorsa engelle
        if az_speed > 0 and az >= r['maxPan']:
            return True
        if az_speed < 0 and az <= r['minPan']:
            return True
        if el_speed > 0 and el >= r['maxTilt']:
            return True
        if el_speed < 0 and el <= r['minTilt']:
            return True
        
        return False
    
    def _is_in_fire_restricted_zone(self) -> bool:
        """Mevcut açı atışa yasak bölgedeyse True döner"""
        if not self.fire_restriction['active']:
            return False
        
        az = self._azimuth
        el = self._elevation
        r = self.fire_restriction
        
        # Atışa yasak bölge DIŞINDA ise ateş açılabilir
        # Yani izin verilen aralık: minPan..maxPan, minTilt..maxTilt
        # Bu aralığın dışındaysa ateş yasak
        if az < r['minPan'] or az > r['maxPan']:
            return True
        if el < r['minTilt'] or el > r['maxTilt']:
            return True
        
        return False

    def fire(self):
        """Ateş komutu gönder"""
        if self._is_armed:
            # H-05 FIX: Cooldown — FIRE spam önleyici (80 Hz karar döngüsüne karşı)
            now = time.time()
            if now - getattr(self, '_last_fire_time', 0.0) < Config.FIRE_COOLDOWN_S:
                return
            
            # Atışa yasak bölge kontrolü
            if self._is_in_fire_restricted_zone():
                logger.warning(f"ATIŞ ENGELLENDİ! Yasak bölge. Az: {self._azimuth:.1f}°, El: {self._elevation:.1f}°")
                return
            
            self._last_fire_time = now
            
            target_id = self._locked_target_id
            
            print(f"[Controller] FIRE! Target: {target_id}")
            # API_CONTRACT.md'ye göre FIRE:1; formatı
            self._send_command("FIRE:1;") 
            
            # Simülasyon için Visual Feedback
            if self.on_fire_callback and target_id is not None:
                self.on_fire_callback(target_id) 

    def set_fps(self, fps: float) -> None:
        """O-6: VisionWorker ölçülen gerçek FPS'i buraya yazar (HUD/telemetri)."""
        self._current_fps = fps

    def get_state(self) -> SystemState:
        return SystemState(
            mode=self._mode,
            current_azimuth=self._azimuth,
            current_elevation=self._elevation,
            distance_measure=self._last_distance_measure,
            locked_target_id=self._locked_target_id,
            is_armed=self._is_armed,
            fps=self._current_fps
        )
