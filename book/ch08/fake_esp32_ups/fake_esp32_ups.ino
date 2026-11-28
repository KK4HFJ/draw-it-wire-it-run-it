// fake_esp32_ups.ino - a bare ESP32 that answers SNMP as a UPS, so the chapter 8
// panel can't tell it from the real thing. No libraries beyond the ESP32 core.
//
// It speaks SNMP v1 and v2c on UDP 161: Get, GetNext (for walks), GetBulk, and Set
// of sysName and sysLocation. It answers the standard UPS-MIB (RFC 1628), and sends
// an "on battery" trap when you pull its plug. Read community "public", write "private".
//
// Two models, chosen below, differ the way real ones do:
//   'A'  battery temperature in the standard upsBatteryTemperature, whole degrees
//   'B'  no upsBatteryTemperature; battery temperature only in its own
//        1.3.6.1.4.1.32473.2.1.3.0, in tenths of a degree
// (32473 is the enterprise number set aside for examples and documentation.)
//
// Press BOOT to pull the plug: it goes on battery, the runtime counts down, the LED
// lights and a trap goes to TRAP_HOST. Press again to plug it back in.

#include <WiFi.h>
#include <WiFiUdp.h>

#ifndef MODEL
#define MODEL 'A'
#endif

#include "secrets.h"    // your Wi-Fi and broker details: copy secrets.example.h to secrets.h
const uint16_t TRAP_PORT  = 1162;               // the panel's TrapPort
const char    *READ_COMM  = "public";
const char    *WRITE_COMM = "private";
#ifndef BOOT_PIN               // ESP32 core 3.x already defines it (also 0)
#define BOOT_PIN 0
#endif
#define LED_PIN  2

WiFiUDP udp;
char     sysName[32] = "ups-esp32";
char     sysLocation[32] = "Bench";
bool     onMains = true;
float    charge = 100;                          // %
uint32_t lastTick = 0, onBatterySince = 0;
const int LOAD = 45;                            // % of the UPS's rating

// ---------------- the objects it answers, in OID order ----------------
enum Id { SYS_DESCR, SYS_OBJID, SYS_UPTIME, SYS_NAME, SYS_LOCATION, MFR, MODEL_NAME,
          BATT_STATUS, SECS_ON_BATT, MIN_LEFT, CHARGE, BATT_VOLTS, BATT_TEMP,
          IN_VOLTS, OUT_SOURCE, OUT_LOAD, VENDOR_TEMP };
struct Obj { const char *oid; Id id; uint32_t arc[16]; uint8_t n; };
Obj objs[] = {
  {"1.3.6.1.2.1.1.1.0", SYS_DESCR}, {"1.3.6.1.2.1.1.2.0", SYS_OBJID}, {"1.3.6.1.2.1.1.3.0", SYS_UPTIME},
  {"1.3.6.1.2.1.1.5.0", SYS_NAME}, {"1.3.6.1.2.1.1.6.0", SYS_LOCATION},
  {"1.3.6.1.2.1.33.1.1.1.0", MFR}, {"1.3.6.1.2.1.33.1.1.2.0", MODEL_NAME},
  {"1.3.6.1.2.1.33.1.2.1.0", BATT_STATUS}, {"1.3.6.1.2.1.33.1.2.2.0", SECS_ON_BATT},
  {"1.3.6.1.2.1.33.1.2.3.0", MIN_LEFT}, {"1.3.6.1.2.1.33.1.2.4.0", CHARGE},
  {"1.3.6.1.2.1.33.1.2.5.0", BATT_VOLTS},
#if MODEL == 'A'
  {"1.3.6.1.2.1.33.1.2.7.0", BATT_TEMP},
#endif
  {"1.3.6.1.2.1.33.1.3.3.1.3.1", IN_VOLTS}, {"1.3.6.1.2.1.33.1.4.1.0", OUT_SOURCE},
  {"1.3.6.1.2.1.33.1.4.4.1.5.1", OUT_LOAD},
#if MODEL == 'B'
  {"1.3.6.1.4.1.32473.2.1.3.0", VENDOR_TEMP},
#endif
};
const int NOBJ = sizeof objs / sizeof objs[0];

