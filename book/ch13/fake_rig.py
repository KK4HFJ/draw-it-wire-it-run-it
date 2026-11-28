"""
fake_rig.py - a pretend Yaesu FT-991A for chapter 13: the CAT commands the shack panel
uses, served over TCP so the panel's Serial control can reach it as
socket://127.0.0.1:7013 (no radio, no USB cable).

    python fake_rig.py [port]                      (default 7013)

It answers the way the radio does: every command and every answer ends with ";",
with no line ends at all.

    FA;        -> FA014074000;    VFO-A frequency, 9 digits in Hz      FA007074000;  sets it
    MD0;       -> MD0C;           mode (1 LSB, 2 USB, 3 CW-U, 4 FM, 5 AM, C DATA-USB ...)
                                                                     MD02;  sets USB
    SM0;       -> SM0123;         S meter, 000-255
    TX;        -> TX0;            0 receiving; 2 transmitting (the operator pressed PTT)
    ID;        -> ID0670;         the FT-991A's ID
    anything else                 -> ?;

Type a word and Enter:

    tune 7.074     turn the dial (MHz)
    strong | weak  a loud station, or band noise only
    tx | rx        press and release the PTT on the radio (the panel never transmits)
    off            the radio stops answering (switched off; the USB port stays)
    on             it answers again
"""
import random
import socket
import sys
import threading
import time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7013
MODES = set("123456789ABCDE")
rig = {"freq": 14_074_000, "mode": "C", "level": 60, "tx": 0, "on": True}
lock = threading.Lock()


def answer(cmd):
    """One CAT command, without its ';', to the radio's answer (or None for a set)."""
    with lock:
        if not rig["on"]:
            return None
        if cmd == "FA":
            return f"FA{rig['freq']:09d};"
        if cmd.startswith("FA") and len(cmd) == 11 and cmd[2:].isdigit():
            f = int(cmd[2:])
            if 30_000 <= f <= 470_000_000:
                rig["freq"] = f
                return None
            return "?;"
        if cmd == "MD0":
            return f"MD0{rig['mode']};"
        if cmd.startswith("MD0") and len(cmd) == 4 and cmd[3] in MODES:
            rig["mode"] = cmd[3]
            return None
        if cmd == "SM0":
            s = rig["level"] + random.randint(-12, 12) if not rig["tx"] else 0
            return f"SM0{max(0, min(255, s)):03d};"
        if cmd == "TX":
            return f"TX{rig['tx']};"
        if cmd == "ID":
            return "ID0670;"
        return "?;"


def client(conn):
    buf = ""
    with conn:
        while True:
            try:
                data = conn.recv(256)
            except OSError:
                return
            if not data:
                return
            buf += data.decode("ascii", "replace")
            while ";" in buf:
                cmd, buf = buf.split(";", 1)
                reply = answer(cmd.strip().upper())
                if reply:
                    time.sleep(0.005)              # the radio takes a moment
                    try:
                        conn.sendall(reply.encode())
                    except OSError:
                        return


def serve():
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", PORT))
    s.listen()
    while True:
        conn, _ = s.accept()
        threading.Thread(target=client, args=(conn,), daemon=True).start()


threading.Thread(target=serve, daemon=True).start()
print(f"Pretend FT-991A on socket://127.0.0.1:{PORT}. Type tune 7.074, strong, weak, tx, rx, off or on.",
      flush=True)
for line in sys.stdin:
    w = line.strip().lower().split()
    with lock:
        if w[:1] == ["tune"] and len(w) == 2:
            try:
                rig["freq"] = int(round(float(w[1]) * 1e6))
                print(f"Dial at {rig['freq'] / 1e6:.6f} MHz", flush=True)
            except ValueError:
                print("tune 7.074", flush=True)
        elif w == ["strong"]:
            rig["level"] = 200
            print("A loud station", flush=True)
        elif w == ["weak"]:
            rig["level"] = 60
            print("Band noise", flush=True)
        elif w == ["tx"]:
            rig["tx"] = 2
            print("PTT pressed on the radio", flush=True)
        elif w == ["rx"]:
            rig["tx"] = 0
            print("PTT released", flush=True)
        elif w == ["off"]:
            rig["on"] = False
            print("Radio off: no answers", flush=True)
        elif w == ["on"]:
            rig["on"] = True
            print("Radio on", flush=True)
        elif w:
            print("tune 7.074, strong, weak, tx, rx, off or on", flush=True)
while True:                       # no console (started by a test): keep running
    time.sleep(3600)
