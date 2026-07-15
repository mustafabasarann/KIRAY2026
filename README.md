# KIRAY2026 — Hava Savunma Sistemi

TEKNOFEST **2026 Çelikkubbe Hava Savunma Sistemleri Yarışması** için geliştirilmiş, YOLO tabanlı görüntü işleme ile hedef tespit/takip yapan ve step motorlu pan-tilt tareti süren siber-fiziksel bir sistemdir. macOS (Apple Silicon/MPS) ve Windows (NVIDIA CUDA veya CPU) üzerinde çalışır.

---

## 1. Sistem Mimarisi

Üç ana katman birbirine bağlı çalışır:

```
┌─────────────────────────────────────────────────────────────┐
│  FRONTEND (PySide6 + QWebEngineView)                        │
│  HTML/JS arayüz ─ QWebChannel köprüsü ─ MJPEG video akışı   │
└──────────────────────────┬──────────────────────────────────┘
                           │ WebBridge (JS ↔ Python)
┌──────────────────────────▼──────────────────────────────────┐
│  BACKEND (Python)                                           │
│  Controller ─ Strateji katmanı (Tracking / Scanning)        │
│  VisionWorker (QThread) ─ YOLO + ByteTrack ─ MJPEG Server     │
└──────────────────────────┬──────────────────────────────────┘
                           │ Seri Port (USB, 115200 baud)
┌──────────────────────────▼──────────────────────────────────┐
│  GÖMÜLÜ SİSTEM (Arduino, C++)                               │
│  2× AccelStepper (azimuth/elevation) ─ HC-SR04 sonar        │
│  Ateşleme rölesi (FIRE_PIN) ─ 10 Hz telemetri               │
└─────────────────────────────────────────────────────────────┘
```

**Veri akışı:** Kamera → `CameraVisionProvider` (YOLO tespit + ByteTrack takip) → `VisionWorker` → `Controller.update()` → aktif strateji hız/ateş kararı üretir → seri port üzerinden Arduino'ya `SPD`/`FIRE` komutu gider. Aynı anda kareler MJPEG sunucusundan (`http://127.0.0.1:8767/video_feed`) arayüze akar; tespit kutuları ve telemetri QWebChannel/JS üzerinden çizilir.

---

## 2. Dizin Yapısı

```
KIRAY2026/
├── src/
│   ├── app.py                    # Giriş noktası: python -m src.app
│   ├── config.py                 # Merkezi konfigürasyon (.env okur)
│   ├── backend/
│   │   ├── controller.py         # Ana kontrolcü: seri port, mod yönetimi, yasak bölgeler
│   │   └── strategies/
│   │       ├── base_strategy.py
│   │       ├── tracking_strategy.py   # Aşama 2: PID'li tam otonom takip + oklüzyon coast
│   │       └── scanning_strategy.py   # Aşama 3: hedef tipi/mesafe kurallı seçmeli otonom
│   ├── vision/
│   │   ├── camera_vision.py      # Kamera + YOLO + ByteTrack (MPS/CUDA/CPU otomatik)
│   │   ├── vision_worker.py      # QThread: kare al → tespit et → sinyal yay
│   │   └── mjpeg_server.py       # Yerel MJPEG HTTP sunucusu (port 8767)
│   ├── frontend/
│   │   ├── web_main_window.py    # QWebEngineView ana pencere
│   │   ├── web_bridge.py         # QWebChannel köprüsü (JS slot'ları)
│   │   └── static/               # index.html, app.js, styles.css
│   ├── common/
│   │   ├── types.py              # SystemMode, TargetType, Detection, SystemState
│   │   └── interfaces.py         # IVisionProvider, IController (ABC)
│   └── utils/logger.py
├── firmware/main/main.ino        # Arduino gömülü yazılım
├── models/best.pt                # Eğitilmiş YOLO ağırlıkları
├── config/bytetrack_macos.yaml   # Elle yazılmış ByteTrack fallback config
│   (bytetrack_generated.yaml runtime'da otomatik üretilir)
├── scripts/
│   ├── setup_environment.py      # Platform-aware kurulum (CUDA/MPS/CPU)
│   └── test_cameras.py           # Kamera index tarayıcı (0-5)
├── docs/architecture/            # C4 mimari dokümanları + ADR'ler
├── Makefile                      # macOS/Linux komutları
└── .env / .env.example           # Ortam değişkenleri
```

---

## 3. Kurulum

