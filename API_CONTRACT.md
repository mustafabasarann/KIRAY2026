# API Sözleşmesi ve Sistem Mimarisi

Bu belge, Hava Savunma Sistemi projesi için arayüzleri ve protokolleri tanımlar. Frontend, Backend, Vision ve Gömülü Yazılım ekiplerinin paralel çalışabilmesi için bir anlaşma niteliğindedir.

## 1. Sistem Mimarisine Genel Bakış
Sistem, genellikle Python (yüksek seviyeli mantık için) ve C++ (Teensy için) ile uygulanan modüler bir mimariyi takip eder.

- **Frontend (Arayüz)**: PySide6/Qt tabanlı uygulama. Kullanıcı girişi ve görselleştirmeden sorumludur.
- **Backend (Çekirdek)**: Merkezi kontrolcü. Durumu yönetir, Vision ve Donanımı koordine eder, balistik/takip hesaplamalarını yapar.
- **Vision (Görüntü İşleme)**: YOLOv8 + ByteTrack çalıştırır. Nesne tespiti ve takip verilerini sağlar.
- **Embedded (Gömülü)**: Teensy 4.1. Gerçek zamanlı motor kontrolü ve sensör okumasını yönetir.

---

## 2. Paylaşılan Veri Modelleri (Python/JSON)
Bu veri yapıları, Python modülleri arasındaki ortak dildir.

### 2.1 Enumlar (Numaralandırmalar)
```python
class SystemMode(Enum):
    IDLE = "IDLE"           # Motor hareketi yok, sadece video
    MANUAL = "MANUAL"       # Kullanıcı motorları GUI/Joystick ile kontrol eder
    TRACKING = "TRACKING"   # Kilitlenen hedefi otomatik takip
    SCANNING = "SCANNING"   # Alanı otomatik tarama (opsiyonel)

class TargetType(Enum):
    DRONE = "DRONE"
    F16 = "F16"
    HELICOPTER = "HELICOPTER"
    ROCKET = "ROCKET"
    PLANE = "PLANE"
    ALLY = "ALLY"
```

### 2.2 Veri Sınıfları (Data Classes)
**Tespit Verisi (Vision -> Backend)**
```python
@dataclass
class Detection:
    id: int                 # ByteTrack'ten gelen Takip ID'si
    class_name: TargetType  # Tespit edilen sınıf
    confidence: float       # 0.0 ile 1.0 arası
    bbox: Tuple[int, int, int, int] # (x1, y1, x2, y2)
    center: Tuple[int, int] # (merkez_x, merkez_y)
    timestamp: float        # Yakalanma zamanı
```

**Sistem Durumu (Backend -> Frontend)**
```python
@dataclass
class SystemState:
    mode: SystemMode
    current_azimuth: float  # Mevcut motor açısı (Yaw)
    current_elevation: float # Mevcut motor açısı (Pitch)
    distance_measure: float # TF02 Pro'dan gelen mesafe (metre)
    locked_target_id: Optional[int]
    is_armed: bool
    fps: float
```

---

## 3. Modül Arayüzleri

### 3.1 Vision Modül Arayüzü
*Sorumluluk: Kareyi yakala, çıkarımı (inference) çalıştır, sonuçları döndür.*

```python
class IVisionProvider(ABC):
    @abstractmethod
    def start_stream(self, source: int = 0) -> None:
        """Kamera akışını başlatır."""
        pass

    @abstractmethod
    def get_latest_frame(self) -> np.ndarray:
        """GUI gösterimi için ham görüntü karesini döndürür."""
        pass

    @abstractmethod
    def get_detections(self) -> List[Detection]:
        """Şu anda takip edilen nesnelerin listesini döndürür."""
        pass
```

### 3.2 Backend Kontrolcü Arayüzü
*Sorumluluk: Ana döngü, mantık, Frontend ve Gömülü sistem arasında köprü kurma.*

```python
class IController(ABC):
    @abstractmethod
    def set_mode(self, mode: SystemMode) -> None:
        """Sistem çalışma modunu değiştirir."""
        pass

    @abstractmethod
    def set_manual_velocity(self, az_speed: float, el_speed: float) -> None:
        """Manuel Mod için doğrudan motor kontrolü."""
        pass

    @abstractmethod
    def select_target(self, target_id: int) -> None:
        """Kilitlenmek için manuel olarak bir hedef seçer."""
        pass

    @abstractmethod
    def get_state(self) -> SystemState:
        """UI güncellemesi için mevcut sistem durumunu sorgular."""
        pass
```

---

## 4. Gömülü İletişim Protokolü (Seri Haberleşme)
*Backend (Python) ve Gömülü (Teensy) arasındaki arayüz.*

**Ayarlar:**
- Baud Rate: 115200 (veya daha yüksek, örn: kontrol döngüleri için 500000 önerilir)
- Data Bits: 8, Parity: None, Stop Bits: 1

### 4.1 Paket Yapısı
Basit metin tabanlı veya ikili protokol. (Hata ayıklama için Metin, hız için İkili önerilir).
*Önerilen Format: `<KOMUT>:<DEGER1>,<DEGER2>...;\n`*

### 4.2 Alttan Yukarı Komutlar (PC -> Teensy)

| Komut | Sözdizimi | Açıklama |
| :--- | :--- | :--- |
| **Açıları Ayarla** | `ANG:<azimuth>,<elevation>;` | Belirli açılara git (derece). |
| **Hızı Ayarla** | `SPD:<az_speed>,<el_speed>;` | Motor hızlarını ayarla (adım/sn veya der/sn). |
| **Ateşle** | `FIRE:1;` | Ateşleme mekanizmasını tetikle (varsa). |
| **Ping** | `PING:0;` | Bağlantı kontrolü. |

**Örnekler:**
- `ANG:45.5,12.0;` (Azimuth 45.5, Elevation 12.0 konumuna git)

### 4.3 Telemetri Verisi (Teensy -> PC)
Teensy bu veriyi sabit bir hızda (örn: 10Hz veya 50Hz) göndermelidir.

| Veri | Sözdizimi | Açıklama |
| :--- | :--- | :--- |
| **Durum** | `STS:<az>,<el>,<dist>;` | Mevcut açılar ve sensör mesafesi. |
| **Onay (Ack)** | `ACK:<cmd_id>;` | Komut alındı onayı. |
| **Log** | `LOG:<message>;` | Hata ayıklama mesajları. |

**Örnekler:**
- `STS:45.0,12.1,150.4;` (Az: 45.0, El: 12.1, Mes: 150.4m)

---

## 5. Geliştirme Yol Haritası (Paralel)

1.  **Vision Ekibi**:
    - Statik görüntüler/rastgele tespitler döndüren `MockVisionProvider`'ı uygula.
    - Gerçek `YoloVisionProvider`'ı uygula.
2.  **Frontend Ekibi**:
    - `MockController` (simüle edilmiş durum) kullanarak arayüzü oluştur.
    - Video bileşenini `IVisionProvider`'a bağla.
3.  **Backend Ekibi**:
    - `Controller` mantığını uygula.
    - Teensy ile konuşmak için `SerialHandler`'ı uygula.
    - Donanım olmadan test etmek için `MockSerial` kullan.
