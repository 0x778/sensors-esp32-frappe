#include "Config.h"
#if TRANSPORT_MODE == TRANSPORT_MQTT
#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include "ITransport.h"

namespace Transport {
class MqttTransport final : public ITransport {
  WiFiClient plain;
  WiFiClientSecure secure;
  PubSubClient mqtt;
  uint32_t lastTry = 0;
  bool attempted = false;

 public:
  MqttTransport() {
    if (Config::TLS) {
      secure.setCACert(Config::ROOT_CA);
      mqtt.setClient(secure);
    } else {
      mqtt.setClient(plain);
    }
    mqtt.setServer(Config::MQTT_HOST, Config::MQTT_PORT);
    mqtt.setSocketTimeout(3);
  }

  void loop() override {
    if (mqtt.connected()) {
      mqtt.loop();
      return;
    }
    const uint32_t now = millis();
    if (attempted && now - lastTry < 10000U) return;
    attempted = true;
    lastTry = now;
    String id = String("tank-") + WiFi.macAddress();
    id.replace(":", "");
    const bool ok = Config::MQTT_USER[0]
        ? mqtt.connect(id.c_str(), Config::MQTT_USER, Config::MQTT_PASSWORD)
        : mqtt.connect(id.c_str());
    Serial.printf("[MQTT] %s (state %d)\n", ok ? "Connected" : "Retry later", mqtt.state());
  }

  bool send(const Telemetry& data) override {
    // نشر القياسات فقط. لا توجد أوامر تشغيل من الشبكة.
    char json[160];
    return mqtt.connected() && data.toJson(json, sizeof(json))
           && mqtt.publish(Config::MQTT_TOPIC, json);
  }
};

ITransport& selected() {
  static MqttTransport instance;
  return instance;
}
}
#endif
