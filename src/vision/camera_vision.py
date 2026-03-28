import cv2
import numpy as np
import os
import platform
import time
from typing import List, Optional
from ultralytics import YOLO  # YOLO kütüphanesini ekledik
import torch  # GPU kontrolü için
import supervision as sv  # Stabil tracking için

# Bu importların projenizdeki yerleri doğru kabul edilmiştir
from ..common.interfaces import IVisionProvider
from ..common.types import Detection, TargetType
from ..config import Config

class CameraVisionProvider(IVisionProvider):
    """Kamera görüntüsü ve YOLOv8 tespit sağlayıcısı."""
    
    def __init__(self):
        self.cap = None
        
        # Kamera dönüşüm ayarları
        self._rotation = 0        # 0, 90, 180, 270 derece
        self._flip_horizontal = False  # Yatay ayna
        self._flip_vertical = False    # Dikey ayna
        
        # YOLO class_id -> TargetType mapping
        self._class_id_to_target = {
            0: TargetType.BALON,
            1: TargetType.BALISTIK,
            2: TargetType.HELIKOPTER,
            3: TargetType.SAVAS_UCAGI,
            4: TargetType.DRONE,
        }

        self.current_mode = "IDLE"
        self.last_frame = None # Son okunan kareyi saklamak için
        # Tracking ayarları - Supervision ByteTrack
        self._use_tracker = True
        self._sv_tracker = sv.ByteTrack(
            track_activation_threshold=0.25,   # Düşük conf hedefleri de takip et
            lost_track_buffer=30,              # 30 frame kayıp toleransı (~1 sn)
            minimum_matching_threshold=0.8,    # IOU eşleşme hassasiyeti
            frame_rate=30,                     # FPS
        )
        # Performans: YOLOv8 için optimal çözünürlük (640x640)
        self._imgsz = 640  # YOLOv8'in en iyi çalıştığı boyut
        
        # GPU/CPU ayarı (Mac için MPS desteği)
        self._device = self._detect_device()
        
        # --- MODEL YÜKLEME ---
        try:
            # Dosya yollarını dinamik olarak tanımlıyoruz
            current_dir = os.path.dirname(os.path.abspath(__file__))
            model_path_engine = os.path.join(current_dir, 'best.engine')
            model_path_pt = os.path.join(current_dir, 'best.pt')
            
            # Platform kontrolü: TensorRT sadece NVIDIA GPU (CUDA) olan sistemlerde çalışır
            is_cuda_available = torch.cuda.is_available()
            
            # --- ADIM 1: MODEL SEÇİMİ ---
            if is_cuda_available and os.path.exists(model_path_engine):
                print(f"🚀 [HIZ MODU] TensorRT Modeli yükleniyor: {model_path_engine}")
                self.model = YOLO(model_path_engine, task="detect")
                is_engine = True
            elif os.path.exists(model_path_pt):
                print(f"📦 Standart PT Modeli yükleniyor: {model_path_pt}")
                self.model = YOLO(model_path_pt)
                is_engine = False
            else:
                print(f"❌ HATA: Hiçbir model dosyası bulunamadı!")
                self.model = None
                return

            # --- ADIM 2: CİHAZ (GPU) AYARI ---
            try:
                if is_cuda_available:
                    self._device = 'cuda'
                    self.model.to('cuda')
                    print("✅ Model NVIDIA GPU (CUDA) üzerinde aktif!")
                elif torch.backends.mps.is_available() and not is_engine:
                    self._device = 'mps'
                    # MPS için model.to() yerine predict/track sırasında device parametresi kullanılır
                    print("✅ Model Apple Metal (MPS) üzerinde çalışacak!")
                else:
                    self._device = 'cpu'
                    print("⚠️  Model CPU üzerinde çalışıyor (Performans düşük olabilir)")
            except Exception as gpu_error:
                print(f"⚠️  GPU ayarı hatası: {gpu_error}")
                self._device = 'cpu'

            # --- ADIM 3: MODEL WARMUP (MPS derleme gecikmesini önler) ---
            try:
                print(f"🔥 Model warmup başlatılıyor ({self._device})...")
                dummy_frame = np.zeros((640, 640, 3), dtype=np.uint8)
                self.model(dummy_frame, verbose=False, imgsz=640, device=self._device)
                print("✅ Model warmup tamamlandı!")
            except Exception as warmup_error:
                print(f"⚠️  Warmup hatası (sorun değil): {warmup_error}")

            print("Model kurulumu başarıyla tamamlandı.")
            
        except Exception as e:
            print(f"MODEL YÜKLEME HATASI: {e}")
            self.model = None
            self._device = 'cpu'
    
    def _detect_device(self) -> str:
        """Kullanılabilir en iyi cihazı tespit eder"""
        try:
            if torch.backends.mps.is_available():
                return 'mps'  # Apple Silicon GPU
            elif torch.cuda.is_available():
                return 'cuda'  # NVIDIA GPU
            else:
                return 'cpu'
        except:
            return 'cpu'
        
    def set_camera_transform(self, rotation: int, flip_h: bool, flip_v: bool):
        """Kamera dönüşüm ayarlarını güncelle"""
        self._rotation = rotation if rotation in (0, 90, 180, 270) else 0
        self._flip_horizontal = flip_h
        self._flip_vertical = flip_v
        print(f"[CameraVision] Dönüşüm güncellendi: Rotation={self._rotation}°, FlipH={self._flip_horizontal}, FlipV={self._flip_vertical}")

    def _apply_transform(self, frame):
        """Frame'e döndürme ve ayna dönüşümlerini uygula"""
        if frame is None:
            return None
        
        # Döndürme uygula
        if self._rotation == 90:
            frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif self._rotation == 180:
            frame = cv2.rotate(frame, cv2.ROTATE_180)
        elif self._rotation == 270:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        
        # Ayna uygula
        if self._flip_horizontal and self._flip_vertical:
            frame = cv2.flip(frame, -1)  # Her iki eksende çevir
        elif self._flip_horizontal:
            frame = cv2.flip(frame, 1)   # Yatay çevir
        elif self._flip_vertical:
            frame = cv2.flip(frame, 0)   # Dikey çevir
        
        return frame

    def set_system_mode(self, mode):
        """Sistem modunu günceller"""
        if hasattr(mode, 'value'):
            self.current_mode = str(mode.value)
        else:
            self.current_mode = str(mode)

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
                # Yeni AR0234 için Sıkıştırılmamış YUY2 (YUYV) Formatını Zorla
                self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'YUYV'))

                # Kamera çözünürlüğünü Config'den ayarla
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                self.cap.set(cv2.CAP_PROP_FPS, Config.CAMERA_FPS)
                # KRİTİK: Kameranın eski kareleri biriktirmesini engeller (Step 3)
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                actual_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                actual_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                print(f"Kamera başlatıldı: kaynak {source}, çözünürlük {actual_w}x{actual_h}")
        except Exception as e:
            print(f"Kamera hatası: {e}")
            self.cap = None

    def get_latest_frame(self) -> np.ndarray:
        if self.cap is None or not self.cap.isOpened():
            return None
            
        ret, frame = self.cap.read()
        if not ret:
            return None
        
        # Dönüşümleri uygula (döndürme + ayna)
        frame = self._apply_transform(frame)
            
        # Kareyi OpenCV (BGR) formatında saklıyoruz (YOLO BGR sever)
        self.last_frame = frame 
        
        # Arayüz için RGB'ye çevirip döndürüyoruz
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return frame_rgb

    def get_detections(self) -> List[Detection]:
        """
        Son alınan kare üzerinde YOLO ile tespit + supervision ByteTrack ile takip yapar.
        """
        if self.model is None or self.last_frame is None:
            return []

        detections_list = []
        
        try:
            # YOLO tahmini (sadece predict - tracking supervision tarafından yapılır)
            use_half = (self._device == 'cuda')
            
            results = self.model(
                self.last_frame, 
                verbose=False, 
                imgsz=640,
                device=self._device,
                half=use_half,
                conf=Config.YOLO_CONF_THRESHOLD,
            )

            # --- SUPERVISION TRACKING ---
            if self._use_tracker and len(results) > 0:
                # YOLO sonuçlarını supervision formatına dönüştür
                sv_detections = sv.Detections.from_ultralytics(results[0])
                
                # ByteTrack ile takip et (stabil ID'ler)
                sv_detections = self._sv_tracker.update_with_detections(sv_detections)
                
                # Debug: Kaç nesne takip ediliyor?
                if len(sv_detections) > 0:
                    print(f"[Vision DEBUG] Tracked Detections: {len(sv_detections)}")
                    for i in range(len(sv_detections)):
                        tracker_id = sv_detections.tracker_id[i] if sv_detections.tracker_id is not None else -1
                        conf_val = sv_detections.confidence[i] if sv_detections.confidence is not None else 0.0
                        cls_val = sv_detections.class_id[i] if sv_detections.class_id is not None else -1
                        print(f"  - Det {i}: Conf={conf_val:.4f}, Cls={cls_val}, TrackID={tracker_id}")
                
                # Frame boyutlarını al
                height, width = self.last_frame.shape[:2]
                
                # Supervision detection'lardan proje Detection nesnelerine dönüştür
                for i in range(len(sv_detections)):
                    x1, y1, x2, y2 = sv_detections.xyxy[i].astype(int)
                    conf = float(sv_detections.confidence[i]) if sv_detections.confidence is not None else 0.0
                    cls_id = int(sv_detections.class_id[i]) if sv_detections.class_id is not None else -1
                    tracker_id = int(sv_detections.tracker_id[i]) if sv_detections.tracker_id is not None else -1
                    
                    # Class ID'den TargetType'a çevir
                    class_name = self._class_id_to_target.get(cls_id, TargetType.UNKNOWN)
                    
                    # Merkez noktası hesapla
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    
                    det = Detection(
                        id=tracker_id,
                        class_name=class_name,
                        confidence=conf,
                        bbox=(int(x1), int(y1), int(x2), int(y2)),
                        center=(cx, cy),
                        timestamp=time.time(),
                        frame_size=(width, height),
                        distance=None  # Lidar'dan gelecek
                    )
                    detections_list.append(det)
            else:
                # Tracking kapalıysa sadece raw detection döndür
                for result in results:
                    for box in result.boxes:
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                        conf = float(box.conf[0])
                        cls_id = int(box.cls[0])
                        class_name = self._class_id_to_target.get(cls_id, TargetType.UNKNOWN)
                        cx = int((x1 + x2) / 2)
                        cy = int((y1 + y2) / 2)
                        height, width = self.last_frame.shape[:2]
                        
                        det = Detection(
                            id=-1,
                            class_name=class_name,
                            confidence=conf,
                            bbox=(x1, y1, x2, y2),
                            center=(cx, cy),
                            timestamp=time.time(),
                            frame_size=(width, height),
                            distance=None
                        )
                        detections_list.append(det)
                    
        except Exception as e:
            print(f"Tespit Hatası: {e}")
            import traceback
            traceback.print_exc()
            
        return detections_list

    def stop(self):
        if self.cap:
            self.cap.release()