// garden_node.ino - an ESP32 that reads four soil moisture sensors and opens four
// irrigation valves when the panel says so. PanelWorks book, chapter 12.
//
// Hardware: ESP32 dev board; four capacitive soil moisture sensors (v1.2 or v2.0,
// powered from 3.3 V) on ADC1 pins; a 4-channel relay module switching the valves:
// 12 V DC solenoid valves with a diode across each coil, or 24 V AC sprinkler valves.
// Libraries: PubSubClient (Nick O'Leary), Library Manager.
//
// Publishes  home/garden/telemetry      {"soil1":31,"soil2":44,"soil3":28,"soil4":47,"faults":"","rssi":-61}
//                                       every 30 s, retained; a failed sensor's soilN is left out
//                                       and its number listed in faults, e.g. "faults":"2"
//            home/garden/valve/N/state  ON | OFF               retained, on every change
//            home/garden/status         online | offline       retained; offline is the Last Will
//            home/garden/event          text                   what happened, refusals
// Listens    home/garden/valve/N/cmd    "ON 20" (minutes) | "OFF"
//
// The safety rules live here, not in the panel: one valve at a time, every valve
// closes itself when its minutes are up (60 at most), with or without the network,
// and every valve is closed at power-up.

#include <WiFi.h>
#include <PubSubClient.h>

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h

#if CONFIG_IDF_TARGET_ESP32S3
const int SOIL_PIN[4]  = {4, 5, 6, 7};       // S3: ADC1 is GPIO 1-10
const int VALVE_PIN[4] = {15, 16, 17, 18};
#else
const int SOIL_PIN[4]  = {32, 33, 34, 35};   // ADC1: ADC2 can't be read while Wi-Fi is on
const int VALVE_PIN[4] = {16, 17, 18, 19};
#endif
const bool ACTIVE_LOW = true;                // most blue relay modules switch on a LOW

// Calibrate each sensor: the raw reading in dry air, and standing in a glass of water
const int DRY_RAW[4] = {2900, 2900, 2900, 2900};
const int WET_RAW[4] = {1250, 1250, 1250, 1250};
const float MAX_MINUTES = 60;

#ifdef MQTT_TLS
#include <WiFiClientSecure.h>
WiFiClientSecure net;     // encrypted, and it checks the broker's certificate against MQTT_CA
#else
WiFiClient net;
#endif
PubSubClient mqtt(net);
int openZone = 0;                            // 0 = all closed, else 1-4
unsigned long openedAt = 0, openFor = 0, lastReport = 0, lastTry = 0;

void relay(int zone, bool on) {
  digitalWrite(VALVE_PIN[zone - 1], (on != ACTIVE_LOW) ? HIGH : LOW);
}

void publishState(int zone, bool on) {
  char topic[40];
  snprintf(topic, sizeof topic, "home/garden/valve/%d/state", zone);
  mqtt.publish(topic, on ? "ON" : "OFF", true);
}

void event(const char* text) {
  mqtt.publish("home/garden/event", text);
}

void closeValve(const char* why) {
  if (!openZone) return;
  int z = openZone;
  relay(z, false);
  openZone = 0;
  publishState(z, false);
  char msg[60];
  snprintf(msg, sizeof msg, "Valve %d closed: %s", z, why);
  event(msg);
}

void openValve(int zone, float minutes) {
  if (openZone && openZone != zone) closeValve("one zone at a time");
  if (minutes > MAX_MINUTES) minutes = MAX_MINUTES;
  relay(zone, true);
  openZone = zone;
  openedAt = millis();
  openFor = (unsigned long)(minutes * 60000UL);
  publishState(zone, true);
  char msg[60];
  snprintf(msg, sizeof msg, "Valve %d open for %g min", zone, minutes);
  event(msg);
}

float soil(int i) {                          // 0 % bone dry .. 100 % in water
  long sum = 0;
  for (int n = 0; n < 16; n++) sum += analogRead(SOIL_PIN[i]);
  float raw = sum / 16.0;
  return (DRY_RAW[i] - raw) * 100.0 / (DRY_RAW[i] - WET_RAW[i]);
}

void report() {
  // A reading far outside the calibration isn't dry or wet soil: it's a broken wire,
  // a dead sensor or one pulled out of the ground. Leave it out and name it as a fault,
  // so the panel never waters (or doesn't) on a number that means nothing.
  char msg[160], part[32], faults[8] = "";      // faults: at most "1,2,3,4"
  strcpy(msg, "{");
  for (int i = 0; i < 4; i++) {
    float pct = soil(i);
    if (pct < -10 || pct > 110) {
      snprintf(part, sizeof part, "%s%d", faults[0] ? "," : "", i + 1);
      strcat(faults, part);
    } else {
      snprintf(part, sizeof part, "\"soil%d\":%.0f,", i + 1, constrain(pct, 0, 100));
      strcat(msg, part);
    }
  }
  snprintf(part, sizeof part, "\"faults\":\"%s\",", faults);
  strcat(msg, part);
  snprintf(part, sizeof part, "\"rssi\":%d}", WiFi.RSSI());
  strcat(msg, part);
  mqtt.publish("home/garden/telemetry", msg, true);
}

void onMessage(char* topic, byte* payload, unsigned int len) {
  int zone = 0;
  if (sscanf(topic, "home/garden/valve/%d/cmd", &zone) != 1 || zone < 1 || zone > 4) return;
  char cmd[24];
  unsigned int n = len < sizeof cmd - 1 ? len : sizeof cmd - 1;
  memcpy(cmd, payload, n); cmd[n] = 0;
  float minutes = 0;
  if (strncasecmp(cmd, "ON", 2) == 0) {
    if (sscanf(cmd + 2, "%f", &minutes) != 1 || minutes <= 0) { event("Refused: send ON <minutes>"); return; }
    openValve(zone, minutes);
  } else if (strncasecmp(cmd, "OFF", 3) == 0 && openZone == zone) {
    closeValve("from the panel");
  }
}

void connectMqtt() {
  if (mqtt.connect("garden-node", MQTT_USER, MQTT_PASS, "home/garden/status", 0, true, "offline")) {
    mqtt.publish("home/garden/status", "online", true);
    for (int z = 1; z <= 4; z++) publishState(z, openZone == z);
    mqtt.subscribe("home/garden/valve/+/cmd");
  }
}

void setup() {
  for (int i = 0; i < 4; i++) {
    pinMode(VALVE_PIN[i], OUTPUT);
    relay(i + 1, false);                     // every valve closed at power-up
  }
  analogSetAttenuation(ADC_11db);            // the full 0-3.1 V range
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
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() && millis() - lastTry > 5000) {
    lastTry = millis();
    connectMqtt();
  }
  mqtt.loop();

  // the valve closes on time whether or not the network is there
  if (openZone && millis() - openedAt >= openFor) closeValve("time's up");

  if (mqtt.connected() && (millis() - lastReport >= 30000 || lastReport == 0)) {
    lastReport = millis();
    report();
  }
}