uint8_t parseOid(const char *s, uint32_t *arc) {
  uint8_t n = 0;
  while (*s && n < 16) { arc[n++] = strtoul(s, (char **)&s, 10); if (*s == '.') s++; }
  return n;
}

int cmpOid(const uint32_t *a, uint8_t na, const uint32_t *b, uint8_t nb) {
  for (uint8_t i = 0; i < na && i < nb; i++)
    if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
  return na == nb ? 0 : (na < nb ? -1 : 1);
}

int minutesLeft() { return (int)lround((60.0 * (100 - LOAD) / 60 + 8) * charge / 100); }

// ---------------- writing BER backwards: content first, then length, then tag ----------------
struct Rev {
  uint8_t *b; int p;
  void byte(uint8_t x) { b[--p] = x; }
  void bytes(const uint8_t *x, int n) { p -= n; memcpy(b + p, x, n); }
  void len(int n) {
    if (n < 128) byte(n);
    else if (n < 256) { byte(n); byte(0x81); }
    else { byte(n & 0xFF); byte(n >> 8); byte(0x82); }
  }
  void wrap(uint8_t tag, int mark) { len(mark - p); byte(tag); }
  void sint(int32_t v, uint8_t tag = 0x02) {
    int m = p;
    do { byte(v & 0xFF); v >>= 8; }
    while (!((v == 0 && !(b[p] & 0x80)) || (v == -1 && (b[p] & 0x80))));
    wrap(tag, m);
  }
  void uint(uint32_t v, uint8_t tag) {
    int m = p;
    do { byte(v & 0xFF); v >>= 8; } while (v);
    if (b[p] & 0x80) byte(0);
    wrap(tag, m);
  }
  void str(const char *s) { int m = p; bytes((const uint8_t *)s, strlen(s)); wrap(0x04, m); }
  void oid(const uint32_t *a, uint8_t n) {
    int m = p;
    for (int i = n - 1; i >= 2; i--) {
      uint32_t v = a[i];
      byte(v & 0x7F);
      while (v >>= 7) byte(0x80 | (v & 0x7F));
    }
    byte(40 * a[0] + a[1]);
    wrap(0x06, m);
  }
};

void value(Rev &w, Id id);    // declared first, so the IDE doesn't put its own
                               // prototype above struct Rev (a compile error)
void value(Rev &w, Id id) {
  static uint32_t objid[16];
  static uint8_t nobjid = parseOid(MODEL == 'A' ? "1.3.6.1.4.1.32473.1.1" : "1.3.6.1.4.1.32473.1.2", objid);
  int left = minutesLeft();
  float temp = 27 + (onMains ? 0 : 2) + random(-3, 4) / 10.0;
  switch (id) {
    case SYS_DESCR:    w.str(MODEL == 'A' ? "Pretend UPS, model A, ESP32" : "Pretend UPS, model B, ESP32"); break;
    case SYS_OBJID:    w.oid(objid, nobjid); break;
    case SYS_UPTIME:   w.uint(millis() / 10, 0x43); break;                       // TimeTicks
    case SYS_NAME:     w.str(sysName); break;
    case SYS_LOCATION: w.str(sysLocation); break;
    case MFR:          w.str("Pretend Power Co."); break;
    case MODEL_NAME:   w.str(MODEL == 'A' ? "Model A" : "Model B"); break;
    case BATT_STATUS:  w.sint(left > 10 ? 2 : (left > 0 ? 3 : 4)); break;    // normal, low, depleted
    case SECS_ON_BATT: w.sint(onMains ? 0 : (millis() - onBatterySince) / 1000); break;
    case MIN_LEFT:     w.sint(left); break;
    case CHARGE:       w.sint((int)lround(charge)); break;
    case BATT_VOLTS:   w.sint((int)lround((50 + charge / 20) * 10)); break;    // 0.1 V
    case BATT_TEMP:    w.sint((int)lround(temp)); break;
    case IN_VOLTS:     w.sint(onMains ? 121 : 0); break;
    case OUT_SOURCE:   w.sint(onMains ? 3 : 5); break;                         // normal, battery
    case OUT_LOAD:     w.sint(LOAD + random(-1, 2)); break;
    case VENDOR_TEMP:  w.sint((int)lround(temp * 10)); break;
  }
}

