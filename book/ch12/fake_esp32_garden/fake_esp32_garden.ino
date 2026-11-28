// fake_esp32_garden.ino - a bare ESP32 that behaves like chapter 12's garden node,
// so the irrigation panel can't tell it from the real thing.
//
// Same topics as garden_node.ino, with no sensors and no valves: four zones of
// pretend soil dry out slowly, an open "valve" wets its zone, and the built-in LED
// lights while any valve is open. To keep a demonstration short, a "minute" lasts
// SECONDS_PER_MINUTE real seconds (1 below: a 20-minute zone takes 20 seconds).
// For the same speed on the panel's valve watch, set GARDEN_MINUTE=1 there too.
//
// Press BOOT for a good shower: every zone gets wetter.
//
// Library: PubSubClient (Nick O'Leary). Put your Wi-Fi and broker details in secrets.h
// (copy secrets.example.h to secrets.h).

#include <WiFi.h>
#include <PubSubClient.h>

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h

const float SECONDS_PER_MINUTE = 1;          // 60 for real time

#ifndef LED_BUILTIN
#define LED_BUILTIN 2                        // ESP32 Dev Module boards: the blue LED on GPIO 2
#endif
#ifndef BOOT_PIN                             // ESP32 core 3.x already defines it (also 0)
#define BOOT_PIN 0
#endif

#ifdef MQTT_TLS
#include <WiFiClientSecure.h>
WiFiClientSecure net;     // encrypted, and it checks the broker's certificate against MQTT_CA
#else
WiFiClient net;
#endif
PubSubClient mqtt(net);
float soilPct[4] = {31, 44, 28, 47};
int openZone = 0;
unsigned long openedAt = 0, openFor = 0, lastStep = 0, lastReport = 0, lastTry = 0;

void publishState(int zone, bool on) {
  char topic[40];
  snprintf(topic, sizeof topic, "home/garden/valve/%d/state", zone);
  mqtt.publish(topic, on ? "ON" : "OFF", true);
}

void closeValve(const char* why) {
  if (!openZone) return;
  int z = openZone;
  openZone = 0;
  digitalWrite(LED_BUILTIN, LOW);
  publishState(z, false);
  char msg[60];
  snprintf(msg, sizeof msg, "Valve %d closed: %s", z, why);
  mqtt.publish("home/garden/event", msg);
}

void openValve(int zone, float minutes) {
  if (openZone && openZone != zone) closeValve("one zone at a time");
  if (minutes > 60) minutes = 60;
  openZone = zone;
  openedAt = millis();
  openFor = (unsigned long)(minutes * SECONDS_PER_MINUTE * 1000);
  digitalWrite(LED_BUILTIN, HIGH);
  publishState(zone, true);
  char msg[60];
  snprintf(msg, sizeof msg, "Valve %d open for %g min", zone, minutes);
  mqtt.publish("home/garden/event", msg);
}

void onMessage(char* topic, byte* payload, unsigned int len) {
  int zone = 0;
  if (sscanf(topic, "home/garden/valve/%d/cmd", &zone) != 1 || zone < 1 || zone > 4) return;
  char cmd[24];
  unsigned int n = len < sizeof cmd - 1 ? len : sizeof cmd - 1;
  memcpy(cmd, payload, n); cmd[n] = 0;
  float minutes = 0;
  if (strncasecmp(cmd, "ON", 2) == 0) {
    if (sscanf(cmd + 2, "%f", &minutes) != 1 || minutes <= 0) {
      mqtt.publish("home/garden/event", "Refused: send ON <minutes>");
      return;
    }
    openValve(zone, minutes);
  } else if (strncasecmp(cmd, "OFF", 3) == 0 && openZone == zone) {
    closeValve("from the panel");
  }
}

void report() {
  char msg[100];
  snprintf(msg, sizeof msg, "{\"soil1\":%.1f,\"soil2\":%.1f,\"soil3\":%.1f,\"soil4\":%.1f,\"rssi\":%d}",
           soilPct[0], soilPct[1], soilPct[2], soilPct[3], WiFi.RSSI());
  mqtt.publish("home/garden/telemetry", msg, true);
}

void connectMqtt() {
  if (mqtt.connect("garden-node", MQTT_USER, MQTT_PASS, "home/garden/status", 0, true, "offline")) {
    mqtt.publish("home/garden/status", "online", true);
    for (int z = 1; z <= 4; z++) publishState(z, openZone == z);
    mqtt.subscribe("home/garden/valve/+/cmd");
    Serial.println("Connected to the broker");
  }
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);
  pinMode(BOOT_PIN, INPUT_PULLUP);
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);                  // native USB: don't wait for the PC
#endif
  WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);      // several access points, one name:
  WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);  // join the strongest, not the first heard
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  WiFi.setSleep(false);   // stay awake: with modem sleep the broker lost the node every few minutes
  while (WiFi.status() != WL_CONNECTED) delay(250);
  Serial.print("Pretend garden node at ");
  Serial.println(WiFi.localIP().toString());
#ifdef MQTT_TLS
  net.setCACert(MQTT_CA);
#endif
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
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
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() && millis() - lastTry > 5000) {
    lastTry = millis();
    connectMqtt();
  }
  mqtt.loop();

  static bool wasDown = false;               // BOOT: a good shower
  bool down = bootDown();
  if (down && !wasDown) {
    for (int i = 0; i < 4; i++) soilPct[i] = min(70.0f, soilPct[i] + 25);
    Serial.println("A good shower");
    lastReport = 0;                          // report it straight away
  }
  wasDown = down;

  if (millis() - lastStep >= 2000) {         // the pretend soil, every 2 s
    lastStep = millis();
    for (int i = 0; i < 4; i++) {
      soilPct[i] -= 0.02;                                          // sun and wind
      if (openZone == i + 1) soilPct[i] += 2.0 / SECONDS_PER_MINUTE;  // ~1 % a minute
      soilPct[i] = constrain(soilPct[i], 5, 70);
    }
  }

  if (openZone && millis() - openedAt >= openFor) closeValve("time's up");

  if (mqtt.connected() && (lastReport == 0 || millis() - lastReport >= 5000)) {
    lastReport = millis();
    report();
  }
}
