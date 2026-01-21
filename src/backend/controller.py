import time
import serial
import serial.tools.list_ports
import threading
from typing import Optional, List
from ..common.interfaces import IController
from ..common.types import SystemMode, SystemState, Detection, TargetType

class Controller(IController):
    def __init__(self):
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

        # Ayarlar (Config)
        self.MAX_RANGE_M = 150.0 
        self.CENTER_THRESHOLD = 20 

        # --- SERIAL CONNECTION ---
        self.serial_port = None
        self._connect_serial()
        
        # Start Serial Reader Thread
        self.running = True
        self.read_thread = threading.Thread(target=self._serial_read_loop, daemon=True)
        self.read_thread.start()

    def _connect_serial(self):
        """Otomatik olarak portu bul ve bağlan"""
        ports = list(serial.tools.list_ports.comports())
        target_port = None
        
        # Mac için genelde /dev/tty.usbmodem veya /dev/ttyUSB
        possible_patterns = ["usbmodem", "usbserial", "USB"]
        
        print("Mevcut Portlar:")
        for p in ports:
            print(f" - {p.device} | {p.description}")
            for pattern in possible_patterns:
                if pattern in p.device:
                    target_port = p.device
                    break
        
        if target_port:
            try:
                self.serial_port = serial.Serial(target_port, 115200, timeout=1)
                print(f"[Controller] Bağlandı: {target_port}")
                time.sleep(2) # Arduino reset beklemesi
            except Exception as e:
                print(f"[Controller] Bağlantı Hatası: {e}")
        else:
            print("[Controller] UYGUN CİHAZ BULUNAMADI! (Mock Modu Çalışabilir)")

    def _serial_read_loop(self):
        """Sürekli olarak seri porttan veri okur (STS:az,el,dist;)"""
        while self.running:
            if self.serial_port and self.serial_port.is_open:
                try:
                    if self.serial_port.in_waiting > 0:
                        line = self.serial_port.readline().decode('utf-8').strip()
                        self._parse_telemetry(line)
                except Exception as e:
                    print(f"Serial Read Error: {e}")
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
            except Exception as e:
                print(f"Serial Write Error: {e}")

    def set_mode(self, mode: SystemMode) -> None:
        self._mode = mode
        print(f"[Controller] Mode changed to {mode.value}")
        # Mod değişince hızları sıfırla
        self._cmd_az_speed = 0.0
        self._cmd_el_speed = 0.0
        self._send_command("SPD:0.0,0.0;")
        
        if mode == SystemMode.IDLE:
            self._locked_target_id = None

    def set_manual_velocity(self, az_speed: float, el_speed: float) -> None:
        if self._mode == SystemMode.ASAMA_1:
            self._cmd_az_speed = az_speed
            self._cmd_el_speed = el_speed
            
            # Hız katsayıları (Örn: 1000 adım/sn)
            speed_factor = 500.0 
            cmd = f"SPD:{az_speed * speed_factor},{el_speed * speed_factor};"
            self._send_command(cmd)

    def select_target(self, target_id: int) -> None:
        self._locked_target_id = target_id
        # Hedef seçilince otomatik takibe geçelim mi?
        # self.set_mode(SystemMode.TRACKING)

    def update(self, detections: List[Detection]):
        """
        Vision Worker tarafından her karede çağrılır.
        Karar verme mekanizması (Beyin) burasıdır.
        """
        self._last_detections = detections
        
        # --- 1. MANUEL MOD ---
        if self._mode == SystemMode.ASAMA_1:
            # Hız komutları set_manual_velocity ile zaten gönderildi
            pass

        # --- 2. TAM OTONOM (TRACKING / ASAMA 2) ---
        elif self._mode == SystemMode.ASAMA_2:
            self._logic_full_auto(detections)

        # --- 3. SEÇMELİ OTONOM (SCANNING / ASAMA 3) ---
        elif self._mode == SystemMode.ASAMA_3:
            self._logic_selective_auto(detections)

        # --- 4. IDLE ---
        else:
            # Hiçbir şey yapma
            pass

    def _logic_full_auto(self, detections: List[Detection]):
        """
        Gördüğü her şeye, menzil içindeyse kilitlenir.
        """
        if not detections:
            # Hedef yoksa dur
            self._send_command("SPD:0.0,0.0;")
            return

        target = detections[0]
        self._locked_target_id = target.id
        self._aim_at_target(target)
        
        # Menzil Kontrolü ile Ateş
        if self._should_fire(target.class_name, self._last_distance_measure):
            self.fire()
        else:
            print(f"Hedef {target.class_name.name} menzil dışı ({self._last_distance_measure}m). Ateş edilmiyor.")

    def _logic_selective_auto(self, detections: List[Detection]):
        """
        Sadece DÜŞMAN hedefleri vurur. DOST'a dokunmaz.
        """
        if not detections:
            self._send_command("SPD:0.0,0.0;")
            return

        # 1. Filtrele: Dostları çıkar
        enemies = [d for d in detections if d.class_name != TargetType.ALLY_PLANE]
        
        if not enemies:
            self._send_command("SPD:0.0,0.0;")
            return

        # 2. Öncelik Sıralaması (Tehdit Puanı)
        priority_order = {
            TargetType.ROCKET: 10,
            TargetType.F16: 8,
            TargetType.HELICOPTER: 6,
            TargetType.UAV: 4,
            TargetType.MINI_UAV: 2,
            TargetType.UNKNOWN: 0
        }
        
        # Puanı en yüksek olanı seç
        enemies.sort(key=lambda x: priority_order.get(x.class_name, 0), reverse=True)
        chosen_target = enemies[0]
        
        self._locked_target_id = chosen_target.id
        self._aim_at_target(chosen_target)
        
        # Menzil Kontrolü
        if self._should_fire(chosen_target.class_name, self._last_distance_measure):
            self.fire()

    def _should_fire(self, target_type: TargetType, distance: float) -> bool:
        """
        Her hedef tipi için belirlenen menzil kurallarını kontrol eder.
        Kurallar:
        F16:        10-15m
        Helikopter: 5-15m
        Füze:       5-15m
        İHA:        0-15m
        Mini İHA:   0-15m
        """
        ranges = {
            TargetType.F16:         (10.0, 15.0),
            TargetType.HELICOPTER:  (5.0, 15.0),
            TargetType.ROCKET:      (5.0, 15.0),
            TargetType.UAV:         (0.0, 15.0),
            TargetType.MINI_UAV:    (0.0, 15.0),
        }
        
        if target_type in ranges:
            min_dist, max_dist = ranges[target_type]
            return min_dist <= distance <= max_dist
        
        return False

    def _aim_at_target(self, target: Detection):
        cx, cy = target.center
        # Görüntü merkezi varsayımı (640x480 -> 320, 240)
        frame_center_x = 320
        frame_center_y = 240
        
        error_x = cx - frame_center_x
        error_y = cy - frame_center_y # Y ekseni ters olabilir, duruma göre bakacağız
        
        # P-Kontrol
        kp = 2.0 # Hız çarpanı
        az_speed = error_x * kp
        el_speed = -error_y * kp # Kamera genelde Y aşağı artar, motor yukarı gitmeli
        
        # Saturasyon (Max Hızi Sınırla)
        max_speed = 1000.0
        az_speed = max(min(az_speed, max_speed), -max_speed)
        el_speed = max(min(el_speed, max_speed), -max_speed)
        
        cmd = f"SPD:{az_speed:.1f},{el_speed:.1f};"
        self._send_command(cmd)

    def fire(self):
        if self._is_armed:
            print(f"[Controller] FIRE! Target: {self._locked_target_id}")
            # Arduino'da FIRE komutu tanımlanmamış olabilir ama gönderelim
            # Eğer tanımlı değilse logicleyeceği bir pin olabilir
            self._send_command("FIRE;") 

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
