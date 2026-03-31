# KIRAY2026 Firmware

Arduino/Teensy gömülü yazılımı bu dizinde bulunur.

## Gereksinimler

- Arduino IDE 2.x veya PlatformIO
- AccelStepper kütüphanesi

## Derleme ve Yükleme

1. Arduino IDE ile `firmware/main/main.ino` dosyasını açın
2. Board: Arduino Mega (veya Teensy 4.1)
3. Port: Uygun seri portu seçin
4. Upload butonuna basın

## Pin Tanımları

| Pin | Fonksiyon |
|-----|-----------|
| 2   | AZ_STEP   |
| 4   | AZ_DIR    |
| 6   | EL_STEP   |
| 8   | EL_DIR    |
| 12  | FIRE      |
| 19  | TRIG (HC-SR04) |
| 21  | ECHO (HC-SR04) |

## Seri Protokol

- Baud Rate: 115200
- Format: `<COMMAND>:<VALUE1>,<VALUE2>;\n`
- Telemetri: `STS:<az>,<el>,<dist>;` (10Hz)
