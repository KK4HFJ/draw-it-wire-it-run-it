"""Chapter 11, part b: fake_esp32_gx.ino, compiled for the PC, against the off-grid panel.

The sketch runs with the stand-in Arduino and modbus-esp8266 headers (tests/host); its
Modbus TCP server listens on GW_PORT. The panel must read it, switch the generator on
through relay 1 (register 806), and see the generator's power. Then SIGUSR1 "presses"
BOOT: the generator breaks, and the panel's check must say FAULT."""
import os, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch11")
H = os.path.join(HERE, "host")
PORT = 15502
subprocess.run([os.path.join(H, "build_sketch.sh"), os.path.join(D, "fake_esp32_gx", "fake_esp32_gx.ino"),
                "/tmp/fake_gx", os.path.join(H, "libs")], check=True)
sk = subprocess.Popen(["/tmp/fake_gx"], env={**os.environ, "GW_PORT": str(PORT)},
                      stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
time.sleep(1.0)
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
points, down = [], [False]
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b'{"status":"pass"}')
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        if down[0]:
            self.send_response(503); self.end_headers(); return
        points.extend(int(ln.rsplit(" ", 1)[1]) for ln in body.split("\n") if ln)
        self.send_response(204); self.end_headers()
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update(GX_PORT=str(PORT), INFLUX_URL=f"http://127.0.0.1:{srv.server_address[1]}",
                  INFLUX_ORG="x", INFLUX_TOKEN="x")

from panelworks.runtime import load_form
f = load_form(os.path.join(D, "offgrid.json"))
r = {}
steps = [
    (4000, lambda: (r.update(a=(f.lblLink.Caption, f.gauSOC.Value, f.lblVolts.Caption, f.lblLoads.Caption)),
                    setattr(f.optOn, "Value", True), f.optOn.fire("Click"))),
    (8000, lambda: (r.update(b=(f.lblGenState.Caption, f.lblGenCheck.Caption, f.lblGen.Caption)),
                    sk.send_signal(signal.SIGUSR1))),
    (12000, lambda: r.update(c=(f.lblGenState.Caption, f.lblGenCheck.Caption))),
    (12500, lambda: (setattr(f.optOff, "Value", True), f.optOff.fire("Click"))),
    (15000, lambda: (r.update(d=(f.lblGenState.Caption, f.lblGenCheck.Caption, f.flx.Written)), down.__setitem__(0, True))),
    (47000, lambda: (r.update(e=(f.shpInflux.FillColor, f.flx.Pending, f.lblLogged.Caption, f.flx.Written)),
                     down.__setitem__(0, False))),
    (95000, lambda: (r.update(g=(f.shpInflux.FillColor, f.flx.Pending, f.flx.Written, sorted(points))), sk.kill())),
    (99000, lambda: r.update(h=(f.shpLink.FillColor, f.alm.Active))),
    (104000, lambda: r.update(i=(f.shpLink.FillColor, f.alm.Active, f.lblLink.Caption))),
    (104500, lambda: f.root.destroy()),
]
for ms, fn in steps:
    f.root.after(ms, fn)
f.root.mainloop()
sk.terminate()
err = sk.stderr.read()

ok = True
def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"   [{detail}]" if detail and not cond else ""))
    ok &= bool(cond)

link, soc, volts, loads = r["a"]
check("panel reads the ESP32 GX", f"127.0.0.1:{PORT}" in link and 50 <= soc <= 60 and "V" in volts and "AC" in loads,
      r["a"])
check("relay 1 on: generator 3000 W", r["b"][0] == "Generator running, 3000 W" and r["b"][1] == "OK", r["b"])
check("BOOT breaks it: FAULT", r["c"][1] == "FAULT" and "no power" in r["c"][0], r["c"])
check("Off: generator off, check OK", r["d"][0] == "Generator off" and r["d"][1] == "OK", r["d"])
check("points written while InfluxDB is up", r["d"][2] >= 1, r["d"])
lamp, pend, logged, w_down = r["e"]
check("InfluxDB down: lamp red, points wait", lamp == "red" and pend >= 2 and "InfluxDB" in logged, r["e"])
lamp2, pend2, w2, ts = r["g"]
gaps = [(b - a) / 1000 for a, b in zip(ts, ts[1:])]
check("back up: all written, lamp green, no gap", lamp2 == "lime green" and pend2 <= 1 and w2 >= w_down + pend - 1
      and max(gaps) < 15, (lamp2, pend2, w2, max(gaps) if gaps else None))
check("GX gone: lamp red at once, no NoGX alarm yet", r["h"][0] == "red" and "NoGX" not in r["h"][1], r["h"])
check("NoGX alarm after 5 s", "NoGX" in r["i"][1], r["i"])
check("sketch printed its banner and the BOOT message",
      "Pretend Victron GX" in err and "Generator BROKEN" in err, err[:200])
print("RESULT:", "ALL PASS" if ok else "FAILURES")
