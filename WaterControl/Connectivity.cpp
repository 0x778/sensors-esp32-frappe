#include <Arduino.h>
#include <WiFi.h>
#include <ArduinoOTA.h>
#include "Connectivity.h"
#include "Config.h"
#include "Outputs.h"

namespace Connectivity {
using namespace Config;
static bool configured = false;
static bool online = false;
static bool ready = false;
static bool inUpdate = false;
static uint32_t lastTry = 0;

bool updating() { return inUpdate; }
bool otaReady() { return ready && !inUpdate; }

static void setupOTA() {
  if (!OTA_PASSWORD[0] || strcmp(OTA_PASSWORD, "CHANGE_OTA_PASSWORD") == 0) {
    Serial.println("[OTA] Disabled. Set OTA_PASSWORD in Config.h");
    return;
  }
  ArduinoOTA.setHostname(OTA_HOSTNAME);
  ArduinoOTA.setPassword(OTA_PASSWORD);
  ArduinoOTA.onStart([]() {
    inUpdate = true;
    Outputs::stopAll();
    Serial.println("[OTA] Update started");
  });
  ArduinoOTA.onEnd([]() {
    Serial.println("\n[OTA] Update completed");
    // تبقى المخارج متوقفة حتى إعادة التشغيل.
  });
  ArduinoOTA.onProgress([](unsigned int done, unsigned int total) {
    if (total) Serial.printf("[OTA] Progress: %u%%\r",
        static_cast<unsigned int>(uint64_t(done) * 100 / total));
  });
  ArduinoOTA.onError([](ota_error_t error) {
    Outputs::stopAll();
    inUpdate = false;
    Serial.printf("\n[OTA] Error: %u\n", static_cast<unsigned int>(error));
  });
  ArduinoOTA.begin();
  ready = true;
  Serial.println("[OTA] Ready");
}

void begin() {
  if (!WIFI_PASSWORD[0] || strcmp(WIFI_PASSWORD, "YOUR_WIFI_PASSWORD") == 0) {
    Serial.println("[WIFI] Offline. Set WIFI_PASSWORD in Config.h");
    return;
  }
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  if (!WiFi.config(IPAddress(LOCAL_IP), IPAddress(GATEWAY), IPAddress(SUBNET),
                   IPAddress(DNS1), IPAddress(DNS2))) {
    Serial.println("[WIFI] Static IP configuration failed");
    return;
  }
  configured = true;
  Serial.println("[WIFI] Static IP configured");
  WiFi.onEvent([](WiFiEvent_t event, WiFiEventInfo_t info) {
    if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
      Serial.printf("[WIFI] Disconnect reason: %d\n", info.wifi_sta_disconnected.reason);
    }
  });
  Serial.println("[WIFI] Connecting...");
  lastTry = millis();
  WiFi.begin(SSID, WIFI_PASSWORD);
}

void loop() {
  if (!configured) return;
  if (!WiFi.isConnected()) {
    if (online) {
      if (ready) ArduinoOTA.end();
      ready = online = false;
      Serial.println("[WIFI] Disconnected");
    }
    if (uint32_t(millis() - lastTry) >= WIFI_RETRY_MS) {
      lastTry = millis();
      Serial.println("[WIFI] Reconnecting...");
      WiFi.reconnect();
    }
    return;
  }

  if (!online) {
    online = true;
    Serial.println("[WIFI] Connected");
    Serial.print("[WIFI] IP Address: ");
    Serial.println(WiFi.localIP());
    Serial.print("[WIFI] Gateway: ");
    Serial.println(WiFi.gatewayIP());
    Serial.print("[WIFI] MAC Address: ");
    Serial.println(WiFi.macAddress());
    Serial.print("[WIFI] RSSI: ");
    Serial.println(WiFi.RSSI());
    setupOTA();
  }
  if (ready) ArduinoOTA.handle();
}

void printStatus() {
  Serial.printf("WiFi       : %s\n", online ? "CONNECTED" : "DISCONNECTED");
  Serial.print("IP Address : ");
  if (online) Serial.println(WiFi.localIP());
  else Serial.println("0.0.0.0");
  Serial.printf("OTA        : %s\n", otaReady() ? "READY" : "OFFLINE");
}
}
