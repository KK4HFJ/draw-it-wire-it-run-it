"""Appendix A, part 2: the example panels for the controls that talk to something, each
against what the appendix says to run: a real Mosquitto, pyserial's loop://, PanelWorks'
power_meter, nut and weather simulators, chapter 8's fake UPS, and a pretend InfluxDB 2.
Run: xvfb-run -a python appA2_test.py   (all)   or   ... appA2_test.py mqtt nut   (some)"""
import json, os, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__))
BC = os.path.join(HERE, "..", "book")
D = os.path.join(BC, "appA")
MQ = "18841"

CASES = {
    "mqtt": ([(2000, "r['link'] = f.lblLink.Caption; f.cmdSend.Click()"), (3500, "r['in'] = f.lstIn.List")],
             [("connected, with the address it used", "r['link'] == 'Connected to localhost'"),
              ("the published note comes back", "any(x.endswith('cookbook/note  Hello from the cookbook') for x in r['in'])")]),
    "serial": ([(1500, "r['open'] = f.ser1.PortOpen; f.cmdSend.Click()"), (2500, "r['in'] = f.lstIn.List; r['port'] = f.lblPort.Caption")],
               [("loop:// opens by itself", "r['open'] is True"), ("what's sent comes back", "r['in'][:1] == ['< STATUS']"),
                ("the port is shown", "r['port'] == 'Port: loop://'")]),
    "watchdog": ([(2000, "f.cmdBeat.Click()"), (3000, "r['a'] = f.lblState.Caption"),
                  (14500, "r['b'] = f.lblState.Caption"), (20000, "r['c'] = f.lblState.Caption; f.cmdBeat.Click()"),
                  (21500, "r['d'] = f.lblState.Caption")],
                 [("heard: OK", "r['a'] == 'Kettle: OK'"), ("DeviceLost fired", "'kettle lost after' in OUT"), ("quiet 10 s: LATE", "r['b'] == 'Kettle: LATE'"),
                  ("quiet 15 s: LOST", "r['c'] == 'Kettle: LOST'"), ("heard again: back to OK", "r['d'] == 'Kettle: OK'")]),
    "modbus": ([(3000, "r['a'] = (f.lblVolts.Caption, f.lblAmps.Caption, f.lblRelay.Caption); f.cmdRelay.Click()"),
                (5000, "r['b'] = f.lblRelay.Caption; f.cmdRelay.Click()"), (7000, "r['c'] = f.lblRelay.Caption")],
               [("volts and amps from the meter", "r['a'][0].endswith(' V') and 200 < float(r['a'][0].split()[0]) < 260 and r['a'][1].endswith(' A')"),
                ("the button switches the relay coil, and back", "{r['a'][2], r['b']} == {'Relay on', 'Relay off'} and r['c'] == r['a'][2]")]),
    "snmp": ([(4000, "r['a'] = (f.lblModel.Caption, f.lblCharge.Caption, f.lblRuntime.Caption, f.lblSource.Caption)")],
             [("model, charge, runtime and source from UPS-MIB", "r['a'][0] != '' and r['a'][1].endswith(' %') and r['a'][1] != '-- %' "
               "and r['a'][2].endswith('min left') and r['a'][3] == 'On mains'")]),
    "nut": ([(3000, "r['a'] = (f.lblStatus.Caption, f.lblCharge.Caption, f.lblRuntime.Caption)"),
             (3100, "SAY('nut', 'cut')"), (6500, "r['b'] = (f.lblStatus.Caption, f.shpMains.FillColor)")],
            [("mains, charge and runtime", "r['a'][0] == 'On mains' and r['a'][1].startswith('Charge ') and r['a'][2].startswith('About ')"),
             ("cut: on battery, orange", "r['b'] == ('On battery', 'orange')")]),
    "webrequest": ([(3000, "r['a'] = (f.lblTemp.Caption, f.lblWind.Caption, f.lblWhen.Caption)")],
                   [("temperature, wind and the time", "r['a'][0].endswith(' °F') and r['a'][1].startswith('Wind ') and r['a'][2].startswith('Fetched at ')")]),
    "data": ([(500, "f.sldLevel.Value = 42; f.cmdLog.Click(); f.sldLevel.Value = 57; f.cmdLog.Click()"),
              (1200, "r['rows'] = f.grdLog.Rows; r['n'] = f.lblCount.Caption")],
             [("two rows, newest first, in the Grid with no code", "[row[1] for row in r['rows']][:2] in (['57', '42'], [57, 42], [57.0, 42.0], ['57.0', '42.0'])"),
              ("Logged reports the row", "r['n'] == '2 rows; the last one: 57'")]),
    "influx": ([(12000, "r['a'] = (f.lblLink.Caption, f.lblWritten.Caption, f.influx.Written)")],
               [("connected, and points written every 5 s", "r['a'][0] == 'InfluxDB is taking points' and r['a'][2] >= 2 "
                 "and r['a'][1] == str(r['a'][2]) + ' points written'"),
                ("the server got cookbook temp=68", "any('cookbook' in l and 'temp=68' in l for l in INFLUX)")]),
    "alarms": ([(600, "f.sldTemp.Value = 15"), (1800, "r['a'] = f.alm1.State('Warm')"), (4500, "r['b'] = (f.alm1.State('Warm'), f.lblSummary.Caption)"),
                (4600, "f.sldTemp.Value = 35"), (5800, "r['c'] = (f.alm1.State('Thawing'), f.alm1.HighestPriority)"),
                (5900, "f.cmdAck.Click(); f.sldTemp.Value = 9"), (7500, "r['d'] = f.alm1.State('Warm')"),
                (7600, "f.sldTemp.Value = 0"), (9000, "r['e'] = (f.alm1.State('Warm'), f.alm1.State('Thawing'))")],
               [("over 10: pending for its 3 s delay", "r['a'] == 'Pending'"), ("then Active, and the summary counts it", "r['b'] == ('Active', '1 alarm, 1 unacknowledged')"),
                ("over 32: Thawing, priority 1", "r['c'] == ('Active', 1)"), ("9 is inside the deadband: still not cleared", "r['d'] in ('Acked', 'Active')"),
                ("back to 0: both clear", "r['e'][0] in ('Cleared', 'Normal') and r['e'][1] in ('Cleared', 'Normal')")]),
}

