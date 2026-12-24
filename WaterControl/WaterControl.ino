// الطبقة الأولى. هذا هو الملف الرئيسي الذي تفتحه في Arduino IDE.
// ابدأ من Config.h لتعديل إعدادات الشبكة واللوحة.
#include <Arduino.h>
#include "Config.h"
#include "Commands.h"
#include "Connectivity.h"
#include "Outputs.h"
#include "Sensor.h"
#include "ITransport.h"
#include "RelayServer.h"
#include "RuntimeConfig.h"
static float distanceCM = -1.0f;
static uint32_t lastRead = 0;

// فلتر اختياري يستخدم آخر ثلاث قراءات صالحة متتالية دون تأخير القياس.
static float filterDistance(float current) {
  if (!Config::MEDIAN_OF_THREE) return current;
  static float a, b;
  static uint8_t count = 0;
  if (current < 0) {
    count = 0;
    return -1.0f;
  }
  float result = current;
  if (count == 2) {
    const float low = a < b ? a : b;
    const float high = a > b ? a : b;
    result = current < low ? low : (current > high ? high : current);
  } else {
    ++count;
  }
  a = b;
  b = current;
  return result;
}

static void handleSensor() {
  const uint32_t now = millis();
  if (now - lastRead < Config::SENSOR_INTERVAL_MS) return;
  lastRead = now;
  distanceCM = filterDistance(Sensor::readCM());
  const bool valid = distanceCM >= 0;
  if (valid) {
    Serial.printf("[SENSOR] %.2f cm | %.3f m\n", distanceCM, distanceCM / 100.0f);
  } else {
    Serial.println("[SENSOR] Invalid measurement");
  }

  // لا تتحكم القراءة بالمضخة أو الصمام. الإرسال اختياري.
  Telemetry data{distanceCM, valid, Outputs::motorOn(), Outputs::valveOn(), now / 1000U};
  Transport::submit(data);
}

void setup() {
  Serial.begin(115200);
  Outputs::begin();
  Sensor::begin();
  Serial.println("\n================================");
  Serial.println("   ESP32 WATER CONTROL SYSTEM");
  Serial.println("================================");
  delay(1000);
Serial.println("===== NEW FIRMWARE VERSION 2 =====");
Serial.printf("Transport Mode: %d\n", TRANSPORT_MODE);
  RuntimeConfig::begin();
  Connectivity::begin();
  Transport::begin();
  RelayServer::begin();
  Commands::printHelp();
  Serial.println("[SYSTEM] Ready");
}

void loop() {

    Connectivity::loop();

    if (!Connectivity::updating()) {

        Commands::handleSerial(distanceCM);

        Outputs::poll();

        RelayServer::loop();

        handleSensor();
    }

    delay(1);
}
