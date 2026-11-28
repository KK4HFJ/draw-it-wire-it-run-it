"""
fake_ups.py - a pretend UPS fleet for chapter 8: three UPSes answering SNMP v1/v2c,
built on Python's own libraries (no snmpsim, no pysnmp).

    python fake_ups.py               UPS 1 and 2 are "model A", UPS 3 is "model B"
                                     on UDP 127.0.0.1 ports 1611, 1612, 1613;
                                     traps go to 127.0.0.1:1162

Type a number and Enter to pull that UPS's plug (it goes on battery, its runtime
counts down, and it sends an "on battery" trap); again to plug it back in.
Type "all" to pull every plug at once, like a site power cut. On battery, a UPS
loses 0.5 % of its charge a second (--drain to change it), far faster than a real one.

Both models answer the standard UPS-MIB (RFC 1628) and SNMPv2-MIB, read community
"public", write community "private" (sysName and sysLocation can be Set). They differ
the way real models do:
  model A  sysObjectID 1.3.6.1.4.1.32473.1.1  battery temperature in upsBatteryTemperature
  model B  sysObjectID 1.3.6.1.4.1.32473.1.2  no upsBatteryTemperature; its own
           1.3.6.1.4.1.32473.2.1.3.0 holds battery temperature in tenths of a degree
(32473 is the enterprise number set aside for examples and documentation, RFC 5612.)
"""
import argparse
import random
import socket
import sys
import threading
import time

# ---------------- BER, the encoding SNMP uses ----------------
INTEGER, OCTETS, NULL, OID, SEQ = 0x02, 0x04, 0x05, 0x06, 0x30
IPADDR, COUNTER, GAUGE, TICKS = 0x40, 0x41, 0x42, 0x43
NO_OBJECT, NO_INSTANCE, END_OF_MIB = 0x80, 0x81, 0x82
GET, GETNEXT, RESPONSE, SET, GETBULK, TRAP2 = 0xA0, 0xA1, 0xA2, 0xA3, 0xA5, 0xA7


