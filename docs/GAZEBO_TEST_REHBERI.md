# Gazebo Sim — Uçtan Uca Test Rehberi

**Tarih:** 6 Temmuz 2026  
**Kapsam:** WSL2 Gazebo + Windows KIRAY2026 simülasyon testi

---

## 0. Ön Koşullar (Bir Kez)

### WSL2 Tarafı (Ubuntu)
```bash
# 1. Gazebo Harmonic kurulu mu?
gz sim --version

# 2. gz-transport Python binding testi
python3 -c "from gz.transport13 import Node; print('OK')"
# Hata verirse: sudo apt install python3-gz-transport13

# 3. OpenCV headless
pip3 install opencv-python-headless numpy

# 4. Repo dizini (WSL mount)
ls /mnt/c/Users/Msi/Desktop/kiray-shyt3/DOSYA/gazebo_sim/parkur.world
```

### Windows Tarafı
```powershell
# Python bağımlılıkları (KIRAY2026 dizininde)
cd C:\Users\Msi\Desktop\kiray-shyt3\KIRAY2026
pip install -r requirements.txt

# .env kontrol (YOLO_CONF_THRESHOLD=0.25 olmalı)
type .env | findstr YOLO_CONF
```

---

## 1. Çalıştırma Sırası (4 Terminal)

### Terminal 1 — WSL2: Gazebo
```bash
cd /mnt/c/Users/Msi/Desktop/kiray-shyt3/DOSYA/gazebo_sim
gz sim parkur.world
```
> Açılınca sol alttan **Play ▶** bas (kamera yayına başlar).

### Terminal 2 — WSL2: Kamera Köprüsü
```bash
cd /mnt/c/Users/Msi/Desktop/kiray-shyt3/DOSYA/gazebo_sim
python3 gz_camera_bridge.py
```
> **Beklenen:** `~30 FPS` logları başlamalı.  
> **Doğrulama:** Windows tarayıcıda `http://127.0.0.1:8770` → canlı görüntü.

### Terminal 3 — WSL2: Senaryo (birini seç)
```bash
cd /mnt/c/Users/Msi/Desktop/kiray-shyt3/DOSYA/gazebo_sim
python3 scenario_runner.py 1      # Aşama 1: durağan hedefler
python3 scenario_runner.py 2      # Aşama 2: sürü hareketi
python3 scenario_runner.py 3      # Aşama 3: hareketli + IFF
python3 scenario_runner.py reset  # başlangıç konumları
```

### Terminal 4 — Windows: KIRAY Arayüz (sim modunda)
```powershell
cd C:\Users\Msi\Desktop\kiray-shyt3\KIRAY2026
python -m src.app --sim
```
> Arayüzde sim kamerası + YOLO kutuları + BoT-SORT ID'leri görünmeli.

---

## 2. Aşama Bazlı Test Kontrol Listesi

### Aşama 1 — Durağan Hedefler
| Kontrol | Beklenen |
|---------|----------|
| 4 hedef görünüyor mu? | Evet (balistik, f16, helikopter, iha) |
| YOLO kutuları çıkıyor mu? | Evet (conf >= 0.25) |
| BoT-SORT ID'leri stabil mi? | Evet (ID atlaması yok) |
| Mesafe doğru mu? | ~5/10/15 m (LiDAR sim'de yok, 0 gelebilir) |
| Hedef sınıfları doğru mu? | Domain gap nedeniyle karışabilir — OK |

### Aşama 2 — Sürü Hareketi (4 tur)
| Kontrol | Beklenen |
|---------|----------|
| 3 hedef 3 kolda hareket ediyor mu? | Evet |
| Hareket yönü A→B (uzaktan yakına) mı? | Evet (x=1.5→13.5) |
| B'ye varınca tur bitiyor mu? | Evet + yenilenme |
| 4 tur sonra duruyor mu? | Evet |
| YOLO takip devam ediyor mu? | Kamera FOV'unda kaldığı sürece evet |
| Oklüzyon sonrası ID korunuyor mu? | Grace period (15+ frame) devrede |

### Aşama 3 — IFF Testi (8 tur)
| Kontrol | Beklenen |
|---------|----------|
| 1 düşman (gri f16) + 2 dost (mavi) mu? | Evet |
| Gri f16 → is_ally=False (düşman) mı? | Evet (düşük sat → n_color<20) |
| Mavi dost_f16 → is_ally=True mı? | Evet (mavi HSV → düşman aralığına girmez) |
| Mavi dost_helikopter → is_ally=True mı? | Evet |
| Strateji sadece düşmanı kilitliyor mu? | Aşama 3 modunda evet |

---

## 3. Bilinen Sorunlar ve Çözümleri

### WSL2 Localhost Forward
WSL2'de `127.0.0.1:8770` Windows'tan erişilemezse:
```bash
# WSL IP'sini öğren
hostname -I
# Çıktı örn: 172.25.123.45
```
Windows `.env`'e ekle: `SIM_STREAM_HOST=172.25.123.45`

### Domain Gap (STL → YOLO)
STL modeller gerçek maketlerden çok farklı. Tespit olmuyorsa:
- `YOLO_CONF_THRESHOLD` daha da düşür (0.15 dene)
- `FIRE_CONF_THRESHOLD`'u da düşür (test amaçlı 0.3)

### gz-transport Sürüm Uyumsuzluğu
```bash
# Hangi sürüm kurulu?
python3 -c "import gz.transport13" 2>/dev/null && echo "13" || \
python3 -c "import gz.transport12" 2>/dev/null && echo "12" || echo "NOT FOUND"
# gz_camera_bridge.py otomatik dener (14, 13, 12, boş)
```

---

## 4. Sim Sonrası Gerçek Kameraya Geçiş

```ini
# .env'de geri al:
YOLO_CONF_THRESHOLD=0.5
# SIM_STREAM_* satırlarını sil veya yorum yap

# Gerçek kamera ile çalıştır (--sim OLMADAN):
python -m src.app
```
