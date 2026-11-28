// Host stand-in for the ESP32 WiFi library: always connected.
#pragma once
#include "Arduino.h"
#define WIFI_STA 1
#define WL_CONNECTED 3
#define WIFI_OFF 0
enum wifi_scan_method_t { WIFI_FAST_SCAN, WIFI_ALL_CHANNEL_SCAN };
enum wifi_sort_method_t { WIFI_CONNECT_AP_BY_SIGNAL, WIFI_CONNECT_AP_BY_SECURITY };
struct IPAddress {
  uint32_t addr = 0x7F000001;                    // host byte order; 127.0.0.1
  IPAddress() {}
  explicit IPAddress(uint32_t a) : addr(a) {}
  String toString() const {
    char b[20]; snprintf(b, sizeof b, "%u.%u.%u.%u", addr >> 24, (addr >> 16) & 255, (addr >> 8) & 255, addr & 255);
    return b;
  }
};
struct WiFiClass {
  void mode(int) {}
  void begin(const char *, const char *, int32_t = 0, const uint8_t * = nullptr) {}
  void setScanMethod(wifi_scan_method_t) {}
  bool setSleep(bool) { return true; }
  void setSortMethod(wifi_sort_method_t) {}
  int32_t channel() { return 6; }
  uint8_t *BSSID() { static uint8_t b[6] = {2, 0, 0, 0, 0, 1}; return b; }
  bool disconnect(bool = false) { return true; }
  int status() { return WL_CONNECTED; }
  bool reconnect() { return true; }
  IPAddress localIP() { return IPAddress(); }
  int RSSI() { return -60; }
};
static WiFiClass WiFi;

struct WiFiClient { const char *ca_ = nullptr; };   // ca_ is set by WiFiClientSecure
