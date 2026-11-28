// Runs a sketch on the PC: setup() once, loop() forever. SIGUSR1 "presses" BOOT (GPIO 0)
// for 200 ms. Serial2 is the fd in FAKE_FD; Serial (the console) goes to stderr.
#include "Arduino.h"
#include <poll.h>
#include <setjmp.h>
#include <errno.h>
static struct timespec t0;
static volatile int bootPressedUntil = 0;
static int pins[64];
HardwareSerial Serial(2), Serial2(-1);
static uint64_t nowUs() {
  struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
  return (uint64_t)(t.tv_sec - t0.tv_sec) * 1000000 + (t.tv_nsec - t0.tv_nsec) / 1000;
}
uint32_t millis() { return nowUs() / 1000 + fakeStartMs(); }
uint32_t fakeStartMs() { static uint32_t s = getenv("FAKE_START_MS") ? atol(getenv("FAKE_START_MS")) : 0; return s; }
uint32_t micros() { return (uint32_t)nowUs(); }
void delay(uint32_t ms) { usleep(ms * 1000); }
void pinMode(int p, int m) { pins[p & 63] = (m == INPUT_PULLUP) ? HIGH : LOW; }
void digitalWrite(int p, int v) { pins[p & 63] = v; }
int digitalRead(int p) { if (p == 0) return (int)(nowUs() / 1000) < bootPressedUntil ? LOW : HIGH; return pins[p & 63]; }
int analogReadMilliVolts(int) { return getenv("FAKE_MV") ? atoi(getenv("FAKE_MV")) : 1960; }
int analogRead(int) { return getenv("FAKE_ADC") ? atoi(getenv("FAKE_ADC")) : 2075; }
long random(long lo, long hi) { return lo + rand() % (hi - lo); }
int HardwareSerial::available() {
  struct pollfd pf = {fd, POLLIN, 0};
  return poll(&pf, 1, 0) > 0 && (pf.revents & POLLIN) ? 1 : 0;
}
int HardwareSerial::read() { uint8_t b; return ::read(fd, &b, 1) == 1 ? b : -1; }
static void onUsr1(int) {                     // BOOT held for FAKE_BOOT_MS (200 by default)
  bootPressedUntil = nowUs() / 1000 + (getenv("FAKE_BOOT_MS") ? atoi(getenv("FAKE_BOOT_MS")) : 200);
}
static jmp_buf wakeJump;
static uint64_t sleepUs = 0;
static int wakeCause = 0;                      // 0 power-on, 2 BOOT, 4 timer
void esp_sleep_enable_timer_wakeup(uint64_t us) { sleepUs = us; }
int esp_sleep_get_wakeup_cause_int() { return wakeCause; }
[[noreturn]] void esp_deep_sleep_start_impl() {
  fprintf(stderr, "[deep sleep %.1f s]\n", sleepUs / 1e6);
  struct timespec req = {(time_t)(sleepUs / 1000000), (long)(sleepUs % 1000000) * 1000}, rem;
  wakeCause = 4;
  while (nanosleep(&req, &rem) != 0) {
    if (errno == EINTR && (int)(nowUs() / 1000) < bootPressedUntil) { wakeCause = 2; break; }
    req = rem;
  }
  clock_gettime(CLOCK_MONOTONIC, &t0);         // millis() starts again from 0, as after a real wake
  longjmp(wakeJump, 1);
}
void setup(); void loop();
int main() {
  clock_gettime(CLOCK_MONOTONIC, &t0);
  Serial2.fd = atoi(getenv("FAKE_FD") ? getenv("FAKE_FD") : "0");
  Serial.fd = atoi(getenv("FAKE_CONSOLE_FD") ? getenv("FAKE_CONSOLE_FD") : "2");   // e.g. a pty, to be a USB port
  signal(SIGUSR1, onUsr1);
  setjmp(wakeJump);
  setup();
  for (;;) { loop(); usleep(200); }
}
