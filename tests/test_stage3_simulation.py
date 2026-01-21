import time
import sys
import os

# Adjust path to find src
sys.path.append(os.path.join(os.path.dirname(__file__), '../'))

from src.backend.controller import Controller
from src.vision.mock_vision import MockVisionProvider
from src.common.types import SystemMode, TargetType

def test_simulation():
    print("--- STAGE 3 SIMULATION TEST ---")
    
    # 1. Component Setup
    vision = MockVisionProvider()
    controller = Controller() # Uses MockSerial internally
    
    # Connect Feedback Loop
    controller.on_fire_callback = vision.destroy_target
    
    # 2. Start Stage 3
    controller.set_mode(SystemMode.ASAMA_3)
    controller.set_stage3_tracking(True)
    controller.set_stage3_auto_fire(True)
    print("System Armed and Tracking.")
    
    # 3. Simulation Loop
    start_time = time.time()
    targets_destroyed = 0
    initial_targets = len(vision.targets)
    
    print(f"Initial Targets: {initial_targets}")
    
    while time.time() - start_time < 10: # Run for 10 seconds
        detections = vision.get_detections()
        controller.update(detections)
        
        # Check current targets
        current_count = len(vision.targets)
        
        # Note: Vision spawns new ones, but destroy should reduce count temporarily or log it
        # We rely on stdout logs from component classes
        
        time.sleep(0.1)

    print("Test Finished.")

if __name__ == "__main__":
    test_simulation()
