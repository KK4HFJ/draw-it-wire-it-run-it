"""A pretend relay_board.ino, for trying chapter 5 without hardware.

    python fake_relay_board.py            (listens on 127.0.0.1:7000)

Then set the panel's Serial Port to  socket://127.0.0.1:7000  and press Start.
It speaks exactly the same line protocol as the sketch: R1 ON, ALL OFF, STATUS,
PING; it replies with {"r1":..} lines, ERR lines and WATCHDOG.
"""
import json
import socket
import sys
import threading
import time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7000
WATCHDOG = 10.0


def serve(conn):
    relay = [False] * 4
    last_heard = time.time()
    lock = threading.Lock()

    def send(text):
        try:
            conn.sendall((text + "\r\n").encode())   # println ends lines with CR LF
        except OSError:
            pass

    def report():
        send(json.dumps({f"r{i + 1}": int(on) for i, on in enumerate(relay)}, separators=(",", ":")))

    def ticker():
        nonlocal last_heard
        while True:
            time.sleep(1)
            with lock:
                if any(relay) and time.time() - last_heard > WATCHDOG:
                    relay[:] = [False] * 4
                    send("WATCHDOG")
                report()

    threading.Thread(target=ticker, daemon=True).start()
    report()
    buf = b""
    while True:
        data = conn.recv(256)
        if not data:
            return
        buf += data
        while b"\n" in buf:
            raw, buf = buf.split(b"\n", 1)
            cmd = raw.decode(errors="replace").strip().upper()
            with lock:
                last_heard = time.time()
                if cmd in ("", "PING"):
                    continue
                if cmd == "STATUS":
                    report()
                elif cmd == "ALL OFF":
                    relay[:] = [False] * 4
                    report()
                elif len(cmd) >= 5 and cmd[0] == "R" and cmd[1] in "1234":
                    i, on = int(cmd[1]) - 1, cmd.endswith(" ON")
                    if on and ((i == 0 and relay[1]) or (i == 1 and relay[0])):
                        send("ERR interlock: R1 and R2 can't both be on")
                    else:
                        relay[i] = on
                    report()
                else:
                    send("ERR unknown command: " + cmd)


srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", PORT))
srv.listen(1)
print(f"fake relay board on socket://127.0.0.1:{PORT}  (Ctrl+C to stop)")
while True:
    c, _ = srv.accept()
    threading.Thread(target=serve, args=(c,), daemon=True).start()
