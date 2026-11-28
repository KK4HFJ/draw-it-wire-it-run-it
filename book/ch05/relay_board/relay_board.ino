// relay_board.ino - four relays that report what they really did.
// PanelWorks book, chapter 5.  Board: Uno, Nano or ESP32.
//
// Commands (one per line, any capitals):  R1 ON  R3 OFF  ALL OFF  STATUS  PING
// Replies:  {"r1":1,"r2":0,"r3":0,"r4":0}   after every change and once a second
//           ERR <reason>                    when a command is refused
//           WATCHDOG                        when the panel went quiet and all relays dropped

const int RELAY_PIN[4] = {4, 5, 6, 7};   // classic ESP32: use 16, 17, 18, 19
                                         // (ESP32-S3: 4-7 are fine as they are)
const bool ACTIVE_LOW = true;            // most blue relay modules switch on a LOW
const unsigned long WATCHDOG_MS = 10000; // all off if the panel says nothing for 10 s

bool relay[4] = {false, false, false, false};
unsigned long lastHeard = 0;
unsigned long lastReport = 0;

void drive(int i, bool on) {
  relay[i] = on;
  digitalWrite(RELAY_PIN[i], (on != ACTIVE_LOW) ? HIGH : LOW);
}

bool isOn(int i) {
  // read the pin back, not our variable: this is what the coil is actually getting
  bool level = digitalRead(RELAY_PIN[i]) == HIGH;
  return level != ACTIVE_LOW;
}

void report() {
  Serial.print("{");
  for (int i = 0; i < 4; i++) {
    Serial.print("\"r"); Serial.print(i + 1); Serial.print("\":");
    Serial.print(isOn(i) ? 1 : 0);
    if (i < 3) Serial.print(",");
  }
  Serial.println("}");
  lastReport = millis();
}

void command(String cmd) {
  cmd.trim();
  cmd.toUpperCase();
  lastHeard = millis();                  // any line at all feeds the watchdog
  if (cmd == "PING") return;
  if (cmd == "STATUS") { report(); return; }
  if (cmd == "ALL OFF") { for (int i = 0; i < 4; i++) drive(i, false); report(); return; }

  // "R2 ON"
  if (cmd.length() >= 5 && cmd[0] == 'R' && cmd[1] >= '1' && cmd[1] <= '4') {
    int i = cmd[1] - '1';
    bool on = cmd.endsWith(" ON");
    // interlock: relays 1 and 2 run a motor forward and reverse - never both
    if (on && ((i == 0 && relay[1]) || (i == 1 && relay[0]))) {
      Serial.println("ERR interlock: R1 and R2 can't both be on");
      report();                          // so the panel puts its box back
      return;
    }
    drive(i, on);
    report();
    return;
  }
  Serial.print("ERR unknown command: ");
  Serial.println(cmd);
}

void setup() {
  for (int i = 0; i < 4; i++) { pinMode(RELAY_PIN[i], OUTPUT); drive(i, false); }
  Serial.begin(115200);
  lastHeard = millis();
  report();
}

void loop() {
  if (Serial.available()) command(Serial.readStringUntil('\n'));

  bool anyOn = relay[0] || relay[1] || relay[2] || relay[3];
  if (anyOn && millis() - lastHeard > WATCHDOG_MS) {
    for (int i = 0; i < 4; i++) drive(i, false);
    Serial.println("WATCHDOG");
    report();
  }
  if (millis() - lastReport >= 1000) report();
}
