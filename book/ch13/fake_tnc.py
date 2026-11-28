"""
fake_tnc.py - a pretend packet TNC for chapter 13, speaking KISS over TCP the way
Dire Wolf does on its port 8001. The panel reaches it as socket://127.0.0.1:7015.

    python fake_tnc.py [port]                      (default 7015)

It "hears" APRS packets from three pretend stations and passes each to the panel as
a KISS frame. The calls are made up on purpose (DEMO-9, TEST-7, FAKE-1), so they
can't be anyone's real callsign. Frames the panel sends are "transmitted": printed
here, then heard again a second later through a pretend digipeater, DIGI1, as a real
beacon would be.

Type a word and Enter:

    busy     the pretend stations beacon every 3 s instead of every 10
    quiet    nobody on the air
    normal   back to every 10 s
    bad      one corrupted frame, which the panel should ignore
"""
import socket
import sys
import threading
import time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7015
FEND, FESC, TFEND, TFESC = 0xC0, 0xDB, 0xDC, 0xDD
STATIONS = [
    ("DEMO-9", "!3610.20N/08647.50W>Mobile, 146.52 simplex"),
    ("TEST-7", ">On the air for the PanelWorks book"),
    ("FAKE-1", "!3612.00N/08645.00W#Pretend digipeater"),
]
state = {"every": 10.0, "next": 0, "bad": False}
clients = []
lock = threading.Lock()


def addr(call, last=False, heard=False):
    """'DEMO-9' -> the 7-byte AX.25 address: six letters shifted left one bit, then the SSID."""
    name, _, ssid = call.partition("-")
    b = bytes((ord(c) << 1) for c in name.upper().ljust(6)[:6])
    return b + bytes([0x60 | (int(ssid or 0) << 1) | (0x80 if heard else 0) | (1 if last else 0)])


def frame(src, dest, path, info, heard=()):
    calls = [dest, src] + list(path)
    out = b""
    for i, c in enumerate(calls):
        out += addr(c, last=(i == len(calls) - 1), heard=(c in heard))
    return out + b"\x03\xf0" + info.encode("ascii", "replace")


def kiss(ax25):
    body = ax25.replace(bytes([FESC]), bytes([FESC, TFESC])).replace(bytes([FEND]), bytes([FESC, TFEND]))
    return bytes([FEND, 0x00]) + body + bytes([FEND])


def unkiss(stream):
    """Split a byte stream into the AX.25 frames inside its KISS data frames."""
    frames = []
    for chunk in stream.split(bytes([FEND])):
        if len(chunk) < 2 or chunk[0] != 0x00:
            continue
        frames.append(chunk[1:].replace(bytes([FESC, TFEND]), bytes([FEND]))
                      .replace(bytes([FESC, TFESC]), bytes([FESC])))
    return frames


def decode(ax25):
    calls, i = [], 0
    while i + 7 <= len(ax25):
        a = ax25[i:i + 7]
        call = "".join(chr(c >> 1) for c in a[:6]).strip()
        ssid = (a[6] >> 1) & 0x0F
        calls.append(call + (f"-{ssid}" if ssid else ""))
        i += 7
        if a[6] & 1:
            break
    info = ax25[i + 2:].decode("ascii", "replace")
    return calls[1], calls[0], calls[2:], info


def broadcast(data):
    for conn in list(clients):
        try:
            conn.sendall(data)
        except OSError:
            clients.remove(conn)


def from_panel(conn):
    buf = b""
    while True:
        try:
            data = conn.recv(1024)
        except OSError:
            return
        if not data:
            return
        buf += data
        if buf.count(bytes([FEND])) >= 2:
            last = buf.rfind(bytes([FEND]))
            for ax in unkiss(buf[:last + 1]):
                src, dest, path, info = decode(ax)
                print(f"Transmit: {src}>{dest}{',' + ','.join(path) if path else ''}:{info}", flush=True)
                heard = frame(src, dest, ["DIGI1"] + [p for p in path if not p.startswith("WIDE1")], info,
                              heard=("DIGI1",))
                threading.Timer(1.0, broadcast, args=(kiss(heard),)).start()
            buf = buf[last + 1:]


def serve():
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", PORT))
    s.listen()
    while True:
        conn, _ = s.accept()
        clients.append(conn)
        threading.Thread(target=from_panel, args=(conn,), daemon=True).start()


def air():
    n = 0
    while True:
        time.sleep(0.2)
        with lock:
            if not state["every"] or time.time() < state["next"]:
                continue
            state["next"] = time.time() + state["every"]
            bad = state["bad"]
            state["bad"] = False
        src, info = STATIONS[n % len(STATIONS)]
        n += 1
        f = frame(src, "APRS", ["WIDE1-1", "WIDE2-1"], info)
        if bad:
            f = f[:5]                            # a frame cut off by a burst of noise
        broadcast(kiss(f))


threading.Thread(target=serve, daemon=True).start()
threading.Thread(target=air, daemon=True).start()
print(f"Pretend KISS TNC on socket://127.0.0.1:{PORT}. Type busy, quiet, normal or bad.", flush=True)
for line in sys.stdin:
    w = line.strip().lower()
    with lock:
        if w == "busy":
            state.update(every=3.0, next=0)
        elif w == "quiet":
            state["every"] = 0
        elif w == "normal":
            state.update(every=10.0, next=0)
        elif w == "bad":
            state.update(bad=True, next=0)
        elif w:
            print("busy, quiet, normal or bad", flush=True)
            continue
    print(f"OK: {w}", flush=True)
while True:
    time.sleep(3600)
