import time
import random

class MockSerialHandler:
    def __init__(self, port="COM3", baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self.is_open = False
        print(f"[MockSerial] Initialized on {port}@{baudrate}")

    def open(self):
        self.is_open = True
        print("[MockSerial] Connection Opened.")

    def close(self):
        self.is_open = False
        print("[MockSerial] Connection Closed.")

    def write(self, data: str):
        if not self.is_open:
            print("[MockSerial] Error: Port not open.")
            return
        print(f"[MockSerial] TX -> {data.strip()}")

    def read_line(self) -> str:
        if not self.is_open:
            return ""
        
        # Simulate occasional telemetry data from Teensy
        if random.random() > 0.8:
            # STS:az,el,dist;
            az = random.uniform(0, 360)
            el = random.uniform(0, 90)
            dist = random.uniform(50, 500)
            return f"STS:{az:.1f},{el:.1f},{dist:.1f};\n"
        return ""
