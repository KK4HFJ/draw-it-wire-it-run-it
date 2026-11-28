// fake_esp32_scale.ino - a bare ESP32 that behaves like a truck-scale indicator's
// continuous output, so the chapter 14 weighbridge panel can be tried over USB.
//
// Five times a second it sends one line, like many indicators:
//     ST,GS,+0012340lb      ST = stable, US = unstable (in motion), OL = overload
//
// Press BOOT and the next truck arrives: a loaded one drives on, then the platform
// clears; press again and it comes back empty to weigh out, then clears. Or type a
// weight in pounds and Enter (Serial Monitor, newline on) to put it on: 0 clears it.
// Set the panel's ser1 Port to this board's COM port.

#ifndef LED_BUILTIN
#define LED_BUILTIN 2                    // ESP32 Dev Module boards: the blue LED on GPIO 2
#endif
#ifndef BOOT_PIN
#define BOOT_PIN 0
#endif

const long CAPACITY = 120000;            // lb: above this the indicator says OL
const int  DIVISION = 20;                // lb: readings go up in 20s, as a truck scale's do

float weight = 0, target = 0;
long tare = 0;                           // the truck that's on the yard, for its way out
int step = 0;                            // 0 empty, 1 loaded truck on, 2 empty, 3 empty truck on
unsigned long lastSend = 0, settleAt = 0;
char line[16];
int len = 0;

void nextTruck() {
  step = (step + 1) % 4;
  if (step == 1) {                       // a loaded truck drives on
    tare = 24000 + random(0, 500) * 20;
    target = tare + 8000 + random(0, 1900) * 20;
  } else if (step == 3) {                // back empty, to weigh out
    target = tare;
  } else {
    target = 0;                          // it drives off
  }
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(BOOT_PIN, INPUT_PULLUP);
  Serial.begin(9600);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);              // native USB: don't wait for the PC
#endif
}

// BOOT is a real contact and it bounces: believe a change only once it has lasted 50 ms.
bool bootDown() {
  static bool stable = false, last = false;
  static unsigned long since = 0;
  bool now = digitalRead(BOOT_PIN) == LOW;
  if (now != last) { last = now; since = millis(); }
  else if (now != stable && millis() - since >= 50) stable = now;
  return stable;
}

void loop() {
  static bool wasDown = false;
  bool down = bootDown();
  if (down && !wasDown) nextTruck();
  wasDown = down;

  while (Serial.available()) {           // a weight typed in, one line
    int ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (len) { line[len] = 0; target = atol(line); len = 0; }
    } else if (ch >= '0' && ch <= '9' && len < (int)sizeof line - 1) {
      line[len++] = ch;
    }
  }

  if (millis() - lastSend >= 200) {
    float dt = (millis() - lastSend) / 1000.0;
    lastSend = millis();
    float gap = target - weight;
    bool moving = fabs(gap) >= 30;
    if (moving) weight += gap * min(1.0f, dt * 1.6f) + random(-120, 121);   // driving on, bouncing
    else        weight = target;
    long w = lround(weight / DIVISION) * DIVISION;
    if (w < 0) w = 0;
    const char* status = w > CAPACITY ? "OL" : (moving ? "US" : "ST");
    char out[32];
    snprintf(out, sizeof out, "%s,GS,%+08ldlb", status, w);
    Serial.println(out);
    digitalWrite(LED_BUILTIN, moving ? HIGH : LOW);   // the LED is on while the weight moves
  }
}
