// fake_esp32_cistern.ino - a bare ESP32 pretending to be cistern_node.ino.
// No sensor, no relay: the level is simulated. Same topics, same JSON, same Last Will,
// same interlocks, so the panel can't tell the difference.
// The built-in LED (GPIO 2 on most dev boards) lights while the "pump" runs.

#include <WiFi.h>
#include <PubSubClient.h>

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h
const float STOP_AT = 95;
const float FULL_AT = 90;   // won't start again above this

#ifdef MQTT_TLS
#include <WiFiClientSecure.h>
WiFiClientSecure net;     // encrypted, and it checks the broker's certificate against MQTT_CA
#else
WiFiClient net;
#endif
PubSubClient mqtt(net);
float level = 48;
bool pumpOn = false;
unsigned long lastReport = 0, lastTry = 0;

void setPump(bool on, const char* why) {
  pumpOn = on;
  digitalWrite(2, on ? HIGH : LOW);
  mqtt.publish("home/cistern/pump/state", on ? "ON" : "OFF", true);
  if (why) mqtt.publish("home/cistern/event", why);
}

void onMessage(char* topic, byte* payload, unsigned int len) {
  String cmd;
  for (unsigned int i = 0; i < len; i++) cmd += (char)payload[i];
  cmd.trim(); cmd.toUpperCase();
  if (cmd == "ON") {
    if (level >= FULL_AT) { mqtt.publish("home/cistern/event", "Refused: tank is full"); setPump(false, nullptr); }
    else setPump(true, "Pump started");
  } else if (cmd == "OFF") setPump(false, "Pump stopped from the panel");
}

void setup() {
  pinMode(2, OUTPUT);
#ifdef RGB_BUILTIN
  rgbLedWrite(RGB_BUILTIN, 0, 0, 0);   // S3 boards: the RGB LED can power up lit; switch it off
#endif
  WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);      // several access points, one name:
  WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);  // join the strongest, not the first heard
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  WiFi.setSleep(false);   // stay awake: with modem sleep the broker lost the node every few minutes
#ifdef MQTT_TLS
  net.setCACert(MQTT_CA);
#endif
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
  randomSeed(esp_random());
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
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() && millis() - lastTry > 5000) {
    lastTry = millis();
    if (mqtt.connect("fake-cistern", MQTT_USER, MQTT_PASS, "home/cistern/status", 0, true, "offline")) {
      mqtt.publish("home/cistern/status", "online", true);
      mqtt.subscribe("home/cistern/pump/cmd");
      mqtt.publish("home/cistern/pump/state", pumpOn ? "ON" : "OFF", true);
    }
  }
  mqtt.loop();
  if (millis() - lastReport < 2000) return;
  lastReport = millis();
  level += (pumpOn ? 2.0 : 0) - 0.15 + random(-10, 11) / 100.0;
  level = constrain(level, 0, 100);
  if (pumpOn && level >= STOP_AT) setPump(false, "Pump stopped: tank full");
  char msg[80];
  snprintf(msg, sizeof msg, "{\"level\":%.1f,\"cm\":%d,\"rssi\":%d}",
           level, (int)(230 - level / 100 * 190), WiFi.RSSI());
  mqtt.publish("home/cistern/telemetry", msg, true);
}
