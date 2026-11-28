// soil_probe.ino - one soil moisture sensor on its own battery-powered ESP32, for a bed
// too far from the garden node to run a cable. PanelWorks book, chapter 12.
//
// It sleeps. Every EVERY_S seconds it wakes, powers the sensor, takes a reading,
// joins Wi-Fi, publishes one message, and goes back to deep sleep. Awake for a second
// or two in every five minutes is what makes a battery last.
//
// Hardware: ESP32 board with low sleep current (a bare dev board's USB chip and LEDs
// can draw more asleep than the ESP32 itself); a capacitive soil sensor (TLC555) powered
// from SENSOR_PWR, so it draws nothing while the ESP32 sleeps; a LiPo or LiFePO4 cell
// with a 100k/100k divider from the battery to BATT_PIN.
// Libraries: PubSubClient (Nick O'Leary).
//
// Publishes  home/garden/probe5   {"soil":38,"batt":3.92,"wake":1234,"every":300,"rssi":-70}
//            not retained: a reading the panel sees should be a fresh one
// Reads      home/garden/probe5/set   {"every":600}   retained, read at each wake
//            (a sleeping node can't be told anything; it asks when it wakes)

#include <WiFi.h>
#include <PubSubClient.h>
#include "esp_sleep.h"

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h

#if CONFIG_IDF_TARGET_ESP32S3
const int SOIL_PIN = 4, BATT_PIN = 5, SENSOR_PWR = 6;     // ADC1 on an S3
#else
const int SOIL_PIN = 32, BATT_PIN = 33, SENSOR_PWR = 25;  // ADC1 on a classic ESP32
#endif
const int DRY_RAW = 2900, WET_RAW = 1250;  // calibrate: in air, and in a glass of water

// RTC memory survives deep sleep (not a power cut): the wake count, the interval,
// and where the access point was last time, so the next join skips the scan
RTC_DATA_ATTR uint32_t wakes = 0;
RTC_DATA_ATTR uint32_t everyS = 300;
RTC_DATA_ATTR int32_t  apChannel = 0;
RTC_DATA_ATTR uint8_t  apBssid[6];

#ifdef MQTT_TLS
#include <WiFiClientSecure.h>
WiFiClientSecure net;     // encrypted, and it checks the broker's certificate against MQTT_CA
#else
WiFiClient net;
#endif
PubSubClient mqtt(net);

void sleepNow() {
  mqtt.disconnect();
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
  esp_sleep_enable_timer_wakeup((uint64_t)everyS * 1000000ULL);
  esp_sleep_enable_ext0_wakeup(GPIO_NUM_0, 0);   // BOOT wakes it early, for testing
  esp_deep_sleep_start();                        // never returns: the next wake starts at setup()
}

bool gotSet = false;

void onMessage(char* topic, byte* payload, unsigned int len) {   // the retained /set
  char msg[64];
  unsigned int n = len < sizeof msg - 1 ? len : sizeof msg - 1;
  memcpy(msg, payload, n); msg[n] = 0;
  const char* p = strstr(msg, "\"every\"");
  unsigned long v = 0;
  gotSet = true;
  if (p && sscanf(strchr(p, ':') + 1, "%lu", &v) == 1 && v >= 5 && v <= 86400) everyS = v;
}

void setup() {
  wakes++;
  pinMode(SENSOR_PWR, OUTPUT);
  digitalWrite(SENSOR_PWR, HIGH);                // power the sensor only while awake
  delay(200);                                    // let its oscillator settle
  long sum = 0;
  for (int i = 0; i < 16; i++) sum += analogRead(SOIL_PIN);
  digitalWrite(SENSOR_PWR, LOW);
  float raw = sum / 16.0;
  float pct = (DRY_RAW - raw) * 100.0 / (DRY_RAW - WET_RAW);
  float batt = analogReadMilliVolts(BATT_PIN) * 2 / 1000.0;   // the divider halves it

  WiFi.mode(WIFI_STA);
  if (apChannel) WiFi.begin(WIFI_SSID, WIFI_PASS, apChannel, apBssid);   // straight there
  else {                                    // first wake: find the strongest AP (~2 s more), then remember it
    WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);
    WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
  }
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - t0 > 10000) { apChannel = 0; sleepNow(); }   // give up; scan next time
    delay(20);
  }
  apChannel = WiFi.channel();
  memcpy(apBssid, WiFi.BSSID(), 6);

#ifdef MQTT_TLS
  net.setCACert(MQTT_CA);
#endif
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
  if (!mqtt.connect("soil-probe-5", MQTT_USER, MQTT_PASS)) sleepNow();   // try again next wake
  mqtt.subscribe("home/garden/probe5/set");
  unsigned long t1 = millis();                   // the broker sends the retained /set, if any:
  while (!gotSet && millis() - t1 < 500) { mqtt.loop(); delay(5); }   // wait up to half a second

  char msg[120];
  if (pct < -10 || pct > 110)       // far outside the calibration: a broken wire, not dry soil
    snprintf(msg, sizeof msg, "{\"fault\":\"soil sensor\",\"batt\":%.2f,\"wake\":%lu,\"every\":%lu,\"rssi\":%d}",
             batt, (unsigned long)wakes, (unsigned long)everyS, WiFi.RSSI());
  else
    snprintf(msg, sizeof msg, "{\"soil\":%.0f,\"batt\":%.2f,\"wake\":%lu,\"every\":%lu,\"rssi\":%d}",
             constrain(pct, 0, 100), batt, (unsigned long)wakes, (unsigned long)everyS, WiFi.RSSI());
  mqtt.publish("home/garden/probe5", msg);
  for (int i = 0; i < 5; i++) { mqtt.loop(); delay(10); }                // let it go out
  sleepNow();
}

void loop() {}                                   // never reached
