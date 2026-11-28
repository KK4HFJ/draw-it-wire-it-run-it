// Host stand-in for the Arduino core, so ESP32 sketches compile and run on the PC
// for testing. Serial2 talks to a file descriptor (a pty) given in FAKE_FD.
#pragma once
#define ESP_ARDUINO_VERSION_MAJOR 3   // the core the book uses

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <unistd.h>
#include <fcntl.h>
#include <time.h>
#include <signal.h>
#define PI 3.14159265358979
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define SERIAL_8N1 0x800001c
#define SERIAL_8E1 0x800001e
#define HEX 16
using std::lround; using std::sin; using std::cos;
struct String : std::string {           // Arduino's String: the few methods the sketches use
  using std::string::string;
  String() {}
  String(const std::string &s) : std::string(s) {}
  void trim() { size_t a = find_first_not_of(" \t\r\n"), b = find_last_not_of(" \t\r\n");
                *this = a == npos ? String() : String(substr(a, b - a + 1)); }
  void toUpperCase() { for (auto &c : *this) c = (char)toupper((unsigned char)c); }
  long toInt() const { return atol(c_str()); }
};
typedef uint8_t byte;
uint32_t millis();
uint32_t micros();
void delay(uint32_t ms);
inline void delayMicroseconds(uint32_t) {}
inline unsigned long pulseIn(int, int, unsigned long = 1000000) { return 0; }   // no echo
void pinMode(int, int);
void digitalWrite(int, int);
int digitalRead(int);
long random(long lo, long hi);
inline void randomSeed(unsigned long s) { srand((unsigned)s); }
inline uint32_t esp_random() { return (uint32_t)rand(); }
#include <strings.h>
#define ADC_11db 3
int analogRead(int pin);
int analogReadMilliVolts(int pin);      // FAKE_MV, or 1960 (a 3.92 V cell through a 1:2 divider)                 // FAKE_ADC, or mid-scale
inline void analogSetAttenuation(int) {}
class HardwareSerial {
 public:
  int fd = -1;
  explicit HardwareSerial(int f) : fd(f) {}
  void begin(unsigned long, uint32_t = 0, int = -1, int = -1) {}
  int available();
  int read();
  size_t write(const uint8_t *b, size_t n) { return ::write(fd, b, n); }
  size_t write(uint8_t b) { return ::write(fd, &b, 1); }
  void flush() {}
  void setTimeout(unsigned long) {}
  template <typename T> void print(T v) { std::string s = toStr(v); ::write(fd, s.data(), s.size()); }
  template <typename T> void println(T v) { print(v); ::write(fd, "\r\n", 2); }
  void println() { ::write(fd, "\r\n", 2); }
  operator bool() { return true; }
 private:
  int peeked = -1;
  static std::string toStr(const char *s) { return s; }
  static std::string toStr(char *s) { return s; }
  static std::string toStr(const std::string &s) { return s; }
  static std::string toStr(const String &s) { return s; }
  template <typename T> static std::string toStr(T v) { return std::to_string(v); }
};
// as the ESP32 core 3.x Arduino.h provides them
using std::min;
using std::max;
#ifndef constrain
#define constrain(amt, low, high) ((amt) < (low) ? (low) : ((amt) > (high) ? (high) : (amt)))
#endif
#ifndef PI
#define PI 3.1415926535897932384626433832795
#endif
extern HardwareSerial Serial, Serial2;
typedef HardwareSerial Stream;
uint32_t fakeStartMs();
