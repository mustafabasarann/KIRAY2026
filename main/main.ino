#include <AccelStepper.h>

// --- PIN DEFINITIONS ---
// Updated per user request
#define AZ_STEP_PIN 2
#define AZ_DIR_PIN 4
#define EL_STEP_PIN 6
#define EL_DIR_PIN 8
#define FIRE_PIN 12

// HC-SR04 Sensor Pins
#define TRIG_PIN 19
#define ECHO_PIN 21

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
  azMotor.setMaxSpeed(4000);     // 4000
  azMotor.setAcceleration(2000); // 2000

  elMotor.setMaxSpeed(4000);
  elMotor.setAcceleration(2000);

  // Sensor Setup
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(FIRE_PIN, OUTPUT);
  digitalWrite(FIRE_PIN, LOW);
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

  if (values.endsWith(";"))
    values.remove(values.length() - 1);

  if (commandType == "SPD") {
    int commaIndex = values.indexOf(',');
    if (commaIndex != -1) {
      float azSpeed = values.substring(0, commaIndex).toFloat();
      float elSpeed = values.substring(commaIndex + 1).toFloat();

      azMotor.setSpeed(azSpeed);
      elMotor.setSpeed(elSpeed);

      // Feedback LED
      // digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
    }
  } else if (commandType == "FIRE") {
    int fireValue = values.toInt();
    if (fireValue == 1) {
      digitalWrite(FIRE_PIN, HIGH);
      delay(100);
      digitalWrite(FIRE_PIN, LOW);
      Serial.println("ACK:FIRE;");
    }
  } else if (commandType == "PING") {
    Serial.println("ACK:PONG;");
  }
}

float readDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  // Read Echo (timeout 30000 microseconds = 30ms ~ 5m range)
  long duration = pulseIn(ECHO_PIN, HIGH, 30000);

  if (duration == 0)
    return -1.0; // Out of range or timeout

  // Calculate cm: Speed of sound = 343m/s = 0.0343 cm/us
  // Distance = (Time * Speed) / 2
  float distanceCm = (duration * 0.0343) / 2;

  // Convert to meters for system compatibility
  return distanceCm / 100.0;
}

void sendTelemetry() {
  // Format: STS:az,el,dist;
  float azPos = azMotor.currentPosition();
  float elPos = elMotor.currentPosition();
  float dist = readDistance();

  Serial.print("STS:");
  Serial.print(azPos);
  Serial.print(",");
  Serial.print(elPos);
  Serial.print(",");
  Serial.print(dist, 3); // 3 decimal places
  Serial.println(";");
}
