"""fake_thermostat.py - a pretend thermostat with a serial-style text protocol, served over
TCP so a panel can open it as socket://127.0.0.1:7100 (Appendix D).

    python fake_thermostat.py [port]             (default 7100)

The protocol, one line each way, ending in a newline:
    T?          ->  T=68.4            the room temperature, °F
    S?          ->  S=70              the set point
    SET 72      ->  OK                change the set point (50 to 90), or ERR range
    H?          ->  H=1               the heat: 1 on, 0 off
    anything    ->  ERR unknown
It also reports by itself every 2 s:  T=68.4 S=70 H=1

Type a word and Enter to make it misbehave, the way real devices do:
    cold        open a window: the room drops 10 °F
    garbage     send one line of noise
    slow        answer the next question 3 s late
    dead        stop answering (and stop reporting) until you type ok
    ok          back to normal
    quit
"""
import random, socket, sys, threading, time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7100
s = {"temp": 66.0, "set": 70, "heat": False, "dead": False, "slow": False}
lock = threading.Lock()
clients = []


def physics():                       # the room: heat on warms it, off it cools; a little noise
    while True:
        time.sleep(1)
        with lock:
            s["temp"] += (0.3 if s["heat"] else -0.1) + random.uniform(-0.05, 0.05)
            if s["temp"] < s["set"] - 0.5:   # a simple thermostat, with a 1 °F band
                s["heat"] = True
            elif s["temp"] > s["set"] + 0.5:
                s["heat"] = False


def answer(line):
    cmd = line.strip().upper()
    with lock:
        if cmd == "T?":
            return f"T={s['temp']:.1f}"
        if cmd == "S?":
            return f"S={s['set']}"
        if cmd == "H?":
            return f"H={int(s['heat'])}"
        if cmd.startswith("SET "):
            try:
                v = int(cmd[4:])
            except ValueError:
                return "ERR range"
            if not 50 <= v <= 90:
                return "ERR range"
            s["set"] = v
            return "OK"
    return "ERR unknown"


def send(conn, text):
    try:
        conn.sendall((text + "\n").encode())
    except OSError:
        pass


def serve(conn):
    clients.append(conn)
    buf = b""
    while True:
        try:
            data = conn.recv(256)
        except OSError:
            break
        if not data:
            break
        buf += data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            if s["dead"]:
                continue
            if s["slow"]:
                s["slow"] = False
                time.sleep(3)
            send(conn, answer(line.decode(errors="replace")))
    clients.remove(conn)


def report():                        # what it says without being asked
    while True:
        time.sleep(2)
        if not s["dead"]:
            with lock:
                line = f"T={s['temp']:.1f} S={s['set']} H={int(s['heat'])}"
            for c in list(clients):
                send(c, line)


def listen():
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", PORT))
    srv.listen()
    print(f"Pretend thermostat on socket://127.0.0.1:{PORT}. Type cold, garbage, slow, dead, ok or quit.")
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=serve, args=(conn,), daemon=True).start()


for fn in (physics, report, listen):
    threading.Thread(target=fn, daemon=True).start()
for word in sys.stdin:
    w = word.strip().lower()
    with lock:
        if w == "cold":
            s["temp"] -= 10
        elif w == "garbage":
            for c in list(clients):
                send(c, "\x07#%T=?? 9 9")
        elif w == "slow":
            s["slow"] = True
        elif w == "dead":
            s["dead"] = True
        elif w == "ok":
            s["dead"] = False
        elif w == "quit":
            break
