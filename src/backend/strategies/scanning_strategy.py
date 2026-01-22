from typing import List, Tuple, Optional
from ...common.types import Detection, SystemState, TargetType

class ScanningStrategy:
    """
    Aşama 3 Strategiesi: Seçicili Otonom Mod.
    - Dost hedefleri vurma.
    - Düşman hedefleri menzile girince vur.
    - Tekil hedef odaklanma.
    """
    def __init__(self):
        self.locked_target_id: Optional[int] = None
        self.last_fire_time = 0.0
        
        # Hedef Tipine göre Vurulma Mesafeleri (Features.txt ve PDF Bazlı)
        # (Min Metre, Max Metre)
        # Hedef Tipine göre Vurulma Mesafeleri (Features.txt ve PDF Bazlı)
        # (Min Metre, Max Metre)
        self.ENGAGEMENT_RULES = {
            TargetType.F16: (10.0, 15.0),
            TargetType.HELICOPTER: (5.0, 15.0),
            TargetType.ROCKET: (5.0, 15.0),
            TargetType.UAV: (0.0, 15.0),
            TargetType.MINI_UAV: (0.0, 15.0)
        }
        
        # Hangi hedeflerin vurulacağı (Dinamik)
        self.enabled_targets = {
            TargetType.F16, 
            TargetType.HELICOPTER,
            TargetType.ROCKET,
            TargetType.UAV,
            TargetType.MINI_UAV
        }
        
        # --- Workflow Controls ---
        self.is_tracking_active = False # Start/Stop Tracking
        self.is_auto_fire = True        # Auto/Manual Fire Toggle

    def update_rule(self, target_type: TargetType, min_dist: float, max_dist: float):
        if target_type in self.ENGAGEMENT_RULES:
            self.ENGAGEMENT_RULES[target_type] = (min_dist, max_dist)
            print(f"[Strategy] Updated Rule for {target_type.name}: {min_dist}-{max_dist}m")

    def set_target_enabled(self, target_type: TargetType, enabled: bool):
        if enabled:
            self.enabled_targets.add(target_type)
            print(f"[Strategy] Enabled: {target_type.name}")
        else:
            self.enabled_targets.discard(target_type)
            # Eğer bu hedefe kilitliysek kilidi bırak
            # Not: Bu kontrolü process() içinde yapmak daha güvenli ama burada da yapabiliriz
            print(f"[Strategy] Disabled: {target_type.name}")
    
    def set_tracking_active(self, active: bool):
        self.is_tracking_active = active
        if not active:
            self.locked_target_id = None # Stop tracking immediately
        print(f"[Strategy] Tracking Active: {active}")

    def set_auto_fire(self, auto: bool):
        self.is_auto_fire = auto
        print(f"[Strategy] Auto Fire: {auto}")

    def process(self, detections: List[Detection], state: SystemState) -> Tuple[float, float, bool, Optional[int]]:
        """
        Döndürür: (az_speed, el_speed, should_fire, locked_target_id)
        """
        # Eğer Tracking Aktif değilse, sadece tespitleri (logları) izleriz ama motor oynatmayız ve ateş etmeyiz
        if not self.is_tracking_active:
             # Loglama için target seçimi yapılabilir ama şimdilik "idle" gibi dursun
             # Ya da sadece hedef bulmayı simüle edelim ama output üretmeyelim
             return 0.0, 0.0, False, None

        # 1. Mevcut kilitli hedef hala listede mi ve hala enabled mı?
        target = None
        
        # Eğer kilitliysek önce onu bulmaya çalışalım
        if self.locked_target_id is not None:
            for d in detections:
                if d.id == self.locked_target_id:
                    # Hedef hala enabled ve dost değil mi kontrol et
                    if d.class_name in self.enabled_targets and d.class_name != TargetType.ALLY_PLANE:
                        target = d
                        break
                    else:
                        # Hedef disabled oldu veya dost, kilidi bırak
                        self.locked_target_id = None
                        break
            # Bulamadıysak kilidi bırak
            if target is None and self.locked_target_id is not None:
                self.locked_target_id = None
        
        # 2. Eğer hedef yoksa yeni hedef seç (Dost OLMAYAN ve EN YAKIN)
        if target is None:
            potential_targets = []
            for d in detections:
                # Dost hedefleri hariç tut
                if d.class_name != TargetType.ALLY_PLANE and d.class_name in self.enabled_targets:
                    potential_targets.append(d)
            
            if potential_targets:
                # Merkeze en yakın olanı seç (daha iyi hedefleme için)
                FRAME_CX, FRAME_CY = 320, 240
                best_target = None
                min_dist_sq = float('inf')
                
                for d in potential_targets:
                    cx, cy = d.center
                    dist_sq = (cx - FRAME_CX)**2 + (cy - FRAME_CY)**2
                    if dist_sq < min_dist_sq:
                        min_dist_sq = dist_sq
                        best_target = d
                
                if best_target:
                    target = best_target
                    self.locked_target_id = target.id
                    print(f"[Strategy] New Target Locked: {target.class_name} (ID: {target.id})")

        # 3. Hala hedef yoksa dur
        if target is None:
            return 0.0, 0.0, False, None

        # 4. Hedefe yönelme (Basit P Kontrol)
        # Görüntü merkezi (Varsayım 640x480)
        FRAME_CX, FRAME_CY = 320, 240
        dx = target.center[0] - FRAME_CX
        dy = target.center[1] - FRAME_CY # Y koordinatı genelde aşağı pozitiftir, motor için ters olabilir
        
        # Deadzone
        if abs(dx) < 20: dx = 0
        if abs(dy) < 20: dy = 0
        
        # Hız hesapla (Basit oransal)
        kp = 0.05
        az_speed = dx * kp
        el_speed = dy * kp * -1 # Pitch yukarı için negatif olabilir, duruma göre ayarla
        
        # Sınırla
        az_speed = max(-1.0, min(1.0, az_speed))
        el_speed = max(-1.0, min(1.0, el_speed))

        # 5. Ateşleme Kontrolü
        should_fire = False
        dist = state.distance_measure
        
        # Sadece hedefe hizalıysak mesafeye bak (Bunu basitleştirebiliriz)
        # Mesela dx, dy sıfır ise (Deadzone içinde)
        if dx == 0 and dy == 0:
            min_dist, max_dist = self.ENGAGEMENT_RULES.get(target.class_name, (999, 999))
            
            # Mesafe kuralı
            if min_dist <= dist <= max_dist:
                # Sadece Otonom Atış açıksa ateşlenir
                if self.is_auto_fire:
                    should_fire = True
            else:
                pass

        return az_speed, el_speed, should_fire, self.locked_target_id
