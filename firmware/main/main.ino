#include <AccelStepper.h>

// --- PIN DEFINITIONS ---
#define AZ_STEP_PIN 2
#define AZ_DIR_PIN 4
#define EL_STEP_PIN 6
#define EL_DIR_PIN 8
#define FIRE_PIN 12

// TF02 Pro LiDAR — UART üzerinden bağlı (Serial1: Pin 0=RX, Pin 1=TX)
// Bağlantı: Kırmızı=5V, Siyah=GND, Yeşil(TX)→Pin0(RX), Beyaz(RX)→Pin1(TX)
// NOT: HC-SR04 sonar tamamen kaldırıldı (TRIG/ECHO pinleri serbest bırakıldı)

// --- SERIAL CONFIG ---
#define SERIAL_BAUD 115200
#define LIDAR_BAUD  115200
#define RX_BUFFER_SIZE 64

// O-7: Adım/derece dönüşümü (16000 adım/tur ÷ 360° = 44.44).
// PC tarafındaki Config.STEPS_PER_DEGREE ile AYNI değer olmalı.
// MTR komutundaki max hız/ivme derece cinsinden gelirse adıma çevirmek için kullanılır.
#define STEPS_PER_DEGREE 44.44f

// --- OBJECTS ---
AccelStepper azMotor(AccelStepper::DRIVER, AZ_STEP_PIN, AZ_DIR_PIN);
AccelStepper elMotor(AccelStepper::DRIVER, EL_STEP_PIN, EL_DIR_PIN);

// --- VARIABLES ---
// Serial Buffer (PC ↔ Teensy)
char rxBuffer[RX_BUFFER_SIZE];
int rxIndex = 0;
bool cmdReady = false;

// Timing Variables
unsigned long lastTelemetryTime = 0;
const long TELEMETRY_INTERVAL = 100; // 10Hz

// Motor Control Variables (Default)
float mtrDeadzone = 0.5;
float mtrSmoothing = 0.3;
float mtrBrake = 0.8;
float mtrAccel = 50.0;

// Target Speeds
float targetAzSpeed = 0.0;
float targetElSpeed = 0.0;

// Current Filtered Speeds
float currentAzSpeed = 0.0;
float currentElSpeed = 0.0;

// PID Variables (Storage Only)
// O-8: PID hesabı PC tarafında (TrackingStrategy) yapılır; firmware yalnızca hız
// komutu (SPD) alır. Bu değişkenler ileride firmware-içi PID'e geçilirse diye
// saklanır — şu an ACK dışında KULLANILMIYOR. Silinmedi (ileri uyumluluk).
float az_kp = 1.0, az_ki = 0.05, az_kd = 0.1;
float el_kp = 1.2, el_ki = 0.03, el_kd = 0.08;

// H-05 FIX: Non-blocking FIRE (delay(100) motorlari 100ms durduruyordu)
bool fireActive = false;
unsigned long fireStartTime = 0;
const unsigned long FIRE_DURATION_MS = 100;

// --- TF02 PRO LiDAR VARIABLES ---
// 9-byte frame format: [0x59][0x59][Dist_L][Dist_H][Str_L][Str_H][Temp_L][Temp_H][Checksum]
// Mesafe birimi: santimetre (firmware içinde metreye çevrilir)
static uint8_t lidarBuf[9];
static uint8_t lidarIdx = 0;
float lastDistance = 0.0;  // Son geçerli mesafe ölçümü (metre)

void setup() {
  // PC haberleşme (USB Serial)
  Serial.begin(SERIAL_BAUD);

  // TF02 Pro LiDAR (Serial1: Pin 0=RX, Pin 1=TX)
  Serial1.begin(LIDAR_BAUD);

  // Motor Setup
  azMotor.setMaxSpeed(4000);
  azMotor.setAcceleration(2000);

  elMotor.setMaxSpeed(4000);
  elMotor.setAcceleration(2000);

  // Ateşleme ve LED pinleri
  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(FIRE_PIN, OUTPUT);
  digitalWrite(FIRE_PIN, LOW);
}

void loop() {
  // 1. Motor Run (KRİTİK: Mümkün olduğunca sık çağrılmalı)
  runMotorLogic();
  azMotor.runSpeed();
  elMotor.runSpeed();

  // 2. PC'den Komut Okuma (Karakter karakter)
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == ';') {
      rxBuffer[rxIndex] = '\0';
      cmdReady = true;
      rxIndex = 0;
    } else {
      if (rxIndex < RX_BUFFER_SIZE - 1) {
        rxBuffer[rxIndex++] = c;
      }
    }
    // Burst okuma sırasında motor kaymayı önle
    azMotor.runSpeed();
    elMotor.runSpeed();
  }

  // 3. Komutu İşle
  if (cmdReady) {
    parseCommand(rxBuffer);
    cmdReady = false;
  }

  // 4. TF02 Pro LiDAR Okuma (Non-blocking)
  runLidarLogic();

  // 4b. H-05 FIX: Atis suresi doldu mu? (Non-blocking kapatma)
  if (fireActive && (millis() - fireStartTime >= FIRE_DURATION_MS)) {
    digitalWrite(FIRE_PIN, LOW);
    fireActive = false;
  }

  // 5. Telemetri Gönder (10Hz)
  unsigned long currentMillis = millis();
  if (currentMillis - lastTelemetryTime > TELEMETRY_INTERVAL) {
    sendTelemetry();
    lastTelemetryTime = currentMillis;
  }
}

