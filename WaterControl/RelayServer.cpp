#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>

#include "Config.h"
#include "Outputs.h"
#include "RelayServer.h"

namespace RelayServer {

static WebServer server(80);

static bool running = false;

// ================= RECEIVE COMMAND =================

static void receive() {

    // Authentication

    if (!Config::RELAY_KEY[0] ||
        server.header("X-Relay-Key") != Config::RELAY_KEY) {

        return server.send(
            403,
            "text/plain",
            "Bad key"
        );
    }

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

// ================= SERVER SETUP =================

void begin() {

    const char* headers[] = {
        "X-Relay-Key"
    };

    server.collectHeaders(headers, 1);

    server.on(
        Config::RELAY_PATH,
        HTTP_POST,
        receive
    );
}

// ================= SERVER LOOP =================

void loop() {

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