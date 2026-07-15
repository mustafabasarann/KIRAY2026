# Sistem Bağlamı (C4 Model - Seviye 1)

Bu doküman, KIRAY2026 Hava Savunma Sistemi'nin dış dünyayla ve diğer sistemlerle olan yüksek seviyeli etkileşimlerini (System Context) gösterir.

## Diyagram

```mermaid
graph TD
    %% Aktörler (Kullanıcılar)
    Kullanici(("👤 Operatör"))

    %% Dış Sistemler
    Kamera["📷 Kamera Donanımı<br/>(Fiziksel Video Sağlayıcı)"]
    Gazebo["🎮 Gazebo Simülatörü<br/>(--sim Modu Veri Sağlayıcı)"]
    Hedef["🛩️ Uçan Hedefler<br/>(İHA, Helikopter, Balon)"]

    %% Ana Sistem
    subgraph KIRAY_SYSTEM ["KIRAY2026 Hava Savunma Sistemi"]
        KIRAY(("🛡️ KIRAY2026 Merkez<br/>(Siber-Fiziksel Sistem)"))
    end

    %% İlişkiler
    Kullanici -- "Arayüzden ayarları değiştirir,<br/>Hedef Seçer, Ateş Eder" --> KIRAY
    KIRAY -- "Video Akışı (HUD),<br/>Telemetri Verisi Gösterir" --> Kullanici
    
    Kamera -- "Gerçek Dünya Video Kareleri<br/>(80 FPS)" --> KIRAY
    Gazebo -- "Sanal Dünya Video Kareleri<br/>(MJPEG Stream)" --> KIRAY
    
    KIRAY -- "Lazer/Mermi ile müdahale<br/>(Donanımsal Ateşleme)" --> Hedef
    Hedef -- "Fiziksel Görüntü (Kamera Üzerinden)" --> Kamera

    classDef system fill:#1168bd,stroke:#0b4884,color:#ffffff,stroke-width:2px;
    classDef external fill:#999999,stroke:#666666,color:#ffffff,stroke-width:2px;
    classDef actor fill:#08427b,stroke:#052e56,color:#ffffff,stroke-width:2px;
    
    class KIRAY system;
    class Kamera,Gazebo,Hedef external;
    class Kullanici actor;
```

## Aktörler ve Dış Sistemler

| Adı | Tipi | Açıklama |
|---|---|---|
| **Operatör** | Kullanıcı | Sistemi arayüz üzerinden izler, hedef sınıflarının angajman kurallarını (IDLE, Aşama 1/2/3) değiştirir ve otonom sistem gerektiğinde manuel ateşleme/hedef seçimi yapar. |
| **Kamera Donanımı** | Dış Sistem | Gerçek dünyada taretin üzerine takılı (örneğin AR0234) veya bilgisayara bağlı global-shutter sensördür. |
| **Gazebo Simülatörü** | Dış Sistem | Eğer sistem `--sim` parametresiyle başlatılırsa, kamera yerine WSL/Ubuntu içindeki Gazebo simülasyon dünyasından HTTP MJPEG akışını girdi olarak kabul eder. |
| **Uçan Hedefler** | Dış Varlık | Yarışma veya gerçek dünya şartlarındaki hedeflerdir. Sistem bu hedefleri yapay zeka ile bulur ve lazer/namlu ile angaje olur. |

## Sistem Sınırları ve Sorumluluklar

KIRAY2026 sisteminin sorumluluğu; aldığı ham görüntüleri `YOLO` ile işleyerek dost-düşman ayrımı (Renk-IFF) yapmak, hedef mesafesine (sonar) göre angajman kuralı işletmek ve step motorları (donanım) kullanarak kilitlendiği hedefi sürekli görüntünün merkezinde tutmaktır (Tracking).
