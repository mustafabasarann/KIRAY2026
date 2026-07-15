# ADR-001: Nesne Takibi için BoT-SORT Yerine ByteTrack Kullanımı

**Tarih:** 2026-07-15  
**Durum:** Kabul Edildi (Accepted)  
**Bağlam:** YOLO algoritması ile tespit edilen uçan hedeflerin, kareler arası ID'lerinin korunması (Tracking) ihtiyacı.

## Karar

KIRAY2026 Hava Savunma Sisteminde nesne takibi (Tracking) algoritması olarak daha karmaşık olan **BoT-SORT** yerine **ByteTrack** (`bytetrack_generated.yaml`) kullanılmasına karar verilmiştir.

## Nedenler (Bağlam ve Karşılaştırma)

1. **Performans ve FPS (Hız):** 
   - Sistemin saniyede 80 kare (80 FPS) işletme gibi agresif bir hedefi vardır.
   - BoT-SORT, kamera hareketlerini algılamak için GMC (Global Motion Compensation - `sparseOptFlow`) yöntemini hesaplar. Pan-tilt sistemi sürekli hareket halinde olduğu için bu işlemler CPU'ya ciddi yük bindirmekte ve toplam FPS'i düşürmektedir.
   - ByteTrack ise ağırlıklı olarak IoU (Intersection over Union) ve basit Kalman Filtresi kullandığından, sistem kaynaklarını daha az tüketip hız hedefini karşılamaktadır.
2. **Low-Score Association (Düşük Skorlu İlişkilendirme):**
   - ByteTrack'in en büyük yeniliği; YOLO'dan gelen düşük güvenli (`conf=0.05` gibi) tespitleri doğrudan çöpe atmayıp, bir önceki karedeki güçlü tespitlerle eşleştirme yeteneğidir. 
   - Hedef oklüzyona (bir engelin arkasına) girmeye başladığında güven skoru düşse bile, ByteTrack hedefin izini (Track ID) koruyarak coasting (tahmini kayma) süresini başarılı şekilde aşmamızı sağlamaktadır.

## Sonuçlar

- **Olumlu:** Sistemin hedef tespit-takip döngüsü hafiflemiş, 12 ms civarına inerek (80 FPS) donanımsal ateşleme tepki süresini iyileştirmiştir.
- **Olumlu:** Oklüzyon algoritmamız (`Config.get_track_buffer()`) düşük skorlu eşleştirmeler sayesinde çok daha tutarlı çalışır hale gelmiştir.
- **Olumsuz/Kabul Edilen Risk:** Yüksek hızlı kamera (Pan) çevirmelerinde nesne ID'si değişimi BoT-SORT'a kıyasla bir miktar artabilir, ancak bu risk arayüzden gönderilen yumuşatılmış ivme parametreleriyle (`accelLimit`, `smoothing`) minimuma indirilmiştir.
