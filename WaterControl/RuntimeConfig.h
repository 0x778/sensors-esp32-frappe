#pragma once

#include <ArduinoJson.h>
#include <stdint.h>

namespace RuntimeConfig {

struct Settings {
  uint32_t serverIp;
  uint32_t serverPort;
  uint32_t gateway;
  uint32_t subnet;
  uint32_t dns1;
  uint32_t dns2;
  uint32_t wifiRetryMs;
  char wifiSsid[33];
  char wifiPassword[65];
  char apiKey[129];
  char apiSecret[129];
};

enum class Result { Invalid, Unchanged, Saved, StorageError };

void begin();
const Settings& get();
Result save(JsonObjectConst patch);

}
