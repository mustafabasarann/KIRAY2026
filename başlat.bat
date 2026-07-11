@echo off
REM ============================================================
REM KIRAY2026 - Hava Savunma Sistemi Başlatma Scripti
REM ============================================================
REM Bu script KIRAY2026 GUI'yi başlatmak için yapılandırılmıştır.
REM Kullanım: Double-click veya cmd'den çalıştır

echo.
echo ════════════════════════════════════════════════════════════
echo  KIRAY2026 Hava Savunma Sistemi - Başlangıç
echo ════════════════════════════════════════════════════════════
echo.

REM Proje dizinine git
cd /d "%~dp0KIRAY2026"

echo [1/5] Python ortamı kontrol ediliyor...
if not exist "venv" (
    echo.
    echo ⚠️  Sanal ortam bulunamadı. Oluşturuluyor...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo [2/5] Bağımlılıklar yükleniyor (ilk kez, 2-3 dakika sürebilir)...
    pip install -r requirements.txt
) else (
    echo ✅ Sanal ortam mevcut
    call venv\Scripts\activate.bat
)

echo [3/5] Ortam değişkenleri kontrol ediliyor...
if not exist ".env" (
    echo ⚠️  .env dosyası bulunamadı. Oluşturuluyor...
    copy NUL .env
    (
        echo # KIRAY2026 Environment Variables
        echo SERIAL_PORT=AUTO
        echo CAMERA_INDEX=0
        echo CAMERA_FPS=80
        echo YOLO_DEVICE=auto
        echo LOG_LEVEL=INFO
    ) >> .env
    echo ✅ .env dosyası oluşturuldu. Düzenleme için Notepad ile açılıyor...
    start notepad .env
    pause
)

echo [4/5] Sistem hazırlıkları tamamlanıyor...
if not exist "src\vision\best.onnx" (
    echo ⚠️  YOLO modeli bulunamadı. Indiriliyor...
    python scripts\setup_environment.py
)

echo [5/5] KIRAY2026 başlatılıyor...
echo.
echo ════════════════════════════════════════════════════════════
echo  GUI PENCERESI AÇILACAK - Lütfen Bekleyin...
echo ════════════════════════════════════════════════════════════
echo.

REM Başlat
python -m src.app

echo.
echo Sistem kapandı. Çıkış için herhangi bir tuşa basın...
pause
