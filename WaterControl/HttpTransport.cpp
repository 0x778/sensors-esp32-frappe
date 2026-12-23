#include "Config.h"
#if TRANSPORT_MODE == TRANSPORT_HTTP
#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include "ITransport.h"
#include <ArduinoJson.h>
#include "Outputs.h"

namespace Transport {
class HttpTransport final : public ITransport {
public:
  void loop() override {}  // اتصال مستقل لكل POST

  bool send(const Telemetry& data) override {
    char json[160];
    if (!data.toFrappeJson(json, sizeof(json))) return false;
    String url = String(Config::FRAPPE_SITE)
                 + Config::FRAPPE_PATH;
    WiFiClient plain;
    WiFiClientSecure secure;
    WiFiClient& client = Config::TLS ? static_cast<WiFiClient&>(secure) : plain;
    if (Config::TLS) secure.setCACert(Config::ROOT_CA);
    HTTPClient http;
    Serial.println("[HTTP] URL:");
    Serial.println(url);

    Serial.println("[HTTP] JSON:");
    Serial.println(json);
    http.setConnectTimeout(3000);
    http.setTimeout(3000);
    if (!http.begin(client, url)) return false;
    http.addHeader("Content-Type", "application/json");
    if (Config::API_KEY[0] && Config::API_SECRET[0]) {

      if ( Config::TLS || !url.startsWith("http://")) {
        Serial.println("[HTTP] Credentials require HTTPS");
        http.end();
        return false;
      }

      String authorization = String("token ")
                             + Config::API_KEY
                             + ":"
                             + Config::API_SECRET;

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