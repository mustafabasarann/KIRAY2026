#include <AccelStepper.h>

// --- PIN DEFINITIONS ---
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
#define RX_BUFFER_SIZE 64

// --- OBJECTS ---
AccelStepper azMotor(AccelStepper::DRIVER, AZ_STEP_PIN, AZ_DIR_PIN);
AccelStepper elMotor(AccelStepper::DRIVER, EL_STEP_PIN, EL_DIR_PIN);

// --- VARIABLES ---
// Serial Buffer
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
float az_kp = 1.0, az_ki = 0.05, az_kd = 0.1;
float el_kp = 1.2, el_ki = 0.03, el_kd = 0.08;

// --- NON-BLOCKING SONAR VARIABLES ---
enum SonarState {
  SONAR_IDLE,
  SONAR_TRIGGERED,
  SONAR_WAIT_ECHO_START,
  SONAR_WAIT_ECHO_END,
  SONAR_COOLDOWN
};
SonarState sonarState = SONAR_IDLE;
unsigned long sonarStateTime = 0;
unsigned long echoStartTime = 0;
float lastDistance = 0.0;
const unsigned long SONAR_TIMEOUT = 30000; // 30ms (approx 5m)

void setup() {
  Serial.begin(SERIAL_BAUD);

  // Motor Setup
  azMotor.setMaxSpeed(4000);
  azMotor.setAcceleration(2000);

  elMotor.setMaxSpeed(4000);
  elMotor.setAcceleration(2000);

  // Sensor Setup
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);

  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(FIRE_PIN, OUTPUT);
  digitalWrite(FIRE_PIN, LOW);
}

void loop() {
  // 1. Motor Run (CRITICAL: Must be called as fast as possible)
  runMotorLogic();
  azMotor.runSpeed();
  elMotor.runSpeed();

  // 2. Serial Reading (Character by character)
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == ';') {
      rxBuffer[rxIndex] = '\0'; // Null terminate
      cmdReady = true;
      rxIndex = 0; // Reset for next command
    } else {
      if (rxIndex < RX_BUFFER_SIZE - 1) {
        rxBuffer[rxIndex++] = c;
      }
    }
    // Interleave motor run to prevent stuttering during burst reads
    azMotor.runSpeed();
    elMotor.runSpeed();
  }

  // 3. Process Command
  if (cmdReady) {
    parseCommand(rxBuffer);
    cmdReady = false;
  }

  // 4. Non-Blocking Sonar Logic
  runSonarLogic();

  // 5. Send Telemetry
  unsigned long currentMillis = millis();
  if (currentMillis - lastTelemetryTime > TELEMETRY_INTERVAL) {
    sendTelemetry();
    lastTelemetryTime = currentMillis;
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

void runSonarLogic() {
  unsigned long now = micros();

  switch (sonarState) {
  case SONAR_IDLE:
    // Start Trigger
    digitalWrite(TRIG_PIN, LOW);
    if (now - sonarStateTime > 2) { // 2us clean low
      digitalWrite(TRIG_PIN, HIGH);
      sonarStateTime = now;
      sonarState = SONAR_TRIGGERED;
    }
    break;

  case SONAR_TRIGGERED:
    if (now - sonarStateTime > 10) { // 10us trigger pulse
      digitalWrite(TRIG_PIN, LOW);
      sonarState = SONAR_WAIT_ECHO_START;
      sonarStateTime = now; // Timeout start
    }
    break;

  case SONAR_WAIT_ECHO_START:
    if (digitalRead(ECHO_PIN) == HIGH) {
      echoStartTime = now;
      sonarState = SONAR_WAIT_ECHO_END;
    } else if (now - sonarStateTime >
               5000) { // Timeout waiting for echo start (5ms)
      sonarState = SONAR_COOLDOWN;
      sonarStateTime = millis();
    }
    break;

  case SONAR_WAIT_ECHO_END:
    if (digitalRead(ECHO_PIN) == LOW) {
      // Echo received!
      long duration = now - echoStartTime;
      lastDistance = (duration * 0.0343) / 2.0 / 100.0; // cm to m
      sonarState = SONAR_COOLDOWN;
      sonarStateTime = millis();
    } else if (now - echoStartTime > SONAR_TIMEOUT) {
      // Timeout waiting for echo end
      lastDistance = -1.0;
      sonarState = SONAR_COOLDOWN;
      sonarStateTime = millis();
    }
    break;

  case SONAR_COOLDOWN:
    // Wait 50ms before next ping to prevent echo overlap
    if (millis() - sonarStateTime > 50) {
      sonarState = SONAR_IDLE;
      sonarStateTime = micros(); // Prepare for next cycle
    }
    break;
  }
}

void parseCommand(char *cmd) {
  // Basic parsing without String class
  // cmd format: TYPE:VAL1,VAL2...

  char *separator = strchr(cmd, ':');
  if (!separator)
    return;

  *separator = '\0'; // Split into TYPE and VALUES
  char *type = cmd;
  char *values = separator + 1;

  if (strcmp(type, "SPD") == 0) {
    char *comma = strchr(values, ',');
    if (comma) {
      *comma = '\0';
      float rawAz = atof(values);
      float rawEl = atof(comma + 1);

      // Simple deadzone
      float deadZoneStepSpeed = mtrDeadzone * 10;
      if (abs(rawAz) < deadZoneStepSpeed)
        rawAz = 0;
      if (abs(rawEl) < deadZoneStepSpeed)
        rawEl = 0;

      targetAzSpeed = rawAz;
      targetElSpeed = rawEl;
    }
  } else if (strcmp(type, "FIRE") == 0) {
    if (atoi(values) == 1) {
      digitalWrite(FIRE_PIN, HIGH);
      delay(100); // Blocking delay is OK for fire (it's short and intentional)
      digitalWrite(FIRE_PIN, LOW);
      Serial.println("ACK:FIRE;");
    }
  } else if (strcmp(type, "PID") == 0) {
    // Basic parsing for PID (just ack)
    // We could implement full parsing if needed using strtok
    Serial.print("ACK:PID;"); // Simple ACK to save logic space
    Serial.println();
  } else if (strcmp(type, "MTR") == 0) {
    // MTR parsing - Simplified for robustness
    // Format: MTR:az_max,el_max,deadzone,smoothing,accel,brake;
    // Parsing 6 floats with strtok
    float mtrVals[6];
    int idx = 0;
    char *token = strtok(values, ",");
    while (token != NULL && idx < 6) {
      mtrVals[idx++] = atof(token);
      token = strtok(NULL, ",");
    }

    if (idx == 6) {
      azMotor.setMaxSpeed(mtrVals[0] * 44.44);
      elMotor.setMaxSpeed(mtrVals[1] * 44.44);
      mtrDeadzone = mtrVals[2];
      mtrSmoothing = mtrVals[3];
      mtrAccel = mtrVals[4];
      mtrBrake = mtrVals[5];
      azMotor.setAcceleration(mtrAccel * 44.44);
      elMotor.setAcceleration(mtrAccel * 44.44);
      Serial.println("ACK:MTR;");
    }
  } else if (strcmp(type, "PING") == 0) {
    Serial.println("ACK:PONG;");
  }
}

void sendTelemetry() {
  Serial.print("STS:");
  Serial.print(azMotor.currentPosition());
  Serial.print(",");
  Serial.print(elMotor.currentPosition());
  Serial.print(",");
  Serial.print(lastDistance, 3);
  Serial.println(";");
}
