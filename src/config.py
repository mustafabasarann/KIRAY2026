"""
KIRAY2026 Configuration
Centralized configuration for all system parameters
Environment variables are loaded from .env file
"""
import math
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

class Config:
    """System-wide configuration"""
    
    # ============================================
    # SERIAL COMMUNICATION
    # ============================================
    SERIAL_PORT = os.getenv("SERIAL_PORT", "AUTO")  # "AUTO" to auto-detect, or specify like "COM7"
    SERIAL_BAUD = int(os.getenv("SERIAL_BAUD", 115200))
    SERIAL_TIMEOUT = 1.0  # seconds
    SERIAL_RECONNECT_INTERVAL = 5.0  # seconds
    
    # ============================================
    # MOTOR CONTROL
    # ============================================
    MAX_MANUAL_SPEED = 4000.0  # steps/second (must match Arduino setMaxSpeed)
    MIN_MANUAL_SPEED = -4000.0  # steps/second
    # Adım <-> Derece dönüşümü (16000 adım/tur / 360° = 44.44)
    # Firmware MTR komutundaki 44.44 çarpanı ile aynı kaynak
    STEPS_PER_DEGREE = float(os.getenv("STEPS_PER_DEGREE", 44.44))
    
    # ============================================
    # VISION SYSTEM
    # ============================================
    # Model yolu: src/vision/ altındaki derlenmiş dosyalar kullanılır.
    # Öncelik: .engine (TensorRT, en hızlı) > .onnx > .pt
    YOLO_MODEL_PATH = os.getenv("YOLO_MODEL_PATH", "src/vision/best.onnx")
    YOLO_CONF_THRESHOLD = float(os.getenv("YOLO_CONF_THRESHOLD", 0.5))  # Confidence threshold (0.0 - 1.0)
    # KTR gereği: bu skorun altındaki tespitlere ATEŞ engellenir (tespit/takip devam eder)
    FIRE_CONF_THRESHOLD = float(os.getenv("FIRE_CONF_THRESHOLD", 0.7))
    # Ateş komutları arası minimum süre (saniye) — FIRE spam önleyici
    FIRE_COOLDOWN_S = float(os.getenv("FIRE_COOLDOWN_S", 0.5))
    YOLO_DEVICE = os.getenv("YOLO_DEVICE", "auto")  # "auto", "cpu", "cuda", "mps"
    YOLO_HALF_PRECISION = os.getenv("YOLO_HALF_PRECISION", "true").lower() == "true"  # FP16: CUDA'da ~%30-50 hız artışı
    
    CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", 0))  # Default camera index
    CAMERA_WIDTH = int(os.getenv("CAMERA_WIDTH", 960))
    CAMERA_HEIGHT = int(os.getenv("CAMERA_HEIGHT", 600))
    CAMERA_FPS = int(os.getenv("CAMERA_FPS", 80))
    
    # MJPEG Stream Server
    MJPEG_HOST = '127.0.0.1'
    MJPEG_PORT = 8767            # Yerel MJPEG sunucu portu
    MJPEG_JPEG_QUALITY = 85      # JPEG kalitesi (0-100), 85 = yüksek kalite
    
    # ============================================
    # SYSTEM TIMING
    # ============================================
    TELEMETRY_UPDATE_RATE_MS = 100  # Update telemetry every 100ms (10Hz)
    VISION_THROTTLE_MS = 12  # ~80 FPS for vision processing
    
    # ============================================
    # COMPETITION TRACK PHYSICAL PARAMETERS
    # ============================================
    # Pist boyutları (yaklaşık 18x16 metre)
    TRACK_LENGTH_M = 18.0       # Pist uzunluğu (metre)
    TRACK_WIDTH_M = 16.0        # Pist genişliği (metre)
    
    # Oklüzyon hesaplama değişkenleri
    OBSTACLE_WIDTH_M = float(os.getenv("OBSTACLE_WIDTH_M", 1.5))      # Engelin genişliği (metre) — yarışma günü ölçüp güncelle
    TARGET_SPEED_MS = float(os.getenv("TARGET_SPEED_MS", 3.0))       # Hedefin tahmini hızı (m/s) — yarışma günü gözlemle
    SAFETY_MULTIPLIER = float(os.getenv("SAFETY_MULTIPLIER", 1.5))     # Güvenlik çarpanı (hesaplanan süreyi 1.5x artır)
    
    # ============================================
    # TRACKING STRATEGY (ASAMA 2)
    # ============================================
    # Angajman mesafe penceresi — şartname: F16=10-15m, Heli/Füze=5-15m, İHA=0-15m
    # Genel kural olarak ASAMA 2'de tüm hedefler düşman sayılır, 5-15m arası ateş
    TRACKING_MIN_ENGAGEMENT_DISTANCE = float(os.getenv("TRACKING_MIN_DIST", 5.0))
    TRACKING_MAX_ENGAGEMENT_DISTANCE = float(os.getenv("TRACKING_MAX_DIST", 15.0))
    TRACKING_MAX_SPEED = 2000.0  # steps/s for tracking
    
    # ============================================
    # Y-OFFSET: Balon nişan kaydırması (KTR özgünlük maddesi)
    # ============================================
    # Nişan noktası = bbox merkezi + (oran × bbox yüksekliği) AŞAĞI kaydırılır.
    # Balon maket gövdesinin altında asılı olduğu için pozitif oran = aşağı nişan.
    # Simülasyonda/sahada kalibre edilecek — hedef tipine göre gövde/balon geometrisi farklı.
    Y_OFFSET_RATIOS = {
        "SAVAS_UCAGI": 0.35,
        "HELIKOPTER": 0.40,
        "BALISTIK": 0.30,
        "DRONE": 0.40,
        "BALON": 0.0,      # Balon direkt tespit edildiyse kaydırma yok
        "ALLY_PLANE": 0.0,
        "UNKNOWN": 0.0,
    }
    
    # ============================================
    # SCANNING STRATEGY (ASAMA 3)
    # ============================================
    SCANNING_DEADZONE_PIXELS = 30  # Pixel deadzone for aiming
    SCANNING_MAX_SPEED = 1500.0  # steps/s for scanning
    
    # ============================================
    # GAZEBO SİMÜLASYON (--sim modu)
    # ============================================
    # WSL2'deki gz_camera_bridge.py MJPEG akışı. WSL localhost forward açıksa
    # 127.0.0.1 çalışır; değilse `wsl hostname -I` çıktısındaki IP'yi kullan.
    SIM_STREAM_HOST = os.getenv("SIM_STREAM_HOST", "127.0.0.1")
    SIM_STREAM_PORT = int(os.getenv("SIM_STREAM_PORT", 8770))
    SIM_STREAM_URL = os.getenv("SIM_STREAM_URL", "")  # boşsa host:port'tan kurulur
    # Hikrobot MV-CU020-90UC lens seçimi: HFOV (rad). 6mm≈1.065, 8mm≈0.83
    SIM_HFOV_RAD = float(os.getenv("SIM_HFOV_RAD", 0.887))
    
    # ============================================
    # RENK-IFF (Aşama 3 dost/düşman ayrımı)
    # ============================================
    # Düşman gövde rengi HSV aralık(lar)ı. OpenCV HSV: H 0-179, S/V 0-255.
    # TEKNOFEST hedef görselleri açıklanınca arayüz/config'ten kalibre edilir.
    # BOŞ liste => IFF pasif, tüm gövdeler düşman sayılır (güvenli varsayılan).
    #
    # SIM KALIBRASYONU (parkur.world renkleri):
    #   Düşman (gri): hedef_fuze  diffuse(0.65,0.65,0.70) → HSV≈(115,18,178) düşük sat
    #                 hedef_f16   diffuse(0.70,0.72,0.68) → HSV≈(90,14,184)  düşük sat
    #                 hedef_drone diffuse(0.18,0.18,0.18) → HSV≈(0,0,46)     gri
    #                 hedef_heli  diffuse(0.28,0.40,0.22) → HSV≈(80,115,102) yeşilimsi
    #   Dost (mavi):  dost_*      diffuse(0.15,0.35,0.85) → HSV≈(113,210,217) yüksek sat mavi
    #
    # Strateji: Gri düşmanlar IFF_MIN_SAT filtresine takılır (n_color<20→düşman).
    # Helikopter yeşilimsi olduğu için yeşil aralık da düşman sayılır.
    # Mavi (H~95-130, yüksek S) bu aralıklara girmez → dost kalır.
    ENEMY_HSV_RANGES = [
        # Kırmızı-turuncu-sarı tonları (H 0-30): potansiyel düşman renkleri
        ((0, 40, 40), (30, 255, 255)),
        # Yeşil-sarımsı tonlar (H 30-90): helikopter yeşilimsi gövdesi
        ((30, 40, 40), (90, 255, 255)),
        # Kırmızı wrap-around (H 160-179)
        ((160, 40, 40), (179, 255, 255)),
    ]
    IFF_ENEMY_RATIO_THRESH = float(os.getenv("IFF_ENEMY_RATIO_THRESH", 0.35))
    IFF_MIN_SAT = int(os.getenv("IFF_MIN_SAT", 40))
    IFF_MIN_VAL = int(os.getenv("IFF_MIN_VAL", 40))
    
    # ============================================
    # LOGGING
    # ============================================
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    LOG_TO_FILE = False
    LOG_FILE_PATH = "logs/kiray.log"
    
    # ============================================
    # COMPUTED: Occlusion Parameters (Auto-calculated)
    # ============================================
    @staticmethod
    def calculate_occlusion_params(obstacle_width_m=None, target_speed_ms=None, 
                                    camera_fps=None, safety_multiplier=None):
        """
        Fiziksel pist parametrelerinden track_buffer ve grace_period hesaplar.
        
        Formül:
            T_hidden = OBSTACLE_WIDTH_M / TARGET_SPEED_MS  (saniye)
            frames_hidden = T_hidden × CAMERA_FPS
            track_buffer = ceil(frames_hidden × SAFETY_MULTIPLIER)
            grace_period = ceil(frames_hidden × 0.6)  (track_buffer'ın %60'ı)
        
        Returns:
            dict: {
                'occlusion_time_sec': float,    # Hedefin gizli kalma süresi
                'frames_hidden': float,          # Gizli kalma süresi (frame)
                'track_buffer': int,             # BoT-SORT track_buffer değeri
                'grace_period_frames': int,      # TrackingStrategy grace period
            }
        """
        W = obstacle_width_m or Config.OBSTACLE_WIDTH_M
        V = target_speed_ms or Config.TARGET_SPEED_MS
        FPS = camera_fps or Config.CAMERA_FPS
        S = safety_multiplier or Config.SAFETY_MULTIPLIER
        
        # Temel hesap
        occlusion_time_sec = W / V
        frames_hidden = occlusion_time_sec * FPS
        
        # track_buffer: Güvenlik çarpanı ile (hedef yavaşlayabilir, engel daha geniş olabilir)
        track_buffer = math.ceil(frames_hidden * S)
        
        # grace_period: track_buffer'ın %60'ı (coast süresi, tracker zaten ID'yi tutuyor)
        grace_period_frames = math.ceil(frames_hidden * 0.6)
        
        # Minimum güvenlik sınırları
        track_buffer = max(track_buffer, 30)         # En az 30 frame
        grace_period_frames = max(grace_period_frames, 15)  # En az 15 frame
        
        return {
            'occlusion_time_sec': round(occlusion_time_sec, 3),
            'frames_hidden': round(frames_hidden, 1),
            'track_buffer': track_buffer,
            'grace_period_frames': grace_period_frames,
        }
    
    @staticmethod
    def get_track_buffer():
        """Hesaplanmış track_buffer değerini döndürür."""
        return Config.calculate_occlusion_params()['track_buffer']
    
    @staticmethod
    def get_grace_period_frames():
        """Hesaplanmış grace_period değerini döndürür."""
        return Config.calculate_occlusion_params()['grace_period_frames']