Önkoşul: **Python 3.10+** (Windows'ta "Add to PATH" işaretli kurulmalı).

### macOS (Apple Silicon önerilir)

```bash
cd KIRAY2026
make setup          # veya: python3 scripts/setup_environment.py
cp .env.example .env
make run            # veya: python3 -m src.app
```

PyTorch, Apple Silicon'da **MPS (Metal)** GPU'yu otomatik kullanır — model yüklenince konsolda "Model Apple Metal (GPU) üzerinde çalışıyor" görürsünüz.

### Windows

```bat
cd KIRAY2026
python scripts\setup_environment.py
copy .env.example .env
python -m src.app
```

Kurulum scripti `nvidia-smi` ile NVIDIA GPU arar:
- GPU varsa → **CUDA 12.6** uyumlu `torch 2.9.1` kurulur (cu126 wheel).
- GPU yoksa → CPU torch kurulur (tespit hızı düşer, sistem yine çalışır).

> Not: torch 2.9.x için cu121 wheel'i yoktur; script cu126 kullanır. NVIDIA sürücünüzün güncel olduğundan emin olun.

### Kurulum doğrulama

Script sonunda torch sürümü ile CUDA/MPS durumu yazdırılır. Kameraları test etmek için: `make check-cameras` (macOS) / `python scripts\test_cameras.py` (Windows).

---

## 4. Konfigürasyon (`.env`)

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `SERIAL_PORT` | `AUTO` | `AUTO`: portu otomatik bul. Manuel: macOS `/dev/tty.usbmodemXXXX`, Windows `COM7` |
| `SERIAL_BAUD` | `115200` | Arduino ile aynı olmalı |
| `CAMERA_INDEX` | `0` | `test_cameras.py` çıktısına göre ayarlayın |
| `CAMERA_WIDTH/HEIGHT/FPS` | `960/600/80` | AR0234 global-shutter kamera için |
| `YOLO_CONF_THRESHOLD` | `0.5` | Tespit güven eşiği |
| `YOLO_DEVICE` | `auto` | `auto`/`cpu`/`cuda`/`mps` |
| `OBSTACLE_WIDTH_M` | `1.5` | Pistteki engel genişliği — **yarışma günü ölçüp güncelleyin** |
| `TARGET_SPEED_MS` | `3.0` | Hedefin tahmini hızı (m/s) — yarışma günü gözlemleyin |
| `SAFETY_MULTIPLIER` | `1.5` | Oklüzyon hesabı güvenlik çarpanı |
| `LOG_LEVEL` | `INFO` | DEBUG/INFO/WARNING/ERROR |
| `FIRE_CONF_THRESHOLD`| `0.7` | Ateşleme için minimum YOLO güven skoru |
| `FIRE_COOLDOWN_S` | `0.5` | İki ateşleme komutu arasındaki minimum bekleme süresi |
| `YOLO_HALF_PRECISION`| `true` | CUDA/NVIDIA sistemlerde FP16 aktif (Hız artışı sağlar) |

### Yeni Konfigürasyon Özellikleri (Renk-IFF, Simülasyon, Offset)

- **Renk-IFF (Dost/Düşman Ayrımı):** Aşama 3'te hedeflerin HSV renk değerlerine bakılarak dost (mavi) veya düşman (sarı, kırmızı, yeşilimsi) oldukları tespit edilir.
- **Gazebo Simülasyonu:** Sistem fiziksel donanım olmadan `SIM_STREAM_HOST` üzerinden simülasyon ortamına (`--sim`) bağlanıp otonom karar mekanizmalarını test edebilir.
- **Balon Nişan Kaydırması (Offset):** Balon maketinin gövdesi asılı olduğu için, hedef türü "BALON" olduğunda otonom nişan noktası otomatik olarak `Y_OFFSET_RATIOS` oranında aşağı kaydırılır.

### Oklüzyon (engel arkası) hesabı

Hedef engel arkasından geçerken kaybolur; `config.py` fiziksel parametrelerden tracker ayarlarını **otomatik hesaplar**:

```
T_gizli        = OBSTACLE_WIDTH_M / TARGET_SPEED_MS      (saniye)
frames_hidden  = T_gizli × CAMERA_FPS
track_buffer   = ceil(frames_hidden × SAFETY_MULTIPLIER)  → ByteTrack ID koruma süresi
grace_period   = ceil(frames_hidden × 0.6)                → TrackingStrategy coast süresi
```

Bu değerlerle her başlatmada `config/bytetrack_generated.yaml` üretilir. Yarışma günü sadece `.env`'deki fiziksel değerleri güncellemek yeterlidir.

---

## 5. Çalışma Modları

| Mod | Adı | Davranış |
|---|---|---|
| `IDLE` | Boşta | Motor hareketi yok, sadece izleme. Hedef kilidi sıfırlanır. |
| `ASAMA_1` | Manuel | Arayüzdeki joystick/klavye ile doğrudan motor hız kontrolü (±4000 adım/s). |
| `ASAMA_2` | Tam Otonom (Tracking) | Merkeze en yakın düşman hedefe kilitlenir, PID ile merkezde tutar. Hedef `MIN_ENGAGEMENT_DISTANCE` (5 m) dışındaysa ateş. Oklüzyonda grace period boyunca son hızla "coast" eder, tracker ID'yi geri eşleştirirse kesintisiz devam eder. ALLY_PLANE asla vurulmaz. |
| `ASAMA_3` | Seçmeli Otonom (Scanning) | Hedef tipi bazlı angajman kuralları: her tip için min–max mesafe aralığı ve aktif/pasif durumu arayüzden ayarlanır. Otonom/manuel ateş seçilebilir. |

### Hedef sınıfları (YOLO class → TargetType)

Sistemde tanımlı hedef sınıfları: `ALLY_PLANE`, `BALON`, `BALISTIK`, `HELIKOPTER`, `SAVAS_UCAGI`, `DRONE`, `UNKNOWN`. Dost hedefler (`ALLY_PLANE`) tüm otonom modlarda angajman dışıdır.

### Güvenlik mekanizmaları

- **ARM/DISARM**: Sistem varsayılan DISARMED açılır; ateş için arayüzden ARM gerekir.
- **Harekete yasak bölge**: Pan/tilt açı limitleri dışına motor komutu engellenir (manuel + otonom).
- **Atışa yasak bölge**: Taret izin verilen açı aralığının dışındayken `FIRE` komutu bloklanır.
- **Oklüzyon Koruması:** Grace period sırasında hedef engel arkasındayken ateş edilmez.
- **Minimum Güven Eşiği:** Tespitteki güven skoru `FIRE_CONF_THRESHOLD` değerinin altındaysa takip sürer ancak ateş edilmez.
- **Ateşleme Soğuma Süresi (Cooldown):** Sistemin donanımını yormamak ve spam önlemek için iki atış komutu arasında en az `FIRE_COOLDOWN_S` saniye beklenir.

---

## 6. Seri Haberleşme Protokolü (PC ↔ Arduino)

115200 baud, komutlar `;` ile biter. Detay: `firmware/README.md`.

**PC → Arduino:**

| Komut | Format | Açıklama |
|---|---|---|
| Hız | `SPD:az,el;` | Motor hızları (adım/s) |
| Ateş | `FIRE:1;` | Ateşleme rölesini tetikle |
| PID | `PID:kp1,ki1,kd1,kp2,ki2,kd2;` | PID parametreleri |
| Motor profili | `MTR:az_max,el_max,deadzone,smoothing,accel,brake;` | Sürüş profili |

**Arduino → PC (10 Hz):**

| Veri | Format | Açıklama |
|---|---|---|
| Telemetri | `STS:az,el,dist;` | Motor pozisyonları (adım) + sonar mesafesi (m) |

**Gömülü yazılım (`firmware/main/main.ino`):** 2× AccelStepper (max 4000 adım/s), non-blocking HC-SR04 state-machine (motor titremesini önler), her `loop()` iterasyonunda `runSpeed()` çağrısı, seri okuma sırasında bile motor interleave edilir.

---

## 7. Platform Desteği (Mac & Windows)

Kod tabanı her iki platformda da çalışacak şekilde platform-aware'dir:

| Bileşen | macOS | Windows |
|---|---|---|
| YOLO cihazı | MPS (Metal) otomatik | CUDA otomatik, yoksa CPU |
| Kamera backend | Varsayılan (AVFoundation otomatik seçilir) | `CAP_DSHOW` (hızlı açılış, güvenilir FourCC) |
| Kamera FourCC | Zorlanmaz (AVFoundation desteklemez) | `YUY2` zorlanır |
| Seri port otomatik bulma | `usbmodem`, `usbserial`, `tty.`, `cu.` desenleri | `COM` portlarında `Arduino`, `CH340`, `CP210`, `FTDI`, `USB Serial` açıklamaları |
| Seri port açma | `dsrdtr=True` (stabil) | varsayılan ayarlar (`dsrdtr` CH340 klonlarda sorun çıkarır) |
| PyTorch kurulumu | standart pip (MPS dahili) | GPU varsa cu126 index, yoksa CPU |
| Çalıştırma | `make run` | `python -m src.app` |
| Kurulum | `make setup` | `python scripts\setup_environment.py` |

Her iki platformda da backend açılamazsa varsayılan OpenCV backend'ine otomatik fallback yapılır; seri cihaz bulunamazsa sistem donanımsız (kamera + arayüz) modda çalışmaya devam eder.

---

## 8. Performans Notları

- YOLO çıkarımı 640×640'ta yapılır (hız/doğruluk dengesi).
- Tracker'a `conf=0.05` ile düşük güvenli tespitler de iletilir (ByteTrack low-score recovery, oklüzyon direnci); kullanıcıya/karar katmanına yalnızca `YOLO_CONF_THRESHOLD` üzeri tespitler gider.
- ByteTrack algoritması ile daha hafif ve hızlı hedef takibi sağlanır (oklüzyon anında kesintisiz takip).
- Video akışı QWebChannel yerine MJPEG HTTP stream ile taşınır (IPC/Base64 darboğazı yok); önizleme 640×400'e `INTER_NEAREST` ile küçültülür.
- GPU'da tespit aralığı 1 ms, CPU'da 200 ms'ye düşürülür (`vision_worker.py`).

---

## 9. Komutlar

| İşlem | macOS/Linux | Windows |
|---|---|---|
| Çalıştır | `make run` | `python -m src.app` |
| Kurulum | `make setup` | `python scripts\setup_environment.py` |
| Test | `make test` | `python -m pytest tests\ -v` |
| Lint | `make lint` | `python -m ruff check src\ tests\` |
| Kamera tara | `make check-cameras` | `python scripts\test_cameras.py` |
| Temizlik | `make clean` | — |

---

## 10. Sorun Giderme

- **"UYGUN CİHAZ BULUNAMADI"** → Arduino USB'ye takılı mı? `.env`'de `SERIAL_PORT`'u elle girin (Windows: Aygıt Yöneticisi → Bağlantı Noktaları; macOS: `ls /dev/tty.usb*`). CH340 klon kartlarda Windows'a sürücü kurmanız gerekebilir.
- **Kamera açılmıyor (macOS)** → 1) Sistem Ayarları → Gizlilik ve Güvenlik → Kamera'dan Terminal/iTerm/IDE'ye izin verin (uygulamayı yeniden başlatın). 2) iPhone Continuity Camera index 0'ı işgal edebilir; `test_cameras.py` ile tarayıp `.env`'de `CAMERA_INDEX` değiştirin.
- **Kamera açılmıyor (Windows)** → `test_cameras.py` ile doğru index'i bulun; başka bir uygulama kamerayı kullanıyor olabilir.
- **"Model CPU üzerinde çalışıyor" (yavaş)** → NVIDIA'da `python scripts\setup_environment.py`'yi yeniden çalıştırın (cu126 torch kurulmalı); `python -c "import torch; print(torch.cuda.is_available())"` ile doğrulayın.
- **Arayüzde video yok** → 8767 portu başka uygulama tarafından kullanılıyor olabilir (`config.py → MJPEG_PORT` değiştirin).
- **Model dosyası bulunamadı** → `models/best.pt` mevcut olmalı; yoksa sistem tespitsiz (sadece video) çalışır.

---

## 11. Karar Mekanizması (Ne Zaman Ne Oluyor?)

Sistemin siber-fiziksel karar akışı ve otonom tepki döngüsü aşağıdaki aşamalarla gerçekleşir:

1. **Görüntü Yakalama:** Kamera (`CameraVisionProvider`) üzerinden gerçek zamanlı video kareleri alınır ve bu kareler arka planda ayrı bir iş parçacığı (`VisionWorker`) üzerinde işlenmeye başlar.
2. **Yapay Zeka Tespit & Takip:** Alınan her bir kare, YOLO algoritması (ve takiben ByteTrack) kullanılarak analiz edilir. Sistem, görüntüdeki olası hedeflerin (İHA, helikopter, kuş, vb.) sınıfını, güven skorunu (Confidence) ve ekrandaki piksel koordinatlarını (Bounding Box) saptar. Aynı hedefin bir sonraki karede de aynı ID ile takip edilmesi sağlanır.
3. **Sapma Hesaplama:** Tespit edilen kilitli hedefin koordinat merkezinin, kameranın/ekranın tam ortasına (hedef noktası) olan uzaklığı X ve Y eksenlerinde piksel (sapma/error) olarak hesaplanır.
4. **Strateji Seçimi ve Kural İşletimi (Karar Anı):** Elde edilen bu veriler `Controller` birimine aktarılır ve sistemin o anki "Aşama" moduna göre bir karar stratejisi tetiklenir:
   - **Manuel Mod (Aşama 1):** Sistem yapay zekanın verisini sadece ekrana çizer, motor kararlarını tamamen kullanıcının arayüzden gönderdiği joystick komutlarına bırakır.
   - **Tam Otonom Mod (Aşama 2 - Tracking):** Sistem, hesaplanan piksel sapmalarını kullanarak hedefin tam merkezde kalması için gerekli motor yönünü ve hızını bir PID kontrol (veya oransal) mantığıyla hesaplar. 
   - **Seçmeli Otonom Mod (Aşama 3 - Scanning):** Sistem, hedef tespiti yapsa bile doğrudan takip kararı vermez. Arduino'dan (`STS` paketiyle) gelen "hedef mesafesi" verisine, arayüzde tanımlanmış "hedef sınıfı angajman kurallarına" (örneğin: Sadece İHA'lar, 50m'den yakınsa) ve **Renk-IFF** sonuçlarına (hedefin HSV profiline göre dost mu düşman mı olduğuna) bakar. Eğer kurallar eşleşirse hedefe kilitlenip Aşama 2'deki gibi takip başlatır; eşleşmezse kilitlenmeyi reddeder ve motorları tarama hareketinde bırakır. Ayrıca kilitlenilen hedefin türüne göre nişan noktası (örneğin Balon ise) otomatik olarak aşağı kaydırılabilir (`Y_OFFSET_RATIOS`).
5. **Seri Port Komut İletimi:** Karar verilen hedef hızlar ve -eğer angajman/oklüzyon kuralları uygunsa- ateşleme yetkisi (FIRE), saniyede defalarca seri port üzerinden Arduino'ya iletilir (`SPD:x,y;` veya `FIRE:1;`).
6. **Donanımsal İcra:** Arduino, aldığı hız komutlarını step motorlara ileterek tareti yönlendirir. Eş zamanlı olarak mesafe okumalarını (`STS`) ve anlık motor konumlarını bilgisayara geri raporlayarak geri bildirim döngüsünü tamamlar.

---

## 12. Kullanılan Teknolojiler (Tech Stack)

Projede yapay zeka, gömülü sistemler ve modern web teknolojileri bir araya getirilmiştir:

### Yapay Zeka & Görüntü İşleme
- **Algoritma:** YOLO (Ultralytics) Nesne Tespiti, ByteTrack (Nesne Takibi)
- **Kütüphaneler:** OpenCV (cv2), PyTorch
- **Donanım Hızlandırma:** Apple Silicon için Metal Performance Shaders (MPS), Windows/NVIDIA için CUDA

### Backend (Sistem Kontrolü & Köprü)
- **Dil:** Python (3.10+)
- **Paralel İşleme:** QThread (Görüntü işleme iş parçacığı)
- **Haberleşme:** PySerial (Arduino ile iletişim)
- **Video Akışı:** HTTP tabanlı MJPEG Server (Kendi iç sunucusu)

### Frontend (Kullanıcı Arayüzü)
- **Masaüstü Çerçevesi:** PySide6 (Qt)
- **Tarayıcı Motoru:** QWebEngineView (Masaüstü uygulaması içinde web render)
- **Arayüz Teknolojileri:** Vanilla JavaScript, HTML5, CSS3 (Modern arayüz)
- **Köprü İletişimi:** QWebChannel (JavaScript ile Python arasında çift yönlü veri akışı)

### Gömülü Sistem & Donanım
- **Mikrodenetleyici:** Arduino (C/C++)
- **Motor Sürüşü:** AccelStepper Kütüphanesi (Hızlanma, yavaşlama ve step sinyalleri)
- **Sensörler:** Mesafe ölçümleri için HC-SR04 veya gelişmiş LiDAR (TF02 Pro) sensörleri
- **Simülasyon Entegrasyonu:** Gerçek dünya yerine `--sim` modunda Gazebo entegrasyonu

---

## 13. İlgili Dokümanlar

- `docs/architecture/01_system_context.md` — sistem bağlamı (C4 Seviye 1)
- `docs/architecture/02_containers.md` — konteyner mimarisi (C4 Seviye 2)
- `docs/architecture/03_components.md` — backend bileşen mimarisi (C4 Seviye 3)
- `docs/architecture/04_data_flow_and_security.md` — veri akışı ve güvenlik mekanizmaları
- `docs/architecture/adrs/` — mimari karar kayıtları (ADR'ler)
- `firmware/README.md` — gömülü yazılım notları ve seri protokol
