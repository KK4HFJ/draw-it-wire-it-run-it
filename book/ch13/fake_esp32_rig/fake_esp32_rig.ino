// fake_esp32_rig.ino - a bare ESP32 that answers like a Yaesu FT-991A's CAT port, so the
// chapter 13 shack panel can be tried over a real USB serial port with no radio.
//
// It answers the commands the panel uses, each ending in ';' with no line ends:
//   FA;   -> FA014074000;   VFO-A in Hz, 9 digits      FA007074000;  sets it
//   MD0;  -> MD0C;          mode (1 LSB, 2 USB, 3 CW-U, 4 FM, C DATA-USB ...)   MD02; sets it
//   SM0;  -> SM0118;        S meter, 000-255 (pretend band noise)
//   TX;   -> TX0;           TX2 while BOOT is held: the radio's own PTT
//   ID;   -> ID0670;        the FT-991A's ID
//   anything else -> ?;
//
// Hold BOOT to "transmit": the LED lights and TX; answers TX2. It never needs Wi-Fi.
// Set the panel's RIG_PORT to this board's port (COM5, /dev/ttyACM0 ...); the speed
// doesn't matter over USB, so leave the panel's 38400.

#ifndef LED_BUILTIN
#define LED_BUILTIN 2                    // ESP32 Dev Module boards: the blue LED on GPIO 2
#endif
#ifndef BOOT_PIN
#define BOOT_PIN 0
#endif

unsigned long freqHz = 14074000;
char mode = 'C';
char cmd[24];
int len = 0;

void reply(const char* text) {
  Serial.print(text);
}

void handle(const char* c) {
  char out[24];
  bool tx = digitalRead(BOOT_PIN) == LOW;
  if (strcmp(c, "FA") == 0) {
    snprintf(out, sizeof out, "FA%09lu;", freqHz);
    reply(out);
  } else if (strncmp(c, "FA", 2) == 0 && strlen(c) == 11) {
    unsigned long f = strtoul(c + 2, nullptr, 10);
    if (f >= 30000 && f <= 470000000) freqHz = f;
    else reply("?;");
  } else if (strcmp(c, "MD0") == 0) {
    snprintf(out, sizeof out, "MD0%c;", mode);
    reply(out);
  } else if (strncmp(c, "MD0", 3) == 0 && strlen(c) == 4 && strchr("123456789ABCDE", c[3])) {
    mode = c[3];
  } else if (strcmp(c, "SM0") == 0) {
    int s = tx ? 0 : 100 + random(-20, 21);          // band noise around S7
    snprintf(out, sizeof out, "SM0%03d;", s);
    reply(out);
  } else if (strcmp(c, "TX") == 0) {
    reply(tx ? "TX2;" : "TX0;");
  } else if (strcmp(c, "ID") == 0) {
    reply("ID0670;");
  } else {
    reply("?;");
  }
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(BOOT_PIN, INPUT_PULLUP);
  Serial.begin(38400);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);              // native USB: don't wait for the PC
#endif
}

void loop() {
  digitalWrite(LED_BUILTIN, digitalRead(BOOT_PIN) == LOW ? HIGH : LOW);
  while (Serial.available()) {
    int ch = Serial.read();
    if (ch < 0) break;
    if (ch == ';') {                      // the end of one command
      cmd[len] = 0;
      for (int i = 0; i < len; i++) cmd[i] = toupper(cmd[i]);
      handle(cmd);
      len = 0;
    } else if (ch >= ' ' && len < (int)sizeof cmd - 1) {
      cmd[len++] = ch;
    }
  }
}
