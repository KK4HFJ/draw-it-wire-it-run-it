// bench_meter.ino - temperature and current, one JSON line a second.
// PanelWorks book, chapter 5.
//   DS18B20 on pin 2 (4.7k pull-up to 5 V / 3.3 V)
//   ACS712-5A current sensor output on A0 (Uno/Nano). ESP32: see the book.
// Libraries: OneWire, DallasTemperature (Library Manager).

#include <OneWire.h>
#include <DallasTemperature.h>

OneWire bus(2);
DallasTemperature probe(&bus);

const float VREF = 5.0;          // ADC reference on an Uno or Nano
const float ZERO_V = 2.5;        // ACS712 output at 0 A
const float V_PER_AMP = 0.185;   // ACS712-5A: 185 mV per amp

float readAmps() {
  long sum = 0;
  for (int i = 0; i < 200; i++) sum += analogRead(A0);   // average out the noise
  float volts = (sum / 200.0) * VREF / 1023.0;
  return (volts - ZERO_V) / V_PER_AMP;
}

void setup() {
  Serial.begin(115200);
  probe.begin();
  probe.setWaitForConversion(false);
  probe.requestTemperatures();
}

void loop() {
  static unsigned long last = 0;
  if (millis() - last < 1000) return;
  last = millis();

  float tempC = probe.getTempCByIndex(0);
  probe.requestTemperatures();               // start the next one; ready in 750 ms

  // No snprintf("%f") here: the AVR's printf has no floating point.
  Serial.print("{\"temp\":");  Serial.print(tempC, 1);
  Serial.print(",\"amps\":");  Serial.print(readAmps(), 2);
  Serial.println("}");
}
