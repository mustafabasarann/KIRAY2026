import cv2
import numpy as np
import os
import platform
import time
from typing import List, Optional
from ultralytics import YOLO  # YOLO kütüphanesini ekledik
import torch  # GPU kontrolü için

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
            0: TargetType.SAVAS_UCAGI,
            1: TargetType.HELIKOPTER,
            2: TargetType.BALISTIK,
            3: TargetType.DRONE,
            4: TargetType.DRONE,
            5: TargetType.ALLY_PLANE,
        }

        self.current_mode = "IDLE"
        self.last_frame = None # Son okunan kareyi saklamak için
        self._last_dummy_frame = None
        self._last_dummy_frame_time = 0.0
        # Tracking ayarları
        # macOS: ByteTrack kullanıyoruz (GMC yok = MPS uyumlu, kararlı ID)
        # Linux/Windows: BoT-SORT kullanıyoruz (GMC + ReID)
        self._use_tracker = True  # Her platformda tracker aktif
        
        # Performans: YOLOv8 için optimal çözünürlük (640x640)
        self._imgsz = 640  # YOLOv8'in en iyi çalıştığı boyut
        
        # Tracker config: platforma göre ByteTrack (macOS) veya BoT-SORT (Linux/Win)
        self._tracker_config = self._generate_tracker_config()
        
        # --- Kararlı Pseudo-ID Sistemi ---
        # Tracker ID=-1 döndürdüğünde backup olarak devreye girer.
        # {cls_id: {'id': int, 'bbox': (x1,y1,x2,y2), 'last_seen': float}}
        self._pseudo_tracks: dict = {}
        self._pseudo_id_counter: int = 1
        
        # --- MODEL YÜKLEME ---
        try:
            # Dosya yolunu Config üzerinden dinamik olarak buluyoruz
            # PROJECT_ROOT: src/vision/camera_vision.py -> src/vision -> src -> KIRAY2026
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            
            # Öncelik: macOS ise .pt (MPS/GPU desteği için — TensorRT Mac'te çalışmaz)
            #          Windows/Linux: .engine (TensorRT) > .onnx > config yolu
            engine_path = os.path.join(project_root, "src", "vision", "best.engine")
            onnx_path   = os.path.join(project_root, "src", "vision", "best.onnx")
            pt_path     = os.path.join(project_root, "src", "vision", "best.pt")
            config_path = os.path.join(project_root, Config.YOLO_MODEL_PATH)
            
            is_macos = platform.system() == "Darwin"
            
            if os.path.exists(pt_path) and (is_macos or not os.path.exists(engine_path)):
                model_path = pt_path
            elif os.path.exists(engine_path) and not is_macos:
                model_path = engine_path
            elif os.path.exists(onnx_path):
                model_path = onnx_path
            elif os.path.exists(config_path):
                model_path = config_path
            else:
                model_path = None
            
            if model_path is None:
                print("UYARI: Hiçbir model dosyası bulunamadı!")
                print(f"  Aranan: {engine_path}")
                print(f"  Aranan: {onnx_path}")
                print(f"  Aranan: {config_path}")
                print("Model olmadan çalışıyor (tespit yapılamayacak)")
                self.model = None
                self._use_half = False
                self._device = 'cpu'
            else:
                print(f"Model yükleniyor: {model_path}")
                self.model = YOLO(model_path)
                
                # --- PERFORMANS AYARI 1: GPU KULLANIMI ---
                # FP16 (half): CUDA'da %30-50 hız artışı. MPS/CPU'da otomatik devre dışı.
                _use_half = Config.YOLO_HALF_PRECISION
                try:
                    if torch.backends.mps.is_available():
                        # Apple Silicon (M1/M2/M3) GPU desteği
                        self.model.to('mps')
                        self._device = 'mps'
                        _use_half = False  # MPS FP16 desteklemez
                        print("✅ Model Apple Metal (GPU) üzerinde çalışıyor - ÇOK HIZLI!")
                    elif torch.cuda.is_available():
                        # NVIDIA GPU desteği
                        self.model.to('cuda')
                        self._device = 'cuda'
                        print(f"✅ Model NVIDIA GPU üzerinde çalışıyor - HIZLI! FP16={'AÇIK' if _use_half else 'KAPALI'}")
                    else:
                        self._device = 'cpu'
                        _use_half = False  # CPU FP16 desteklemez
                        print("⚠️  Model CPU üzerinde çalışıyor (Yavaş olabilir)")
                except Exception as gpu_error:
                    print(f"⚠️  GPU ayarı hatası, CPU kullanılıyor: {gpu_error}")
                    self._device = 'cpu'
                    _use_half = False
                
                self._use_half = _use_half
                print(f"Model başarıyla yüklendi. Cihaz={self._device}, FP16={self._use_half}")
        except Exception as e:
            print(f"MODEL YÜKLEME HATASI: {e}")
            self.model = None
            self._device = 'cpu'
            self._use_half = False
    
    def _generate_tracker_config(self) -> str:
        """
        Config'deki fiziksel pist parametrelerinden track_buffer hesaplayarak
        runtime'da BoT-SORT YAML config dosyası üretir.
        
        Bu sayede yarışma günü Config.OBSTACLE_WIDTH_M veya Config.TARGET_SPEED_MS
        değiştirildiğinde tracker otomatik olarak güncellenir.
        """
        params = Config.calculate_occlusion_params()
        track_buffer = params['track_buffer']
        
        print(f"{'='*60}")
        print(f"  KIRAY2026 Oklüzyon Hesaplaması")
        print(f"{'='*60}")
        print(f"  Engel Genişliği  : {Config.OBSTACLE_WIDTH_M} m")
        print(f"  Hedef Hızı       : {Config.TARGET_SPEED_MS} m/s")
        print(f"  Kamera FPS       : {Config.CAMERA_FPS}")
        print(f"  Güvenlik Çarpanı : {Config.SAFETY_MULTIPLIER}x")
        print(f"  ─────────────────────────────────────")
        print(f"  Gizli Kalma Süresi : {params['occlusion_time_sec']} saniye")
        print(f"  Gizli Frame Sayısı : {params['frames_hidden']} frame")
        print(f"  ★ track_buffer     : {track_buffer} frame")
        print(f"  ★ grace_period     : {params['grace_period_frames']} frame")
        print(f"{'='*60}")
        
        # Runtime'da YAML dosyası üret
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        config_dir = os.path.join(project_root, 'config')
        
        is_macos = platform.system() == "Darwin"
        
        if is_macos:
            # macOS: ByteTrack (GMC yok, MPS uyumlu, kararlı ID)
            generated_config_path = os.path.join(config_dir, 'bytetrack_macos.yaml')
            yaml_content = f"""# KIRAY2026 - ByteTrack Config (macOS/Apple Silicon)
# GMC yok = MPS GPU ile uyumlu. Kararlı ID takibi.
tracker_type: bytetrack
track_high_thresh: 0.25
track_low_thresh: 0.05
new_track_thresh: 0.20
track_buffer: {track_buffer}
match_thresh: 0.70
"""
        else:
            # Linux/Windows: BoT-SORT (GMC + Kalman, oklüzyon dayanıklı)
            generated_config_path = os.path.join(config_dir, 'botsort_generated.yaml')
            yaml_content = f"""# KIRAY2026 - Auto-Generated BoT-SORT Config
# Hesaplama: {Config.OBSTACLE_WIDTH_M}m / {Config.TARGET_SPEED_MS}m/s = {params['occlusion_time_sec']}s x {Config.CAMERA_FPS}fps x {Config.SAFETY_MULTIPLIER}x = {track_buffer} frame
tracker_type: botsort
track_high_thresh: 0.15
track_low_thresh: 0.05
new_track_thresh: 0.15
track_buffer: {track_buffer}
match_thresh: 0.60
fuse_score: true
gmc_method: sparseOptFlow
proximity_thresh: 0.5
appearance_thresh: 0.80
with_reid: false
model: auto
"""
        try:
            with open(generated_config_path, 'w') as f:
                f.write(yaml_content)
            tracker_name = "ByteTrack (macOS)" if is_macos else "BoT-SORT (Linux)"
            print(f"  [CameraVision] {tracker_name} config üretildi: {generated_config_path}")
            return generated_config_path
        except Exception as e:
            print(f"  [CameraVision] Config üretme hatası: {e}, fallback kullanılıyor")
            # Fallback: elle yazılmış statik config
            return os.path.join(config_dir, 'botsort_kiray.yaml')
    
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

    def start_stream(self, source = 0) -> None:
        """Kamera akışını başlatır."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        
        # 'DUMMY', 'MOCK' veya negatif değerler için kamerayı açmadan dummy moda geç
        if isinstance(source, str) and source.upper() in ("DUMMY", "MOCK"):
            print("[CameraVision] Dummy modu aktif. Fiziksel kamera açılmayacak.")
            self.cap = None
            return
            
        try:
            if isinstance(source, int) and source < 0:
                print(f"[CameraVision] Geçersiz kamera indeksi ({source}). Dummy moda geçiliyor.")
                self.cap = None
                return
                
            self.cap = cv2.VideoCapture(source)
            if not self.cap.isOpened():
                print(f"Hata: Kamera kaynağı {source} açılamadı")
                self.cap = None
            else:
                # 1. Yarışma kamerası ayarlarını uygula (YUYV, FPS, Çözünürlük)
                self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'YUYV'))
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                self.cap.set(cv2.CAP_PROP_FPS, Config.CAMERA_FPS)
                
                # Test okuması yap - Mac FaceTime veya standart web kamerası YUYV/80FPS desteklemez ve boş döner
                ret, test_frame = self.cap.read()
                if not ret or test_frame is None:
                    print("⚠️ YUYV/80FPS ayarlarıyla görüntü alınamadı. Standart modda yeniden açılıyor...")
                    self.cap.release()
                    self.cap = cv2.VideoCapture(source)
                    # Sadece çözünürlüğü ayarla, formatı ve FPS'i varsayılana bırak
                    self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                    self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                    
                    ret, test_frame = self.cap.read()
                    if not ret or test_frame is None:
                        print("⚠️ Çözünürlük ayarlarıyla da görüntü alınamadı. Tamamen varsayılan ayarlara dönülüyor...")
                        self.cap.release()
                        self.cap = cv2.VideoCapture(source)
                
                if self.cap.isOpened():
                    actual_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    actual_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    actual_fps = int(self.cap.get(cv2.CAP_PROP_FPS))
                    print(f"Kamera başarıyla başlatıldı: kaynak {source}, çözünürlük {actual_w}x{actual_h}, FPS {actual_fps}")
        except Exception as e:
            print(f"Kamera hatası: {e}")
            self.cap = None

    def _generate_dummy_frame(self) -> np.ndarray:
        """Kamera bağlı olmadığında simüle edilmiş radar ekranı görüntüsü üretir."""
        now = time.time()
        # 30 FPS ile sınırla (yaklaşık 33ms) - CPU kullanımını azaltır
        if self._last_dummy_frame is not None and (now - self._last_dummy_frame_time) < 0.033:
            return self._last_dummy_frame

        height, width = Config.CAMERA_HEIGHT, Config.CAMERA_WIDTH
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        
        # Koyu gri arka plan
        frame[:] = (20, 20, 20)
        
        # Izgara çizgileri
        for x in range(0, width, 80):
            cv2.line(frame, (x, 0), (x, height), (40, 40, 40), 1)
        for y in range(0, height, 80):
            cv2.line(frame, (0, y), (width, y), (40, 40, 40), 1)
            
        # Merkez ve radar halkaları
        cx, cy = width // 2, height // 2
        cv2.drawMarker(frame, (cx, cy), (0, 255, 0), cv2.MARKER_CROSS, 30, 2)
        cv2.circle(frame, (cx, cy), 150, (0, 100, 0), 1)
        cv2.circle(frame, (cx, cy), 300, (0, 100, 0), 1)
        
        # Simüle hedef konumu (dairesel hareket)
        r = 180
        tx = int(cx + r * np.cos(now * 0.5))
        ty = int(cy + r * np.sin(now * 0.5))
        
        # Hedefi çiz
        cv2.circle(frame, (tx, ty), 15, (0, 0, 255), -1)
        cv2.putText(frame, "SIMULE IHAI", (tx - 50, ty - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        
        # Mod / Uyarı yazısı
        cv2.putText(frame, "CAMERA DISCONNECTED - DUMMY MODE ACTIVE", (50, 40), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
                    
        self.last_frame = frame
        self._last_dummy_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self._last_dummy_frame_time = now
        return self._last_dummy_frame

    def _generate_dummy_detections(self) -> List[Detection]:
        """Simüle edilmiş radar hedefi için YOLO tespiti taklit eder."""
        height, width = Config.CAMERA_HEIGHT, Config.CAMERA_WIDTH
        cx, cy = width // 2, height // 2
        t = time.time()
        r = 180
        tx = int(cx + r * np.cos(t * 0.5))
        ty = int(cy + r * np.sin(t * 0.5))
        
        box_size = 40
        x1 = tx - box_size // 2
        y1 = ty - box_size // 2
        x2 = tx + box_size // 2
        y2 = ty + box_size // 2
        
        det = Detection(
            id=42,  # Simüle takip ID
            class_name=TargetType.DRONE,
            confidence=0.88,
            bbox=(x1, y1, x2, y2),
            center=(tx, ty),
            timestamp=t,
            frame_size=(width, height),
            distance=12.5,
            is_ally=False
        )
        return [det]

    def get_latest_frame(self) -> np.ndarray:
        if self.cap is None or not self.cap.isOpened():
            return self._generate_dummy_frame()
            
        ret, frame = self.cap.read()
        if not ret:
            # Görüntü alınamadığında da dummy moda geç
            return self._generate_dummy_frame()
        
        # Dönüşümleri uygula (döndürme + ayna)
        frame = self._apply_transform(frame)
            
        # Kareyi OpenCV (BGR) formatında saklıyoruz (YOLO BGR sever)
        self.last_frame = frame 
        
        # Arayüz için RGB'ye çevirip döndürüyoruz
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return frame_rgb

    def get_detections(self) -> List[Detection]:
        """
        Son alınan kare üzerinde YOLOv8 ile tespit yapar.
        """
        if self.cap is None or not self.cap.isOpened():
            return self._generate_dummy_detections()

        if self.model is None or self.last_frame is None:
            return []

        detections_list = []
        
        try:
            # YOLO tahmini / tracking
            # track() kullanırsak box.id gelir (ByteTrack). persist=True ile ID'ler frameler arasında korunur.
            # --- PERFORMANS AYARI 2 & 3: Boyut ve Hafif Tracker ---
            # imgsz=640: YOLOv8'in optimal çözünürlüğü (hız ve doğruluk dengesi)
            # tracker="bytetrack.yaml": Daha hafif ve hızlı takip algoritması
            # persist=True: Tracking modunun (ID atama) çalışması için şarttır
            # device: Otomatik tespit edilen cihaz (MPS/CUDA/CPU)
            
            if self._use_tracker:
                # ★ ÖNEMLİ: conf değerini tracker config'deki track_low_thresh'e eşitle (0.05)
                # Böylece YOLO düşük confidence'lı tespitleri de tracker'a iletir.
                # Tracker'ın 2. aşaması (low-score association) bu sayede oklüzyon sırasında
                # yarı görünen hedefi mevcut track ile eşleştirebilir.
                # Gerçek filtreleme aşağıda conf >= YOLO_CONF_THRESHOLD ile yapılıyor.
                results = self.model.track(
                    self.last_frame,
                    verbose=False,
                    persist=True,  # Tracking için şart - ID'ler frameler arasında korunur
                    tracker=self._tracker_config,  # BoT-SORT (oklüzyon-dirençli, GMC aktif)
                    imgsz=self._imgsz,  # 640x640 (YOLOv8 optimal)
                    device=self._device,  # Otomatik tespit edilen cihaz
                    half=self._use_half,  # FP16: Config.YOLO_HALF_PRECISION (CUDA'da açık)
                    conf=0.05,   # Tracker'ın low-score recovery'si için düşük tutuyoruz
                )
            else:
                results = self.model(
                    self.last_frame, 
                    verbose=False, 
                    imgsz=self._imgsz,
                    device=self._device,
                    half=self._use_half,  # FP16: Config.YOLO_HALF_PRECISION
                    conf=Config.YOLO_CONF_THRESHOLD,
                )
            

            # Debug: Kaç nesne bulundu?
            if len(results) > 0 and len(results[0].boxes) > 0:
                 print(f"[Vision DEBUG] Raw Detections Found: {len(results[0].boxes)}")
                 for i, box in enumerate(results[0].boxes):
                     # Extract tracking ID for debug output
                     track_id = -1
                     try:
                         if getattr(box, "id", None) is not None:
                             track_id = int(box.id[0]) if hasattr(box.id, "__len__") else int(box.id)
                     except Exception:
                         track_id = -1
                     
                     print(f"  - Box {i}: Conf={float(box.conf[0]):.4f}, Cls={int(box.cls[0])}, TrackID={track_id}")
            else:
                 # Çok sık spam yapmaması için her 30 framede bir basabiliriz veya şimdilik her frame basalım debug için
                 # print("[Vision DEBUG] No detections.")
                 pass

            #    print(f"[Vision] Tespit Sayısı: {len(results[0].boxes)}")
            
            for result in results:
                for box in result.boxes:
                    # Koordinatları al (x1, y1, x2, y2)
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                    
                    # Güven skoru ve sınıf ID'si
                    conf = float(box.conf[0])
                    cls_id = int(box.cls[0])
                    
                    # ★ Düşük confidence'lı tespitleri filtrele
                    # Tracker bunları eşleştirme için gördü ama Detection listesine eklememize gerek yok.
                    # Bu sayede controller'a sadece güvenilir tespitler gider.
                    if conf < Config.YOLO_CONF_THRESHOLD:
                        continue
                    
                    # Class ID'den TargetType'a çevir
                    class_name = self._class_id_to_target.get(cls_id, TargetType.UNKNOWN)
                    
                    # Merkez noktası hesapla
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    
                    # Tracking ID: BoT-SORT'tan gelir, yoksa yedek ID sistemi devreye girer
                    tracking_id = -1
                    try:
                        if getattr(box, "id", None) is not None:
                            tracking_id = int(box.id[0]) if hasattr(box.id, "__len__") else int(box.id)
                    except Exception:
                        tracking_id = -1
                    
                    # BoT-SORT ID atayamadıysa yedek ID sistemi
                    if tracking_id == -1:
                        now_t = time.time()
                        prev = self._pseudo_tracks.get(cls_id)
                        if prev is not None:
                            # IoU hesapla — aynı nesne mi?
                            px1, py1, px2, py2 = prev['bbox']
                            ix1 = max(x1, px1); iy1 = max(y1, py1)
                            ix2 = min(x2, px2); iy2 = min(y2, py2)
                            inter = max(0, ix2-ix1) * max(0, iy2-iy1)
                            area_a = (x2-x1)*(y2-y1)
                            area_b = (px2-px1)*(py2-py1)
                            iou = inter / (area_a + area_b - inter + 1e-6)
                            if iou > 0.20 or (now_t - prev['last_seen']) < 0.5:
                                # Aynı nesne — eski ID'yi koru
                                tracking_id = prev['id']
                            else:
                                # Farklı nesne — yeni ID ata
                                tracking_id = self._pseudo_id_counter
                                self._pseudo_id_counter += 1
                        else:
                            # İlk görülme — yeni ID ata
                            tracking_id = self._pseudo_id_counter
                            self._pseudo_id_counter += 1
                        # Güncelle
                        self._pseudo_tracks[cls_id] = {'id': tracking_id, 'bbox': (x1,y1,x2,y2), 'last_seen': now_t}
                    
                    # Frame boyutlarını al
                    height, width = self.last_frame.shape[:2]

                    # Detection nesnesi oluştur (doğru format)
                    det = Detection(
                        id=tracking_id,
                        class_name=class_name,
                        confidence=conf,
                        bbox=(x1, y1, x2, y2),
                        center=(cx, cy),
                        timestamp=time.time(),
                        frame_size=(width, height),
                        distance=None  # Lidar'dan gelecek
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