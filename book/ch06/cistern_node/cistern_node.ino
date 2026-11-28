// cistern_node.ino - an ESP32 that measures a cistern and runs its fill pump.
// PanelWorks book, chapter 6.
//
// Hardware: ESP32 dev board, JSN-SR04T waterproof ultrasonic sensor (TRIG 5, ECHO 18,
// ECHO through a 1k/2k divider: the sensor's echo is 5 V), relay module on GPIO 26
// (GPIO 16 on an ESP32-S3, where 26 belongs to the flash chip)
// switching the well pump's contactor coil.
// Libraries: PubSubClient (Nick O'Leary), Library Manager.
//
// Publishes  home/cistern/telemetry    {"level":62.5,"cm":71,"rssi":-61}  every 10 s, retained
//            home/cistern/pump/state   ON | OFF                          retained, on every change
//            home/cistern/status       online | offline                  retained; offline is the Last Will
//            home/cistern/event        text                              why the pump stopped, refusals
// Listens    home/cistern/pump/cmd     ON | OFF

#include <WiFi.h>
#include <PubSubClient.h>

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h

#if CONFIG_IDF_TARGET_ESP32S3
const int TRIG = 5, ECHO = 18, PUMP = 16;   // S3: GPIO 26 is the flash/PSRAM chip select
#else
const int TRIG = 5, ECHO = 18, PUMP = 26;
#endif
const float EMPTY_CM = 230;      // sensor to water surface when the tank is empty
const float FULL_CM  = 40;       // ... and when it's full (keep 30 cm clear of the sensor)
const float STOP_AT  = 95;       // % : the pump stops itself here, whatever the panel says
const float FULL_AT  = 90;       // % : and won't start again above this (no short cycling)
const unsigned long MAX_RUN_MS = 45UL * 60 * 1000;   // and after 45 minutes, in case the sensor fails

#ifdef MQTT_TLS
#include <WiFiClientSecure.h>
WiFiClientSecure net;     // encrypted, and it checks the broker's certificate against MQTT_CA
#else
WiFiClient net;
#endif
PubSubClient mqtt(net);
bool pumpOn = false;
unsigned long pumpStarted = 0, lastReport = 0, lastTry = 0;
float level = -1;

float readLevel() {
  float best = 0; int good = 0;
  for (int i = 0; i < 5; i++) {                     // five pings, keep the average of the sane ones
    digitalWrite(TRIG, LOW);  delayMicroseconds(5);
    digitalWrite(TRIG, HIGH); delayMicroseconds(20);
    digitalWrite(TRIG, LOW);
    unsigned long us = pulseIn(ECHO, HIGH, 30000);  // 30 ms = no echo
    float cm = us / 58.0;
    if (cm > 20 && cm < 400) { best += cm; good++; }
    delay(60);
  }
  if (good == 0) return -1;                         // sensor fault
  float cm = best / good;
  float pct = (EMPTY_CM - cm) / (EMPTY_CM - FULL_CM) * 100.0;
  return constrain(pct, 0, 100);
}

void setPump(bool on, const char* why) {
  pumpOn = on;
  digitalWrite(PUMP, on ? HIGH : LOW);
  if (on) pumpStarted = millis();
  mqtt.publish("home/cistern/pump/state", on ? "ON" : "OFF", true);
  if (why) mqtt.publish("home/cistern/event", why);
}

void onMessage(char* topic, byte* payload, unsigned int len) {
  String cmd;
  for (unsigned int i = 0; i < len; i++) cmd += (char)payload[i];
  cmd.trim(); cmd.toUpperCase();
  if (String(topic) != "home/cistern/pump/cmd") return;
  if (cmd == "ON") {
    if (level < 0)            { mqtt.publish("home/cistern/event", "Refused: level sensor fault"); setPump(false, nullptr); }
    else if (level >= FULL_AT){ mqtt.publish("home/cistern/event", "Refused: tank is full");       setPump(false, nullptr); }
    else                      setPump(true, "Pump started");
  } else if (cmd == "OFF") {
    setPump(false, "Pump stopped from the panel");
  }
}

void report() {
  if (level < 0) {                                     // don't publish a level we don't have
    mqtt.publish("home/cistern/event", "Level sensor fault");
    return;
  }
  char msg[80];
  snprintf(msg, sizeof msg, "{\"level\":%.1f,\"cm\":%d,\"rssi\":%d}",
           level, (int)(EMPTY_CM - level / 100.0 * (EMPTY_CM - FULL_CM)), WiFi.RSSI());
  mqtt.publish("home/cistern/telemetry", msg, true);   // retained: a panel opening later sees it at once
}

void connectMqtt() {
  // Last Will: if this node drops off the network, the broker publishes "offline" for it
  if (mqtt.connect("cistern-node", MQTT_USER, MQTT_PASS,
                   "home/cistern/status", 0, true, "offline")) {
    mqtt.publish("home/cistern/status", "online", true);
    mqtt.subscribe("home/cistern/pump/cmd");
    mqtt.publish("home/cistern/pump/state", pumpOn ? "ON" : "OFF", true);
  }
}

void setup() {
  pinMode(TRIG, OUTPUT); pinMode(ECHO, INPUT); pinMode(PUMP, OUTPUT);
  digitalWrite(PUMP, LOW);                             // pump off at power-up, always
  Serial.begin(115200);
  WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);      // several access points, one name:
  WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);  // join the strongest, not the first heard
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  WiFi.setSleep(false);   // stay awake: with modem sleep the broker lost the node every few minutes
#ifdef MQTT_TLS
  net.setCACert(MQTT_CA);
#endif
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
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
  // reconnect without blocking: the safety checks below must keep running
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() && millis() - lastTry > 5000) {
    lastTry = millis();
    connectMqtt();
  }
  mqtt.loop();

  if (millis() - lastReport >= 10000 || lastReport == 0) {
    lastReport = millis();
    level = readLevel();
    if (mqtt.connected()) report();
  }

  // the interlocks live here, in the device, and run with or without the network
  if (pumpOn && level >= STOP_AT)                  setPump(false, "Pump stopped: tank full");
  if (pumpOn && level < 0)                         setPump(false, "Pump stopped: level sensor fault");
  if (pumpOn && millis() - pumpStarted > MAX_RUN_MS) setPump(false, "Pump stopped: ran too long");
}
