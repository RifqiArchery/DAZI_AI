
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

// ==========================================
// DAZI AI ROBOT - ESP32 PCA9685 CONTROLLER
// ==========================================

// I2C Configuration
#define SDA_PIN 21
#define SCL_PIN 22

// PCA9685 Configuration
#define PCA9685_ADDRESS 0x40
#define SERVO_FREQ 50

Adafruit_PWMServoDriver pwm =
    Adafruit_PWMServoDriver(PCA9685_ADDRESS);

// Servo channels
#define CH_MOUTH  0
#define CH_EYE_H  1
#define CH_EYE_V  2
#define CH_NECK_H 3
#define CH_NECK_V 4

// Servo configuration
#define SERVO_MIN_US 500
#define SERVO_MAX_US 2500

#define MIN_ANGLE 0
#define MAX_ANGLE 180

// Smooth movement
#define SMOOTH_INTERVAL 15
#define SMOOTH_STEP 1

// Servo index
enum ServoIndex {
    MOUTH = 0,
    EYE_H,
    EYE_V,
    NECK_H,
    NECK_V,
    SERVO_COUNT
};

// Channel mapping
const uint8_t servoChannels[SERVO_COUNT] = {
    CH_MOUTH,
    CH_EYE_H,
    CH_EYE_V,
    CH_NECK_H,
    CH_NECK_V
};

// Servo positions
int currentAngle[SERVO_COUNT] = {
    90, 90, 90, 90, 90
};

int targetAngle[SERVO_COUNT] = {
    90, 90, 90, 90, 90
};

// Serial buffer
String serialBuffer = "";

unsigned long lastSmoothUpdate = 0;


// ==========================================
// SERVO FUNCTIONS
// ==========================================

int limitAngle(int angle) {
    return constrain(angle, MIN_ANGLE, MAX_ANGLE);
}

uint16_t angleToPulse(int angle) {
    angle = limitAngle(angle);

    int pulse = map(
        angle,
        0,
        180,
        SERVO_MIN_US,
        SERVO_MAX_US
    );

    return (uint16_t)(
        pulse * SERVO_FREQ * 4096UL / 1000000UL
    );
}

void writeServo(uint8_t index, int angle) {
    if (index >= SERVO_COUNT) return;

    angle = limitAngle(angle);

    uint16_t pulse = angleToPulse(angle);

    pwm.setPWM(
        servoChannels[index],
        0,
        pulse
    );
}

void setTarget(uint8_t index, int angle) {
    if (index >= SERVO_COUNT) return;

    targetAngle[index] = limitAngle(angle);
}

void setAllTargets(int angle) {
    angle = limitAngle(angle);

    for (int i = 0; i < SERVO_COUNT; i++) {
        targetAngle[i] = angle;
    }
}


// ==========================================
// SMOOTH SERVO MOVEMENT
// ==========================================

void updateServos() {
    unsigned long now = millis();

    if (now - lastSmoothUpdate < SMOOTH_INTERVAL) {
        return;
    }

    lastSmoothUpdate = now;

    for (int i = 0; i < SERVO_COUNT; i++) {

        if (currentAngle[i] < targetAngle[i]) {
            currentAngle[i] += SMOOTH_STEP;
        }
        else if (currentAngle[i] > targetAngle[i]) {
            currentAngle[i] -= SMOOTH_STEP;
        }

        if (currentAngle[i] != targetAngle[i]) {
            writeServo(i, currentAngle[i]);
        }
    }
}


// ==========================================
// SERIAL COMMAND HANDLER
// ==========================================

void processCommand(String command) {
    command.trim();

    if (command.length() == 0) return;

    int separator = command.indexOf(',');

    String name;
    int angle = 0;

    if (separator >= 0) {
        name = command.substring(0, separator);
        String value = command.substring(separator + 1);
        value.trim();

        if (value.length() == 0) return;

        angle = value.toInt();
    } else {
        name = command;
    }

    name.trim();
    name.toUpperCase();

    if (name == "M") {
        setTarget(MOUTH, angle);
    }
    else if (name == "EX") {
        setTarget(EYE_H, angle);
    }
    else if (name == "EY") {
        setTarget(EYE_V, angle);
    }
    else if (name == "NX") {
        setTarget(NECK_H, angle);
    }
    else if (name == "NY") {
        setTarget(NECK_V, angle);
    }
    else if (name == "ALL") {
        setAllTargets(angle);
    }
    else if (name == "STATUS") {
        Serial.print("STATUS");

        Serial.print(",M=");
        Serial.print(currentAngle[MOUTH]);

        Serial.print(",EX=");
        Serial.print(currentAngle[EYE_H]);

        Serial.print(",EY=");
        Serial.print(currentAngle[EYE_V]);

        Serial.print(",NX=");
        Serial.print(currentAngle[NECK_H]);

        Serial.print(",NY=");
        Serial.println(currentAngle[NECK_V]);
    }

    // Tidak ada log TARGET agar Serial tetap bersih.
}


// ==========================================
// SERIAL READER
// ==========================================

void readSerial() {
    while (Serial.available() > 0) {

        char incoming = Serial.read();

        if (incoming == '\n') {
            processCommand(serialBuffer);
            serialBuffer = "";
        }
        else if (incoming != '\r') {

            if (serialBuffer.length() < 64) {
                serialBuffer += incoming;
            } else {
                serialBuffer = "";
            }
        }
    }
}


// ==========================================
// SETUP
// ==========================================

void setup() {
    Serial.begin(115200);

    Wire.begin(SDA_PIN, SCL_PIN);

    pwm.begin();
    pwm.setPWMFreq(SERVO_FREQ);

    delay(300);

    // Initialize all servos at 90 degrees
    for (int i = 0; i < SERVO_COUNT; i++) {
        currentAngle[i] = 90;
        targetAngle[i] = 90;

        writeServo(i, 90);
    }

    lastSmoothUpdate = millis();
}


// ==========================================
// MAIN LOOP
// ==========================================

void loop() {
    readSerial();
    updateServos();
}
