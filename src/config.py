"""
KIRAY2026 Configuration
Centralized configuration for all system parameters
"""

class Config:
    """System-wide configuration"""
    
    # ============================================
    # SERIAL COMMUNICATION
    # ============================================
    SERIAL_PORT = "AUTO"  # "AUTO" to auto-detect, or specify like "COM7"
    SERIAL_BAUD = 115200
    SERIAL_TIMEOUT = 1.0  # seconds
    SERIAL_RECONNECT_INTERVAL = 5.0  # seconds
    
    # ============================================
    # MOTOR CONTROL
    # ============================================
    MAX_MANUAL_SPEED = 4000.0  # steps/second (must match Arduino setMaxSpeed)
    MIN_MANUAL_SPEED = -4000.0  # steps/second
    
    # ============================================
    # VISION SYSTEM
    # ============================================
    YOLO_MODEL_PATH = "src/vision/best.pt"
    YOLO_CONF_THRESHOLD = 0.5  # Confidence threshold (0.0 - 1.0)
    YOLO_DEVICE = "auto"  # "auto", "cpu", "cuda", "mps"
    YOLO_HALF_PRECISION = True  # FP16: CUDA GPU'da ~%30-50 hız artışı (CPU'da otomatik kapatılır)
    
    CAMERA_INDEX = 0  # Default camera index
    CAMERA_WIDTH = 1280
    CAMERA_HEIGHT = 720
    CAMERA_FPS = 30
    
    # MJPEG Stream Server
    MJPEG_HOST = '127.0.0.1'
    MJPEG_PORT = 8765            # Yerel MJPEG sunucu portu
    MJPEG_JPEG_QUALITY = 85      # JPEG kalitesi (0-100), 85 = yüksek kalite
    
    # ============================================
    # SYSTEM TIMING
    # ============================================
    TELEMETRY_UPDATE_RATE_MS = 100  # Update telemetry every 100ms (10Hz)
    VISION_THROTTLE_MS = 33  # ~30 FPS for vision processing
    
    # ============================================
    # TRACKING STRATEGY (ASAMA 2)
    # ============================================
    TRACKING_MIN_ENGAGEMENT_DISTANCE = 5.0  # meters
    TRACKING_MAX_SPEED = 2000.0  # steps/s for tracking
    
    # ============================================
    # SCANNING STRATEGY (ASAMA 3)
    # ============================================
    SCANNING_DEADZONE_PIXELS = 30  # Pixel deadzone for aiming
    SCANNING_MAX_SPEED = 1500.0  # steps/s for scanning
    
    # ============================================
    # LOGGING
    # ============================================
    LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    LOG_TO_FILE = False
    LOG_FILE_PATH = "logs/kiray.log"
