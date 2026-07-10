import sys
import cv2


def get_backend_candidates():
    """Platforma göre denenecek backend listesi (sırayla)."""
    if sys.platform == "win32":
        return [cv2.CAP_DSHOW, None]   # DirectShow: hızlı açılır, donmaz
    elif sys.platform == "darwin":
        return [None]                  # macOS: varsayılan (AVFoundation) en güvenilir
    else:
        return [cv2.CAP_V4L2, None]


def open_camera(index):
    for backend in get_backend_candidates():
        cap = cv2.VideoCapture(index) if backend is None else cv2.VideoCapture(index, backend)
        if cap.isOpened():
            return cap
        cap.release()
    return None


def test_cameras():
    print(f"Mevcut kameralar taranıyor (Index 0-5, platform: {sys.platform})...")
    found = 0
    for i in range(6):
        cap = open_camera(i)
        if cap is not None:
            ret, frame = cap.read()
            if ret:
                h, w, _ = frame.shape
                print(f"[✅] Kamera Index {i}: AÇIK (Çözünürlük: {w}x{h})")
                found += 1
            else:
                print(f"[?] Kamera Index {i}: Açıldı ama görüntü alınamadı.")
            cap.release()
        else:
            print(f"[X] Kamera Index {i}: Bulunamadı/Açılamadı.")

    if found == 0 and sys.platform == "darwin":
        print("\n→ macOS: Hiç kamera bulunamadıysa, Sistem Ayarları > Gizlilik ve")
        print("  Güvenlik > Kamera'dan Terminal/IDE'ye kamera izni verin.")


if __name__ == "__main__":
    test_cameras()
