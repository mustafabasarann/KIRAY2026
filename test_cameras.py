
import cv2
import time

def test_cameras():
    print("Mevcut kameralar taranıyor (Index 0-5)...")
    for i in range(6):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                h, w, _ = frame.shape
                print(f"[✅] Kamera Index {i}: AÇIK (Çözünürlük: {w}x{h})")
            else:
                print(f"[?] Kamera Index {i}: Açıldı ama görüntü alınamadı.")
            cap.release()
        else:
            print(f"[X] Kamera Index {i}: Bulunamadı/Açılamadı.")
            
if __name__ == "__main__":
    test_cameras()
