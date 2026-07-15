# Veri Akışı ve Güvenlik Mekanizmaları

Bu doküman, KIRAY2026 sisteminin karar alırken arka planda işlettiği güvenlik filtrelerini ve veri akışını gösterir.

## 1. Ateşleme Karar Akışı (Sequence Diagram)

Otonom ateş kararının verilmesi, birçok güvenlik bariyerinin aşılmasına bağlıdır. Sistem, atış israfını ve yanlış angajmanı önlemek üzere donatılmıştır.

```mermaid
sequenceDiagram
    participant Cam as Kamera
    participant YOLO as VisionWorker
    participant Ctr as Controller
    participant Ard as Arduino (Firmware)

    Cam->>YOLO: Yeni Kare (Frame)
    YOLO->>YOLO: YOLO Tespiti & ByteTrack
    
    alt Güven Skoru Düşük (< FIRE_CONF_THRESHOLD)
        YOLO--x Ctr: Sadece Takip (Ateş İptal)
    else Güven Skoru Yüksek
        YOLO->>Ctr: Detection (BBox, TargetType)
    end

    alt Oklüzyon (Grace Period)
        Ctr--xCtr: Engel Arkası (Ateş İptal)
    else Hedef Görünürde
        Ctr->>Ctr: Hedef Merkezde mi? (PID Sapması)
    end
    
    alt Hedef Aşama 3 IFF Taramasında (Dost - Mavi)
        Ctr--xCtr: IFF İptali (Dost Hedef)
    else Hedef Düşman (Sarı, Kırmızı, Yeşil)
        Ctr->>Ctr: Cooldown Süresi Doldu mu? (FIRE_COOLDOWN_S)
    end

    alt Taret Atışa Yasak Bölgede (Fire Restricted Zone)
        Ctr--xCtr: Mekanik Güvenlik İptali (Engelleme)
    else Taret İzin Verilen Açı Aralığında
        Ctr->>Ard: FIRE:1; (Röleyi Çek)
    end
```

## 2. Renk-IFF (Identification Friend or Foe) Veri Akışı

Aşama 3 (Seçmeli Otonom) tarama stratejisinde, sistem tespit ettiği hedefin doğrudan dost veya düşman olup olmadığına rengi üzerinden karar verir.

1. Bounding Box İçine Bakılır: Hedefin olduğu kutu (BBox) içerisindeki pikseller HSV uzayına çevrilir.
2. Düşman Renk Maskesi (`ENEMY_HSV_RANGES`): Kırmızı, Sarımsı ve Yeşilimsi (Helikopter) aralıklarındaki pikseller sayılır.
3. Yoğunluk ve Eşik Değeri: Eğer kutu içerisindeki "Düşman Rengi" piksel oranı `IFF_ENEMY_RATIO_THRESH` sınırını geçerse hedef DÜŞMAN kabul edilir ve takip başlatılır.
4. Mavi Tespit: Dost hedefler (ALLY_PLANE) genellikle yüksek doygunlukta Mavi olduğu için bu maskeden geçemez, sistem onlara kilitlenmeyi reddeder ve taramaya devam eder.

## 3. Yasak Bölgeler (Restricted Zones)

- **Harekete Yasak Bölge (Movement Restriction):** Taretin kablolarını koparmaması veya mekanik olarak sıkışmaması için belirlenmiş limitlerdir (Örn: `minPan: -90, maxPan: +90`). Kullanıcı manuel olarak zorlasa bile, Backend yazılımı bu açıları geçtiğinde `SPD:0,0;` yollayarak komutları engeller.
- **Atışa Yasak Bölge (Fire Restriction):** Taret hareket edebilir, ancak kendi parçalarına veya hakemlerin bulunduğu masalara ateş etmemesi için daha dar bir açıda (Örn: `minTilt: -5, maxTilt: +30`) ateş komutu serbesttir. Dışarı çıkıldığında `FIRE` sinyali bloklanır.
