# KIRAY2026 Proje Detayları ve Teknik Analizi

KIRAY2026, görünüşe göre **TÜBİTAK / Teknofest 2026 Çelikkubbe Hava Savunma Sistemleri Yarışması** kapsamında geliştirilmiş bir otonom "Pan-Tilt" (Yatay ve Dikey eksenli) yönlendirme ve hedef takip (Taret/Hava Savunma) sistemidir. Proje; bilgisayarlı görü (YOLO tabanlı yapay zeka), donanım motor kontrolü (Arduino) ve gelişmiş bir web tabanlı kullanıcı arayüzü barındırmaktadır. 

Bu belge, sistemi başka bir yapay zekaya veya geliştiriciye tanıtmak, üzerine sorular sorulmasını ve geliştirme yapılmasını kolaylaştırmak amacıyla projenin tüm detaylarını içerecek şekilde hazırlanmıştır.

---

## 1. Sistemin Genel Mimarisi

KIRAY2026, üç ana bileşenin birbiriyle senkronize çalıştığı "Cyber-Physical" (Siber-Fiziksel) bir sistemdir:
1. **Gömülü Sistem (Donanım)**: Motor hareketleri ve mesafe okuma (Arduino tabanlı).
2. **Backend ve Bilgisayarlı Görü (Python)**: Kameradan alınan görüntülerin YOLO nesne tespiti modeliyle işlenmesi, karar mekanizmalarının işletilmesi ve hedefin hız/konum verilerinin hesaplanması.
3. **Frontend (Kullanıcı Arayüzü)**: Gerçek zamanlı olarak kameraları izleme, sistemi farklı aşamalarda (manuel/otonom) çalıştırma, ayarları değiştirme imkanı sunan `PySide6` içerisine gömülü HTML/JS tabanlı arayüz.

---

## 2. Yazılım Mimarisi ve Modüller (`src/` Dizini)

Yazılım altyapısı Python ile yazılmış olup, modüler bir yapıya sahiptir.

### 2.1 Backend ve Karar Mekanizması (`src/backend/`)
Sistemin "Beyin" kısmı burada bulunur.
- **`controller.py`**: Arayüz, yapay zeka ve Arduino arasındaki koordinasyonu sağlar. Motorları sürmek için hedef hızları belirler, gerekli durumlarda seri port üzerinden komut aktarır ve gelen telemetri verilerini işler (`STS` komutları).
- **Stratejiler (`src/backend/strategies/`)**: Proje, yarışmadaki görev konseptlerine uygun olan farklı "Aşama (Stage)" stratejilerini barındırır.
  - **`tracking_strategy.py` (Aşama 2)**: Seçilen hedefin otonom olarak ve sürekli merkezde tutulmaya çalışıldığı (Takip) moddur.
  - **`scanning_strategy.py` (Aşama 3)**: Farklı hedef tipleri için (örneğin İHA, Kuş, Dost/Düşman) minimum ve maksimum menzil kurallarının ayrı ayrı girilebildiği gelişmiş tarama modudur.
  
### 2.2 Görüntü İşleme (`src/vision/`)
- **Yapay Zeka**: Sistem, `ultralytics` kütüphanesi ile çalışmakta olup, cihazın donanım türüne göre (Apple Silicon için MPS, NVIDIA kartları için CUDA) donanım enjeksiyonu (`Config.YOLO_DEVICE`) gerçekleştirerek görüntüleri en düşük gecikmeyle (ideal 80 FPS) işler. `best.pt` ağırlık (weight) dosyasını kullanır.
- **`vision_worker.py` / `camera_vision.py`**: Kameradan karelerin alınması, üzerinde YOLO ile tespit (`Detection`) yapılması işlemlerini farklı Multi-Threading (Paralel İşleme) metotlarıyla non-blocking bir şeklide yürütür.
- **`mjpeg_server.py`**: İşlenen kareleri web tarafında anlık canlı olarak (`127.0.0.1:8765`) yayınlayabilmek için kendi içinde basit bir MJPEG sunucusu ayağa kaldırır.

### 2.3 Frontend / Arayüz (`src/frontend/`)
Sistem masaüstü uygulaması olarak kalkar (`PySide6`) ancak görünümü tamamen web teknolojileri üzerine inşa edilmiştir.
- **`web_main_window.py`**: Masaüstü penceresi oluşturur ve içindeki `QWebEngineView` aracılığıyla `index.html` sayfasını render eder. 
- **`web_bridge.py`**: Arayüz (JavaScript) tarafı ile arka plan (Python) mantığı arasında bir köprüdür (`QWebChannel`). JS üzerinden butonlara basıldığında Python'daki `controller.py` fonksiyonlarını tetikler.

---

## 3. Donanım ve Gömülü Sistem Geliştirmesi (`main/main.ino`)

Gömülü yazılım C++ programlama dili ile Arduino ortamında geliştirilmiştir. Gecikmesiz ve yüksek tepkimeli bir pan-tilt performansı elde etmek için dikkat çeken mimari özellikleri vardır:

