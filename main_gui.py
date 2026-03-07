import sys
import os
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

# Ensure src is in python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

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
    app = QApplication(sys.argv)
    
    window = WebMainWindow()
    window.show()
    
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())