// ============================================================
// TF02 Pro LiDAR — Non-blocking 9-byte frame parser
// ============================================================
// Protokol: Benewake TF02 Pro, varsayılan UART 115200 baud
// Frame: [0x59][0x59][Dist_L][Dist_H][Str_L][Str_H][Temp_L][Temp_H][Checksum]
// Checksum: Byte 0-7 toplamının alt 8 biti
void runLidarLogic() {
  while (Serial1.available()) {
    uint8_t b = Serial1.read();

    // Frame başlangıcını yakala (çift 0x59 header)
    if (lidarIdx == 0 && b != 0x59) {
      return; // Frame başı değil, atla
    }
    if (lidarIdx == 1 && b != 0x59) {
      lidarIdx = 0; // Çift header yok, sıfırla
      return;
    }

    lidarBuf[lidarIdx++] = b;

    // 9 byte tamamlandı mı?
    if (lidarIdx == 9) {
      // Checksum doğrulama
      uint8_t checksum = 0;
      for (int i = 0; i < 8; i++) {
        checksum += lidarBuf[i];
      }

      if (checksum == lidarBuf[8]) {
        // Geçerli frame — mesafeyi cm'den metreye çevir
        uint16_t raw_cm = (uint16_t)lidarBuf[2] | ((uint16_t)lidarBuf[3] << 8);
        lastDistance = raw_cm / 100.0f;

        // Sinyal gücü kontrolü (çok zayıf sinyal = güvenilmez ölçüm)
        uint16_t strength = (uint16_t)lidarBuf[4] | ((uint16_t)lidarBuf[5] << 8);
        if (strength < 100) {
          // Düşük sinyal — son geçerli değeri koru (lastDistance değişmez)
          lidarIdx = 0;
          return;
        }
      }
      // Checksum hatası veya işlem bitti — buffer sıfırla
      lidarIdx = 0;
    }
  }
}

void runMotorLogic() {
  // Smoothing Logic
  float azFactor = (targetAzSpeed == 0) ? mtrBrake : mtrSmoothing;
  float elFactor = (targetElSpeed == 0) ? mtrBrake : mtrSmoothing;

  currentAzSpeed =
      (currentAzSpeed * (1.0 - azFactor)) + (targetAzSpeed * azFactor);
  currentElSpeed =
      (currentElSpeed * (1.0 - elFactor)) + (targetElSpeed * elFactor);

  if (abs(currentAzSpeed) < 1.0)
    currentAzSpeed = 0;
  if (abs(currentElSpeed) < 1.0)
    currentElSpeed = 0;

  azMotor.setSpeed(currentAzSpeed);
  elMotor.setSpeed(currentElSpeed);
}

void parseCommand(char *cmd) {
  // Format: TYPE:VAL1,VAL2...
  char *separator = strchr(cmd, ':');
  if (!separator)
    return;

  *separator = '\0';
  char *type = cmd;
  char *values = separator + 1;

  if (strcmp(type, "SPD") == 0) {
    char *comma = strchr(values, ',');
    if (comma) {
      *comma = '\0';
      float rawAz = atof(values);
      float rawEl = atof(comma + 1);

      float deadZoneStepSpeed = mtrDeadzone * 10;
      if (abs(rawAz) < deadZoneStepSpeed) rawAz = 0;
      if (abs(rawEl) < deadZoneStepSpeed) rawEl = 0;

      targetAzSpeed = rawAz;
      targetElSpeed = rawEl;
    }
  } else if (strcmp(type, "FIRE") == 0) {
    if (atoi(values) == 1) {
      // H-05 FIX: Non-blocking atis — loop() icinde sure dolunca kapatilir
      digitalWrite(FIRE_PIN, HIGH);
      fireActive = true;
      fireStartTime = millis();
      Serial.println("ACK:FIRE;");
    }
  } else if (strcmp(type, "PID") == 0) {
    Serial.print("ACK:PID;");
    Serial.println();
  } else if (strcmp(type, "MTR") == 0) {
    // Format: MTR:az_max,el_max,deadzone,smoothing,accel,brake;
    float mtrVals[6];
    int idx = 0;
    char *token = strtok(values, ",");
    while (token != NULL && idx < 6) {
      mtrVals[idx++] = atof(token);
      token = strtok(NULL, ",");
    }

    if (idx == 6) {
      // O-7: max hız/ivme derece cinsinden gelir → adıma çevir (STEPS_PER_DEGREE).
      azMotor.setMaxSpeed(mtrVals[0] * STEPS_PER_DEGREE);
      elMotor.setMaxSpeed(mtrVals[1] * STEPS_PER_DEGREE);
      mtrDeadzone = mtrVals[2];
      mtrSmoothing = mtrVals[3];
      mtrAccel = mtrVals[4];
      mtrBrake = mtrVals[5];
      azMotor.setAcceleration(mtrAccel * STEPS_PER_DEGREE);
      elMotor.setAcceleration(mtrAccel * STEPS_PER_DEGREE);
      Serial.println("ACK:MTR;");
    }
  } else if (strcmp(type, "PING") == 0) {
    Serial.println("ACK:PONG;");
  }
}

void sendTelemetry() {
  // Format: STS:azimuth_steps,elevation_steps,distance_metres;
  // Python tarafı (Controller._parse_telemetry) bu formatı bekliyor — değişmedi
  Serial.print("STS:");
  Serial.print(azMotor.currentPosition());
  Serial.print(",");
  Serial.print(elMotor.currentPosition());
  Serial.print(",");
  Serial.print(lastDistance, 3);
  Serial.println(";");
}
