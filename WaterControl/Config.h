#pragma once
#include <stdint.h>

// ابدأ هنا. عدّل كلمتي المرور محلياً ولا تشارك الملف بعد ذلك.
namespace Config {

constexpr char SSID[] = "Prosite_Diwan";
constexpr char WIFI_PASSWORD[] = "Felix@prosite$";
constexpr char OTA_HOSTNAME[] = "esp32-ota";
constexpr char OTA_PASSWORD[] = "CHANGE_OTA_PASSWORD";

// ================= FRAPPE SERVER =================
constexpr char SERVER_IP[] = "192.168.88.48";
constexpr uint16_t SERVER_PORT = 8000;
constexpr char FRAPPE_PATH[] = "/api/method/sensors.api.receive_ultrasound";
constexpr char RELAY_PATH[] = "/api/method/relay";
constexpr char CONFIG_PATH[] = "/api/method/config";
constexpr char RELAY_KEY[] = "ahmed";

// ================= AUTHENTICATION =================
constexpr char API_KEY[] = "92009be20be4729";
constexpr char API_SECRET[] = "ad55b2ccee91177";
constexpr bool TLS = false;

// constexpr uint8_t LOCAL_IP[] = {10, 42, 0, 73};
// constexpr uint8_t GATEWAY[] = {10, 42, 0, 1};
// constexpr uint8_t SUBNET[] = {255, 255, 255, 0};
// constexpr uint8_t DNS1[] = {10, 42, 0, 1};
// constexpr uint8_t DNS2[] = {8, 8, 8, 8};
constexpr uint8_t LOCAL_IP[] = {192, 168, 88, 73};
constexpr uint8_t GATEWAY[] = {192, 168, 88, 1};
constexpr uint8_t SUBNET[] = {255, 255, 255, 0};
constexpr uint8_t DNS1[] = {192, 168, 88, 1};
constexpr uint8_t DNS2[] = {8, 8, 8, 8};
constexpr uint32_t WIFI_RETRY_MS = 15000;

constexpr int TRIG_PIN = 18;
constexpr int ECHO_PIN = 19;
constexpr int MOTOR_PIN = 25;
constexpr int VALVE_PIN = 26;
// true يعني أن المستوى LOW يشغّل الريليه.
constexpr bool MOTOR_ACTIVE_LOW = true;
constexpr bool VALVE_ACTIVE_LOW = true;

constexpr float MIN_DISTANCE_CM = 23.0f;
constexpr float MAX_DISTANCE_CM = 500.0f;
constexpr uint32_t TIMEOUT_US = 45000;
constexpr uint32_t SENSOR_INTERVAL_MS = 500;
constexpr bool MEDIAN_OF_THREE = false;  // true لتقليل أثر القراءات الشاذة
}

// الإرسال الخارجي اختياري. اختر وضعاً واحداً فقط.
#define TRANSPORT_OFF  0
#define TRANSPORT_HTTP 1
#define TRANSPORT_MQTT 2
#define TRANSPORT_MODE TRANSPORT_HTTP
namespace Config {
constexpr uint32_t SEND_INTERVAL_MS = 5000;
constexpr char HTTP_URL[] = "";  // رابط POST كاملاً، بما فيه مسار Frappe إن استُخدم
constexpr char MQTT_HOST[] = ""; // اسم المضيف أو عنوان IP فقط
constexpr char MQTT_TOPIC[] = "home/tank/telemetry";

// للاستخدام المشفّر ضع شهادة الجذر بصيغة PEM وغيّر TLS إلى true.
// constexpr bool TLS = false;
constexpr char ROOT_CA[] = "";
constexpr uint16_t MQTT_PORT = TLS ? 8883 : 1883;
// بيانات المصادقة الاختيارية تُستخدم فقط مع TLS.
constexpr char HTTP_AUTH[] = ""; // Authorization، مثلاً token key:secret
constexpr char MQTT_USER[] = "";
constexpr char MQTT_PASSWORD[] = "";
}
