#include "Config.h"
#if TRANSPORT_MODE == TRANSPORT_HTTP
#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include "ITransport.h"
#include "RuntimeConfig.h"

namespace Transport {
class HttpTransport final : public ITransport {
public:
  void loop() override {}  // اتصال مستقل لكل POST

  bool send(const Telemetry& data) override {
    char json[160];
    if (!data.toFrappeJson(json, sizeof(json))) return false;
    const auto& settings = RuntimeConfig::get();
    const String host = IPAddress(settings.serverIp).toString();
    WiFiClient plain;
    WiFiClientSecure secure;
    WiFiClient& client = Config::TLS ? static_cast<WiFiClient&>(secure) : plain;
    if (Config::TLS) secure.setCACert(Config::ROOT_CA);
    HTTPClient http;
    Serial.printf("[HTTP] URL: %s://%s:%u%s\n", Config::TLS ? "https" : "http",
                  host.c_str(), settings.serverPort, Config::FRAPPE_PATH);
    Serial.println("[HTTP] JSON:");
    Serial.println(json);
    http.setConnectTimeout(3000);
    http.setTimeout(3000);
    if (!http.begin(client, host, settings.serverPort, Config::FRAPPE_PATH, Config::TLS)) return false;
    http.addHeader("Content-Type", "application/json");
    if (settings.apiKey[0] && settings.apiSecret[0]) {
      String authorization = String("token ")
                             + settings.apiKey
                             + ":"
                             + settings.apiSecret;

      http.addHeader("Authorization", authorization);
    }

    const int status = http.POST(String(json));

    if (status > 0) {

        String response = http.getString();

        Serial.println("[HTTP] Response:");

        Serial.println(response);

    } else {

        Serial.println(http.errorToString(status));
    }

    http.end();

    Serial.printf("[HTTP] POST: %d\n", status);

    return status >= 200 && status < 300;
  }
};

ITransport& selected() {

    static HttpTransport instance;

    return instance;
}

}

#endif
