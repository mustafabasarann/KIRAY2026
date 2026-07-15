# Bileşen Mimarisi (C4 Model - Seviye 3)

Bu doküman, KIRAY2026 **Backend Konteynerinin** (Python tarafı) iç mimarisini ve parçaların birbiriyle nasıl haberleştiğini gösterir.

## Diyagram

```mermaid
graph TD
    %% QWebEngineView Frontend (Köprü Girişi)
    Frontend["🖥️ QWebChannel (Frontend Bridge)"]

    %% Backend Bileşenleri Sınırı
    subgraph Backend_Components ["⚙️ Backend Konteyneri (src/)"]
        
        Config["Konfigürasyon (config.py)<br/>[Modül]<br/>.env ve Sabit Ayarlar"]
        
        subgraph Vision_Layer ["Görüntü İşleme Katmanı"]
            CamProv["CameraVisionProvider<br/>[Sınıf]<br/>YOLO Tespit + ByteTrack"]
            Worker["VisionWorker<br/>[QThread]<br/>Kare Döngüsü ve Emit"]
            MJPEG["MjpegServer<br/>[Sınıf]<br/>Video Frame Yayıncısı"]
        end

        subgraph Decision_Layer ["Karar Katmanı"]
            Ctrl["Controller<br/>[Sınıf]<br/>Ana Koordinatör & Serial I/O"]
            
            subgraph Strategies ["Stratejiler"]
                StratTrack["TrackingStrategy<br/>(Aşama 2: Tam Otonom)"]
                StratScan["ScanningStrategy<br/>(Aşama 3: Seçmeli Otonom)"]
            end
        end
    end

    %% Firmware (Dışarıya çıkış)
    Firmware["⚡ Arduino (PySerial)"]

    %% İlişkiler: Config her yeri etkiler
    Config -.-> CamProv
    Config -.-> Ctrl

    %% İlişkiler: Frontend -> Backend
    Frontend -- "Aşama Değiştir, Manuel Hız Gir" --> Ctrl

    %% İlişkiler: Vision -> Decision
    CamProv -- "Görüntü Karesi Çeker" --> Worker
    Worker -- "Görüntü ve Çizilmiş Hedef Kutuları (Detections)" --> Ctrl
    Worker -- "Çizilmiş Kare (JPEG)" --> MJPEG

    %% İlişkiler: Karar Katmanı
    Ctrl -- "Güncel Taret Açıları + Detections" --> StratTrack
    StratTrack -- "Hesaplanmış Motor Hızları" --> Ctrl
    
    Ctrl -- "Güncel Açılar + Detections + Mesafe (STS)" --> StratScan
    StratScan -- "Motor Hızları & Ateş Kararı" --> Ctrl

    %% İlişkiler: Backend -> Firmware
    Ctrl -- "Seri Port (TX): SPD:..; FIRE:..;" --> Firmware
    Firmware -- "Seri Port (RX): STS:..;" --> Ctrl

    %% Stiller
    classDef comp fill:#1168bd,stroke:#0b4884,color:#ffffff,stroke-width:2px;
    classDef data fill:#85bbf0,stroke:#5b82a3,color:#000000,stroke-width:1px;
    classDef ext fill:#999999,stroke:#666666,color:#ffffff,stroke-width:2px;
    
    class CamProv,Worker,Ctrl,StratTrack,StratScan,MJPEG comp;
    class Config data;
    class Frontend,Firmware ext;
```

## Bileşen Detayları

| Bileşen | Dizini | Sorumluluğu |
|---|---|---|
| **Controller** | `src/backend/controller.py` | Sistemin ana beynidir. VisionWorker'dan tespit edilen nesne koordinatlarını alır, o an aktif olan "Aşama" stratejisini çağırır, gelen motor hızı kararını (`SPD`) seri port üzerinden Arduino'ya yazar. |
| **VisionWorker** | `src/vision/vision_worker.py` | UI arayüzünü (GUI) kitlememek için `QThread` üzerinde sonsuz döngüde çalışır. Kameradan kare alır, üzerine YOLO/ByteTrack sonuçlarını çizer. |
| **CameraVisionProvider** | `src/vision/camera_vision.py` | `VisionWorker` tarafından çağrılır. `ultralytics` kütüphanesi ve donanım enjeksiyonu (CUDA/MPS) ile asıl AI çıkarımı burada yapılır. |
| **MjpegServer** | `src/vision/mjpeg_server.py` | Arka planda `HTTPServer` (Port: 8767) çalıştırır. `VisionWorker`'ın ürettiği çizilmiş (BBox) kareleri UI'nin `<img>` etiketine aktarır. |
| **TrackingStrategy** | `src/backend/strategies/tracking_strategy.py` | Aşama 2'nin kodlandığı sınıftır. Kilitlenilen hedefi tam merkezde tutmak için PID (veya P) hata-sapma kontrolünü hesaplar. Hedef kaybolursa Oklüzyon süresi boyunca motorları eski hızda (coast) sürer. |
| **ScanningStrategy** | `src/backend/strategies/scanning_strategy.py` | Aşama 3'ün kodlandığı sınıftır. Tespiti yapılsa dahi hedefin sınıfına (`TargetType`), Renk IFF sonucuna ve sensör menziline göre kilitlenme reddi yapabilir. Taretin serbest tarama hareketleri bu sınıftadır. |
