#pragma once
#include <stdint.h>
#include <stdio.h>

struct Telemetry {
  float distanceCM;
  bool sensorValid;
  bool motorOn;
  bool valveOn;
  uint32_t uptimeSeconds;
bool toFrappeJson(char* buffer, size_t capacity) const {

    if (!sensorValid) {
        return false;
    }

    int n = snprintf(
        buffer,
        capacity,
        "{\"distance_cm\":%.2f}",
        distanceCM
    );

    return n > 0 && static_cast<size_t>(n) < capacity;
}
  // نرسل null بدلاً من رقم مضلل إذا فشل القياس.
  bool toJson(char* buffer, size_t capacity) const {
    char distance[20] = "null";
    if (sensorValid) snprintf(distance, sizeof(distance), "%.2f", distanceCM);
    int n = snprintf(buffer, capacity,
        "{\"distance_cm\":%s,\"sensor_valid\":%s,\"motor_on\":%s,"
        "\"valve_on\":%s,\"uptime_s\":%lu}",
        distance, sensorValid ? "true" : "false", motorOn ? "true" : "false",
        valveOn ? "true" : "false", static_cast<unsigned long>(uptimeSeconds));
    return n > 0 && static_cast<size_t>(n) < capacity;
  }
};
