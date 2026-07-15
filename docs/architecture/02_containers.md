# Konteyner Mimarisi (C4 Model - Seviye 2)

Bu doküman, KIRAY2026 sisteminin ana yapı taşlarını (Konteyner/Container) ve bu bileşenler arasındaki teknolojik entegrasyonları göstermektedir.

## Diyagram

```mermaid
graph TD
    %% Operatör
    Operatör(("👤 Operatör"))

    %% Sınırlar
    subgraph KIRAY2026 ["KIRAY2026 Hava Savunma Sistemi"]
        
        %% Frontend Konteyneri
        subgraph Frontend_App ["🖥️ Frontend Arayüzü"]
            UI["Web UI (HTML/JS/CSS)<br/>[Vanilla JS, Tailwind/Vanilla CSS]<br/>Kullanıcı HUD ekranı, butonlar, video önizleme"]
            Bridge["QWebEngineView (PySide6)<br/>[C++/Python]<br/>JS kodlarını Masaüstü pencerede koşturur"]
        end

        %% Backend Konteyneri
        subgraph Backend_App ["⚙️ Backend Servisi (Python)"]
            Core["Controller & VisionWorker<br/>[Python 3.10+, PyTorch]<br/>YOLO tespiti, ByteTrack, PID Hesaplamaları"]
            StreamServer["MJPEG Server<br/>[HTTP/Socket]<br/>Görüntüyü arayüze yayınlar"]
        end

        %% Firmware Konteyneri
        subgraph Firmware ["⚡ Gömülü Sistem (Arduino)"]
            MCU["Arduino Controller<br/>[C++]<br/>Motor hız kontrolü, Mesafe Sensörü okumaları"]
        end
    end

    %% Dış Sistemler
    Kamera["📷 Kamera Donanımı"]

    %% İletişim Hatları (Arayüz - Kullanıcı)
    Operatör -- "Tıklar, İzler, Kontrol Eder" --> UI
    
    %% İletişim Hatları (Frontend - Backend)
    UI -- "QWebChannel<br/>(Aşama değiştir, Joystick Komutları)" --> Bridge
    Bridge -- "Fonksiyon Çağrıları" --> Core
    StreamServer -- "HTTP MJPEG Akışı<br/>(127.0.0.1:8767)" --> UI
    
    %% İletişim Hatları (Backend - Firmware)
    Core -- "PySerial (115200 Baud)<br/>(SPD:x,y; / FIRE:1;)" --> MCU
    MCU -- "PySerial (10 Hz)<br/>(STS:az,el,dist;)" --> Core

    %% İletişim Hatları (Dış Sistem - Backend)
    Kamera -- "Video Kareleri" --> Core
    
    %% Stil Sınıfları
    classDef container fill:#1168bd,stroke:#0b4884,color:#ffffff,stroke-width:2px;
    classDef web fill:#088f45,stroke:#055f2e,color:#ffffff,stroke-width:2px;
    classDef hardware fill:#e8702a,stroke:#a64d19,color:#ffffff,stroke-width:2px;
    classDef person fill:#08427b,stroke:#052e56,color:#ffffff,stroke-width:2px;
    classDef external fill:#999999,stroke:#666666,color:#ffffff,stroke-width:2px;
    
    class UI,Bridge web;
    class Core,StreamServer container;
    class MCU hardware;
    class Operatör person;
    class Kamera external;
```

## Konteyner Detayları

### 1. Frontend Arayüzü (Web UI & PySide6)
- **Teknoloji:** HTML5, Vanilla JavaScript, CSS, PySide6 (Qt tabanlı Masaüstü Çerçevesi).
- **Görev:** Kullanıcının hedef kamerasını (HUD) canlı izlemesini sağlamak. Radar grafiklerini (mesafe) çizmek, butonlar (ARM, DISARM, IDLE) ile komut alıp `QWebChannel` üzerinden Python arka planına (Backend) asenkron olarak iletmek.

### 2. Backend Servisi (Python Core)
- **Teknoloji:** Python 3.10+, PyTorch (CUDA/MPS destekli), Ultralytics (YOLO), ByteTrack.
- **Görev:** Kameradan veya simülasyondan ham görüntüyü almak, saniyede 80+ kez yapay zeka çıkarımı (inference) yapmak. Görüntüdeki sapma hatalarını hesaplayıp PID algoritmasıyla motor hızlarına karar vermek. İlgili komutları seri port üzerinden donanıma ulaştırmak. Eş zamanlı olarak sonuçları MJPEG formatında `127.0.0.1:8767` adresinden yayınlamak.

### 3. Gömülü Sistem (Arduino Firmware)
- **Teknoloji:** C/C++, AccelStepper kütüphanesi.
- **Görev:** Bilgisayardan gelen metin tabanlı (`SPD:x,y;`) komutları anlık okuyarak (saniyede 4000 adıma kadar) pan-tilt taretini çevirmek. Titremesiz motor sürüşü (`non-blocking`) sağlamak ve HC-SR04/TF02 sensörlerinden okunan fiziksel mesafe bilgisini 10 Hz hızla bilgisayara raporlamak.
