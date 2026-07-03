#!/usr/bin/env python3
"""
color_iff.py — Renk tabanlı IFF (dost/düşman ayrımı).

Şartname: dost hedefler "aynı maketlerin farklı renkleri"; balon rengi tüm
hedeflerde aynı ve DEĞİŞEBİLİR. Bu yüzden ayrım GÖVDE rengine dayanır, balona
DEĞİL. TEKNOFEST hedef görselleri yarışma günü açıklanınca renkler arayüz/
config üzerinden kalibre edilir — model yeniden eğitilmez.

Mantık:
  1. bbox'ın merkez gövde bölgesini al (balonun asılı olduğu alt kısmı ve
     kenar gürültüsünü dışla → orta-üst gövde şeridi).
  2. Bölgeyi HSV'ye çevir, düşük doygunluk/parlaklık (gri/gölge) pikselleri ele.
  3. Kalan piksellerin config'teki DÜŞMAN renk aralığına düşme oranını hesapla.
  4. Oran eşiğin altındaysa → dost (is_ally=True).

Config'te tanımlı olması beklenenler (yoksa güvenli varsayılan kullanılır):
  Config.ENEMY_HSV_RANGES : [((h_lo,s_lo,v_lo),(h_hi,s_hi,v_hi)), ...]
  Config.IFF_ENEMY_RATIO_THRESH : float (varsayılan 0.35)
  Config.IFF_MIN_SAT / IFF_MIN_VAL : gri piksel filtresi (varsayılan 40/40)
"""
from typing import List, Tuple
import numpy as np
import cv2

try:
    from ..config import Config
except Exception:  # standalone test
    Config = None


def _get_cfg(name, default):
    return getattr(Config, name, default) if Config is not None else default


def _body_roi(frame, bbox) -> np.ndarray:
    """bbox içinden gövde şeridini keser (balon/kenar hariç)."""
    x1, y1, x2, y2 = bbox
    h, w = frame.shape[:2]
    x1, x2 = max(0, x1), min(w, x2)
    y1, y2 = max(0, y1), min(h, y2)
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    bw, bh = x2 - x1, y2 - y1
    # Yatayda ortadaki %60, dikeyde üstten %15–%65 arası (gövde; alt = balon)
    rx1 = x1 + int(bw * 0.20)
    rx2 = x2 - int(bw * 0.20)
    ry1 = y1 + int(bh * 0.15)
    ry2 = y1 + int(bh * 0.65)
    roi = frame[ry1:ry2, rx1:rx2]
    return roi if roi.size else None


def classify_ally(frame_bgr: np.ndarray, bbox: Tuple[int, int, int, int]) -> bool:
    """
    True  -> DOST  (düşman rengi baskın DEĞİL)
    False -> DÜŞMAN (düşman rengi baskın)  [güvenli varsayılan: renk okunamazsa düşman]
    """
    enemy_ranges = _get_cfg("ENEMY_HSV_RANGES", None)
    if not enemy_ranges:
        # Renk kalibrasyonu henüz yok → ayrım yapma, hepsini düşman kabul et (güvenli).
        return False

    roi = _body_roi(frame_bgr, bbox)
    if roi is None:
        return False

    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    min_sat = _get_cfg("IFF_MIN_SAT", 40)
    min_val = _get_cfg("IFF_MIN_VAL", 40)

    # Gri/gölge/parlama piksellerini ele (renk taşımayan pikseller kararı bozar)
    sat = hsv[:, :, 1]
    val = hsv[:, :, 2]
    color_mask = (sat >= min_sat) & (val >= min_val)
    n_color = int(color_mask.sum())
    if n_color < 20:  # yeterli renkli piksel yok → karar verme, düşman say
        return False

    # Düşman renk aralıklarına düşen piksel sayısı
    enemy_mask = np.zeros(hsv.shape[:2], dtype=bool)
    for lo, hi in enemy_ranges:
        lo = np.array(lo, dtype=np.uint8)
        hi = np.array(hi, dtype=np.uint8)
        m = cv2.inRange(hsv, lo, hi).astype(bool)
        enemy_mask |= m
    enemy_mask &= color_mask

    enemy_ratio = int(enemy_mask.sum()) / max(1, n_color)
    thresh = _get_cfg("IFF_ENEMY_RATIO_THRESH", 0.35)
    is_enemy = enemy_ratio >= thresh
    return not is_enemy  # is_ally


def annotate_detections(frame_bgr: np.ndarray, detections: List) -> None:
    """Detection listesindeki her öğeye is_ally değerini yazar (in-place)."""
    if frame_bgr is None or not detections:
        return
    from ..common.types import TargetType  # local import (döngüsel importu önle)
    for det in detections:
        # BALON tespiti ayrımdan muaf (renk zaten değişken); gövde sınıfları için IFF
        if det.class_name == TargetType.BALON:
            det.is_ally = False
            continue
        try:
            det.is_ally = classify_ally(frame_bgr, det.bbox)
        except Exception:
            det.is_ally = False  # hata → düşman (güvenli)
