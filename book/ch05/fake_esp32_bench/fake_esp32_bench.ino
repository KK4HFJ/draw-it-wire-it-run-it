// fake_esp32_bench.ino - a bare ESP32 pretending to be bench_meter.ino.
// No sensors needed. Same JSON lines, same speed, so the panel can't tell.
//   Send "HOT" to push the probe into the red zone, "LOAD 4.5" to set the load,
//   "NORMAL" to go back to the slow warm-up.

float targetTemp = 62.0, tempC = 22.0;
float loadAmps = -1;              // -1: wander by itself

void setup() {
  Serial.begin(115200);
  randomSeed(esp_random());
}

void loop() {
  static unsigned long last = 0;

  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim(); cmd.toUpperCase();
    if (cmd == "HOT") targetTemp = 95;
    else if (cmd == "NORMAL") { targetTemp = 62; loadAmps = -1; }
    else if (cmd.startsWith("LOAD ")) loadAmps = cmd.substring(5).toFloat();
  }

  if (millis() - last < 1000) return;
  last = millis();

  tempC += (targetTemp - tempC) / 60.0 + random(-20, 21) / 100.0;   // warms like a real probe
  float amps = loadAmps >= 0 ? loadAmps
                             : 2.0 + 1.5 * sin(millis() / 15000.0) + random(-5, 6) / 100.0;

  Serial.printf("{\"temp\":%.1f,\"amps\":%.2f}\n", tempC, amps);   // the ESP32's printf does floats
}
