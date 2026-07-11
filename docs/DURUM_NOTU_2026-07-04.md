# KIRAY2026 — Yazılım Durum Notu (KTR Sonrası)

**Tarih:** 4 Temmuz 2026
**Kapsam:** KTR sonrası yazılım sağlamlaştırma oturumu — model entegrasyonu, Gazebo sim köprüsü, kritik güvenlik düzeltmeleri, optimizasyon ve arayüz bütünlük kontrolü.

---

## 1. Bu Oturumda Yapılanlar (özet)

| Aşama | İş | Commit |
|-------|-----|--------|
| Model | first_train_v1 (mAP50 %93.4) entegrasyonu, ONNX export | `97ae96b` |
| Perf | CUDA torch + TensorRT FP16 engine (~88 FPS) | `4e23273` |
| Fix | Export modelde device/half hatası düzeltmesi | `48cdfe7` |
| Kritik | H-01…H-06 güvenlik/isabet düzeltmeleri | `f68cef6` |
| Özellik | Gazebo sim köprüsü + `--sim` + renk-IFF | `37cca93` |
| Opt | O-1…O-9 verimlilik/temizlik | `b895bd9` |
| Sim | Kamera `update_rate` 30→80 | (gazebo_sim reposu) |
| Arayüz | `arm`/`disarm` bridge alias uyumsuzluğu | (bu not ile) |

---

## 2. Model Durumu

- **Aktif model:** `src/vision/best.pt` (+ `best.onnx`, `best.engine`). Kaynak: modelci `first_train_v1` (Colab, YOLOv8n, 100 epoch, batch 32).
- **Metrikler:** mAP50 %93.4, mAP50-95 %74.4, precision %93.6, recall %89.6.
- **Sınıflar (data.yaml sırası):** `0=balon, 1=drone, 2=f16, 3=helikopter, 4=roket`. Koddaki `_class_id_to_target` bu sırayla birebir eşleşiyor — **model yeniden eğitilirse bu harita tekrar doğrulanmalı.**
- **Hız:** TensorRT FP16 engine ile ~11 ms/kare (saf çıkarım), tracker+I/O dahil ~28 ms (~35 FPS).
- **Eksik:** Dost (ally) sınıfı yok → IFF renk moduyla çözülüyor (bkz. §5).

## 3. Kritik Düzeltmeler (H-01…H-06)

- **H-01:** Telemetri adım→derece dönüşümü (`STEPS_PER_DEGREE=44.44`) → yasak bölge kontrolleri artık gerçek açıyla çalışıyor.
- **H-02:** Balon nişan kaydırması (`Y_OFFSET_RATIOS`) iki stratejide de aktif — bbox merkezi yerine gövde altındaki balona nişan.
- **H-03:** Sınıf haritası data.yaml sırasına düzeltildi.
- **H-04:** Aşama 2 ateşi artık hizalama (deadzone içi) + geçerli mesafe + conf şartına bağlı.
- **H-05:** Firmware non-blocking FIRE (`millis()` tabanlı) + Python 0.5 s ateş cooldown.
- **H-06:** `FIRE_CONF_THRESHOLD=0.7` ateş kilidi; UNKNOWN sınıf hedef alınmıyor; geçersiz LiDAR (≤0) ateş engeli.

## 4. Gazebo Simülasyon Köprüsü

**Mimari:** WSL2'de Gazebo + Windows'ta YOLO/TensorRT. Köprü MJPEG üzerinden.

- `gazebo_sim/gz_camera_bridge.py` (WSL2): `/kiray/camera` topic'ine native gz-transport aboneliği → MJPEG `:8770`.
- `src/vision/gazebo_vision.py` (Windows): `GazeboVisionProvider`, `CameraVisionProvider`'dan miras — aynı YOLO+BoT-SORT+IFF, sadece kaynak MJPEG.
- `gazebo_sim/scenario_runner.py` (WSL2): Aşama 1/2/3 hedef hareketi.
- Giriş: `python -m src.app --sim`

**Çalıştırma sırası (WSL2):**
1. `gz sim parkur.world` → Play
2. `python3 gz_camera_bridge.py`
3. `python3 scenario_runner.py 2`
4. Windows: `python -m src.app --sim`

