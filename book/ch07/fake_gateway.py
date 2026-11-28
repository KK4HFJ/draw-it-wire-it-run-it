"""
fake_gateway.py - the chapter 7 transformer gateway, in Python, for a PC.

Answers Modbus TCP with exactly the register map of transformer_gateway.ino, so the
panel can't tell the difference:

    hr 0-3    temperature of T1-T4, C x10, signed
    hr 10-13  meter status: 0 OK, 1 not answering (after 3 misses in a row)
    hr 20     fans start at this temperature, C x10 (read/write; 30.0-100.0 only)
    hr 30     heartbeat: counts up once per scan
    co 0-3    fan for T1-T4 (read only: the gateway decides)
    co 10     override: set it to run every fan

Two ways to run it:

    python fake_gateway.py                    pretend meters (T3 cycles 60-90 C every 5 min)
    python fake_gateway.py --start 140        start 140 s into that cycle: T3 near 90 C
    python fake_gateway.py --rtu COM5         read real meters (units 1-4, 9600 8E1,
                                              register 2) through a USB RS-485 adapter

It listens on 127.0.0.1:5022 (--port to change; 502 needs admin rights on Linux).
With pretend meters, type 2 and Enter to unplug meter 2; again to plug it back.
Type f and Enter to freeze the scan: the gateway still answers, but its readings
stop changing (the heartbeat stops too). Again to unfreeze.
"""
import argparse
import asyncio
import math
import random
import sys
import threading
import time

from pymodbus.server import StartTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

METERS, MISSES, HYST = 4, 3, 50
FC_BLOCK = {1: "co", 5: "co", 15: "co", 3: "hr", 6: "hr", 16: "hr"}


class Gateway:
    def __init__(self, start=0.0):
        self.lock = threading.Lock()
        self.hr = {**{i: 0 for i in range(METERS)}, **{10 + i: 1 for i in range(METERS)}, 20: 650, 30: 0}
        self.co = {**{i: True for i in range(METERS)}, 10: False}
        self.misses = [MISSES] * METERS
        self.fan_start = 650
        self.unplugged = set()
        self.frozen = False
        self.t0 = time.monotonic() - start

    # ---- the pretend meters (same shapes as fake_esp32_meters.ino) ----
    def pretend(self, unit):
        if unit in self.unplugged:
            return None
        t = time.monotonic() - self.t0
        c = {1: 52 + 3 * math.sin(t / 40), 2: 58 + 4 * math.sin(t / 55 + 1),
             3: 75 - 15 * math.cos(t * 2 * math.pi / 300), 4: 49 + 2 * math.sin(t / 70 + 2)}[unit]
        return round((c + random.uniform(-0.2, 0.2)) * 10)

    # ---- one scan, the same logic as the sketch ----
    def scan(self, read):
        for i in range(METERS):
            raw = read(i + 1)                     # tenths of a degree, or None
            with self.lock:
                if raw is not None:
                    if self.misses[i] >= MISSES:
                        self.co[i] = raw >= self.fan_start
                    self.hr[i] = raw & 0xFFFF
                    self.misses[i] = 0
                elif self.misses[i] < MISSES:
                    self.misses[i] += 1
                self.hr[10 + i] = 1 if self.misses[i] >= MISSES else 0
        with self.lock:
            v = self.hr[20]
            if v != self.fan_start:
                if 300 <= v <= 1000:
                    self.fan_start = v
                else:
                    self.hr[20] = self.fan_start  # nonsense: put the old value back
            for i in range(METERS):
                t = self.hr[i] - 0x10000 if self.hr[i] > 0x7FFF else self.hr[i]
                if self.hr[10 + i] == 1 or self.co[10] or t >= self.fan_start:
                    self.co[i] = True
                elif t <= self.fan_start - HYST:
                    self.co[i] = False
            self.hr[30] = (self.hr[30] + 1) & 0xFFFF

    # ---- Modbus TCP ----
    async def action(self, function_code, start_address, address, count, current_registers, set_values):
        block = FC_BLOCK.get(function_code)
        if block is None:
            return None
        regs = self.hr if block == "hr" else self.co
        with self.lock:
            if set_values is not None:
                for k, v in enumerate(set_values):
                    if (block, address + k) in (("hr", 20), ("co", 10)):   # the only writable ones
                        regs[address + k] = bool(v) if block == "co" else int(v)
                return None
            if block == "co":
                # pymodbus keeps coils packed 16 to a register, lowest address in bit 0
                for j in range(len(current_registers)):
                    current_registers[j] = sum(1 << b for b in range(16)
                                               if regs.get(start_address + 16 * j + b))
                return None
            for k in range(count):
                if address + k in regs:
                    current_registers[address - start_address + k] = regs[address + k]
        return None

    def device(self):
        def runs(regs, kind):
            out, addrs = [], sorted(regs)
            run = [addrs[0]]
            for a in addrs[1:] + [None]:
                if a is not None and a == run[-1] + 1:
                    run.append(a)
                    continue
                vals = [bool(regs[x]) if kind == DataType.BITS else int(regs[x]) for x in run]
                out.append(SimData(run[0], values=vals, datatype=kind))
                if a is not None:
                    run = [a]
            return out
        # pymodbus needs something in every table; the gateway has no discrete or
        # input registers, so park one of each far away, at 9999
        unused_bits = [SimData(9999, values=[False], datatype=DataType.BITS)]
        unused_regs = [SimData(9999, values=[0], datatype=DataType.REGISTERS)]
        return SimDevice(id=1, simdata=(runs(self.co, DataType.BITS), unused_bits,
                                        runs(self.hr, DataType.REGISTERS), unused_regs),
                         action=self.action)


