// hx711_scale_head.ino - a real scale head for the bench: a load cell, an HX711
// amplifier board and an ESP32, sending the same line as a truck-scale indicator,
//     ST,GS,+0012340lb
// so the chapter 14 weighbridge panel reads it as it would the real thing.
//
// Wiring: load cell to the HX711 (E+ red, E- black, A- white, A+ green on most cells);
// HX711 VCC 3.3 V, GND, DT to DOUT_PIN, SCK to SCK_PIN.
// Library: "HX711" by Bogdan Necula (bogde), Library Manager.
//
// Calibrating, once: set CAL to 1, upload, and note the reading with nothing on it,
// then with a known weight on (say a 5 lb bag of flour): CAL = (with - without) / 5.
// Press BOOT at any time to zero the scale (tare).
//
// A bench load cell weighs pounds, not trucks, so this plays weighbridge: MODEL_FACTOR
// 10000 turns a 4 lb toy truck into 40,000 lb, in 20 lb steps like the real thing.
// For an honest bench scale in whole pounds, set MODEL_FACTOR and DIVISION to 1.

#include <HX711.h>      // "HX711 Arduino Library" by Bogdan Necula (not Rob Tillaart's "HX711")

#if CONFIG_IDF_TARGET_ESP32S3
const int DOUT_PIN = 4, SCK_PIN = 5;
#else
const int DOUT_PIN = 16, SCK_PIN = 4;
#endif
#ifndef BOOT_PIN
#define BOOT_PIN 0
#endif

const float CAL = 2280.0;                // raw units per lb: from calibration, above
const float MODEL_FACTOR = 10000;        // 10000 plays weighbridge; 1 for real pounds
const long  CAPACITY = 120000;           // lb, after MODEL_FACTOR: above this, OL
const float DIVISION = 20;              // lb: the steps the reading moves in
const int   STABLE_READINGS = 5;         // this many in a row within one division = stable

HX711 cell;
long history[STABLE_READINGS];
int filled = 0;

void setup() {
  pinMode(BOOT_PIN, INPUT_PULLUP);
  Serial.begin(9600);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);              // native USB: don't wait for the PC
#endif
  cell.begin(DOUT_PIN, SCK_PIN);
  cell.set_scale(CAL);
  cell.tare(20);                         // whatever's on it at power-up is zero
}

void loop() {
  if (digitalRead(BOOT_PIN) == LOW) {    // BOOT: zero it now
    cell.tare(20);
    filled = 0;
    delay(300);
  }
  if (!cell.is_ready()) return;          // the HX711 has a new reading about 10 times a second
  long w = lround(cell.get_units(2) * MODEL_FACTOR / DIVISION) * DIVISION;

  for (int i = STABLE_READINGS - 1; i > 0; i--) history[i] = history[i - 1];
  history[0] = w;
  if (filled < STABLE_READINGS) filled++;
  bool stable = filled == STABLE_READINGS;
  for (int i = 1; i < filled && stable; i++)
    if (labs(history[i] - w) > DIVISION) stable = false;   // more than one step apart

  const char* status = labs(w) > CAPACITY ? "OL" : (stable ? "ST" : "US");
  char out[32];
  snprintf(out, sizeof out, "%s,GS,%+08ldlb", status, w);
  Serial.println(out);
}
