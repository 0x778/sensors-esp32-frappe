#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>

#include "Config.h"
#include "Outputs.h"
#include "RelayServer.h"
#include "RuntimeConfig.h"

namespace RelayServer {

static WebServer server(80);

static bool running = false;
static bool restarting = false;
static uint32_t restartRequestedAt = 0;

static bool authorize() {
    if (Config::RELAY_KEY[0] && server.header("X-Relay-Key") == Config::RELAY_KEY) {
        return true;
    }
    server.send(403, "text/plain", "Bad key");
    return false;
}

static void receive() {
    if (!authorize()) return;

    // Read JSON body

    String body = server.arg("plain");

    JsonDocument doc;

    if (body.length() > 128 ||
        deserializeJson(doc, body.c_str()) ||
        !doc["relay"].is<int>() ||
        !doc["on"].is<int>()) {

        return server.send(
            400,
            "text/plain",
            "Invalid JSON"
        );
    }

    // Extract values

    int n = doc["relay"].as<int>();

    int on = doc["on"].as<int>();

    // Validate command

    if (n < 1 || n > 7 ||
        (on != 0 && on != 1)) {

        return server.send(
            400,
            "text/plain",
            "Invalid command"
        );
    }

    // Execute command

    if (!Outputs::remote(n, on)) {

        return server.send(
            409,
            "text/plain",
            "Type ARM"
        );
    }

    // Success without response body

    server.send(204, "text/plain", "");
}

static void receiveConfig() {
    if (!authorize()) return;

    String contentType = server.header("Content-Type");
    const int parameter = contentType.indexOf(';');
    if (parameter >= 0) contentType.remove(parameter);
    contentType.trim();
    if (!contentType.equalsIgnoreCase("application/json")) {
        server.send(415, "text/plain", "Expected application/json");
        return;
    }

    const String body = server.arg("plain");
    if (body.length() > 4096) {
        server.send(413, "text/plain", "Configuration body is too large");
        return;
    }
    JsonDocument doc;
    if (deserializeJson(doc, body)) {
        server.send(400, "text/plain", "Invalid JSON");
        return;
    }

    const auto result = RuntimeConfig::save(doc.as<JsonObjectConst>());
    if (result == RuntimeConfig::Result::Invalid) {
        server.send(400, "text/plain", "Invalid configuration fields");
        return;
    }
    if (result == RuntimeConfig::Result::StorageError) {
        server.send(500, "text/plain", "Could not save configuration");
        return;
    }

    server.send(204, "text/plain", "");
    if (result == RuntimeConfig::Result::Saved) {
        restartRequestedAt = millis();
        restarting = true;
    }
}

// ================= SERVER SETUP =================

void begin() {

    const char* headers[] = {
        "X-Relay-Key",
        "Content-Type"
    };

    server.collectHeaders(headers, 2);

    server.on(
        Config::RELAY_PATH,
        HTTP_POST,
        receive
    );
    server.on(Config::CONFIG_PATH, HTTP_POST, receiveConfig);
}

// ================= SERVER LOOP =================

void loop() {
    if (restarting) {
        if (uint32_t(millis() - restartRequestedAt) >= 250) {
            Outputs::stopAll();
            ESP.restart();
        }
        return;
    }

    if (!WiFi.isConnected()) {

        if (running) {

            server.stop();

            Outputs::stopAll();

            running = false;
        }

        return;
    }

    if (!running) {

        server.begin();

        running = true;

        Serial.print("[RELAY] http://");

        Serial.print(WiFi.localIP());

        Serial.println(Config::RELAY_PATH);
    }

    server.handleClient();
}

}
