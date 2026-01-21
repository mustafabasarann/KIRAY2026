from abc import ABC, abstractmethod
from typing import List, Tuple
from ...common.types import Detection, SystemState

class BaseStrategy(ABC):
    """
    Otonom modların (Mod 2, Mod 3 vb.) mantığını içeren temel arayüz.
    Her mod bu sınıftan türemelidir.
    """
    
    @abstractmethod
    def process(self, detections: List[Detection], state: SystemState) -> Tuple[float, float, bool, int]:
        """
        Gelen tespiklere göre motor hızlarını (az_speed, el_speed) ve ateşleme kararını (fire) döndürür.
        
        Args:
            detections: Vision'dan gelen nesne listesi
            state: Sistemin anlık durumu (mesafe, açı vb.)
            
        Returns:
            (az_speed, el_speed, should_fire, locked_target_id)
        """
        pass
