import time
import sys
import os

# Ensure src is in python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.backend.mock_controller import MockController
from src.vision.mock_vision import MockVisionProvider
from src.common.types import SystemMode

def main():
    print("Initializing Kiray Air Defense System (Mock Mode)...")
    
    # Initialize Mocks
    vision = MockVisionProvider()
    controller = MockController()
    
    vision.start_stream()
    
    # Simulate a basic loop
    print("\n--- Starting Main Loop (Running for 5 seconds) ---")
    start = time.time()
    
    try:
        while time.time() - start < 5:
            # 1. Get Vision Data
            frame = vision.get_latest_frame()
            detections = vision.get_detections()
            
            # 2. Update Controller (normally would pass detections to controller)
            if detections:
                print(f"[Vision] Detected {len(detections)} objects. First: {detections[0].class_name.value}")
                # Simple logic to auto-lock on first detection if IDLE
                state = controller.get_state()
                if state.mode == SystemMode.IDLE:
                    controller.select_target(detections[0].id)
            
            # 3. Get State for UI
            state = controller.get_state()
            # In a real app, we would update the GUI here
            
            time.sleep(0.5) # Slow down for demo
            
    except KeyboardInterrupt:
        print("Stopped by user.")
    
    print("\n--- Execution Finished ---")

if __name__ == "__main__":
    main()
