// fake_esp32_probe.ino - a bare ESP32 that behaves like chapter 12's battery soil probe:
// it really deep-sleeps and wakes, but its soil and battery are pretend.
//
// Every EVERY_S seconds (20 here, so you don't wait five minutes) it wakes, joins Wi-Fi,
// publishes one reading to home/garden/probe5, reads home/garden/probe5/set, and
// sleeps again. The soil dries a little each wake; the battery falls a millivolt or
// two. The built-in LED is on while it's awake: watch how short that is.
//
// Press BOOT while it sleeps to wake it at once. Pull the power and the panel
// should notice within three wakes.
//
// Library: PubSubClient. Put your Wi-Fi and broker details in secrets.h
// (copy secrets.example.h to secrets.h).

#include <WiFi.h>
#include <PubSubClient.h>
#include "esp_sleep.h"

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h

#ifndef LED_BUILTIN
#define LED_BUILTIN 2
#endif

RTC_DATA_ATTR uint32_t wakes = 0;
RTC_DATA_ATTR uint32_t everyS = 20;
RTC_DATA_ATTR int32_t  apChannel = 0;
RTC_DATA_ATTR uint8_t  apBssid[6];
RTC_DATA_ATTR float    soil = 42, batt = 4.10;

#ifdef MQTT_TLS
#include <WiFiClientSecure.h>
WiFiClientSecure net;     // encrypted, and it checks the broker's certificate against MQTT_CA
#else
WiFiClient net;
#endif
PubSubClient mqtt(net);

void sleepNow() {
  digitalWrite(LED_BUILTIN, LOW);
  mqtt.disconnect();
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
  esp_sleep_enable_timer_wakeup((uint64_t)everyS * 1000000ULL);
  esp_sleep_enable_ext0_wakeup(GPIO_NUM_0, 0);
  esp_deep_sleep_start();
}

bool gotSet = false;

void onMessage(char* topic, byte* payload, unsigned int len) {
  char msg[64];
  unsigned int n = len < sizeof msg - 1 ? len : sizeof msg - 1;
  memcpy(msg, payload, n); msg[n] = 0;
  const char* p = strstr(msg, "\"every\"");
  unsigned long v = 0;
  gotSet = true;
  if (p && sscanf(strchr(p, ':') + 1, "%lu", &v) == 1 && v >= 5 && v <= 86400) everyS = v;
}

void setup() {
  unsigned long t0 = millis();
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, HIGH);
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);                      // native USB: don't wait for the PC
#endif
  wakes++;
  bool byButton = esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_EXT0;
  soil = soil - 0.3 + random(-10, 11) / 100.0;   // the pretend bed dries a little
  if (soil < 8) soil = 45;                       // ... until someone waters it
  batt -= 0.0015;

  WiFi.mode(WIFI_STA);
  if (apChannel) WiFi.begin(WIFI_SSID, WIFI_PASS, apChannel, apBssid);
  else {                                    // first wake: find the strongest AP (~2 s more), then remember it
    WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);
    WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
  }
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - t0 > 10000) { apChannel = 0; sleepNow(); }
    delay(20);
  }
  apChannel = WiFi.channel();
  memcpy(apBssid, WiFi.BSSID(), 6);

#ifdef MQTT_TLS
  net.setCACert(MQTT_CA);
#endif
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
  if (!mqtt.connect("soil-probe-5", MQTT_USER, MQTT_PASS)) sleepNow();
  mqtt.subscribe("home/garden/probe5/set");
  unsigned long t1 = millis();                   // the broker sends the retained /set, if any:
  while (!gotSet && millis() - t1 < 500) { mqtt.loop(); delay(5); }   // wait up to half a second

  char msg[120];
  snprintf(msg, sizeof msg, "{\"soil\":%.0f,\"batt\":%.2f,\"wake\":%lu,\"every\":%lu,\"rssi\":%d}",
           soil, batt, (unsigned long)wakes, (unsigned long)everyS, WiFi.RSSI());
  mqtt.publish("home/garden/probe5", msg);
  for (int i = 0; i < 5; i++) { mqtt.loop(); delay(10); }
  Serial.print("Wake ");
  Serial.print((unsigned long)wakes);
  Serial.print(byButton ? " (BOOT)" : "");
  Serial.print(": awake ");
  Serial.print((unsigned long)(millis() - t0));
  Serial.println(" ms");
  sleepNow();
}

void loop() {}
