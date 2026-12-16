# KIRAY2026 — Autonomous Air Defense System

> **TEKNOFEST 2025–2026 Çelikkubbe Air Defense Systems Competition**  
> Cyber-physical real-time target detection, multi-object tracking, autonomous IFF engagement, and dual-axis pan-tilt turret control.

---

## System Architecture

```
+-----------------------------------------------------------------------+
|  GROUND CONTROL STATION (PySide6 + QWebEngineView)                    |
|  * Real-time HUD, radar & telemetry UI (HTML/JS via QWebChannel)      |
|  * Low-latency MJPEG stream (http://127.0.0.1:8767/video_feed)        |
|  * Manual joystick / keyboard override, ARM/DISARM, No-Fire Zones     |
+-----------------------------------+-----------------------------------+
                                    | WebBridge (Qt Signals <-> JS)
+-----------------------------------v-----------------------------------+
|  VISION & ENGAGEMENT BACKEND (Python)                                 |
|  * VisionWorker (QThread): YOLO (.engine/.onnx/.pt) + BoT-SORT        |
|  * Dynamic occlusion buffer calculated from track physics (.env)      |
|  * Controller + Strategy pattern (TrackingStrategy / ScanningStrategy)|
|  * PID pan-tilt tracking, autonomous IFF & confidence/range gating    |
+-----------------------------------+-----------------------------------+
                                    | USB Serial (115200 baud, ';' term)
+-----------------------------------v-----------------------------------+
|  EMBEDDED TURRET FIRMWARE (Arduino / Teensy C++)                      |
|  * 2x AccelStepper (Azimuth / Elevation up to 4000 steps/sec)         |
|  * Non-blocking HC-SR04 / sonar range telemetry (10 Hz STS frames)    |
|  * Hardware-interleaved firing relay (FIRE_PIN)                       |
+-----------------------------------------------------------------------+
```

---

## Core Engineering Highlights

- **Cross-Platform Inference Pipeline:** Automatic hardware selection (`TensorRT .engine` → `ONNX` → `PyTorch .pt`) across NVIDIA CUDA (FP16), Apple Silicon MPS, and CPU fallback.
- **Occlusion-Resilient Multi-Object Tracking:** Integrates BoT-SORT with `sparseOptFlow` global motion compensation; `src/config.py` dynamically computes `track_buffer` and `grace_period` from physical obstacle width and target speed so targets passing behind obstacles retain persistent IDs while coasting safely without firing.
- **Autonomous Engagement & Safety Protocols:**
  - `IDLE` — Monitoring only, target lock cleared.
  - `ASAMA_1` (Manual) — Direct operator velocity control via UI/keyboard/gamepad (`±4000 steps/s`).
  - `ASAMA_2` (Full Autonomous Tracking) — Locks onto nearest hostile target, stabilizes via tuned dual-axis PID, enforces `MIN_ENGAGEMENT_DISTANCE` and `FIRE_CONF_THRESHOLD`, and strictly avoids `ALLY_PLANE`.
  - `ASAMA_3` (Selective Autonomous Scanning) — Class-specific min/max range engagement rules (`SAVAS_UCAGI`, `HELIKOPTER`, `BALISTIK`, `DRONE`) with configurable autonomous/manual fire gates.
  - **Hard Safety Interlocks:** Default `DISARMED` startup, software-defined **No-Move Zones** (azimuth/elevation limits), **No-Fire Zones (NFZ)**, cooldown throttling (`FIRE_COOLDOWN_S`), and immediate emergency cutoff.
- **Non-Blocking Embedded Control:** `firmware/main/main.ino` runs `AccelStepper::runSpeed()` on every loop iteration—even interleaved during serial packet parsing—preventing stepper jitter during 10 Hz telemetry (`STS:az,el,dist;`).

---

## Repository Structure

```text
KIRAY2026/
├── src/
│   ├── app.py                     # Application entry point (python -m src.app)
│   ├── config.py                  # Centralized .env configuration & occlusion math
│   ├── backend/
│   │   ├── controller.py          # Serial link, safety zones, mode switching
│   │   └── strategies/            # TrackingStrategy (PID + coast) & ScanningStrategy
│   ├── vision/
│   │   ├── camera_vision.py       # Camera capture + YOLO + BoT-SORT tracker
│   │   ├── vision_worker.py       # Threaded inference loop & telemetry emission
│   │   ├── color_iff.py           # Friend/foe visual filtering utilities
│   │   ├── gazebo_vision.py       # Gazebo simulation vision adapter
│   │   └── mjpeg_server.py        # Local MJPEG HTTP streamer (port 8767)
│   ├── frontend/
│   │   ├── web_main_window.py     # PySide6 QWebEngineView window
│   │   ├── web_bridge.py          # QWebChannel Python <-> JS bridge
│   │   └── static/                # Ground Control Station HTML/CSS/JS
│   ├── common/                    # Shared dataclasses & ABC interfaces
│   └── utils/                     # Logging utilities
├── firmware/main/main.ino         # Stepper + sonar + firing relay firmware
├── config/                        # BoT-SORT / ByteTrack tracker configs
├── scripts/                       # Platform setup & camera diagnostics
├── docs/                          # Competition spec, API contract & design docs
├── tests/                         # Pytest fixtures & test suite
├── Makefile                       # Linux/macOS targets (run, setup, test, lint)
├── run.bat                        # Windows one-click environment & launcher
└── .env.example                   # Environment template
```

---

## Quickstart

### macOS / Linux
```bash
cp .env.example .env
make setup
make run
```

### Windows
```powershell
copy .env.example .env
run.bat
```

Verify Python syntax & run tests:
```bash
python -m pytest tests/ -v
```

---

## Serial Protocol Summary (115200 baud)

| Direction | Frame | Description |
| :--- | :--- | :--- |
| PC → Turret | `SPD:az,el;` | Azimuth & elevation stepper speeds (steps/s) |
| PC → Turret | `FIRE:1;` | Trigger firing relay (gated by ARM + NFZ + cooldown) |
| PC → Turret | `PID:kp1,ki1,kd1,kp2,ki2,kd2;` | Live PID tuning parameters |
| PC → Turret | `MTR:az_max,el_max,deadzone,smooth,accel,brake;` | Stepper motion profile |
| Turret → PC | `STS:az,el,dist;` | 10 Hz motor step positions & sonar range (m) |

---

## Türkçe Özet

**KIRAY2026**, TEKNOFEST 2025–2026 Çelikkubbe Hava Savunma Sistemleri Yarışması kapsamında geliştirilmiş; PySide6 + QWebEngineView yer kontrol istasyonu, YOLO + BoT-SORT tabanlı gerçek zamanlı hedef tespit/takip ve dost-düşman ayrımı (IFF), oklüzyon dayanımlı PID takip stratejileri ve Arduino/Teensy step motor gömülü yazılımından oluşan otonom hava savunma yazılımıdır. Detaylı teknik dokümantasyon için `docs/API_CONTRACT.md` ve `docs/KIRAY_Proje_Dokumani.md` dosyalarını inceleyebilirsiniz.
