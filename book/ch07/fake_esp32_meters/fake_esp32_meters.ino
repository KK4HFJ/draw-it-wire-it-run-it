// fake_esp32_meters.ino - a bare ESP32 that answers as FOUR RS-485 temperature
// meters (Modbus RTU unit IDs 1-4), so the transformer gateway and panel in
// chapter 7 can't tell it from the real thing.
//
// Like the real meters: 9600 baud, 8 data bits, even parity, 1 stop bit (8E1);
// function 03 or 04 reads the temperature, x10, from register 2; any other
// register gets "illegal address", any other function "illegal function".
//
// Wiring: a MAX485 module, the same as the gateway's.
//   RO -> GPIO 16 (RX)   DI -> GPIO 17 (TX)   DE and RE together -> GPIO 4
//   A -> the gateway's A, B -> the gateway's B, and join the two GNDs.
//
// Press BOOT to unplug meter 2 (it stops answering); press again to plug it back.
// T3 climbs from 60 to 90 C and back every five minutes, to trip the fans and alarms.
// No libraries needed: the Modbus RTU part is about sixty lines, below.

#define RX_PIN   16
#define TX_PIN   17
#define DIR_PIN  4      // MAX485 DE + RE: HIGH to talk, LOW to listen
#ifndef BOOT_PIN               // ESP32 core 3.x already defines it (also 0)
#define BOOT_PIN 0
#endif
#define LED_PIN  2
#define FIRST_ID 1
#define METERS   4
#define TEMP_REG 2      // the register the real meters keep the temperature in

uint8_t  rx[64];
uint8_t  rxLen = 0;
uint32_t lastByteUs = 0;
bool     unplugged[METERS + 1] = {false};

// Modbus CRC-16: polynomial 0xA001, starting at 0xFFFF, sent low byte first
uint16_t crc16(const uint8_t *buf, uint8_t len) {
  uint16_t crc = 0xFFFF;
  for (uint8_t i = 0; i < len; i++) {
    crc ^= buf[i];
    for (uint8_t b = 0; b < 8; b++)
      crc = (crc & 1) ? (crc >> 1) ^ 0xA001 : crc >> 1;
  }
  return crc;
}

// The pretend temperature of meter id, in tenths of a degree C
int16_t temperatureX10(uint8_t id) {
  float t = millis() / 1000.0;
  float c;
  switch (id) {
    case 1:  c = 52 + 3 * sin(t / 40);                       break;
    case 2:  c = 58 + 4 * sin(t / 55 + 1);                   break;
    case 3:  c = 75 - 15 * cos(t * 2 * PI / 300);            break;   // 60..90, five-minute cycle
    default: c = 49 + 2 * sin(t / 70 + 2);                   break;
  }
  c += random(-2, 3) / 10.0;                                           // a little noise
  return (int16_t)lround(c * 10);
}

void sendFrame(uint8_t *out, uint8_t len) {
  uint16_t crc = crc16(out, len);
  out[len++] = crc & 0xFF;
  out[len++] = crc >> 8;
  digitalWrite(DIR_PIN, HIGH);
  Serial2.write(out, len);
  Serial2.flush();                    // wait until the last bit has left
  digitalWrite(DIR_PIN, LOW);
  digitalWrite(LED_PIN, !digitalRead(LED_PIN));
}

void sendException(uint8_t id, uint8_t fc, uint8_t code) {
  uint8_t out[5] = {id, (uint8_t)(fc | 0x80), code};
  sendFrame(out, 3);
}

void handleFrame() {
  if (rxLen < 4) return;
  if (crc16(rx, rxLen - 2) != (rx[rxLen - 2] | rx[rxLen - 1] << 8)) return;  // garbled: ignore
  uint8_t id = rx[0], fc = rx[1];
  if (id < FIRST_ID || id >= FIRST_ID + METERS) return;   // someone else on the bus
  if (unplugged[id]) return;                              // a dead meter says nothing
  if (fc != 3 && fc != 4)        { sendException(id, fc, 1); return; }   // illegal function
  if (rxLen != 8) return;
  uint16_t start = rx[2] << 8 | rx[3];
  uint16_t count = rx[4] << 8 | rx[5];
  if (start != TEMP_REG || count != 1) { sendException(id, fc, 2); return; }   // illegal address
  int16_t v = temperatureX10(id);
  uint8_t out[7] = {id, fc, 2, (uint8_t)((uint16_t)v >> 8), (uint8_t)(v & 0xFF)};
  sendFrame(out, 5);
}

void setup() {
  Serial.begin(115200);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(DIR_PIN, LOW);
  pinMode(LED_PIN, OUTPUT);
#ifdef RGB_BUILTIN
  rgbLedWrite(RGB_BUILTIN, 0, 0, 0);   // S3 boards: the RGB LED can power up lit; switch it off
#endif
  pinMode(BOOT_PIN, INPUT_PULLUP);
  Serial2.begin(9600, SERIAL_8E1, RX_PIN, TX_PIN);
  Serial.println("Fake temperature meters: Modbus RTU units 1-4, 9600 8E1, register 2");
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
  // A Modbus RTU frame ends with a gap of 3.5 characters: about 4 ms at 9600 baud
  while (Serial2.available()) {
    uint8_t b = Serial2.read();
    if (rxLen < sizeof rx) rx[rxLen++] = b;
    lastByteUs = micros();
  }
  if (rxLen && micros() - lastByteUs > 4000) {
    handleFrame();
    rxLen = 0;
  }

  static bool wasDown = false;
  bool down = bootDown();
  if (down && !wasDown) {
    unplugged[2] = !unplugged[2];
    Serial.println(unplugged[2] ? "Meter 2 unplugged" : "Meter 2 plugged back in");
  }
  wasDown = down;
}
