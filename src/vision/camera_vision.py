import cv2
import numpy as np
from typing import List
from ..common.interfaces import IVisionProvider
from ..common.types import Detection

class CameraVisionProvider(IVisionProvider):
    """Kamera görüntüsü sağlayıcısı. Mock veri içermez."""
    
    def __init__(self):
        self.cap = None
        self.current_mode = "IDLE"

    def set_mock_threshold(self, value: float):
        # Gerçek sistemde threshold kamera filtrelemesinde kullanılabilir
        pass
        
    def set_system_mode(self, mode):
        """Sistem modunu günceller"""
        if hasattr(mode, 'value'):
            self.current_mode = str(mode.value)
        else:
            self.current_mode = str(mode)

    def apply_manual_movement(self, az_speed: float, el_speed: float):
        # Gerçek kamerada manuel hareket görüntü işlemesi gerekmez (Kamera zaten hareket eder)
        pass

    def check_manual_hit(self) -> bool:
        # Gerçek sistemde "manual hit" görsel bir şey değildir, mermi atılır.
        return False

    def start_stream(self, source: int = 0) -> None:
        """Kamera akışını başlatır."""
        if self.cap is not None:
            self.cap.release()
        
        try:
            self.cap = cv2.VideoCapture(source)
            if not self.cap.isOpened():
                print(f"Hata: Kamera kaynağı {source} açılamadı")
                self.cap = None
            else:
                print(f"Kamera başlatıldı: kaynak {source}")
        except Exception as e:
            print(f"Kamera hatası: {e}")
            self.cap = None

    def get_latest_frame(self) -> np.ndarray:
        if self.cap is None or not self.cap.isOpened():
            return None
            
        ret, frame = self.cap.read()
        if not ret:
            return None
            
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return frame_rgb

    def get_detections(self) -> List[Detection]:
        # TODO: YOLOv8 entegrasyonu buraya gelecek
        return []

    def stop(self):
        if self.cap:
            self.cap.release()
