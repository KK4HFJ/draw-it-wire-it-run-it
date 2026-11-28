// fake_esp32_gx.ino - a bare ESP32 that answers Modbus TCP like a Victron GX
// (Cerbo GX / Venus GX), so chapter 11's off-grid panel can't tell it from the
// real thing.
//
// It serves the GX's system registers (holding registers 800-866) on port 502,
// as Unit-ID 100 does on a real GX, with an off-grid system behind them: 3.2 kW of
// solar, a 48 V / 10 kWh battery, house loads with a well pump that cycles, and a
// 3 kW generator on relay 1 (register 806, which the panel writes). A simulated
// day passes in 10 minutes, starting at 07:30, the same as PanelWorks' own
// pretend GX (python -m panelworks --simulator solar_battery).
//
// Press BOOT to make the generator "fail": relay 1 still switches, but the
// generator produces nothing, so the panel's GenFault alarm can be tested.
// Press again to fix it.
//
// Library: "modbus-esp8266" by Alexander Emelianov (the same as chapter 7).
// Put your Wi-Fi details in secrets.h (copy secrets.example.h), then set GX_HOST
// to the address it prints and
// GX_PORT to 502.

#include <WiFi.h>
#include <ModbusIP_ESP8266.h>

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h

#ifndef BOOT_PIN               // ESP32 core 3.x already defines it (also 0)
#define BOOT_PIN 0
#endif

const float DAY_SECONDS = 600;      // one simulated day, in real seconds
const float CAPACITY_WH = 10240;    // 51.2 V x 200 Ah

ModbusIP mb;
float soc = 55, simClock = 7.5 * 3600, cloud = 1.0, pumpT = 0;
bool  genBroken = false;
uint32_t lastStep = 0, lastShown = 0;

uint16_t s16(float v) { return (uint16_t)(int16_t)lround(v); }   // signed -> register

void stepPhysics(float dt) {
  float speed = 86400.0 / DAY_SECONDS;
  simClock += dt * speed;
  float h = fmod(simClock / 3600.0, 24.0);
  cloud = constrain(cloud + random(-40, 41) / 1000.0, 0.35, 1.0);
  float sun = (h > 6 && h < 20) ? sin(PI * (h - 6) / 14) : 0;
  float pv = 3200 * pow(max(0.0f, sun), 1.4f) * cloud;
  pumpT = fmod(pumpT + dt, 75);                                    // a well pump every 75 s
  float ac = 170 + ((long)(simClock / 900) % 5 < 2 ? 120 : 0) + (h >= 18 && h < 23 ? 320 : 0)
           + (pumpT < 20 ? 900 : 0) + random(-15, 16);
  float dc = 35 + random(-3, 4);
  float gen = (mb.Hreg(806) == 1 && !genBroken) ? 3000 : 0;
  float batt = pv * 0.97 + gen - ac / 0.92 - dc;
  if (soc >= 100 && batt > 0) { pv = max(0.0f, pv - batt / 0.97f); batt = 0; }   // full: back the PV off
  if (soc <= 3 && batt < 0)   { ac = 0; batt = 0; }                               // empty: loads off
  soc = constrain(soc + batt * dt * speed / 3600 / CAPACITY_WH * 100, 0, 100);
  float volts = 47.6 + 6.4 * soc / 100 + (batt / 50) * 0.012;
  int state = batt > 20 ? 1 : batt < -20 ? 2 : 0;
  float ttg = state == 2 ? (CAPACITY_WH * soc / 100) / -batt * 3600 / 100 : 0;

  mb.Hreg(817, (uint16_t)ac);
  mb.Hreg(823, s16(gen));
  mb.Hreg(840, (uint16_t)(volts * 10));
  mb.Hreg(841, s16(batt / volts * 10));
  mb.Hreg(842, s16(batt));
  mb.Hreg(843, (uint16_t)lround(soc));
  mb.Hreg(844, state);
  mb.Hreg(846, (uint16_t)min(65535.0f, ttg));
  mb.Hreg(850, (uint16_t)pv);
  mb.Hreg(851, s16(pv / max(volts, 1.0f) * 10));
  mb.Hreg(860, s16(dc));
}

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);  // native USB: don't wait for the PC
#endif
  pinMode(BOOT_PIN, INPUT_PULLUP);
  WiFi.mode(WIFI_STA);
  WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);      // several access points, one name:
  WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);  // join the strongest, not the first heard
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  WiFi.setSleep(false);   // stay awake: with modem sleep the broker lost the node every few minutes
  while (WiFi.status() != WL_CONNECTED) delay(250);
  mb.server();                                // Modbus TCP, port 502
  mb.addHreg(800, 0, 67);                     // 800-866, as on a GX
  stepPhysics(0.01);
  lastStep = millis();
  Serial.print("Pretend Victron GX on ");
  Serial.print(WiFi.localIP().toString());
  Serial.println(":502 (Modbus TCP). A day takes 10 minutes.");
}

// BOOT is a real contact and it bounces: believe a change only once it has lasted 50 ms.
bool bootDown() {
  static bool stable = false, last = false;
  static unsigned long since = 0;
  bool now = digitalRead(BOOT_PIN) == LOW;
  if (now != last) { last = now; since = millis(); }
  else if (now != stable && millis() - since >= 50) stable = now;
  return stable;
}

// Rejoin Wi-Fi if it's been gone 15 s. An access point that changes channel, reboots or
// updates its firmware disconnects everyone (reason 8, "AP left"), and the ESP32 core
// doesn't rejoin by itself after that kind of disconnect.
void keepWiFi() {
  static unsigned long lostAt = 0;
  if (WiFi.status() == WL_CONNECTED) lostAt = 0;
  else if (!lostAt) lostAt = millis();
  else if (millis() - lostAt > 15000) { WiFi.reconnect(); lostAt = millis(); }
}

void loop() {
  keepWiFi();
  mb.task();                                  // answer the panel
  if (millis() - lastStep >= 500) {
    stepPhysics((millis() - lastStep) / 1000.0);
    lastStep = millis();
  }
  static bool wasDown = false;                // BOOT: break or mend the generator
  bool down = bootDown();
  if (down && !wasDown) {
    genBroken = !genBroken;
    Serial.println(genBroken ? "Generator BROKEN: relay works, no power" : "Generator fixed");
  }
  wasDown = down;
  if (millis() - lastShown >= 12500) {        // every half simulated hour
    lastShown = millis();
    long h = (long)(simClock / 3600) % 24, m = (long)(simClock / 60) % 60;
    Serial.print(h); Serial.print(":"); Serial.print(m < 10 ? "0" : ""); Serial.print(m);
    Serial.print("  PV "); Serial.print(mb.Hreg(850));
    Serial.print(" W  load "); Serial.print(mb.Hreg(817));
    Serial.print(" W  SOC "); Serial.print(mb.Hreg(843));
    Serial.println(mb.Hreg(806) == 1 ? " %  generator on" : " %  generator off");
  }
}
