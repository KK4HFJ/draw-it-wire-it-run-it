// Host stand-in for WiFiClientSecure: keeps the CA certificate so the PubSubClient
// stand-in can hand it to libmosquitto, which then checks the broker's certificate
// and host name just as the ESP32 does.
#pragma once
#include "WiFi.h"
struct WiFiClientSecure : WiFiClient {
  void setCACert(const char *pem) { ca_ = pem; }
};
