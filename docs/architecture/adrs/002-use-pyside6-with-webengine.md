# ADR-002: GUI Teknolojisi Olarak PySide6 ve QWebEngineView Kullanımı

**Tarih:** 2026-07-15  
**Durum:** Kabul Edildi (Accepted)  
**Bağlam:** Hızlı çalışan Python backendine, modern ve göze hitap eden bir masaüstü kontrol arayüzü yazılması ihtiyacı.

## Karar

Geleneksel Qt (PyQt/PySide6) widget'ları veya Tkinter kullanmak yerine, grafiksel arayüz (UI) **HTML5, JavaScript ve CSS** ile geliştirilmiş ve bu arayüz **PySide6** kütüphanesindeki `QWebEngineView` aracılığıyla masaüstü uygulaması içine gömülmüştür (Hybrid Architecture).

## Nedenler (Bağlam ve Karşılaştırma)

1. **Arayüz Estetiği (Modern UI):**
   - Geleneksel Python masaüstü kütüphaneleriyle Cyberpunk, askeri HUD stili, cam efektleri (Glassmorphism) ve animasyonlu butonlar yapmak inanılmaz derecede zordur.
   - Web teknolojileri (CSS) bu tasarımlara doğal (native) destek verir ve mükemmel bir estetik (Aesthetics) sağlar.
2. **Donanım ve Video Performansı:**
   - Videoyu Base64'e çevirip QWebChannel ile göndermek darboğaz yaratacağı için; backend içerisine entegre bir HTTP `MJPEG Server` (Port 8767) kurulmuş ve WebEngine bu sunucuya HTML `<img>` etiketiyle doğrudan soket açmıştır. Böylece Python Backend ile GUI süreçleri ayrılmış, UI donma (Freeze) sorunu çözülmüştür.
3. **QWebChannel Köprüsü:**
   - Web arayüzünde (JavaScript) basılan joystick kontrolleri veya "ARM" butonları `QWebChannel` üzerinden doğrudan Python `controller.py` fonksiyonlarını asenkron ve beklemesiz bir şekilde tetikleyebilmektedir.

## Sonuçlar

- **Olumlu:** Uygulama tek tıklamayla (.bat / make) bir masaüstü uygulaması (Executable hissiyatı) gibi açılırken, arka planda devasa bir web motorunun görsel esnekliğinden faydalanılmıştır.
- **Olumsuz/Kabul Edilen Risk:** QWebEngine (Chromium altyapısı) projenin bellekte kapladığı boyutu (RAM) ve kurulum boyutunu artırmıştır. Sistemde en az 4-8 GB RAM bulunması varsayılmıştır (ki yapay zeka çıkarımı yapan bir makine için zaten standarttır).
