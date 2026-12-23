#pragma once
#include "Telemetry.h"

// طبقة مشتركة تسمح بتبديل طريقة الإرسال من ملف الإعدادات.
class ITransport {
 public:
  virtual ~ITransport() = default;
  virtual bool send(const Telemetry& data) = 0;
  virtual void loop() = 0;
};

namespace Transport {
void begin();
void submit(const Telemetry& data);
}
