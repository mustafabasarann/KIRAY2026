# -*- coding: utf-8 -*-
"""KIRAY2026 - KTR Yazilim Tasarim Bolumu PDF Uretici"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                 Table, TableStyle, HRFlowable, PageBreak, KeepTogether)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable
import os

# Renkler
NAVY     = HexColor("#0D1B2A")
STEEL    = HexColor("#1B3A6B")
ACCENT   = HexColor("#00A8E8")
GREEN    = HexColor("#2DC653")
RED      = HexColor("#E63946")
AMBER    = HexColor("#F4A261")
LGRAY    = HexColor("#E8EDF2")
MGRAY    = HexColor("#8899AA")
WHITE    = HexColor("#FFFFFF")

PAGE_W, PAGE_H = A4
MARGIN = 2.0 * cm

def reg_fonts():
    wf = r"C:\Windows\Fonts"
    for name, reg, bold in [("Seg","segoeui.ttf","segoeuib.ttf"),
                              ("DJ","DejaVuSans.ttf","DejaVuSans-Bold.ttf")]:
        rp = os.path.join(wf, reg); bp = os.path.join(wf, bold)
        if os.path.exists(rp):
            try:
                pdfmetrics.registerFont(TTFont(name, rp))
                pdfmetrics.registerFont(TTFont(name+"-B", bp if os.path.exists(bp) else rp))
                return name
            except: pass
    return "Helvetica"

FONT = reg_fonts(); FB = FONT + "-B"

def ps(name, **kw):
    d = dict(fontName=FONT, fontSize=10, leading=14, spaceAfter=4)
    d.update(kw); return ParagraphStyle(name, **d)

ST = {
    "h1":  ps("h1",  fontName=FB, fontSize=16, leading=20, textColor=WHITE, spaceAfter=8),
    "h2":  ps("h2",  fontName=FB, fontSize=12, leading=16, textColor=ACCENT, spaceAfter=6, spaceBefore=10),
    "h3":  ps("h3",  fontName=FB, fontSize=10, leading=14, textColor=STEEL,  spaceAfter=4, spaceBefore=6),
    "body":ps("body",fontName=FONT,fontSize=9.5,leading=14,textColor=HexColor("#1A2332"),alignment=TA_JUSTIFY,spaceAfter=5),
    "bull":ps("bull",fontName=FONT,fontSize=9.5,leading=14,textColor=HexColor("#1A2332"),leftIndent=12,spaceAfter=3),
    "cod": ps("cod", fontName="Courier",fontSize=8.5,leading=12,backColor=LGRAY,leftIndent=10,rightIndent=10,spaceAfter=5),
    "th":  ps("th",  fontName=FB, fontSize=9,leading=12,textColor=WHITE,alignment=TA_CENTER),
    "td":  ps("td",  fontName=FONT,fontSize=9,leading=12,textColor=HexColor("#1A2332"),alignment=TA_LEFT),
    "tdc": ps("tdc", fontName=FONT,fontSize=9,leading=12,textColor=HexColor("#1A2332"),alignment=TA_CENTER),
    "tok": ps("tok", fontName=FB,  fontSize=9,leading=12,textColor=GREEN,alignment=TA_CENTER),
    "twn": ps("twn", fontName=FB,  fontSize=9,leading=12,textColor=AMBER,alignment=TA_CENTER),
    "ter": ps("ter", fontName=FB,  fontSize=9,leading=12,textColor=RED,  alignment=TA_CENTER),
    "cap": ps("cap", fontName=FONT,fontSize=7.5,leading=11,textColor=MGRAY,alignment=TA_CENTER,spaceAfter=6),
    "meta":ps("meta",fontName=FONT,fontSize=9,leading=13,textColor=MGRAY,alignment=TA_CENTER,spaceAfter=2),
}

class AccLine(Flowable):
    def __init__(self, w, c=ACCENT, t=1.5):
        super().__init__(); self.width=w; self.color=c; self.thickness=t; self.height=t+4
    def draw(self):
        self.canv.setStrokeColor(self.color); self.canv.setLineWidth(self.thickness)
        self.canv.line(0, self.thickness/2, self.width, self.thickness/2)

def tbl(headers, rows, widths=None):
    data = [[Paragraph(h, ST["th"]) for h in headers]]
    for row in rows:
        cells = []
        for cell in row:
            if isinstance(cell, tuple):
                txt, sname = cell
                cells.append(Paragraph(str(txt), ST[sname]))
            else:
                cells.append(Paragraph(str(cell), ST["td"]))
        data.append(cells)
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),STEEL),("TEXTCOLOR",(0,0),(-1,0),WHITE),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[WHITE,LGRAY]),
        ("GRID",(0,0),(-1,-1),0.4,HexColor("#C8D6E5")),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
    ]))
    return t

def sec(text):
    return [Spacer(1,0.3*cm), Paragraph(text, ST["h2"]), AccLine(16.5*cm,ACCENT,1.5), Spacer(1,0.2*cm)]

def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(NAVY); canvas.rect(0,PAGE_H-1.1*cm,PAGE_W,1.1*cm,fill=1,stroke=0)
    canvas.setFont(FB,7.5); canvas.setFillColor(ACCENT)
    canvas.drawString(MARGIN, PAGE_H-0.72*cm, "KIRAY2026 — KTR Yazılım Tasarım Bölümü")
    canvas.setFont(FONT,7.5); canvas.setFillColor(MGRAY)
    canvas.drawRightString(PAGE_W-MARGIN, PAGE_H-0.72*cm, "GİZLİ DEĞİL  |  TEKNOFEST 2026")
    canvas.setFillColor(NAVY); canvas.rect(0,0,PAGE_W,0.9*cm,fill=1,stroke=0)
    canvas.setFont(FONT,7.5); canvas.setFillColor(MGRAY)
    canvas.drawCentredString(PAGE_W/2,0.3*cm,f"Sayfa {doc.page}")
    canvas.restoreState()

def build(out_path):
    doc = SimpleDocTemplate(out_path, pagesize=A4,
        leftMargin=MARGIN,rightMargin=MARGIN,topMargin=2.4*cm,bottomMargin=1.6*cm,
        title="KIRAY2026 KTR Yazılım Tasarım Bölümü",
        author="KIRAY2026 Yazılım Ekibi")
    W = PAGE_W - 2*MARGIN
    s = []

    # --- KAPAK ---
    s.append(Spacer(1,3*cm))
    s.append(Paragraph("KIRAY2026", ps("ct",fontName=FB,fontSize=30,textColor=WHITE,alignment=TA_CENTER,spaceAfter=6)))
    s.append(Paragraph("Kritik Tasarım Raporu", ps("cs",fontName=FONT,fontSize=16,textColor=ACCENT,alignment=TA_CENTER,spaceAfter=4)))
    s.append(Paragraph("Yazılım Tasarım Bölümü", ps("cs2",fontName=FONT,fontSize=13,textColor=MGRAY,alignment=TA_CENTER,spaceAfter=12)))
    s.append(AccLine(W,ACCENT,2)); s.append(Spacer(1,0.4*cm))
    for k,v in [("TAKIM","KIRAY2026"),("YARIŞ","TEKNOFEST 2026 Çelikkubbe Hava Savunma Sistemleri"),
                ("KATEGORİ","Lise / Üniversite"),("TARİH","9 Mayıs 2026"),
                ("DOKÜMAN","KTR-YAZ-001 v1.0")]:
        s.append(Paragraph(f'<font color="#00A8E8"><b>{k}:</b></font>  <font color="#8899AA">{v}</font>', ST["meta"]))
    s.append(PageBreak())

    # --- 1. YAZILIM MİMARİSİ ---
    s += sec("1. YAZILIM MİMARİSİ")
    s.append(Paragraph(
        "KIRAY2026 yazılımı <b>Sense–Think–Act</b> döngüsü üzerine kurulmuş, "
        "katmanlı ve modüler bir mimariye sahiptir. Tüm zeka Python katmanında "
        "toplanmış; Arduino/Teensy 4.1 yalnızca motor sürme ve sensör okuma görevini üstlenmiştir.",
        ST["body"]))
    s.append(Spacer(1,0.3*cm))

    s.append(Paragraph("1.1 Katman Yapısı", ST["h3"]))
    layer_rows = [
        ("L1 — Görü Katmanı", "camera_vision.py, vision_worker.py",
         "Kamera akışı, YOLOv8 tespit, BoT-SORT takip, MJPEG yayın"),
        ("L2 — Karar Katmanı", "controller.py, tracking_strategy.py, scanning_strategy.py",
         "Mod yönetimi, angajman kuralları, PID kontrol, seri TX"),
        ("L3 — Arayüz Katmanı", "web_bridge.py, web_main_window.py, index.html, app.js",
         "PySide6 + QWebEngineView, QWebChannel köprüsü, MJPEG görüntü"),
        ("L4 — Gömülü Katman", "main.ino (Teensy 4.1)",
         "AccelStepper motor sürme, TF02 Pro LiDAR UART, FIRE/SPD komut alıcı"),
    ]
    s.append(tbl(["KATMAN","ANA DOSYALAR","GÖREV"],layer_rows,[4*cm,5*cm,7*cm]))
    s.append(Spacer(1,0.4*cm))

    s.append(Paragraph("1.2 Veri Akışı", ST["h3"]))
    s.append(Paragraph("Kamera → VisionWorker → YOLO+BoT-SORT → Controller → Seri Port → Teensy", ST["cod"]))
    s.append(Paragraph("Teensy → STS:az,el,dist; → Controller._parse_telemetry() → UI Telemetri", ST["cod"]))
    s.append(Paragraph("UI → QWebChannel → WebBridge → Controller → Teensy", ST["cod"]))

    # --- 2. KULLANILAN KÜTÜPHANELEr ---
    s.append(PageBreak())
    s += sec("2. KULLANILAN KÜTÜPHANELEr VE ARAÇLAR")
    lib_rows = [
        ("ultralytics","8.x","YOLOv8 nesne tespit ve BoT-SORT çok nesne takip"),
        ("OpenCV (cv2)","4.x","Kamera akışı, görüntü işleme, JPEG encode"),
        ("PySide6","6.x","GUI pencere, QWebEngineView, QWebChannel, QTimer"),
        ("pyserial","3.x","Teensy 4.1 ile UART (115200 baud) iletişim"),
        ("python-dotenv","1.x","Yarışma günü .env parametresi yönetimi"),
        ("AccelStepper","Arduino","Step motor hız/ivme kontrolü (Teensy 4.1)"),
        ("Benewake TF02 Pro","Firmware","9-byte UART LiDAR frame parser (main.ino)"),
    ]
    s.append(tbl(["KÜTÜPHANe","SÜRÜM","KULLANIM AMACI"],lib_rows,[4.5*cm,2.5*cm,9*cm]))

    # --- 3. ÇALIŞMA MODLARI ---
    s += sec("3. SİSTEM ÇALIŞMA MODLARI")
    s.append(Paragraph(
        "Sistem dört modda çalışmakta olup geçişler hem arayüzden hem de "
        "seri komutla tetiklenebilir.",ST["body"]))
    mode_rows = [
        ("IDLE","Başlangıç / Bekleme","Tüm motorlar durur, ateş engellenir","—"),
        ("ASAMA_1","Manuel Kontrol","Kullanıcı ok tuşu/joystick ile taret sürer",
         "SPD:az,el; → Teensy"),
        ("ASAMA_2","Tam Otonom","YOLOv8 tespiti + BoT-SORT takip + PID angajman",
         "5 m ≤ mesafe ≤ 15 m → FIRE:1;"),
        ("ASAMA_3","Seçici Otonom","Hedef tipi/mesafe kurallarına göre otomatik vurma",
         "ENGAGEMENT_RULES tablosu"),
    ]
    s.append(tbl(["MOD","AD","DAVRANIŞI","KOŞUL/KOMUT"],mode_rows,[2.5*cm,3*cm,6*cm,4.5*cm]))

    # --- 4. MESAJ ARAYÜZLERİ ---
    s.append(PageBreak())
    s += sec("4. MESAJ ARAYÜZLERİ (Yazılım–Gömülü Sistem)")
    s.append(Paragraph(
        "Python ↔ Teensy 4.1 arasındaki tüm iletişim 115200 baud, ASCII metin, "
        "'\\n' sonlandırmalıdır.", ST["body"]))
    iface_rows = [
        ("SPD:az,el;","PC → Teensy","Motor hız komutu. az/el: ±4000 steps/s"),
        ("FIRE:1;","PC → Teensy","Ateş et: FIRE_PIN 100ms HIGH pulse"),
        ("PID:kp1,ki1,kd1,kp2,ki2,kd2;","PC → Teensy","Azimut + Elevasyon PID katsayıları"),
        ("MTR:azMax,elMax,dz,sm,ac,br;","PC → Teensy","Motor limitleri ve davranış parametreleri"),
        ("PING:;","PC → Teensy","Bağlantı testi"),
        ("STS:az,el,dist;","Teensy → PC","Telemetri: açılar (step) + LiDAR mesafesi (m)"),
        ("ACK:FIRE;","Teensy → PC","Ateş onayı"),
        ("ACK:PONG;","Teensy → PC","PING yanıtı"),
    ]
    s.append(tbl(["MESAJ FORMATI","YÖN","AÇIKLAMA"],iface_rows,[5.5*cm,2.5*cm,8*cm]))

    # --- 5. HEDEF TESPİT VE TAKİP ---
    s += sec("5. HEDEF TESPİT VE TAKİP ALGORİTMASI")
    s.append(Paragraph("5.1 YOLOv8 Konfigürasyonu", ST["h3"]))
    yolo_rows = [
        ("Model","KIRAY2026 özel ağırlık (.pt)","7 sınıf: F16, Helikopter, Balistik, Drone, Drone-2, ALLY_PLANE, Balon"),
        ("imgsz","640px","Hız–doğruluk optimum noktası"),
        ("conf (tracker)","0.05","BoT-SORT low-score recovery için düşük eşik"),
        ("conf (output)","0.50","Controller'a iletilen temiz tespit eşiği"),
        ("device","auto","CUDA > MPS > CPU öncelik sırası"),
    ]
    s.append(tbl(["PARAMETRE","DEĞER","AÇIKLAMA"],yolo_rows,[3*cm,2.5*cm,10.5*cm]))
    s.append(Spacer(1,0.3*cm))

    s.append(Paragraph("5.2 BoT-SORT Tracker Parametreleri", ST["h3"]))
    s.append(Paragraph(
        "track_buffer değeri sabit değil; yarışma pistindeki fiziksel verilerden "
        "<b>otomatik hesaplanır</b>:",ST["body"]))
    s.append(Paragraph("T_hidden = OBSTACLE_WIDTH_M / TARGET_SPEED_MS  →  1.5 / 3.0 = 0.5 s", ST["cod"]))
    s.append(Paragraph("track_buffer = ceil(T_hidden × FPS × SAFETY)  →  ceil(0.5 × 80 × 1.5) = 60 frame", ST["cod"]))
    s.append(Paragraph(
        "Bu değer .env üzerinden yarışma günü saha ölçümüyle güncellenir; "
        "tracker yeniden başlatılmadan etkin olur.",ST["body"]))

    bt_rows = [
        ("tracker_type","botsort","Oklüzyon dirençli; Kalman + GMC"),
        ("track_high_thresh","0.20","Tracker'a gönderilen yüksek güven eşiği"),
        ("track_low_thresh","0.05","Low-score association için düşük eşik"),
        ("track_buffer","60 (dinamik)","80 FPS'de 750 ms oklüzyon toleransı"),
        ("match_thresh","0.75","IoU tabanlı eşleşme kalitesi"),
        ("gmc_method","sparseOptFlow","Kamera hareketi kompanzasyonu"),
        ("with_reid","false","ReID devre dışı (hesaplama tasarrufu)"),
    ]
    s.append(tbl(["PARAMETRE","DEĞER","AÇIKLAMA"],bt_rows,[4*cm,3*cm,9*cm]))

    # --- 6. ANGAJMAN KURALLARI ---
    s.append(PageBreak())
    s += sec("6. ANGAJMAN KURALLARI (Şartname Uyumu)")
    s.append(Paragraph(
        "Tüm ateşleme kararları <b>_should_fire(distance)</b> fonksiyonundan geçer. "
        "Hem ASAMA_2 hem ASAMA_3 stratejileri şartname mesafe pencerelerini uygular.",
        ST["body"]))

    eng_rows = [
        ("SAVAS_UCAGI (F16)", ("10.0 m","tdc"), ("15.0 m","tdc"), ("✔","tok")),
        ("HELIKOPTER",        ("5.0 m","tdc"),  ("15.0 m","tdc"), ("✔","tok")),
        ("BALISTIK",          ("5.0 m","tdc"),  ("15.0 m","tdc"), ("✔","tok")),
        ("DRONE / İHA",       ("0.0 m","tdc"),  ("15.0 m","tdc"), ("✔","tok")),
        ("BALON",             ("0.0 m","tdc"),  ("15.0 m","tdc"), ("✔","tok")),
        ("ALLY_PLANE (Dost)", ("—","tdc"),       ("—","tdc"),      ("✘ Yasak","ter")),
    ]
    data2 = [[Paragraph(h,ST["th"]) for h in ["HEDEF TİPİ","MIN MESAFE","MAX MESAFE","DURUM"]]]
    for row in eng_rows:
        r = [Paragraph(row[0],ST["td"])]
        for cell in row[1:]:
            r.append(Paragraph(cell[0], ST[cell[1]]))
        data2.append(r)
    t2 = Table(data2, colWidths=[5*cm,3*cm,3*cm,3*cm], repeatRows=1)
    t2.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),STEEL),("ROWBACKGROUNDS",(0,1),(-1,-1),[WHITE,LGRAY]),
        ("GRID",(0,0),(-1,-1),0.4,HexColor("#C8D6E5")),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
    ]))
    s.append(t2)
    s.append(Spacer(1,0.3*cm))
    s.append(Paragraph(
        "Ek koruma: <b>distance ≤ 0</b> durumunda (LiDAR bağlı değil / geçersiz ölçüm) "
        "ateşleme tamamen engellenir.", ST["body"]))

    # --- 7. GÜVENLİK MEKANİZMALARI ---
    s += sec("7. GÜVENLİK MEKANİZMALARI")
    sec7_rows = [
        ("Acil DURDUR (Yazılım)","toggleSystem() → systemRunning=false → tüm butonlar pasif, SPD:0,0; gönderilir","✔"),
        ("ARM/DISARM","controller._is_armed=False → FIRE komutu hiçbir modda iletilmez","✔"),
        ("Harekete Yasak Bölge","Pan/Tilt açı limitler backend'de kontrol edilir; sınıra gelindiğinde SPD:0,0;","✔"),
        ("Atışa Yasak Bölge","Mevcut açı yasak aralıktaysa FIRE:1; komutu engellenir","✔"),
        ("LiDAR Geçersiz Veri","dist ≤ 0 → ateş engeli (yeni eklendi, firmware fix ile birlikte)","✔"),
        ("IFF (Dost-Düşman)","ALLY_PLANE sınıfı tüm stratejilerde vurulabilir listesinin dışındadır","✔"),
        ("Fiziksel Acil Durdur","Teensy FIRE_PIN LOW, güç kontaklarına seri bağlı kill switch","✔"),
    ]
    s.append(tbl(["MEKANİZMA","AÇIKLAMA","DURUM"],
        [(r[0],r[1],(r[2],"tok")) for r in sec7_rows],
        [4.5*cm,10*cm,1.5*cm]))

    # --- 8. ARAYÜZ ---
    s.append(PageBreak())
    s += sec("8. KULLANICI ARAYÜZü")
    s.append(Paragraph(
        "Kullanıcı arayüzü HTML5/CSS3/JS tabanlı olup PySide6 QWebEngineView içinde "
        "çalıştırılmaktadır. Video akışı MJPEG HTTP stream (port 8767) üzerinden sağlanır; "
        "kontrol mesajları QWebChannel + WebBridge köprüsü üzerinden Python'a iletilir.",
        ST["body"]))
    s.append(Spacer(1,0.2*cm))
    ui_rows = [
        ("Canlı Video","MJPEG HTTP stream, img etiketi aracılığıyla (640x400, 80 FPS)"),
        ("Telemetri HUD","Azimut, Elevasyon, LiDAR mesafesi (10 Hz güncelleme)"),
        ("Mesafe Renk Kodu","< 5m: Kırmızı | 5-15m: Yeşil (angajman) | > 15m: Sarı"),
        ("Mod Seçimi","Aşama 1/2/3 geçişi, Manuel/Otonom toggle"),
        ("Hedef Overlay","YOLO bbox koordinatları Canvas üzerine çizilir (normalize 0-1)"),
        ("Aşama 3 Kuralları","Her hedef tipi için min/max mesafe ve enable/disable checkbox"),
        ("Yasak Bölge","Hareket ve ateş yasak bölge Pan/Tilt sınırları arayüzden girilir"),
        ("Joystick","Gamepad API; sol analog = hareket, X butonu = ateş"),
        ("PID Ayar","Kp/Ki/Kd sliderları → backend → MTR/PID Teensy komutları"),
        ("ARM/DISARM","Emniyet toggle; DISARM → tüm ateşleme engellenmiş"),
        ("Vuruş Bildirimi","Otonom ateşte hedef ID ve mesafe overlay bildirimi"),
        ("Log Sistemi","Zaman damgalı, pin/unpin, 10 mesaj kapasiteli log popup"),
    ]
    s.append(tbl(["ARAYüZ BİLEŞENİ","AÇIKLAMA"],ui_rows,[5*cm,11*cm]))

    # --- 9. DONANIM ENTEGRASYonu ---
    s += sec("9. DONANIM ENTEGRASYonu")
    hw_rows = [
        ("Kamera","Hikrobot MV-CU020-90UC","USB 3.0 GenICam","Global Shutter, 150 FPS, 1/2\" CMOS"),
        ("Mikrodenetleyici","Teensy 4.1","USB Serial + UART","600 MHz ARM Cortex-M7, 8 MB Flash"),
        ("LiDAR","Benewake TF02 Pro","UART 115200 (Serial1)","40m menzil, 100Hz, IP65, 9-byte frame"),
        ("Motor (Azimut)","Step Motor + Driver","AccelStepper kütüphanesi","SPD komutu, ±4000 steps/s"),
        ("Motor (Elevasyon)","Step Motor + Driver","AccelStepper kütüphanesi","SPD komutu, ±4000 steps/s"),
        ("İşlem Birimi","Bilgisayar (GPU)","USB3 + USB Serial","Python 3.11, CUDA/MPS YOLO çıkarım"),
    ]
    s.append(tbl(["BİLEŞEN","MODEL","ARAYÜZ","AÇIKLAMA"],hw_rows,[3*cm,4.5*cm,4*cm,5*cm]))

    doc.build(s, onFirstPage=on_page, onLaterPages=on_page)
    print(f"[OK] PDF olusturuldu: {out_path}")

if __name__ == "__main__":
    out = r"c:\Users\Msi\Desktop\kıray-shyt3\KIRAY2026\docs\KIRAY2026_KTR_Yazilim_Tasarim.pdf"
    build(out)