SIMS = {}
INFLUX = []


def start(name, args, stdin=False):
    SIMS[name] = subprocess.Popen(args, stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)


class Influx(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):                       # /ping and /health
        self.send_response(204); self.end_headers()
    def do_HEAD(self): self.do_GET()
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        INFLUX.extend(self.rfile.read(n).decode().splitlines())
        self.send_response(204); self.end_headers()


def child(stem):
    steps, _ = CASES[stem]
    sys.path.insert(0, HERE)
    from panelworks.runtime import load_form
    say_to = {"nut": None}
    if stem == "nut":
        import socket
    f = load_form(os.path.join(D, f"cb_{stem}.json"))
    r = {}

    def SAY(sim, word):                     # the parent owns the simulators: ask it through stdout
        print("SAY", sim, word, flush=True)
    last = 0
    for at, code in steps:
        f.root.after(at, lambda code=code: exec(code, {"f": f, "r": r, "os": os, "SAY": SAY}))
        last = max(last, at)
    f.root.after(last + 400, f.root.quit)
    f.root.mainloop()
    print("RESULT", repr(r), flush=True)


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    child(sys.argv[2]); sys.exit(0)

stems = sys.argv[1:] or list(CASES)
env = dict(os.environ, PW_MQTT_PORT=MQ)
if {"mqtt", "watchdog"} & set(stems):
    start("mq", ["mosquitto", "-p", MQ])
if "modbus" in stems:
    start("meter", [sys.executable, "-m", "panelworks", "--simulator", "power_meter"])
if "snmp" in stems:
    start("ups", [sys.executable, os.path.join(BC, "ch08", "fake_ups.py")], stdin=True)
if "nut" in stems:
    start("nut", [sys.executable, "-m", "panelworks", "--simulator", "nut", "--no-auto"], stdin=True)
if "webrequest" in stems:
    start("wx", [sys.executable, "-m", "panelworks", "--simulator", "weather"])
    env["WEATHER_URL"] = "http://127.0.0.1:5023/v1/forecast"
if "influx" in stems:
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Influx)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    env.update(INFLUX_URL=f"http://127.0.0.1:{srv.server_address[1]}", INFLUX_TOKEN="cookbook-token")
if "data" in stems and os.path.exists(os.path.join(D, "CbData.db")):
    os.remove(os.path.join(D, "CbData.db"))
time.sleep(3.0)                              # the pymodbus simulator takes a moment

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

for stem in stems:
    p = subprocess.Popen([sys.executable, __file__, "--child", stem], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, env=env)
    out = []
    for line in p.stdout:
        out.append(line)
        if line.startswith("SAY "):
            _, sim, word = line.split(None, 2)
            SIMS[sim].stdin.write(word); SIMS[sim].stdin.flush()
    p.wait(timeout=90)
    OUT = "".join(out)
    res = [l for l in out if l.startswith("RESULT ")]
    r = eval(res[-1][7:]) if res else {}
    for label, cond in CASES[stem][1]:
        try:
            good = eval(cond, {"r": r, "OUT": OUT, "INFLUX": INFLUX})
        except Exception:
            good = False
        check(f"{stem}: {label}", good, "" if good else (repr(r)[:200] + " " + OUT[-250:]))
for p in SIMS.values():
    p.kill()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
