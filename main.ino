#include <AccelStepper.h>

// --- PIN DEFINITIONS (PLACEHOLDERS) ---
// Please update these based on your actual wiring!
#define AZ_STEP_PIN 6
#define AZ_DIR_PIN 8
#define EL_STEP_PIN 2
#define EL_DIR_PIN 4
#define FIRE_PIN 12  // Ateşleme mekanizması için pin (gerekirse değiştirin)

// --- SERIAL CONFIG ---
#define SERIAL_BAUD 115200

// --- OBJECTS ---
AccelStepper azMotor(AccelStepper::DRIVER, AZ_STEP_PIN, AZ_DIR_PIN);
AccelStepper elMotor(AccelStepper::DRIVER, EL_STEP_PIN, EL_DIR_PIN);

// --- VARIABLES ---
String inputString = "";
boolean stringComplete = false;
unsigned long lastTelemetryTime = 0;
const long TELEMETRY_INTERVAL = 100; // 10Hz

void setup() {
  Serial.begin(SERIAL_BAUD);
  // Wait for serial port to connect (optional for Teensy but good for
  // debugging) while (!Serial) {}

  // Motor Setup
  azMotor.setMaxSpeed(2000);
  azMotor.setAcceleration(1000);

  elMotor.setMaxSpeed(2000);
  elMotor.setAcceleration(1000);

  // Lidar Setup (if using Serial1)
  // Serial1.begin(115200);

  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(FIRE_PIN, OUTPUT);
  digitalWrite(FIRE_PIN, LOW);  // Başlangıçta kapalı
}

void loop() {
  // 1. Motor Run (Must be called as fast as possible)
  azMotor.runSpeed();
  elMotor.runSpeed();

  // 2. Process Incoming Serial Commands
  if (stringComplete) {
    parseCommand(inputString);
    inputString = "";
    stringComplete = false;
  }

  // 3. Serial Event Helper
  while (Serial.available()) {
    char inChar = (char)Serial.read();
    inputString += inChar;
    if (inChar == '\n' || inChar == ';') {
      stringComplete = true;
    }
  }

  // 4. Send Telemetry
  if (millis() - lastTelemetryTime > TELEMETRY_INTERVAL) {
    sendTelemetry();
    lastTelemetryTime = millis();
  }
}

void parseCommand(String cmd) {
  cmd.trim();
  // Format: CMD:VAL1,VAL2;
  // Example: SPD:100.0,50.0;

  int separatorIndex = cmd.indexOf(':');
  if (separatorIndex == -1)
    return;

  String commandType = cmd.substring(0, separatorIndex);
  String values = cmd.substring(separatorIndex + 1);
  // Remove trailing ; if exists
  if (values.endsWith(";"))
    values.remove(values.length() - 1);

  if (commandType == "SPD") {
    // Split values by comma
    int commaIndex = values.indexOf(',');
    if (commaIndex != -1) {
      float azSpeed = values.substring(0, commaIndex).toFloat();
      float elSpeed = values.substring(commaIndex + 1).toFloat();

      azMotor.setSpeed(azSpeed);
      elMotor.setSpeed(elSpeed);

      // Toggle LED on command for feedback
      digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
    }
  } else if (commandType == "FIRE") {
    // FIRE:1; formatında gelir
    int fireValue = values.toInt();
    if (fireValue == 1) {
      // Ateşleme mekanizmasını tetikle
      digitalWrite(FIRE_PIN, HIGH);
      delay(100);  // Kısa bir pulse (süre donanıma göre ayarlanabilir)
      digitalWrite(FIRE_PIN, LOW);
      
      // Onay gönder
      Serial.println("ACK:FIRE;");
    }
  } else if (commandType == "PING") {
    Serial.println("ACK:PONG;");
  }
}

void sendTelemetry() {
  // Format: STS:az,el,dist;
  // We use currentPosition() or speed() depending on what we want to report.
  // Assuming relative position or encoder feed if available.

  float azPos = azMotor.currentPosition();
  float elPos = elMotor.currentPosition();
  float dist = 0.0; // Read from Lidar here

  Serial.print("STS:");
  Serial.print(azPos);
  Serial.print(",");
  Serial.print(elPos);
  Serial.print(",");
  Serial.print(dist);
  Serial.println(";");
}
