#include "RuntimeConfig.h"

#include <Arduino.h>
#include <IPAddress.h>
#include <Preferences.h>
#include <string.h>
#include "Config.h"

namespace RuntimeConfig {
namespace {

constexpr char storageNamespace[] = "water-control";
// Change the key when changing the stored layout.
constexpr char storageKey[] = "settings-v1";
static_assert(sizeof(Settings) == 384, "Unexpected settings layout");

// Set at boot and read by the app and telemetry tasks until the next restart.
Settings active{};

bool readIp(JsonVariantConst value, uint32_t& output) {
  if (value.isUnbound()) return true;
  const JsonString text = value.as<JsonString>();
  IPAddress address;
  if (text.isNull() || text.size() != strlen(text.c_str()) ||
      !address.fromString(text.c_str()) || address.toString() != text.c_str()) return false;
  output = address;
  return true;
}

bool readNumber(JsonVariantConst value, uint32_t& output, uint32_t max) {
  if (value.isUnbound()) return true;
  if (!value.is<uint32_t>()) return false;
  const auto number = value.as<uint32_t>();
  if (number == 0 || number > max) return false;
  output = number;
  return true;
}

template <size_t Size>
bool readText(JsonVariantConst value, char (&output)[Size], size_t min = 0) {
  if (value.isUnbound()) return true;
  const JsonString text = value.as<JsonString>();
  if (text.isNull() || text.size() < min || text.size() >= Size) return false;
  for (size_t i = 0; i < text.size(); ++i) {
    const auto byte = static_cast<unsigned char>(text.c_str()[i]);
    if (byte < 32 || byte == 127) return false;
  }
  memset(output, 0, Size);
  memcpy(output, text.c_str(), text.size());
  return true;
}

bool apply(JsonObjectConst patch, Settings& candidate) {
  if (patch.isNull() || patch.size() == 0) return false;
  size_t remaining = patch.size();
  const auto field = [patch, &remaining](const char* name) {
    const auto value = patch[name];
    if (!value.isUnbound()) --remaining;
    return value;
  };

  if (!readIp(field("server_ip"), candidate.serverIp) ||
      !readNumber(field("server_port"), candidate.serverPort, UINT16_MAX) ||
      !readIp(field("gateway"), candidate.gateway) ||
      !readIp(field("subnet"), candidate.subnet) ||
      !readIp(field("dns1"), candidate.dns1) ||
      !readIp(field("dns2"), candidate.dns2) ||
      !readNumber(field("wifi_retry_ms"), candidate.wifiRetryMs, INT32_MAX) ||
      !readText(field("wifi_ssid"), candidate.wifiSsid, 1) ||
      !readText(field("wifi_password"), candidate.wifiPassword, 8) ||
      !readText(field("api_key"), candidate.apiKey) ||
      !readText(field("api_secret"), candidate.apiSecret) ||
      remaining != 0) return false;

  const size_t passwordLength = strlen(candidate.wifiPassword);
  if (passwordLength == 64 &&
      strspn(candidate.wifiPassword, "0123456789abcdefABCDEF") != passwordLength) {
    return false;
  }
  return (candidate.apiKey[0] == '\0') == (candidate.apiSecret[0] == '\0');
}

}

void begin() {
  IPAddress serverIp;
  serverIp.fromString(Config::SERVER_IP);
  active.serverIp = serverIp;
  active.serverPort = Config::SERVER_PORT;
  active.gateway = IPAddress(Config::GATEWAY);
  active.subnet = IPAddress(Config::SUBNET);
  active.dns1 = IPAddress(Config::DNS1);
  active.dns2 = IPAddress(Config::DNS2);
  active.wifiRetryMs = Config::WIFI_RETRY_MS;
  static_assert(sizeof(Config::SSID) <= sizeof(active.wifiSsid), "SSID too long");
  static_assert(sizeof(Config::WIFI_PASSWORD) <= sizeof(active.wifiPassword), "Wi-Fi password too long");
  static_assert(sizeof(Config::API_KEY) <= sizeof(active.apiKey), "API key too long");
  static_assert(sizeof(Config::API_SECRET) <= sizeof(active.apiSecret), "API secret too long");
  strcpy(active.wifiSsid, Config::SSID);
  strcpy(active.wifiPassword, Config::WIFI_PASSWORD);
  strcpy(active.apiKey, Config::API_KEY);
  strcpy(active.apiSecret, Config::API_SECRET);

  Preferences preferences;
  Settings stored{};
  if (preferences.begin(storageNamespace, true) &&
      preferences.getBytesLength(storageKey) == sizeof(stored) &&
      preferences.getBytes(storageKey, &stored, sizeof(stored)) == sizeof(stored)) {
    active = stored;
  }
}

const Settings& get() { return active; }

Result save(JsonObjectConst patch) {
  Settings candidate = active;
  if (!apply(patch, candidate)) return Result::Invalid;
  if (memcmp(&candidate, &active, sizeof(candidate)) == 0) return Result::Unchanged;

  Preferences preferences;
  if (!preferences.begin(storageNamespace) ||
      preferences.putBytes(storageKey, &candidate, sizeof(candidate)) != sizeof(candidate)) {
    return Result::StorageError;
  }
  return Result::Saved;
}

}
