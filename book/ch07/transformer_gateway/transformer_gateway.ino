// transformer_gateway.ino - an ESP32 Modbus gateway for transformer temperatures.
//
// RTU in:  four RS-485 temperature meters, unit IDs 1-4, 9600 8E1, temperature x10
//          in holding register 2 (function 03). One MAX485 module.
// TCP out: the gateway's own registers on Modbus TCP port 502, for the panel:
//
//   hr 0-3    temperature of T1-T4, C x10, signed
//   hr 10-13  meter status: 0 OK, 1 not answering (after 3 misses in a row)
//   hr 20     fans start at this temperature, C x10 (read/write; 30.0-100.0 only)
//   hr 30     heartbeat: counts up once per full scan of the meters
//   co 0-3    fan relay for T1-T4 (the gateway decides; read only)
//   co 10     override: the panel sets it to run every fan
//
// The fans run when a transformer reaches the start temperature, stop 5.0 C below
// it, and run whenever a meter isn't answering: if you can't see it, cool it.
//
// Libraries (Library Manager): "ModbusMaster" by Doc Walker,
//                              "modbus-esp8266" by Alexander Emelianov (runs on ESP32 too)
//
// Wiring: MAX485 RO -> GPIO 21, DI -> GPIO 22, DE and RE together -> GPIO 4;
//         A and B to the meters' A and B. Fan relays on GPIO 25, 26, 27 and 33.
// ESP32-S3: RO -> 16, DI -> 17 (as on the fake meters), fans on 5, 6, 7 and 15.

#include <WiFi.h>
#include <ModbusMaster.h>
#include <ModbusIP_ESP8266.h>

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h

#if CONFIG_IDF_TARGET_ESP32S3
#define RX_PIN   16                    // S3: there's no GPIO 22
#define TX_PIN   17
#else
#define RX_PIN   21
#define TX_PIN   22
#endif
#define DIR_PIN  4            // MAX485 DE + RE: HIGH to talk, LOW to listen
#define METERS   4
#define TEMP_REG 2            // where the meters keep the temperature
#if CONFIG_IDF_TARGET_ESP32S3
const uint8_t FAN_PIN[METERS] = {5, 6, 7, 15};    // S3: no 25; 26, 27 flash; 33 PSRAM
#else
const uint8_t FAN_PIN[METERS] = {25, 26, 27, 33};
#endif

#define HR_TEMP      0
#define HR_STATUS    10
#define HR_FANSTART  20
#define HR_BEAT      30
#define CO_FAN       0
#define CO_OVERRIDE  10
#define FAN_HYST     50       // fans stop 5.0 C below the start temperature
#define MISSES       3        // missed replies before a meter counts as dead

ModbusMaster meter[METERS];   // one per meter: unit IDs 1-4
ModbusIP     tcp;
uint8_t      misses[METERS];
bool         fanOn[METERS];
uint16_t     fanStart = 650;  // 65.0 C

// The MAX485 must talk only while we send. No delays here: they would only
// slow every reading down.
void preTransmission()  { digitalWrite(DIR_PIN, HIGH); }
void postTransmission() { digitalWrite(DIR_PIN, LOW); }

void setup() {
  Serial.begin(115200);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(DIR_PIN, LOW);
  for (uint8_t i = 0; i < METERS; i++) {
    pinMode(FAN_PIN[i], OUTPUT);
    digitalWrite(FAN_PIN[i], HIGH);          // fans on until we've seen a reading
    fanOn[i] = true;
    misses[i] = MISSES;                      // "not answering" until it answers
  }

  Serial2.begin(9600, SERIAL_8E1, RX_PIN, TX_PIN);
  for (uint8_t i = 0; i < METERS; i++) {
    meter[i].begin(i + 1, Serial2);          // unit ID 1, 2, 3, 4
    meter[i].preTransmission(preTransmission);
    meter[i].postTransmission(postTransmission);
  }

  WiFi.mode(WIFI_STA);
  WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);      // several access points, one name:
  WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);  // join the strongest, not the first heard
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  WiFi.setSleep(false);   // stay awake: with modem sleep the broker lost the node every few minutes
  while (WiFi.status() != WL_CONNECTED) delay(250);
  Serial.print("Gateway at ");
  Serial.println(WiFi.localIP().toString());

  tcp.server();                              // Modbus TCP, port 502
  tcp.addHreg(HR_TEMP, 0, METERS);
  tcp.addHreg(HR_STATUS, 1, METERS);
  tcp.addHreg(HR_FANSTART, fanStart);
  tcp.addHreg(HR_BEAT, 0);
  tcp.addCoil(CO_FAN, true, METERS);
  tcp.addCoil(CO_OVERRIDE, false);
}

void readMeter(uint8_t i) {
  uint8_t result = meter[i].readHoldingRegisters(TEMP_REG, 1);    // function 03
  if (result == meter[i].ku8MBSuccess) {
    int16_t t = (int16_t)meter[i].getResponseBuffer(0);
    // back from the dead (or just started): decide the fan afresh
    if (misses[i] >= MISSES) fanOn[i] = t >= fanStart;
    tcp.Hreg(HR_TEMP + i, (uint16_t)t);
    misses[i] = 0;
  } else if (misses[i] < MISSES) {
    misses[i]++;
  }
  tcp.Hreg(HR_STATUS + i, misses[i] >= MISSES ? 1 : 0);
}

void checkFanStart() {
  uint16_t v = tcp.Hreg(HR_FANSTART);
  if (v == fanStart) return;
  if (v >= 300 && v <= 1000) fanStart = v;   // the panel changed it, and it's sensible
  else tcp.Hreg(HR_FANSTART, fanStart);      // nonsense: put the old value back
}

void runFans() {
  bool override = tcp.Coil(CO_OVERRIDE);
  for (uint8_t i = 0; i < METERS; i++) {
    int16_t t   = (int16_t)tcp.Hreg(HR_TEMP + i);
    bool  dead  = tcp.Hreg(HR_STATUS + i) == 1;
    if (dead || override || t >= fanStart)  fanOn[i] = true;
    else if (t <= fanStart - FAN_HYST)      fanOn[i] = false;   // in between: no change
    digitalWrite(FAN_PIN[i], fanOn[i] ? HIGH : LOW);
    tcp.Coil(CO_FAN + i, fanOn[i]);
  }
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
  tcp.task();                                // answer the panel

  static uint8_t  next = 0;
  static uint32_t lastRead = 0;
  if (millis() - lastRead >= 250) {          // one meter every 250 ms: all four each second
    lastRead = millis();
    readMeter(next);
    next = (next + 1) % METERS;
    if (next == 0) tcp.Hreg(HR_BEAT, tcp.Hreg(HR_BEAT) + 1);
  }

  checkFanStart();
  runFans();
}