// ---------------- reading BER forwards ----------------
struct Fwd {
  const uint8_t *b; int p, end; bool ok = true;
  int tl(uint8_t &tag) {                       // tag and length; leaves p at the content
    if (p + 2 > end) { ok = false; return 0; }
    tag = b[p++];
    int n = b[p++];
    if (n & 0x80) { int k = n & 0x7F; n = 0; while (k--) n = n << 8 | b[p++]; }
    if (p + n > end) ok = false;
    return n;
  }
  int32_t integer() {
    uint8_t t;
    int n = tl(t);
    int32_t v = (n && (b[p] & 0x80)) ? -1 : 0;           // negative: start from all ones
    while (n--) v = v << 8 | b[p++];
    return v;
  }
  uint8_t oid(uint32_t *a) {
    uint8_t t;
    int n = tl(t), e = p + n;
    uint8_t k = 2;
    a[0] = b[p] / 40; a[1] = b[p] % 40; p++;             // the first byte holds two arcs
    uint32_t v = 0;
    while (p < e && k < 16) {                             // then 7 bits a byte, high bit = more
      v = v << 7 | (b[p] & 0x7F);
      if (!(b[p++] & 0x80)) { a[k++] = v; v = 0; }
    }
    p = e;
    return k;
  }
};

struct Bind { uint32_t arc[16]; uint8_t n; uint8_t vtag; const uint8_t *v; int vlen; };

uint8_t in[512], out[1500];

