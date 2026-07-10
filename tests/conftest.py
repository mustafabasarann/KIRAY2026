"""
KIRAY2026 - Pytest Fixtures
Tüm testlerin paylaştığı ortak fixture'lar burada tanımlanır.
"""

import pytest
import sys
import os

# Proje root'unu Python path'e ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def sample_detection():
    """Test için örnek Detection nesnesi oluşturur."""
    from src.common.types import Detection, TargetType
    import time
    
    return Detection(
        id=1,
        class_name=TargetType.DRONE,
        confidence=0.85,
        bbox=(100, 150, 200, 250),
        center=(150, 200),
        timestamp=time.time(),
        frame_size=(960, 600),
        distance=10.0
    )


@pytest.fixture
def sample_state():
    """Test için örnek SystemState nesnesi oluşturur."""
    from src.common.types import SystemState, SystemMode
    
    return SystemState(
        mode=SystemMode.ASAMA_2,
        current_azimuth=0.0,
        current_elevation=0.0,
        distance_measure=10.0,
        locked_target_id=None,
        is_armed=True,
        fps=80.0
    )
