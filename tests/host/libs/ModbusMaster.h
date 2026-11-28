// Host stand-in for Doc Walker's ModbusMaster: same names, speaks real Modbus RTU
// over the Stream it's given, with the library's fixed 2-second response timeout.
#pragma once
#include "Arduino.h"
class ModbusMaster {
 public:
  static const uint8_t ku8MBSuccess = 0x00, ku8MBIllegalFunction = 0x01,
      ku8MBIllegalDataAddress = 0x02, ku8MBInvalidSlaveID = 0xE0, ku8MBInvalidFunction = 0xE1,
      ku8MBResponseTimedOut = 0xE2, ku8MBInvalidCRC = 0xE3;
  static const uint16_t ku16MBResponseTimeout = 2000;
  void begin(uint8_t slave, Stream &serial) { _id = slave; _s = &serial; }
  void preTransmission(void (*f)()) { _pre = f; }
  void postTransmission(void (*f)()) { _post = f; }
  uint8_t readHoldingRegisters(uint16_t a, uint16_t n) { return read(3, a, n); }
  uint8_t readInputRegisters(uint16_t a, uint16_t n) { return read(4, a, n); }
  uint16_t getResponseBuffer(uint8_t i) { return i < 64 ? _buf[i] : 0xFFFF; }
 private:
  uint8_t _id = 1; Stream *_s = nullptr; void (*_pre)() = nullptr; void (*_post)() = nullptr;
  uint16_t _buf[64];
  static uint16_t crc(const uint8_t *b, int n) {
    uint16_t c = 0xFFFF;
    for (int i = 0; i < n; i++) { c ^= b[i]; for (int k = 0; k < 8; k++) c = (c & 1) ? (c >> 1) ^ 0xA001 : c >> 1; }
    return c;
  }
  uint8_t read(uint8_t fc, uint16_t a, uint16_t n) {
    while (_s->available()) _s->read();
    uint8_t q[8] = {_id, fc, (uint8_t)(a >> 8), (uint8_t)a, (uint8_t)(n >> 8), (uint8_t)n};
    uint16_t c = crc(q, 6); q[6] = c & 0xFF; q[7] = c >> 8;
    if (_pre) _pre();
    _s->write(q, 8); _s->flush();
    if (_post) _post();
    uint8_t r[256]; int len = 0, want = 5 + 2 * n;
    uint32_t t0 = millis();
    while (millis() - t0 < ku16MBResponseTimeout) {
      if (_s->available()) {
        r[len++] = _s->read();
        if (len == 5 && (r[1] & 0x80)) want = 5;
        if (len >= want) break;
      } else usleep(200);
    }
    if (len < want) return ku8MBResponseTimedOut;
    if (crc(r, want - 2) != (r[want - 2] | r[want - 1] << 8)) return ku8MBInvalidCRC;
    if (r[0] != _id) return ku8MBInvalidSlaveID;
    if (r[1] & 0x80) return r[2];
    for (int i = 0; i < n; i++) _buf[i] = r[3 + 2 * i] << 8 | r[4 + 2 * i];
    return ku8MBSuccess;
  }
};