void handle(int len, IPAddress from, uint16_t port) {
  Fwd r{in, 0, len};
  uint8_t tag;
  r.tl(tag);                                                // the message SEQUENCE
  int32_t version = r.integer();
  int clen = r.tl(tag); char comm[32] = {0};
  memcpy(comm, in + r.p, clen < 31 ? clen : 31); r.p += clen;
  uint8_t pdu; r.tl(pdu);
  int32_t reqId = r.integer(), p1 = r.integer(), p2 = r.integer();
  r.tl(tag);                                                // the varbind list
  Bind asked[16]; int na = 0;
  while (r.ok && r.p < len && na < 16) {
    r.tl(tag);
    Bind &x = asked[na++];
    x.n = r.oid(x.arc);
    int vl = r.tl(x.vtag); x.v = in + r.p; x.vlen = vl; r.p += vl;
  }
  if (!r.ok || version > 1) return;                         // garbled, or v3: ignore
  bool write = pdu == 0xA3;
  if (strcmp(comm, write ? WRITE_COMM : READ_COMM) && strcmp(comm, WRITE_COMM)) return;  // wrong community: silence

  // Work out the answers, forwards
  struct Ans { const uint32_t *arc; uint8_t n; int obj; uint8_t ex; } ans[48]; int nans = 0;
  int errStatus = 0, errIndex = 0;
  auto findNext = [](const uint32_t *a, uint8_t n) {
    for (int i = 0; i < NOBJ; i++) if (cmpOid(objs[i].arc, objs[i].n, a, n) > 0) return i;
    return -1;
  };
  auto findExact = [](const uint32_t *a, uint8_t n) {
    for (int i = 0; i < NOBJ; i++) if (cmpOid(objs[i].arc, objs[i].n, a, n) == 0) return i;
    return -1;
  };
  if (pdu == 0xA0 || write) {                               // Get, Set
    for (int i = 0; i < na; i++) {
      int o = findExact(asked[i].arc, asked[i].n);
      if (write && !errStatus) {
        if (o < 0 || (objs[o].id != SYS_NAME && objs[o].id != SYS_LOCATION)) { errStatus = o < 0 ? 6 : 17; errIndex = i + 1; }
        else if (asked[i].vtag != 0x04 || asked[i].vlen > 31) { errStatus = 7; errIndex = i + 1; }
      }
      ans[nans++] = {asked[i].arc, asked[i].n, o, (uint8_t)(o < 0 ? 0x80 : 0)};   // noSuchObject
    }
    if (write && !errStatus)
      for (int i = 0; i < na; i++) {
        char *dst = objs[ans[i].obj].id == SYS_NAME ? sysName : sysLocation;
        memcpy(dst, asked[i].v, asked[i].vlen); dst[asked[i].vlen] = 0;
      }
  } else if (pdu == 0xA1 || pdu == 0xA5) {                  // GetNext, GetBulk
    int nonRep = pdu == 0xA5 ? p1 : na, reps = pdu == 0xA5 ? p2 : 0;
    for (int i = 0; i < na && i < nonRep; i++) {
      int o = findNext(asked[i].arc, asked[i].n);
      ans[nans++] = o < 0 ? Ans{asked[i].arc, asked[i].n, -1, 0x82} : Ans{objs[o].arc, objs[o].n, o, 0};
    }
    for (int rep = 0; rep < reps && nans < 40; rep++)
      for (int i = nonRep; i < na && nans < 40; i++) {
        const uint32_t *a = asked[i].arc; uint8_t n = asked[i].n;
        if (rep) { Ans &prev = ans[nans - (na - nonRep)]; a = prev.arc; n = prev.n; }
        int o = findNext(a, n);
        ans[nans++] = o < 0 ? Ans{a, n, -1, 0x82} : Ans{objs[o].arc, objs[o].n, o, 0};   // endOfMibView
      }
  } else return;

  if (version == 0) {                                       // v1 has no noSuchObject: noSuchName
    for (int i = 0; i < nans && !errStatus; i++) if (ans[i].ex) { errStatus = 2; errIndex = i + 1; }
  }

  // Write the response, backwards: the varbinds, then the PDU around them, then the message
  Rev w{out, (int)sizeof out};
  int end = w.p;
  int mVbl = w.p;
  for (int i = nans - 1; i >= 0; i--) {
    int m = w.p;
    if (ans[i].ex && version == 0)  { w.byte(0); w.byte(0x05); }        // v1: NULL
    else if (ans[i].ex)             { w.byte(0); w.byte(ans[i].ex); }   // noSuchObject / endOfMibView
    else if (errStatus)             { w.byte(0); w.byte(0x05); }
    else                            value(w, objs[ans[i].obj].id);
    w.oid(ans[i].arc, ans[i].n);
    w.wrap(0x30, m);
  }
  w.wrap(0x30, mVbl);
  w.sint(errIndex); w.sint(errStatus); w.sint(reqId);
  w.wrap(0xA2, end);                                        // GetResponse
  w.str(comm); w.sint(version);
  w.wrap(0x30, end);
  udp.beginPacket(from, port);
  udp.write(out + w.p, end - w.p);
  udp.endPacket();
}

