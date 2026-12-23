#pragma once

namespace Outputs {

void begin();

void arm();

void poll();

bool remote(int n, int on);

void setMotor(bool state);

void setValve(bool state);

void stopAll();

bool motorOn();

bool valveOn();

}