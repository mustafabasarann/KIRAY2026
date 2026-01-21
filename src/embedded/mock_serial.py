import threading
import time
import random

class MockSerial:
    """
    Teensy 4.1 taklidi yapar.
    Sanal bir COM portu DEĞİL, Controller içinde 'serial_port' yerine geçecek bir nesne.
    """
    def __init__(self):
        self.is_open = True
        self.in_waiting = 0
        self._buffer = []
        self._running = True
        
        # Simüle edilen durum
        self.azimuth = 0.0
        self.elevation = 0.0
        self.distance = 0.0
        
        self.target_dist = 12.0 # Test için varsayılan bir mesafe
        
        self.thread = threading.Thread(target=self._device_loop, daemon=True)
        self.thread.start()
        
    def _device_loop(self):
        while self._running:
            # Telemetri üret (10Hz)
            # Mesafe biraz oynasın
            self.distance = self.target_dist + random.uniform(-0.2, 0.2)
            
            msg = f"STS:{self.azimuth:.1f},{self.elevation:.1f},{self.distance:.1f};\n"
            self._buffer.append(msg.encode('utf-8'))
            self.in_waiting += len(msg)
            
            time.sleep(0.1)

    def readline(self):
        if self._buffer:
            data = self._buffer.pop(0)
            self.in_waiting -= len(data.decode('utf-8')) # Yaklaşık
            if self.in_waiting < 0: self.in_waiting = 0
            return data
        return b""

    def write(self, data):
        # Gelen komutu işle
        s = data.decode('utf-8').strip()
        if s.startswith("SPD:"):
            # SPD:0.5,0.2;
            pass
        elif s.startswith("FIRE;"):
            print(f"[MOCK HARDWARE] FIRE COMMAND RECEIVED! BOOM!")

    def close(self):
        self._running = False
