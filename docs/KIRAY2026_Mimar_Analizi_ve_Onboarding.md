# KIRAY-2026 Hava Savunma Sistemi: Kapsamlı Onboarding ve Sistem Mimarisi Analizi

**Hoş geldin.** 
Bu döküman, TEKNOFEST 2026 Çelikkubbe Hava Savunma Sistemleri yarışması için tasarlanan **KIRAY2026** otonom hedeflendirme ve takip sistemini devralan mühendisler için hazırlanmıştır. Bir "Kıdemli Yazılım Mimarı" gözünden sistemin anatomisi, tercih edilen algoritmaların teknik derivasyonları ve geleceğe yönelik darboğaz analizleri aşağıda sunulmuştur.

---

## 1. Mimari Analiz ve Siber-Fiziksel Veri Akışı (Data Flow)

KIRAY2026 mantıksal olarak **Sensör-İşleme-Eylem (Sense-Think-Act)** döngüsü üzerine kurulu asenkron bir "Siber-Fiziksel" sistemdir.

**Veri Akış Şeması:**

```mermaid
graph TD
    %% Katman 1: Sensör ve Veri Toplama
    Cam[Dinamik Görüntü Kaynağı <br/> Endüstriyel Kamera] --> |Canlı Kare Akışı| VW(vision_worker.py)
    
    %% Katman 2: Karar ve Zeka Katmanı
    subgraph "Python Backend (Bilgisayarlı Görü & Karar)"
        VW --> |Nesne Koordinatları| YOLO[YOLOv8 Detection & Tracking]
        YOLO --> |Hedef Merkez Sapması| TS[tracking_strategy.py]
        TS --> |PID Kontrol / Hedef Hız| CTRL[controller.py]
    end
    
    %% Katman 3: İletişim Stacks
    CTRL -->|SPD:az,el; <br> FIRE:1;| Serial[Serial Port 115200 Baud]
    Serial -->|STS:az,el,dist;| CTRL
    
    %% Katman 4: Gömülü Sistem Katmanı
    subgraph "Arduino Gömülü Sistem"
        Serial --> MainINO[main.ino / Loop]
        MainINO --> |AccelStepper| STEP1[Azimuth Motoru]
        MainINO --> |AccelStepper| STEP2[Elevation Motoru]
        MainINO --> |Non-blocking| SONAR[HC-SR04 Uzaklık]
    end
    
    %% Katman 5: Kullanıcı Arayüzü Katmanı
    CTRL <--> |QWebChannel| T[web_bridge.py]
    T <--> |WebSockets / HTTP| UI[PySide6 WebView - index.html]
    VW -.-> |Canlı Görüntü| MJPEG[mjpeg_server.py 127.0.0.1:8765]
    MJPEG -.-> UI
```

**Sistem Felsefesi:** 
Sistemde **merkeziyetsiz (decoupled)** bir yaklaşım mevcuttur. Arduino sadece motor sürme ve okuma yapan "aptal ama hızlı" bir refleks merkezidir; tüm zeka (stratejiler, yapay zeka, yönelim) Python katmanındadır. Bu sayede gömülü yazılıma hiç dokunmadan üst katman algoritmaları değiştirilebilir.

---

## 2. Algoritmik Derinlik

### YOLOv8 ve ByteTrack Entegrasyonu
Yarışma senaryolarında, birden fazla İHA olması durumu veya hedefin bir ağacın/engelin arkasından geçmesi kilit kayıplarına yol açabilir.
- **YOLOv8:** Seçilmesinin ana sebebi *Anchor-free* (çıpası bulunmayan) mimarisi sayesinde farklı ölçeklerdeki hedefleri ve objeleri olağanüstü hızlarda tespit edebilmesidir. Sistemde Apple Silicon (MPS) ve NVIDIA (CUDA) destekli hibrit hızlandırma yapılarak donanım tahsis edilmesi, bu algoritmanın 80 FPS limitinde çalışmasına olanak tanır.
- **ByteTrack (Öneri/Gizli Mekanizma):** Takip stratejilerinde (`tracking_strategy.py`) muhtemelen `SORT` / `DeepSORT` veya daha modern olan **ByteTrack** tercih edilmektedir/edilmelidir. YOLOv8 ile kutu (Bounding Box) çıksa bile, sistem "Bu kutu önceki karedeki İHA mı?" sorusunu Kalman Filtreleri ile cevaplar. ByteTrack donanım maliyetini zıplatmadan ID atayarak, kuş ile İHA arasındaki "kimlik karmaşasını" önler.

### Stabilizasyon ve Hız Regülasyonu mantığı
Yazılımın çıkardığı piksel hatası (Ekranın merkezi ile hedefin merkezi arasındaki X, Y farkı), doğrudan motor hızına (`SPD` komutu) dönüştürülüyor.
- Araya bir **PID Controller** (Oransal-İntegral-Türevsel kontrolcü) girmesi esastır. Hata büyük olduğunda motorlara agresif ivme (`P`), hedef merkeze yaklaştıkça ise frenleyici komut (`D`) gönderilerek taretin "salınım (oscillation)" ve "overshoot (hedefi aşma)" yapması engellenir.

---

