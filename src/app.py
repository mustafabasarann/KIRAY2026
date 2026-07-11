"""
KIRAY2026 - Application Entry Point
====================================
Uygulamayı başlatmak için:
    python -m src.app
"""

import sys
import os
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

# Proje root'unu Python path'e ekle (src/ paketinin üst dizini)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.frontend.web_main_window import WebMainWindow

# High-DPI desteği: Tüm ekran çözünürlüklerinde net render
QApplication.setHighDpiScaleFactorRoundingPolicy(
    Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
)

# Global Exception Handler
def exception_hook(exctype, value, traceback):
    print("CRITICAL ERROR: Uncaught Exception!")
    print(f"Type: {exctype}")
    print(f"Value: {value}")
    import traceback as tb
    tb.print_tb(traceback)
    sys.__excepthook__(exctype, value, traceback)

sys.excepthook = exception_hook

def main():
    import argparse
    parser = argparse.ArgumentParser(description="KIRAY2026 Hava Savunma Sistemi")
    parser.add_argument("--sim", action="store_true",
                        help="Gazebo simülasyon modu (WSL2 MJPEG akışını kaynak alır)")
    args, _ = parser.parse_known_args()

    app = QApplication(sys.argv)
    
    window = WebMainWindow(use_sim=args.sim)
    window.show()
    
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())