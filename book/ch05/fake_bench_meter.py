"""A pretend bench_meter.ino: a warming probe and a wandering load.

    python fake_bench_meter.py        (listens on 127.0.0.1:7001)

Set the panel's Serial Port to  socket://127.0.0.1:7001 .
"""
import json, math, random, socket, sys, threading, time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7001


def serve(conn):
    t0 = time.time()
    while True:
        t = time.time() - t0
        temp = 22 + 40 * (1 - math.exp(-t / 120)) + random.uniform(-0.2, 0.2)
        amps = 2.0 + 1.5 * math.sin(t / 15) + random.uniform(-0.05, 0.05)
        line = json.dumps({"temp": round(temp, 1), "amps": round(amps, 2)}, separators=(",", ":"))
        try:
            conn.sendall((line + "\r\n").encode())
        except OSError:
            return
        time.sleep(1)


srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", PORT))
srv.listen(1)
print(f"fake bench meter on socket://127.0.0.1:{PORT}  (Ctrl+C to stop)")
while True:
    c, _ = srv.accept()
    threading.Thread(target=serve, args=(c,), daemon=True).start()
