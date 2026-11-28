// Companion sketch for examples/led_panel.json (PanelWorks Serial control).
// "ON" / "OFF" lines from the panel switch the onboard LED; the board replies
// "LED ON" / "LED OFF" so the panel shows what really happened.
// LED_BUILTIN is pin 13 on an Uno/Nano. Boards that don't define it (an
// "ESP32 Dev Module" on core 3.x) get GPIO 2 from the lines below.
// ESP32-S3 on its native USB socket: Tools > USB CDC On Boot: Enabled.
// PanelWorks leaves DTR and RTS low on that socket by itself, so opening the
// port doesn't restart the chip. On most S3 boards LED_BUILTIN is the RGB LED
// (GPIO 48), and it lights white.

#ifndef LED_BUILTIN
#define LED_BUILTIN 2         // ESP32 Dev Module boards: the blue LED on GPIO 2
#endif

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toUpperCase();                 // accept on / On / ON
    if (cmd == "ON")  { digitalWrite(LED_BUILTIN, HIGH); Serial.println("LED ON"); }
    if (cmd == "OFF") { digitalWrite(LED_BUILTIN, LOW);  Serial.println("LED OFF"); }
  }
}
