// Host stand-in for the HX711 library (bogde): the "load" in pounds comes from the file
// named in FAKE_HX711_FILE (re-read every reading, so a test can change it), else 0.
#pragma once
#include "Arduino.h"
#include <cstdio>
class HX711 {
 public:
  void begin(int, int, int = 128) {}
  bool is_ready() { usleep(100000); return true; }          // about 10 readings a second
  void set_scale(float s) { scale_ = s; }
  void tare(int = 10) { offset_ = load(); }
  float get_units(int = 1) { return load() - offset_; }
 private:
  float load() {
    const char *p = getenv("FAKE_HX711_FILE");
    float lb = 0;
    if (p) { FILE *f = fopen(p, "r"); if (f) { if (fscanf(f, "%f", &lb) != 1) lb = 0; fclose(f); } }
    return lb;
  }
  float scale_ = 1, offset_ = 0;
};
