import numpy as np
import time
import random
import threading
import cv2
from typing import List, Dict
from ..common.interfaces import IVisionProvider
from ..common.types import Detection, TargetType

class MockVisionProvider(IVisionProvider):
    def __init__(self):
        self._running = False
        self.frame_width = 640
        self.frame_height = 480
        
        self.lock = threading.Lock()
        
        # Simüle edilen hedefler (ID -> Dict)
        self.targets: Dict[int, Dict] = {}
        self.next_id = 1
        self.last_update = time.time()
        
        # Başlangıçta rastgele hedefler oluştur
        for _ in range(3):
            self._spawn_random_target()

    def destroy_target(self, target_id: int):
        # NOT: Bu metod Controller tarafından (MainThread) çağrılır.
        # Lock kullanarak Thread-Safe işlem yapmalıyız.
        with self.lock:
            if target_id in self.targets:
                print(f"[MockVision] TARGET DESTROYED: ID {target_id}. SUCCESS.")
                del self.targets[target_id]
            else:
                # Hedef zaten yoksa veya yanlış ID ise
                print(f"[MockVision] DESTROY_TARGET FAILED. ID {target_id} not found or already destroyed.")

    def _spawn_random_target(self):
        t_type = random.choice(list(TargetType))
        self._spawn_target(t_type)

    def _spawn_target(self, type: TargetType):
        with self.lock:
            # Daha hızlı hareket (min 2, max 8 birim/frame)
            speed_x = random.uniform(3, 9) * random.choice([-1, 1])
            speed_y = random.uniform(2, 5) * random.choice([-1, 1])
            
            w, h = 60, 60 # Standart Base Size
            if type == TargetType.MINI_UAV: w, h = 30, 30
            elif type == TargetType.HELICOPTER: w, h = 80, 60
            elif type == TargetType.ROCKET: w, h = 20, 20
            
            self.targets[self.next_id] = {
                "type": type,
                "x": random.randint(50, 600),
                "y": random.randint(50, 400),
                "vx": speed_x, 
                "vy": speed_y,
                "w": w,
                "h": h
            }
            self.next_id += 1
            
        self.update_count = 0

    def _update_targets(self):
        # --- FIXED TIME STEP PHYSICS ---
        dt = 0.033 # ~30 FPS Fixed
        
        self.update_count += 1
        
        # Physics Heartbeat (Optional log)
        # if self.update_count % 300 == 0:
        #    print(f"[MockVision] Physics Heartbeat. Targets: {len(self.targets)}")
        
        with self.lock:
            # Hedefleri hareket ettir
            for tid, t in self.targets.items():
                move_factor = dt * 60 
                t["x"] += t["vx"] * move_factor
                t["y"] += t["vy"] * move_factor
                
                # Sınır Kontrolü (Boundary Bounce)
                if t["x"] <= 0:
                    t["x"] = 0
                    t["vx"] = abs(t["vx"])
                elif t["x"] >= self.frame_width - t["w"]:
                    t["x"] = self.frame_width - t["w"]
                    t["vx"] = -abs(t["vx"])
                    
                if t["y"] <= 0:
                    t["y"] = 0
                    t["vy"] = abs(t["vy"])
                elif t["y"] >= self.frame_height - t["h"]:
                    t["y"] = self.frame_height - t["h"]
                    t["vy"] = -abs(t["vy"])
            
        # Spawn Logic
        should_spawn = False
        with self.lock:
             if len(self.targets) < 4:
                 should_spawn = True
        
        if should_spawn and random.random() < 0.05:
             self._spawn_random_target()

    def start_stream(self, source: int = 0) -> None:
        self._running = True
        self.last_update = time.time()
        print(f"Mock Vision Stream Started. (Target Simulation Active)")

    def get_latest_frame(self) -> np.ndarray:
        # Siyah zemin
        frame = np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
        
        with self.lock:
            for tid, t in self.targets.items():
                
                pt1 = (int(t["x"]), int(t["y"]))
                pt2 = (int(t["x"] + t["w"]), int(t["y"] + t["h"]))
                center = (int(t["x"] + t["w"]/2), int(t["y"] + t["h"]/2))
                
                if t["type"] == TargetType.ALLY_PLANE:
                    # DOST: Yeşil Üçgen (0, 255, 0)
                    color = (0, 255, 0)
                    top = (center[0], pt1[1])
                    bl = (pt1[0], pt2[1])
                    br = (pt2[0], pt2[1])
                    pts = np.array([top, bl, br], np.int32)
                    cv2.fillPoly(frame, [pts], color)
                
                elif t["type"] == TargetType.HELICOPTER:
                    # HELİKOPTER: Turuncu Daire (RGB: 255, 165, 0)
                    color = (255, 165, 0) 
                    radius = min(t["w"], t["h"]) // 2
                    cv2.circle(frame, center, radius, color, -1)
                    # Pervane efekti
                    cv2.line(frame, (center[0]-30, center[1]-10), (center[0]+30, center[1]-10), (200, 200, 200), 3)

                elif t["type"] == TargetType.F16:
                    # F16: Kırmızı Ters Üçgen (255, 0, 0)
                    color = (255, 0, 0)
                    p1 = (pt1[0], pt1[1])      # sol üst
                    p2 = (pt2[0], pt1[1])      # sağ üst
                    p3 = (center[0], pt2[1])   # alt orta
                    pts = np.array([p1, p2, p3], np.int32)
                    cv2.fillPoly(frame, [pts], color)
                    
                elif t["type"] == TargetType.UAV:
                    # İHA: Mavi Dikdörtgen (0, 0, 255)
                    color = (0, 0, 255) 
                    cv2.rectangle(frame, pt1, pt2, color, -1)
                    
                elif t["type"] == TargetType.MINI_UAV:
                    # MİNİ İHA: Mor Kare (255, 0, 255)
                    color = (255, 0, 255)
                    cv2.rectangle(frame, pt1, pt2, color, -1)
                    
                elif t["type"] == TargetType.ROCKET:
                    # ROKET: Beyaz Daire (Küçük)
                    color = (255, 255, 255)
                    cv2.circle(frame, center, 10, color, -1)
                    
        return frame

    def get_detections(self) -> List[Detection]:
        if not self._running: return []
        
        self._update_targets()
        
        res = []
        with self.lock:
            for tid, t in self.targets.items():
                if random.random() > 0.05:
                    det = Detection(
                        id=tid,
                        class_name=t["type"],
                        confidence=random.uniform(0.8, 0.99),
                        bbox=(int(t["x"]), int(t["y"]), int(t["x"]+t["w"]), int(t["y"]+t["h"])),
                        center=(int(t["x"] + t["w"]/2), int(t["y"] + t["h"]/2)),
                        timestamp=time.time()
                    )
                    res.append(det)
        return res
