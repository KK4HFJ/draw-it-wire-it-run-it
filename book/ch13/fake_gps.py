"""
fake_gps.py - a pretend GPS receiver for chapter 13: NMEA sentences once a second,
served over TCP so the panel reaches it as socket://127.0.0.1:7014.

    python fake_gps.py [port]                      (default 7014)

Each second it sends what a u-blox module sends by default, cut down to the two
sentences the panel reads, each ending CR LF:

    $GPRMC,123519.00,A,3609.762,N,08646.896,W,0.0,0.0,231126,,,A*hh   time, fix, position, date
    $GPGGA,123519.00,3609.762,N,08646.896,W,1,08,0.9,182.0,M,-33.0,M,,*hh   fix quality, satellites, altitude

Type a word and Enter:

    lost            no fix (indoors, or the antenna's unplugged): status V, no position
    fix             a fix again
    goto LAT LON    move, in decimal degrees (west and south negative): goto 44.59 -75.17
    garbage         one sentence with a wrong checksum, which the panel should ignore
"""
import socket
import sys
import threading
import time
from datetime import datetime, timezone

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7014
gps = {"lat": 36.16270, "lon": -86.78160, "alt": 182.0, "fix": True, "sats": 8, "garbage": False}
clients = []
lock = threading.Lock()


def checksum(body):
    c = 0
    for ch in body:
        c ^= ord(ch)
    return f"{c:02X}"


def sentence(body):
    return f"${body}*{checksum(body)}\r\n"


def ddmm(value, lat):
    """36.1627 -> ('3609.762', 'N'): NMEA's degrees and decimal minutes."""
    hemi = ("N" if value >= 0 else "S") if lat else ("E" if value >= 0 else "W")
    v = abs(value)
    deg = int(v)
    minutes = (v - deg) * 60
    return (f"{deg:02d}{minutes:06.3f}" if lat else f"{deg:03d}{minutes:06.3f}"), hemi


def burst():
    now = datetime.now(timezone.utc)
    t, d = now.strftime("%H%M%S.00"), now.strftime("%d%m%y")
    with lock:
        if gps["fix"]:
            la, ns = ddmm(gps["lat"], True)
            lo, ew = ddmm(gps["lon"], False)
            rmc = f"GPRMC,{t},A,{la},{ns},{lo},{ew},0.0,0.0,{d},,,A"
            gga = f"GPGGA,{t},{la},{ns},{lo},{ew},1,{gps['sats']:02d},0.9,{gps['alt']:.1f},M,-33.0,M,,"
        else:
            rmc = f"GPRMC,{t},V,,,,,,,{d},,,N"
            gga = f"GPGGA,{t},,,,,0,00,99.9,,,,,,"
        out = sentence(rmc) + sentence(gga)
        if gps["garbage"]:
            gps["garbage"] = False
            out += "$GPRMC,000000.00,A,0000.000,N,00000.000,E,0.0,0.0,010100,,,A*00\r\n"
    return out.encode("ascii")


def serve():
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", PORT))
    s.listen()
    while True:
        conn, _ = s.accept()
        clients.append(conn)


def send():
    while True:
        data = burst()
        for conn in list(clients):
            try:
                conn.sendall(data)
            except OSError:
                clients.remove(conn)
        time.sleep(1)


threading.Thread(target=serve, daemon=True).start()
threading.Thread(target=send, daemon=True).start()
print(f"Pretend GPS on socket://127.0.0.1:{PORT}. Type lost, fix, goto LAT LON or garbage.", flush=True)
for line in sys.stdin:
    w = line.strip().lower().split()
    with lock:
        if w == ["lost"]:
            gps["fix"] = False
            print("No fix", flush=True)
        elif w == ["fix"]:
            gps["fix"] = True
            print("Fix", flush=True)
        elif w[:1] == ["goto"] and len(w) == 3:
            try:
                gps["lat"], gps["lon"] = float(w[1]), float(w[2])
                print(f"Now at {gps['lat']}, {gps['lon']}", flush=True)
            except ValueError:
                print("goto 44.59 -75.17", flush=True)
        elif w == ["garbage"]:
            gps["garbage"] = True
            print("One bad sentence on its way", flush=True)
        elif w:
            print("lost, fix, goto LAT LON or garbage", flush=True)
while True:
    time.sleep(3600)