def rtu_reader(port):
    """Read real meters through a USB RS-485 adapter."""
    from pymodbus.client import ModbusSerialClient
    client = ModbusSerialClient(port=port, baudrate=9600, parity="E", bytesize=8, stopbits=1,
                                timeout=0.5, retries=0)
    client.connect()

    def read(unit):
        try:
            rr = client.read_holding_registers(2, count=1, device_id=unit)
            return None if rr.isError() else (rr.registers[0] - 0x10000 if rr.registers[0] > 0x7FFF else rr.registers[0])
        except Exception:
            return None
    return read


def main():
    ap = argparse.ArgumentParser(description="The chapter 7 transformer gateway, in Python")
    ap.add_argument("--port", type=int, default=5022)
    ap.add_argument("--start", type=float, default=0.0, help="seconds into the pretend T3 cycle")
    ap.add_argument("--rtu", help="serial port of a USB RS-485 adapter, to read real meters")
    a = ap.parse_args()

    gw = Gateway(a.start)
    read = rtu_reader(a.rtu) if a.rtu else gw.pretend

    def scanner():
        while True:
            if not gw.frozen:
                gw.scan(read)
            time.sleep(1.0)

    def keyboard():
        for line in sys.stdin:
            if line.strip() == "2":
                gw.unplugged ^= {2}
                print("Meter 2", "unplugged" if 2 in gw.unplugged else "plugged back in", flush=True)
            elif line.strip() == "f":
                gw.frozen = not gw.frozen
                print("Scan", "frozen" if gw.frozen else "running", flush=True)

    threading.Thread(target=scanner, daemon=True).start()
    if not a.rtu:
        threading.Thread(target=keyboard, daemon=True).start()
    where = f"meters on {a.rtu}" if a.rtu else "pretend meters (2 + Enter unplugs meter 2, f + Enter freezes the scan)"
    print(f"Transformer gateway on 127.0.0.1:{a.port}, Modbus TCP unit 1, {where}. Ctrl+C stops it.", flush=True)
    asyncio.set_event_loop(asyncio.new_event_loop())
    StartTcpServer(context=gw.device(), address=("127.0.0.1", a.port))


if __name__ == "__main__":
    main()