def tlv(tag, body):
    n = len(body)
    if n < 128:
        head = bytes([n])
    else:
        lb = n.to_bytes((n.bit_length() + 7) // 8, "big")
        head = bytes([0x80 | len(lb)]) + lb
    return bytes([tag]) + head + body


def enc_int(v, tag=INTEGER):
    # two's complement, shortest form; an unsigned value with its top bit set gets a 0 in front
    n = (v.bit_length() + 8) // 8 if v >= 0 else ((-v - 1).bit_length() + 8) // 8
    return tlv(tag, v.to_bytes(n, "big", signed=True))


def enc_oid(oid):
    p = [int(x) for x in oid.strip(".").split(".")]
    out = bytearray([40 * p[0] + p[1]])
    for n in p[2:]:
        chunk = [n & 0x7F]
        n >>= 7
        while n:
            chunk.insert(0, 0x80 | (n & 0x7F))
            n >>= 7
        out += bytes(chunk)
    return tlv(OID, bytes(out))


def dec(buf, i=0):
    """One TLV at i -> (tag, body, next index)."""
    tag, n = buf[i], buf[i + 1]
    i += 2
    if n & 0x80:
        k = n & 0x7F
        n = int.from_bytes(buf[i:i + k], "big")
        i += k
    return tag, buf[i:i + n], i + n


def dec_items(body):
    out, i = [], 0
    while i < len(body):
        t, b, i = dec(body, i)
        out.append((t, b))
    return out


def dec_oid(b):
    p = [b[0] // 40, b[0] % 40]
    n = 0
    for x in b[1:]:
        n = (n << 7) | (x & 0x7F)
        if not x & 0x80:
            p.append(n)
            n = 0
    return ".".join(map(str, p))


def oid_key(oid):
    return tuple(int(x) for x in oid.split("."))


# ---------------- one pretend UPS ----------------
UPS_MIB = "1.3.6.1.2.1.33.1"
DRAIN = 0.5                                   # % of charge per second on battery
VENDOR = "1.3.6.1.4.1.32473"


class Ups:
    def __init__(self, number, model, trap_to):
        self.number, self.model, self.trap_to = number, model, trap_to
        self.t0 = time.monotonic()
        self.on_mains = True
        self.charge = 100.0                    # %
        self.since_battery = None
        self.name = f"ups{number}"
        self.location = f"Rack {number}"
        self.load = {1: 38, 2: 55, 3: 72}.get(number, 40) + 0.0
        self.lock = threading.Lock()

    # The values, worked out fresh for each request
    def runtime_min(self):
        full = 60 * (100 - self.load) / 60 + 8         # lighter load, longer runtime
        return max(0, round(full * self.charge / 100))

    def mib(self):
        with self.lock:
            now = time.monotonic()
            if not self.on_mains:
                self.charge = max(0.0, self.charge - (now - self._last) * DRAIN)  # fast, for the book
            elif self.charge < 100:
                self.charge = min(100.0, self.charge + (now - self._last) * 0.2)
            self._last = now
            load = self.load + random.uniform(-1.5, 1.5)
            temp = 27 + (self.number % 3) + random.uniform(-0.3, 0.3) + (0 if self.on_mains else 2)
            runtime = self.runtime_min()
            status = 2 if runtime > 10 else (3 if runtime > 0 else 4)   # normal, low, depleted
            on_batt_s = int(now - self.since_battery) if self.since_battery else 0
            ticks = int((now - self.t0) * 100)
        a = {
            "1.3.6.1.2.1.1.1.0": (OCTETS, f"Pretend UPS, model {self.model}, chapter 8"),
            "1.3.6.1.2.1.1.2.0": (OID, f"{VENDOR}.1.{1 if self.model == 'A' else 2}"),
            "1.3.6.1.2.1.1.3.0": (TICKS, ticks),
            "1.3.6.1.2.1.1.5.0": (OCTETS, self.name),
            "1.3.6.1.2.1.1.6.0": (OCTETS, self.location),
            f"{UPS_MIB}.1.1.0": (OCTETS, "Pretend Power Co."),                  # upsIdentManufacturer
            f"{UPS_MIB}.1.2.0": (OCTETS, f"Model {self.model}"),                 # upsIdentModel
            f"{UPS_MIB}.2.1.0": (INTEGER, status),                                # upsBatteryStatus
            f"{UPS_MIB}.2.2.0": (INTEGER, on_batt_s),                             # upsSecondsOnBattery
            f"{UPS_MIB}.2.3.0": (INTEGER, runtime),                               # upsEstimatedMinutesRemaining
            f"{UPS_MIB}.2.4.0": (INTEGER, round(self.charge)),                    # upsEstimatedChargeRemaining
            f"{UPS_MIB}.2.5.0": (INTEGER, round((50 + self.charge / 20) * 10)),  # upsBatteryVoltage, 0.1 V
            f"{UPS_MIB}.3.3.1.3.1": (INTEGER, 121 if self.on_mains else 0),      # upsInputVoltage.1
            f"{UPS_MIB}.4.1.0": (INTEGER, 3 if self.on_mains else 5),             # upsOutputSource
            f"{UPS_MIB}.4.4.1.5.1": (INTEGER, round(load)),                       # upsOutputPercentLoad.1
        }
        if self.model == "A":
            a[f"{UPS_MIB}.2.7.0"] = (INTEGER, round(temp))                        # upsBatteryTemperature
        else:
            a[f"{VENDOR}.2.1.3.0"] = (INTEGER, round(temp * 10))                  # its own, in tenths
        return a

    def pull_plug(self, pulled):
        with self.lock:
            if pulled == (not self.on_mains):
                return
            self.on_mains = not pulled
            self.since_battery = time.monotonic() if pulled else None
        if self.trap_to:
            self.send_trap(pulled)

    def send_trap(self, on_battery):
        mib = self.mib()
        ticks = mib["1.3.6.1.2.1.1.3.0"]
        binds = [("1.3.6.1.2.1.1.3.0", ticks)]
        if on_battery:                                   # upsTrapOnBattery
            binds += [("1.3.6.1.6.3.1.1.4.1.0", (OID, "1.3.6.1.2.1.33.2.0.1")),
                      (f"{UPS_MIB}.2.3.0", mib[f"{UPS_MIB}.2.3.0"]),
                      (f"{UPS_MIB}.2.2.0", mib[f"{UPS_MIB}.2.2.0"])]
        else:                                            # upsTrapAlarmEntryRemoved: upsAlarmOnBattery
            binds += [("1.3.6.1.6.3.1.1.4.1.0", (OID, "1.3.6.1.2.1.33.2.0.4")),
                      (f"{UPS_MIB}.6.2.1.1.1", (INTEGER, 1)),
                      (f"{UPS_MIB}.6.2.1.2.1", (OID, f"{UPS_MIB}.6.3.2"))]
        pdu = tlv(TRAP2, enc_int(random.randint(1, 2 ** 30)) + enc_int(0) + enc_int(0) + varbinds(binds))
        msg = tlv(SEQ, enc_int(1) + tlv(OCTETS, b"public") + pdu)
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(msg, self.trap_to)

    _last = time.monotonic()


def enc_value(tag, v):
    if tag == OCTETS:
        return tlv(OCTETS, v.encode() if isinstance(v, str) else v)
    if tag == OID:
        return enc_oid(v)
    if tag in (NULL, NO_OBJECT, NO_INSTANCE, END_OF_MIB):
        return bytes([tag, 0])
    return enc_int(v, tag)


def varbinds(binds):
    return tlv(SEQ, b"".join(tlv(SEQ, enc_oid(o) + enc_value(*tv)) for o, tv in binds))


# ---------------- the agent: answers Get, GetNext, GetBulk and Set ----------------
WRITABLE = {"1.3.6.1.2.1.1.5.0": "name", "1.3.6.1.2.1.1.6.0": "location"}


def answer(ups, packet):
    _, msg, _ = dec(packet)
    (vt, vb), (ct, cb), (pt, pb) = dec_items(msg)
    version, community = int.from_bytes(vb, "big"), cb.decode(errors="replace")
    if pt == SET and community != "private" or pt != SET and community not in ("public", "private"):
        return None                                      # a wrong community gets no answer at all
    items = dec_items(pb)
    rid = items[0][1]
    p1, p2 = int.from_bytes(items[1][1], "big"), int.from_bytes(items[2][1], "big")
    asked = []
    for _, b in dec_items(items[3][1]):
        (ot, ob), (vt2, vb2) = dec_items(b)
        asked.append((dec_oid(ob), vt2, vb2))
    mib = ups.mib()
    order = sorted(mib, key=oid_key)
    err, err_index, out = 0, 0, []

    def next_after(oid):
        k = oid_key(oid)
        return next((o for o in order if oid_key(o) > k), None)

    if pt == GET:
        for oid, _, _ in asked:
            out.append((oid, mib.get(oid, (NO_SUCH(version), 0))))
    elif pt == GETNEXT:
        for oid, _, _ in asked:
            n = next_after(oid)
            out.append((n, mib[n]) if n else (oid, (END_OF_MIB, 0)))
    elif pt == GETBULK:
        non_rep, reps = p1, p2
        for oid, _, _ in asked[:non_rep]:
            n = next_after(oid)
            out.append((n, mib[n]) if n else (oid, (END_OF_MIB, 0)))
        cur = [o for o, _, _ in asked[non_rep:]]
        for _ in range(min(reps, 50)):
            for j, oid in enumerate(cur):
                n = next_after(oid)
                out.append((n, mib[n]) if n else (oid, (END_OF_MIB, 0)))
                cur[j] = n or oid
            if all(next_after(o) is None for o in cur):
                break
    elif pt == SET:
        for k, (oid, t, b) in enumerate(asked, 1):
            if oid not in WRITABLE:
                err, err_index = (17 if oid in mib else 6), k       # notWritable / noAccess
                break
            if t != OCTETS:
                err, err_index = 7, k                               # wrongType
                break
        if not err:
            for oid, t, b in asked:
                setattr(ups, WRITABLE[oid], b.decode(errors="replace"))
            mib = ups.mib()
        out = [(oid, mib.get(oid, (NULL, 0))) for oid, _, _ in asked]
    else:
        return None
    if version == 0:                                     # SNMP v1 has no noSuchObject: noSuchName
        if any(tv[0] in (NO_OBJECT, NO_INSTANCE, END_OF_MIB) for _, tv in out):
            k = next(i for i, (_, tv) in enumerate(out, 1) if tv[0] in (NO_OBJECT, NO_INSTANCE, END_OF_MIB))
            err, err_index = 2, k
            out = [(oid, (NULL, 0)) for oid, _, _ in asked]
    pdu = tlv(RESPONSE, tlv(INTEGER, rid) + enc_int(err) + enc_int(err_index) + varbinds(out))
    return tlv(SEQ, enc_int(version) + tlv(OCTETS, cb) + pdu)


def NO_SUCH(version):
    return NO_OBJECT


def serve(ups, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", port))
    while True:
        data, peer = s.recvfrom(4096)
        try:
            reply = answer(ups, data)
        except Exception:
            reply = None                                 # malformed: ignore, like a real agent
        if reply:
            s.sendto(reply, peer)


def main():
    ap = argparse.ArgumentParser(description="A pretend UPS fleet answering SNMP")
    ap.add_argument("--port", type=int, default=1611, help="first UDP port (default 1611)")
    ap.add_argument("--models", default="AAB", help="one letter per UPS (default AAB)")
    ap.add_argument("--trap", default="127.0.0.1:1162", help="where to send traps, or 'none'")
    ap.add_argument("--drain", type=float, default=0.5, help="%% of charge lost per second on battery")
    a = ap.parse_args()
    global DRAIN
    DRAIN = a.drain
    trap_to = None if a.trap == "none" else (a.trap.split(":")[0], int(a.trap.split(":")[1]))
    fleet = []
    for n, model in enumerate(a.models.upper(), 1):
        ups = Ups(n, model, trap_to)
        fleet.append(ups)
        threading.Thread(target=serve, args=(ups, a.port + n - 1), daemon=True).start()
        print(f"UPS {n}: model {model} on UDP 127.0.0.1:{a.port + n - 1}", flush=True)
    print("Type a UPS number + Enter to pull its plug (again to plug it back), 'all' for a power cut.",
          flush=True)
    for line in sys.stdin:
        w = line.strip().lower()
        targets = fleet if w == "all" else [u for u in fleet if w == str(u.number)]
        for u in targets:
            u.pull_plug(u.on_mains if w != "all" else True)
            print(f"UPS {u.number}:", "on battery" if not u.on_mains else "back on mains", flush=True)
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
