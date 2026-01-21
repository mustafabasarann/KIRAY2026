import cv2
import numpy as np
from typing import List
from ..common.interfaces import IVisionProvider
from ..common.types import Detection

class CameraVisionProvider(IVisionProvider):
    """Kamera görüntüsü sağlayıcısı ve Mock Data Üreticisi."""
    
    def __init__(self, use_mock: bool = True):
        self.cap = None
        self.use_mock = use_mock
        
        # Mock State
        self.mock_threshold = 5.0 
        self.current_mode = "IDLE" # Mod bilgisini tutmak için
        
        # MOCK HEDEFLER: AŞAMA 2 (TAKİP)
        # Hedefleri büyüttük (60 -> 120 pixels)
        self.mock_targets = [
            {'id': 101, 'x': 100, 'y': 100, 'dx': 2, 'dy': 2, 'dist': 3.0, 'class': 'UAV', 'w': 120, 'h': 120},   
            {'id': 102, 'x': 400, 'y': 300, 'dx': -3, 'dy': 1, 'dist': 15.0, 'class': 'F16', 'w': 120, 'h': 120}, 
            {'id': 103, 'x': 250, 'y': 150, 'dx': 1, 'dy': -2, 'dist': 6.0, 'class': 'HELICOPTER', 'w': 120, 'h': 120} 
        ]
        
        # MOCK HEDEFLER: AŞAMA 1 (MANUEL)
        # Sabit hedefler, vurulunca listeden silinecek
        self.mock_targets_manual = [
            {'id': 201, 'x': 100, 'y': 200, 'w': 100, 'h': 100, 'destroyed': False},
            {'id': 202, 'x': 450, 'y': 100, 'w': 100, 'h': 100, 'destroyed': False},
            {'id': 203, 'x': 300, 'y': 350, 'w': 100, 'h': 100, 'destroyed': False},
            {'id': 204, 'x': 500, 'y': 400, 'w': 100, 'h': 100, 'destroyed': False},
        ]

    def set_mock_threshold(self, value: float):
        """Mock görselleştirme için eşik değerini günceller."""
        self.mock_threshold = value
        
    def set_system_mode(self, mode):
        """Sistem modunu günceller (Görselleştirme için)"""
        if hasattr(mode, 'value'):
            self.current_mode = str(mode.value)
        else:
            self.current_mode = str(mode)

    def apply_manual_movement(self, az_speed: float, el_speed: float):
        """
        Manuel hareket simülasyonu.
        Kamera sağa dönerse -> Görüntü (hedefler) sola kayar.
        Kamera yukarı dönerse -> Görüntü (hedefler) aşağı kayar.
        """
        # Hız çarpanı
        speed_factor = 5.0
        
        dx = -az_speed * speed_factor
        dy = el_speed * speed_factor # Y ekseni genelde terstir ama burada kontrolcüden gelen -> 
                                    # Ekranda yukarı gitmek için el_speed + gelir.
                                    # Kamera yukarı bakarsa, nesneler aşağı (frame'de +y) kaymalı.
                                    
        for t in self.mock_targets_manual:
             t['x'] += dx
             t['y'] += dy
             
             # Sınır Kontrolü (Ekrandan tamamen çıkmasınlar diye wrap-around yapılabilir veya sınır konabilir)
             # Şimdilik wrap-around yapalım ki kaybolmasınlar
             if t['x'] < -200: t['x'] = 800
             if t['x'] > 800: t['x'] = -200
             if t['y'] < -200: t['y'] = 600
             if t['y'] > 600: t['y'] = -200

    def check_manual_hit(self) -> bool:
        """
        Manuel modda ateş edildiğinde çağrılır.
        Merkezdeki crosshair (320, 240) bir hedefe denk gelirse hedefi 'yok eder'.
        """
        cx, cy = 320, 240 # Frame Code
        hit = False
        for t in self.mock_targets_manual:
            if t['destroyed']: continue
            
            # Basit AABB collision
            if t['x'] <= cx <= t['x'] + t['w'] and t['y'] <= cy <= t['y'] + t['h']:
                t['destroyed'] = True
                hit = True
                print(f"[Vision] Hedef {t['id']} VURULDU ve YOK EDİLDİ!")
                break # Tek seferde bir hedef
        return hit

    def start_stream(self, source: int = 0) -> None:
        """Kamera akışını başlatır."""
        if self.cap is not None:
            self.cap.release()
        
        try:
            self.cap = cv2.VideoCapture(source)
            if not self.cap.isOpened():
                print(f"Hata: Kamera kaynağı {source} açılamadı (Mock Modu Devrede)")
                self.cap = None # None olarak kalsın, get_latest_frame bunu handle edecek
            else:
                print(f"Kamera başlatıldı: kaynak {source}")
        except Exception as e:
            print(f"Kamera hatası: {e}")
            self.cap = None

    def get_latest_frame(self) -> np.ndarray:
        frame_rgb = None
        
        # 1. Kameradan Görüntü Almayı Dene
        if self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # 2. Kamera Yoksa veya Okunamadıysa Siyah Ekran Üret (Mock için)
        if frame_rgb is None:
            if self.use_mock:
                # Siyah boş frame (480p)
                frame_rgb = np.zeros((480, 640, 3), dtype=np.uint8)
            else:
                return None # Mock kapalı ve kamera yoksa None dön
        
        h, w, _ = frame_rgb.shape
        cx, cy = w // 2, h // 2
        
        # MOCK Visuals
        if self.use_mock:
            # AŞAMA 1: MANUEL MOD GÖRSELLERİ
            if "AŞAMA 1" in str(self.current_mode):
                # 1. Crosshair Çiz
                # Yeşil Crosshair
                cv2.line(frame_rgb, (cx - 20, cy), (cx + 20, cy), (0, 255, 0), 2)
                cv2.line(frame_rgb, (cx, cy - 20), (cx, cy + 20), (0, 255, 0), 2)
                
                # 2. Manuel Hedefleri Çiz
                for t in self.mock_targets_manual:
                    if t['destroyed']: continue
                    # Koordinatları int'e çevir
                    ix, iy = int(t['x']), int(t['y'])
                    cv2.rectangle(frame_rgb, (ix, iy), (ix+t['w'], iy+t['h']), (0, 0, 255), 3)
                    cv2.putText(frame_rgb, "HEDEF", (ix, iy-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            # AŞAMA 2/3: TAKİP VE TARAMA MODU GÖRSELLERİ
            elif "AŞAMA 2" in str(self.current_mode) or "AŞAMA 3" in str(self.current_mode):
                for t in self.mock_targets:
                    w, h = t.get('w', 60), t.get('h', 60)
                    
                    if t['dist'] > self.mock_threshold:
                        color = (255, 0, 0) # Kırmızı
                        status = "ENGAGE"
                    else:
                        color = (0, 255, 0) # Yeşil
                        status = "SAFE"
                    
                    cv2.rectangle(frame_rgb, (int(t['x']), int(t['y'])), (int(t['x']+w), int(t['y']+h)), color, 2)
                    
                    # DAHA BÜYÜK YAZI VE KALINLIK (İSTEK ÜZERİNE)
                    label = f"ID:{t['id']} {t['dist']}m {status}"
                    cv2.putText(frame_rgb, label, (int(t['x']), int(t['y'])-10), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 3) # Font Scale 0.5 -> 1.0, Thickness 2 -> 3
                           
        return frame_rgb

    def get_detections(self) -> List[Detection]:
        if not self.use_mock:
            return []
            
        detections = []
        from ..common.types import TargetType
        import datetime
        
        h_screen, w_screen = 480, 640 
        
        # Sadece Aşama 2/3'te detection döndür (Aşama 1 Manuel, auto-lock yok)
        # Ama kod yapısı gereği her zaman döndürse de controller moduna göre kullanır.
        # Yine de mantıklı olan sadece tracking modunda detection üretmek.
        if "AŞAMA 2" in str(self.current_mode) or "AŞAMA 3" in str(self.current_mode):
            for t in self.mock_targets:
                # Hareket Ettir
                t['x'] += t['dx']
                t['y'] += t['dy']
                
                w, h = t.get('w', 60), t.get('h', 60)
                
                # Duvarlardan Sektir
                if t['x'] <= 0 or t['x'] >= w_screen - w: t['dx'] *= -1
                if t['y'] <= 0 or t['y'] >= h_screen - h: t['dy'] *= -1
                
                # Detection Objesi Oluştur
                t_type = TargetType.UAV 
                if t['class'] == 'F16': t_type = TargetType.F16
                elif t['class'] == 'HELICOPTER': t_type = TargetType.HELICOPTER
                
                det = Detection(
                    id=t['id'],
                    class_name=t_type,
                    confidence=0.98,
                    bbox=(int(t['x']), int(t['y']), int(t['x']+w), int(t['y']+h)),
                    center=(int(t['x']+w/2), int(t['y']+h/2)),
                    timestamp=datetime.datetime.now().timestamp(),
                    distance=t['dist'] 
                )
                detections.append(det)
            
        return detections

    def stop(self):
        if self.cap:
            self.cap.release()

