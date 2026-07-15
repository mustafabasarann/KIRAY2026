import cv2
import numpy as np
import os
import sys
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
        # H-03 FIX: data.yaml sırasına göre düzeltildi:
        # names: ['balon', 'drone', 'f16', 'helikopter', 'roket']
        # DİKKAT: Model yeniden eğitilirse data.yaml ile birebir doğrula!
        # NOT: Modelde henüz DOST (ally) sınıfı yok — Aşama 3 IFF için
        # dost varyantları eğitim setine eklenmeli.
        self._class_id_to_target = {
            0: TargetType.BALON,
            1: TargetType.DRONE,
            2: TargetType.SAVAS_UCAGI,   # f16
            3: TargetType.HELIKOPTER,
            4: TargetType.BALISTIK,      # roket
        }

        self.current_mode = "IDLE"
        self.last_frame = None # Son okunan kareyi saklamak için
        self._last_seen_times = {}  # Sınıf bazlı histerezis takip bellekleri
        # Tracking ayarları
        # BoT-SORT kullanıyoruz: oklüzyon sırasında GMC + Kalman prediction ile ID korunur.
        self._use_tracker = True
        # Performans: YOLOv8 için optimal çözünürlük (640x640)
        self._imgsz = 640  # YOLOv8'in en iyi çalıştığı boyut
        
        # Tracker config: Config'deki fiziksel parametrelerden hesaplanmış track_buffer ile
        # runtime'da üretilen botsort YAML dosyası
        self._tracker_config = self._generate_tracker_config()
        
        # --- MODEL YÜKLEME ---
        try:
            # Dosya yolunu Config üzerinden dinamik olarak buluyoruz
            # PROJECT_ROOT: src/vision/camera_vision.py -> src/vision -> src -> KIRAY2026
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            
            # Öncelik: .engine (TensorRT, en hızlı) > .onnx > config'deki yol
            engine_path = os.path.join(project_root, "src", "vision", "best.engine")
            onnx_path   = os.path.join(project_root, "src", "vision", "best.onnx")
            config_path = os.path.join(project_root, Config.YOLO_MODEL_PATH)
            
            if os.path.exists(engine_path):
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
                
                # TensorRT/ONNX gibi export edilmiş formatlar .to() ve half= desteklemez;
                # cihaz/precision engine'e gömülüdür. Sadece .pt için GPU'ya taşıma yapılır.
                is_exported = model_path.endswith((".engine", ".onnx"))
                
                # --- PERFORMANS AYARI 1: GPU KULLANIMI ---
                # FP16 (half): CUDA'da %30-50 hız artışı. MPS/CPU'da otomatik devre dışı.
                _use_half = Config.YOLO_HALF_PRECISION
                try:
                    if is_exported:
                        # Engine FP16 olarak derlendi; predict/track'e device/half GEÇİLMEZ.
                        self._device = None
                        _use_half = False
                        fmt = "TensorRT" if model_path.endswith(".engine") else "ONNX"
                        print(f"✅ Model {fmt} (export) formatında yüklendi — cihaz/precision engine'e gömülü.")
                    elif torch.backends.mps.is_available():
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
        generated_config_path = os.path.join(config_dir, 'bytetrack_generated.yaml')
        
        yaml_content = f"""# KIRAY2026 - Auto-Generated ByteTrack Config
# =====================================================
# Bu dosya runtime'da Config parametrelerinden üretilmiştir.
# Manuel düzenleme yapmayın — Config.OBSTACLE_WIDTH_M vb. değiştirin.
# Hesaplama: {Config.OBSTACLE_WIDTH_M}m / {Config.TARGET_SPEED_MS}m/s = {params['occlusion_time_sec']}s × {Config.CAMERA_FPS}fps × {Config.SAFETY_MULTIPLIER}x = {track_buffer} frame

tracker_type: bytetrack

# --- ASSOCIATION THRESHOLDS ---
track_high_thresh: 0.20
track_low_thresh: 0.05
new_track_thresh: 0.30
track_buffer: {track_buffer}
match_thresh: 0.75
fuse_score: true

# --- GLOBAL MOTION COMPENSATION ---
gmc_method: none
"""
        try:
            with open(generated_config_path, 'w') as f:
                f.write(yaml_content)
            print(f"  [CameraVision] Tracker config üretildi: {generated_config_path}")
            return generated_config_path
        except Exception as e:
            print(f"  [CameraVision] Config üretme hatası: {e}, fallback kullanılıyor")
            # Fallback: elle yazılmış statik config
            return os.path.join(config_dir, 'bytetrack_macos.yaml')
    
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

    @staticmethod
    def _get_backend_candidates():
        """
        Platforma göre denenecek OpenCV backend listesi (sırayla).
        - Windows : CAP_DSHOW (hızlı açılır) → varsayılan (MSMF)
        - macOS   : VARSAYILAN (OpenCV zaten AVFoundation seçer;
                    backend'i elle zorlamak bazı kurulumlarda kamerayı açamıyor)
        - Linux   : CAP_V4L2 → varsayılan
        """
        if sys.platform == "win32":
            return [cv2.CAP_DSHOW, None]
        elif sys.platform == "darwin":
            return [None]  # macOS: varsayılan backend en güvenilir yol
        else:
            return [cv2.CAP_V4L2, None]

    def _try_open(self, source: int):
        """
        Backend adaylarını sırayla dener; açılan VE gerçekten kare veren
        ilk VideoCapture'ı döndürür. isOpened()=True olup read()'in
        başarısız olduğu durumlara karşı test okuması yapılır.
        """
        for backend in self._get_backend_candidates():
            cap = cv2.VideoCapture(source) if backend is None else cv2.VideoCapture(source, backend)
            if not cap.isOpened():
                cap.release()
                continue
            ret, _ = cap.read()  # Doğrulama okuması
            if ret:
                return cap
            print(f"Uyarı: Kamera {source} açıldı ama kare vermedi (backend={backend}), sonraki deneniyor...")
            cap.release()
        return None

    def start_stream(self, source: int = 0) -> None:
        """Kamera akışını başlatır (platform-aware, doğrulama okumalı)."""
        if self.cap is not None:
            self.cap.release()

        try:
            self.cap = self._try_open(source)

            if self.cap is None:
                print(f"Hata: Kamera kaynağı {source} açılamadı")
                if sys.platform == "darwin":
                    print("  → macOS İpucu 1: Sistem Ayarları > Gizlilik ve Güvenlik > Kamera'dan")
                    print("    Terminal/IDE uygulamasına kamera izni verildiğinden emin olun.")
                    print("  → macOS İpucu 2: iPhone (Continuity Camera) index 0'ı işgal edebilir;")
                    print("    .env dosyasında CAMERA_INDEX=1 deneyin (tarama: make check-cameras).")
            else:
                # FourCC zorlaması SADECE Windows/Linux'ta yapılır.
                # macOS/AVFoundation FourCC set'ini desteklemez ve
                # zorlamak kamerayı bozabilir — Mac'te dokunmuyoruz.
                if sys.platform == "win32":
                    # AR0234 için sıkıştırılmamış format (DirectShow adı: YUY2)
                    self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'YUY2'))
                elif sys.platform.startswith("linux"):
                    self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'YUYV'))

                # Kamera çözünürlüğünü Config'den ayarla
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                self.cap.set(cv2.CAP_PROP_FPS, Config.CAMERA_FPS)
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
        Son alınan kare üzerinde YOLOv8 ile tespit yapar.
        """
        if self.model is None or self.last_frame is None:
            return []

        detections_list = []
        
        # Export (engine/onnx) modelde device/half GEÇİLMEZ — sadece .pt'de anlamlı.
        infer_kwargs = {}
        if self._device is not None:
            infer_kwargs["device"] = self._device
            infer_kwargs["half"] = self._use_half
        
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
                    conf=0.05,   # Tracker'ın low-score recovery'si için düşük tutuyoruz
                    **infer_kwargs,  # device/half sadece .pt modelde
                )
            else:
                results = self.model(
                    self.last_frame, 
                    verbose=False, 
                    imgsz=self._imgsz,
                    conf=Config.YOLO_CONF_THRESHOLD,
                    **infer_kwargs,  # device/half sadece .pt modelde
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
                    
                    # Tracking ID: ByteTrack varsa box.id gelir, yoksa -1 (veya None) olabilir
                    tracking_id = -1
                    try:
                        if getattr(box, "id", None) is not None:
                            # Ultralytics bazen tensor döndürür
                            tracking_id = int(box.id[0]) if hasattr(box.id, "__len__") else int(box.id)
                    except Exception:
                        tracking_id = -1
                    
                    # ★ DEVLETSEL HİSTEREZİS (Çift Eşikli Güvenli Takip) UYGULAMASI:
                    # - Eğer bu sınıf son 1.0 saniye içinde başarıyla tespit edildiyse, takibin kopmaması için 0.25 barajı yeterlidir.
                    # - Eğer hedef yeni tespit ediliyorsa, gürültü önlemek için YOLO_CONF_THRESHOLD (0.50) aranır.
                    last_seen = self._last_seen_times.get(cls_id, 0.0)
                    is_active = (time.time() - last_seen) < 1.0
                    
                    required_thresh = 0.25 if is_active else Config.YOLO_CONF_THRESHOLD
                    if conf < required_thresh:
                        continue
                    
                    # Tespit kabul edildi, son görülme zamanını güncelle
                    self._last_seen_times[cls_id] = time.time()
                    
                    # Class ID'den TargetType'a çevir
                    class_name = self._class_id_to_target.get(cls_id, TargetType.UNKNOWN)
                    
                    # Merkez noktası hesapla
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    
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
        
        # Renk-IFF: her tespite is_ally değerini yaz (gövde rengine göre dost/düşman)
        try:
            from .color_iff import annotate_detections
            annotate_detections(self.last_frame, detections_list)
        except Exception as iff_err:
            print(f"IFF uyarısı: {iff_err}")
            
        return detections_list

    def stop(self):
        if self.cap:
            self.cap.release()