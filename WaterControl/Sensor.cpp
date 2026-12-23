#include <Arduino.h>
#include "Config.h"
#include "Sensor.h"

namespace Sensor {
using namespace Config;
void begin() {
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);
  Serial.println("[SENSOR] Initialized");
}

float readCM() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(5);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(20);
  digitalWrite(TRIG_PIN, LOW);

  const unsigned long duration = pulseIn(ECHO_PIN, HIGH, TIMEOUT_US);
  if (duration == 0) return -1.0f;
  // زمن الذهاب والعودة بالميكروثانية، لذلك نقسم على اثنين.
  const float cm = (duration * 0.0343f) / 2.0f;
  if (cm < MIN_DISTANCE_CM || cm > MAX_DISTANCE_CM) return -1.0f;
  return cm;
}
}