- **Motor Sürümü (`AccelStepper`)**: `elMotor` (Yükseliş/Dikey Ekseni) ve `azMotor` (Yanal/Yatay Ekseni) adında iki adet step motor kullanılır. Saniyede 4000 adıma kadar çıkabilen bir ayarı vardır.
- **Sensör Entegrasyonu (Non-Blocking Sonar)**: Standart ultrasonik sensör (`HC-SR04`) kütüphaneleri "delay" (bekleme) yaparak motorların dönüşünde titremeye (stuttering) neden olur. `main.ino` içerisinde `runSonarLogic` adı verilen özel bir state-machine (durum makinesi) yazılarak, CPU bloke edilmeden ve asenkron (mikrosaniye süreler tutularak) okuma yapılmıştır.
- **Ateşleme Mekanizması**: Sistemi tanımlayan lazeri veya mekanik silahı tetiklemek için `FIRE_PIN` adı verilen ve röle mantığıyla çalışan bir sinyal ucu bulunmaktadır. 
- **Veri Alımı (`loop`)**: Arduino içindeki `loop` sonsuz döngüsü `runMotorLogic()` fonksiyonunu her iterasyonda çağırarak motorların hiçbir komutu kaçırmasını engeller.

---

## 4. İletişim Protokolü (Serial Haberleşme)

Python (Bilgisayar) ile Arduino arasındaki haberleşme saniyede `115200 Baud Rate` hızıyla USB / Seri port üzerinden gerçekleştirilmektedir. Kullanılan komut standartları şu şekildedir:

### Bilgisayardan Arduino'ya Giden Komutlar
Komut tipi ve virgülle ayrılmış parametreler barındırır, nokta virgül (`;`) ile sonlanır.
- **`SPD:azimuth,elevation;`**: (Speed) Belirtilen motorlara anlık dönüş hızı emri verir. 
- **`FIRE:1;`**: Sistemi belirtilen hedefe "ateşlemesi" için tetikler.
- **`PID:kp1,ki1,kd1,kp2,ki2,kd2;`**: Arayüz üzerinden ince ayar (PID parametresi) gönderir.
- **`MTR:az_max,el_max,deadzone,smoothing,accel,brake;`**: Yüksek seviye motor sürüş profillerini belirler. Motorların fren gücünden pürüzsüz hızlanmasına (smoothing) kadar kararlar içerir.

### Arduino'dan Bilgisayara Gelen Veriler (Telemetri)
Arduino saniyede 10 kez (10 Hz) aşağıdaki formatı aktarır:
- **`STS:az_position,el_position,distance_in_meters;`**: Anlık olarak step motorlarının yatay (azimuth) ve dikey (elevation) yönlerde hangi pozisyonda bulunduğunu ve o esnada mesafe sensörünün ölçtüğü metreyi belirtir.

---

## 5. Sistem Aşamaları ve Çalışma Modları

Sistemin arayüz üzerinden geçiş yapılabilen 4 temel modu vardır (`SystemMode` statüsü):

1. **IDLE (Boşta)**: Motorlar hareketsizdir, sistem sadece izleme ve dinleme yapar. Hedef seçimi sıfırlanır.
2. **AŞAMA 1 (Manuel Kontrol)**: Kullanıcı, arayüzdeki sanal joystick veya klavye bileşenleri ile `WebBridge.move_manual` uç noktasını tetikleyerek motorları kendi istediği yöne ve dilediği hızda döndürür.
3. **AŞAMA 2 (Tam Otonom / Tracking)**: Kullanıcının belirlediği veya sistemin keşfettiği ilk hedefe otomatik olarak kilitlenilir. Modelin verdiği pikseller donanımdaki derece sapmalarına dönüştürülüp `SPD` (hız) komutlarıyla hedefin görüntünün tam ortasında kalması sağlanır.
4. **AŞAMA 3 (Seçmeli Otonom / Scanning)**: En detaylı kısımdır. Sistem örneğin "İHA'ya 50 metreden daha yakın olduğu hedeflerde kilitlen ve takip et, ancak kuşlara hiçbir zaman kilitlenme" gibi kurallar üzerinden çalışır.

---

## 6. Proje Kurulum ve Çalıştırılma Aşamaları (`setup.py`)
Projeyi yeni bir cihazda kaldırmak için özel bir `setup.py` yazılmıştır. Bu betik:
1. Makinede NVIDIA kartı varsı CUDA eklentilerini kullanarak (CUDA 12.1), Apple bilgisayar kullanılıyorsa Metal/MPS kullanacak şekilde `PyTorch` ortamını hazırlar.
2. İhtiyaç duyulan temel bağımlılık paketlerini (`numpy`, `PySide6`, `opencv` vs.) kurar.
3. Başlatmak için `python main_gui.py` komutu kullanılır. Yüksek çözünürlüklü destek için sistem DPI ayarlarıyla uyumlu şekilde kalkar.

---

Bu belge, bu projenin amacı, kilit tasarım felsefeleri ve haberleşme algoritmalarıyla teknik analizini detaylandırmaktadır. Proje hakkındaki detaylı sorularınızı ve geliştirmelerinizi bu taslak sistem üzerine inşa edebilirsiniz.