## 3. Modüler Fonksiyonellik (Antigravity Yaklaşımı ve Donanım)

Bir sistem tasarımcısı (`Antigravity` kod adlı vizyon) olarak baktığımızda, yazılım ne kadar iyi olursa olsun donanımın darboğazı aşılamaz. Bu yüzden "Software-Hardware Co-design" (Donanım-Yazılım Ortak Tasarımı) çok kritiktir:

- **Endüstriyel Kameralar (Global Shutter):** Standart web kameralarında veya telefon kameralarında ("Rolling Shutter") hızlı dönen pervaneler ve taretin hızlı dönüşü, görüntüde "Jello Effect" (jelibon gibi yamulma) yaratır. YOLO bu yamulmuş piksellerde IHA'yı bulamaz. "Global Shutter" endüstriyel kamera kullanımı (örneğin Sony IMX296 veya IMX287 tabanlı sensörler) bu projede yapay zekanın isabetliliğini x10 oranında artıracaktır.
- **Rockchip RK3326 & Edge Computing Entegrasyonu:** RK3326, enerji verimliliği yüksek bir çip olsa da yapay zeka performansı (opsiyonel NPU olmadan) kısıtlıdır. Eğer sistemin zekası bir mikrobilgisayara taşınacaksa, RK3588 gibi entegre 6 TOPS NPU barındıran bir platform seçilmelidir. Bu sayede model `.rknn` formatına veya TFLite INT8 formatına *quantize* edilerek, ağır laptoplara ihtiyaç duyulmadan namlunun altına yerleştirilecek ufak bir kart ile tüm otonomi sağlanabilir.

---

## 4. Hata ve Optimizasyon Potansiyeli

### Mevcut Darboğazlar (Bottlenecks)
1. **İletişim Protokolü Karakter Sınırı:** `SPD:azimuth,elevation;` formatındaki ASCII string tabanlı seri iletişim, parse (ayrıştırma) maliyeti yaratır. `115200` baud rate ile string göndermek yerine, Byte dizileri (`0xAA 0xBB [Az_High] [Az_Low] [El_High] [El_Low] 0xCC`) kullanılarak ikili (binary) bir protokol yazılması iletişimi 3 kat hızlandıracaktır.
2. **Step Motor Handikapları:** `AccelStepper` kütüphanesi çok iyidir ancak açık çevrimdir (Open Loop). Rüzgar taretin yönünü saptırırsa Arduino bunu bilemez.

### Edge Case'ler (Uç Durumlar)
- **Kesişme Paradoksu:** İki düşman hedefin çapraz geçişi sırasında yapay zeka ID'leri karıştırabilir.
- **Sahte Kilitler:** Güneş parlaması (Lens Flare) veya bulut desenleri anlık IHA olarak algılanabilir (Confidence threshold dalgalanmaları).

### TEKNOFEST Sahası İçin Mimari Öneriler
1. **Hareket Öngörüsü (Predictive Targeting / Ballistic Lead):** Hedef 50km/s hızla hareket ediyorsa, lazer/ateş pimi gecikmesi + mermi uçuş süresi (eğer fiziksel fırlatma varsa) hesaplanarak sistemin **hedefin olduğu yere değil, hedefin mermi ile buluşacağı yere (önüne)** nişan alması için basit bir Kinematik (Lead) hesaplaması backend'e eklenmelidir.
2. **BLDC Motor Geçişi:** İlerleyen safhalarda taretin dönüş hızı yeterli gelmeyecektir. Kapalı çevrim FOC (Field Oriented Control) algoritmasına sahip BLDC (Fırçasız) motorlar (Örnek: SimpleFOC ve AS5600 manyetik enkoderler) kullanılması taret ivmelenmesini kusursuzlaştırır.

---

## 5. Eğitici Özet (Yeni Geliştiriciler İçin "Onboarding")

Sevgili geliştirici, projeyi devraldığında odaklanman gereken hiyerarşi basittir:

1. **Bağlantı ve Derleme:** İşlemciye (MPS/CUDA) uygun ortamı kur. Bilgisayar ile USB seri portun doğru ayarlandığına emin ol (`config.py` üzerinden port ayarlarını kontrol et).
2. **Aşama 1 (Manuel) Testleri:** Arayüzden motorları elle sür. Step motorların kaçak yapmadığından emin ol.
3. **Aşama 2 (Takip):** Sistemin beyni buradadır. `tracking_strategy.py` içindeki X ve Y eksenlerindeki merkezleme hassasiyetleri ile oyna. Görüntü pürüzsüz akana kadar PID değerlerini (arayüzden) kalibre et.
4. **Güvenlik Çemberi:** Arduino kodundaki `main.ino` içerisinde `runSonarLogic` mesafe okuyucudur. Eğer bir İHA değil de elini kameraya yaklaştırdığında taretin çılgınca hareket etmesini istemiyorsan, yazılımsal ölü noktaları (Deadzone) koru.

Unutma: Sistem "Sonsuz Döngüde Kamera Modeli (Model In the Loop)" temalidir. AI gördüğü ile motoru çevirmeli, motor döndükçe kamera da dönerek AI'ın yeni merkezine oturmalıdır. Bu döngünün gecikmesiz akması tek başarı kriterindir. Kolay gelsin!
