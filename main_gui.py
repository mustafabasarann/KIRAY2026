import sys
import os
from PySide6.QtWidgets import QApplication

# Ensure src is in python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.frontend.web_main_window import WebMainWindow

def main():
    app = QApplication(sys.argv)
    
    window = WebMainWindow()
    window.show()
    
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())