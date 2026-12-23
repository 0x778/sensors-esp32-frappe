#include <Arduino.h>
#include "Commands.h"
#include "Connectivity.h"
#include "Outputs.h"

namespace Commands {
void printHelp() {
  Serial.println("\n========= COMMANDS =========");
  Serial.println("MOTOR ON\nMOTOR OFF\nVALVE ON\nVALVE OFF");
Serial.println("ARM\nSTOP\nSTATUS\nHELP");
  Serial.println("============================\n");
}

static void printStatus(float distanceCM) {
  Serial.println("\n================================");
  Serial.println("       SYSTEM STATUS");
  Serial.println("================================");
  Connectivity::printStatus();
  Serial.printf("Motor      : %s\n", Outputs::motorOn() ? "ON" : "OFF");
  Serial.printf("Valve      : %s\n", Outputs::valveOn() ? "ON" : "OFF");
  Serial.printf("Sensor     : %s\n", distanceCM >= 0 ? "VALID" : "INVALID");
  if (distanceCM >= 0) Serial.printf("Distance   : %.2f cm\n", distanceCM);
  Serial.printf("Uptime     : %lu seconds\n", millis() / 1000UL);
  Serial.println("================================\n");
}

static void processCommand(String& command, float distanceCM) {
  command.trim();
  command.toUpperCase();
  if (command.length() == 0) return;
  if      (command == "MOTOR ON")  Outputs::setMotor(true);
  else if (command == "MOTOR OFF") Outputs::setMotor(false);
  else if (command == "VALVE ON")  Outputs::setValve(true);
  else if (command == "VALVE OFF") Outputs::setValve(false);
  else if (command == "ARM") Outputs::arm();
  else if (command == "STOP")      Outputs::stopAll();
  else if (command == "STATUS")    printStatus(distanceCM);
  else if (command == "HELP")      printHelp();
  else {
    Serial.println("[SYSTEM] Unknown command");
    Serial.println("Type HELP for available commands");
  }
}

void handleSerial(float distanceCM) {
  static String command;
  static bool overflow = false;
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (!overflow && command.length()) processCommand(command, distanceCM);
      command = "";
      overflow = false;
    } else if (!overflow) {
      if (command.length() < 64) command += c;
      else {
        overflow = true;
        command = "";
        Serial.println("[SYSTEM] Command too long");
      }
    }
  }
}
}