// An SNMPv2 trap: sysUpTime, snmpTrapOID, then the trap's own values
void sendTrap(bool onBattery) {
  static const char *TRAP_OID = "1.3.6.1.6.3.1.1.4.1.0";
  uint32_t a[16]; uint8_t n;
  Rev w{out, (int)sizeof out};
  int end = w.p, mVbl = w.p, m;
  if (onBattery) {                                          // upsTrapOnBattery
    for (int k = 0; k < 2; k++) {                           // upsSecondsOnBattery, upsEstimatedMinutesRemaining
      Id id = k == 0 ? SECS_ON_BATT : MIN_LEFT;
      m = w.p; value(w, id);
      n = parseOid(id == SECS_ON_BATT ? "1.3.6.1.2.1.33.1.2.2.0" : "1.3.6.1.2.1.33.1.2.3.0", a);
      w.oid(a, n); w.wrap(0x30, m);
    }
  } else {                                                  // upsTrapAlarmEntryRemoved: upsAlarmOnBattery
    m = w.p; n = parseOid("1.3.6.1.2.1.33.1.6.3.2", a); w.oid(a, n);
    n = parseOid("1.3.6.1.2.1.33.1.6.2.1.2.1", a); w.oid(a, n); w.wrap(0x30, m);
    m = w.p; w.sint(1);
    n = parseOid("1.3.6.1.2.1.33.1.6.2.1.1.1", a); w.oid(a, n); w.wrap(0x30, m);
  }
  m = w.p; n = parseOid(onBattery ? "1.3.6.1.2.1.33.2.0.1" : "1.3.6.1.2.1.33.2.0.4", a); w.oid(a, n);
  n = parseOid(TRAP_OID, a); w.oid(a, n); w.wrap(0x30, m);
  m = w.p; value(w, SYS_UPTIME); n = parseOid("1.3.6.1.2.1.1.3.0", a); w.oid(a, n); w.wrap(0x30, m);
  w.wrap(0x30, mVbl);
  w.sint(0); w.sint(0); w.sint(random(1, 0x7FFFFFFF));
  w.wrap(0xA7, end);                                        // SNMPv2-Trap
  w.str(READ_COMM); w.sint(1);                              // v2c
  w.wrap(0x30, end);
  udp.beginPacket(TRAP_HOST, TRAP_PORT);
  udp.write(out + w.p, end - w.p);
  udp.endPacket();
}

void setup() {
  Serial.begin(115200);
  pinMode(BOOT_PIN, INPUT_PULLUP);
  pinMode(LED_PIN, OUTPUT);
#ifdef RGB_BUILTIN
  rgbLedWrite(RGB_BUILTIN, 0, 0, 0);   // S3 boards: the RGB LED can power up lit; switch it off
#endif
  for (int i = 0; i < NOBJ; i++) objs[i].n = parseOid(objs[i].oid, objs[i].arc);
  WiFi.mode(WIFI_STA);
  WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);      // several access points, one name:
  WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);  // join the strongest, not the first heard
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  WiFi.setSleep(false);   // stay awake: with modem sleep the broker lost the node every few minutes
  while (WiFi.status() != WL_CONNECTED) delay(250);
  udp.begin(161);
  Serial.print("Pretend UPS, model ");
  Serial.print((char)MODEL);
  Serial.print(", SNMP on ");
  Serial.println(WiFi.localIP().toString());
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

// Rejoin Wi-Fi if it's been gone 15 s. An access point that changes channel, reboots or
// updates its firmware disconnects everyone (reason 8, "AP left"), and the ESP32 core
// doesn't rejoin by itself after that kind of disconnect.
void keepWiFi() {
  static unsigned long lostAt = 0;
  if (WiFi.status() == WL_CONNECTED) lostAt = 0;
  else if (!lostAt) lostAt = millis();
  else if (millis() - lostAt > 15000) { WiFi.reconnect(); lostAt = millis(); }
}

void loop() {
  keepWiFi();
  int len = udp.parsePacket();
  if (len > 0 && len <= (int)sizeof in) {
    udp.read(in, len);
    handle(len, udp.remoteIP(), udp.remotePort());
  } else if (len > 0) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    udp.clear();                                            // too big for us: drop it
#else
    udp.flush();                                            // (clear() is new in core 3)
#endif
  }

  uint32_t now = millis();                                  // the battery, once a second
  if (now - lastTick >= 1000) {
    lastTick = now;
    if (!onMains) charge = charge > 0.5 ? charge - 0.5 : 0;   // fast, for the book
    else if (charge < 100) charge = charge < 99.8 ? charge + 0.2 : 100;
  }

  static bool wasDown = false;
  bool down = bootDown();
  if (down && !wasDown) {
    onMains = !onMains;
    if (!onMains) onBatterySince = millis();
    digitalWrite(LED_PIN, onMains ? LOW : HIGH);
    Serial.println(onMains ? "Back on mains" : "Plug pulled: on battery");
    sendTrap(!onMains);
    delay(30);                                              // crude debounce
  }
  wasDown = down;
}
