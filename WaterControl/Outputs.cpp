#include <Arduino.h>
#include "Config.h"
#include "Outputs.h"

namespace Outputs {

using namespace Config;

// Relay GPIO mapping
static const int pins[] = {
    MOTOR_PIN,  // Relay 1
    VALVE_PIN,  // Relay 2
    27,         // Relay 3
    32,         // Relay 4
    33,         // Relay 5
    21,         // Relay 6
    22          // Relay 7
};

static bool state[7] = {};

static bool armed = false;

static uint32_t lastCommand = 0;

// ================= RELAY CONTROL =================

static void setRelay(int n, bool on) {

    bool low = n == 1 ? MOTOR_ACTIVE_LOW :
               n == 2 ? VALVE_ACTIVE_LOW : true;

    digitalWrite(
        pins[n - 1],
        (low ? !on : on) ? HIGH : LOW
    );

    state[n - 1] = on;

    Serial.printf(
        "[RELAY %d] %s\n",
        n,
        on ? "ON" : "OFF"
    );
}

// ================= INITIALIZATION =================

void begin() {

    armed = false;

    for (int n = 1; n <= 7; n++) {

        pinMode(pins[n - 1], OUTPUT);

        setRelay(n, false);
    }
}

// ================= STOP ALL =================

void stopAll() {

    armed = false;

    for (int n = 1; n <= 7; n++) {
        setRelay(n, false);
    }
}

// ================= ENABLE REMOTE =================

void arm() {

    lastCommand = millis();

    armed = true;

    Serial.println("[REMOTE] ARMED");
}

// ================= SAFETY TIMEOUT =================

void poll() {

    // if (armed && millis() - lastCommand >= 15000UL) {

    //     stopAll();

    //     Serial.println("[REMOTE] Timeout. Type ARM");
    // }
}

// ================= REMOTE COMMAND =================

bool remote(int n, int on) {

    poll();

    if (
      // !armed ||
        n < 1 ||
        n > 7 ||
        (on != 0 && on != 1)) {

        return false;
    }

    setRelay(n, on == 1);

    // lastCommand = millis();

    return true;
}

// ================= OLD FUNCTIONS =================

void setMotor(bool s) {
    setRelay(1, s);
}

void setValve(bool s) {
    setRelay(2, s);
}

bool motorOn() {
    return state[0];
}

bool valveOn() {
    return state[1];
}

}