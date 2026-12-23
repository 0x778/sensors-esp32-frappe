#include "Config.h"
#include "ITransport.h"

#if TRANSPORT_MODE == TRANSPORT_OFF
namespace Transport {
void begin() {}
void submit(const Telemetry&) {}
}

#elif TRANSPORT_MODE == TRANSPORT_HTTP || TRANSPORT_MODE == TRANSPORT_MQTT
#include <Arduino.h>
#include <WiFi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/queue.h>

namespace Transport {
// تنفَّذ عمليات الشبكة في مهمة منفصلة حتى لا ينتظر أمر STOP ردّ السيرفر.
ITransport& selected();
static QueueHandle_t latest = nullptr;

static void worker(void*) {
  ITransport& network = selected();
  uint32_t lastSend = 0;
  bool first = true;
  for (;;) {
    if (WiFi.isConnected()) {
      network.loop();
      uint32_t now = millis();
      Telemetry data;
      if ((first || now - lastSend >= Config::SEND_INTERVAL_MS)
          && xQueueReceive(latest, &data, 0) == pdTRUE) {
        first = false;
        lastSend = now;
        if (!network.send(data)) Serial.println("[TX] Send failed");
      }
    }
    vTaskDelay(pdMS_TO_TICKS(50));
  }
}

void begin() {
  if (Config::TLS && !Config::ROOT_CA[0]) {
    Serial.println("[TX] Set ROOT_CA for TLS");
    return;
  }
#if TRANSPORT_MODE == TRANSPORT_HTTP

  String url = String(Config::FRAPPE_SITE)
             + Config::FRAPPE_PATH;

  if (!url.startsWith(Config::TLS ? "https://" : "http://")) {
    Serial.println("[TX] Invalid URL or TLS configuration");
    return;
  }

  bool hasKey = Config::API_KEY[0] != '\0';
  bool hasSecret = Config::API_SECRET[0] != '\0';

  if (hasKey != hasSecret) {
    Serial.println("[TX] Incomplete API credentials");
    return;
  }

  // if (hasKey) {
    // Serial.println("[TX] Authentication requires HTTPS");
    // return;
  // }

  Serial.println("[TX] HTTP transport ready");
#else
  if (!Config::MQTT_HOST[0] || !Config::MQTT_TOPIC[0] ||
      (!Config::TLS && (Config::MQTT_USER[0] || Config::MQTT_PASSWORD[0])) ||
      (Config::MQTT_PASSWORD[0] && !Config::MQTT_USER[0])) {
    Serial.println("[TX] Check MQTT settings. Auth requires TLS");
    return;
  }
#endif
  if (Config::TLS) configTime(0, 0, "pool.ntp.org", "time.google.com");
  latest = xQueueCreate(1, sizeof(Telemetry));
  if (!latest || xTaskCreate(worker, "telemetry", 10240, nullptr, 1, nullptr) != pdPASS) {
    if (latest) vQueueDelete(latest);
    latest = nullptr;
    Serial.println("[TX] Task unavailable");
  }
}

void submit(const Telemetry& data) {
  if (latest) xQueueOverwrite(latest, &data);
}
}
#else
#error "Select TRANSPORT_OFF, TRANSPORT_HTTP or TRANSPORT_MQTT in Config.h"
#endif