**Notlar:** WSL localhost forward kapalıysa `.env`'e `SIM_STREAM_HOST=<wsl-ip>`. Kamera sensörü artık 80 FPS.

## 5. Renk-IFF (Dost/Düşman)

- `src/vision/color_iff.py`: bbox gövde bölgesinden HSV baskın renk örnekler, `Config.ENEMY_HSV_RANGES` ile karşılaştırır → `Detection.is_ally`.
- **Şu an:** `ENEMY_HSV_RANGES` boş → güvenli varsayılan, herkes düşman.
- **Yarışma günü:** TEKNOFEST renkleri açıklayınca config'e HSV aralığı girilir (kalibrasyon), model yeniden eğitilmez.
- Her iki strateji dost filtresine (`ALLY_PLANE` + `is_ally`) bakıyor.

## 6. Optimizasyonlar (O-1…O-9)

- Frame–detection senkronu (overlay kayması giderildi).
- SPD `0,0` spam önleme (son-komut hafızası).
- Serial: `dsrdtr=False` (Windows Teensy reset fix) + Windows/Teensy port önceliği.
- Gerçek FPS ölçümü (EMA) → HUD.
- MJPEG çifte-FPS sınırı kaldırıldı (80 FPS'e kadar).
- Firmware `44.44` → `STEPS_PER_DEGREE` sabiti; PID ölü kodu belgelendi.

## 7. Arayüz Durumu

- **Yapı:** Tek sayfa HTML (1014 satır) + `app.js` (~64 KB, ~50 fonksiyon) + `styles.css` (82 KB). Backend köprüsü `qrc:///qtwebchannel/qwebchannel.js` ile `window.backend`.
- **Kamera:** MJPEG akışı (`:8767/video_feed`), IPC darboğazı yok.
- **Kontrol yüzeyi:** ACİL DURDUR, mod/aşama seçimi (A1/A2/A3), manuel pan/tilt + joystick (gamepad), arm/disarm, ateş, Aşama 3 hedef kuralları (menzil + aktif/pasif), harekete/atışa yasak bölge, PID paneli, kamera transform, log popup, skor/tur takibi.
- **Bulunan ve düzeltilen uyumsuzluk:** JS iki yerde `backend.arm()`/`disarm()` (kısa ad), iki yerde `arm_system()`/`disarm_system()` çağırıyordu; bridge'te yalnızca uzun adlar vardı → kısa ad çağrıları sessizce düşüyordu. Bridge'e `arm`/`disarm` alias'ları eklendi.

**Genel değerlendirme:** Arayüz KTR'deki tüm işlevleri (yasak bölge tanımı dahil, ki çok takım atlıyor) kapsıyor; şartname Yetenek 1 (arayüzden tüm fonksiyonların gösterimi) için sağlam. İyileştirme alanları: (a) `app.js` tek dosya — modülerleştirilebilir ama fonksiyonel; (b) HUD'daki FPS artık gerçek değer; (c) dost/düşman görsel ayrımı için overlay renk kodu eklenebilir (IFF kalibrasyonu sonrası).

## 8. Bekleyen İşler

| İş | Ne zaman | Not |
|----|----------|-----|
| Hikrobot MVS SDK entegrasyonu | Kamera fiziksel gelince | `HikrobotVisionProvider` — mimari hazır, tek dosya |
| Dost sınıfı / IFF kalibrasyonu | TEKNOFEST renkleri açıklanınca | Config'e HSV aralığı; modelciye yedek dost fotoğrafı |
| Firmware IDE derleme | Teensy'ye yüklemeden | `.ino` değişiklikleri gözle doğrulandı, Arduino IDE derlemesi önerilir |
| Yetenek videosu (10 Ağustos) | KTR sonucu sonrası | Yetenek 2 (15m balon), 5 (hareketli takip), 3-4 (acil durdur) |

## 9. Geri Dönüş

Tüm değişiklikler commit'li. Sorun olursa:
```
git log --oneline        # commit'leri gör
git reset --hard <hash>  # istenen noktaya dön
```
Model öncesi temiz snapshot: `70d8c44`.
