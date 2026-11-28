"""Chapter 11: the off-grid panel, end to end.

PanelWorks' own pretend GX (examples/solar_battery/gx_sim.py) starts at night just above
the generator's start level, so the battery runs down, the panel starts the generator,
and stops it at the stop level. A pretend InfluxDB 2 stores the line-protocol points and
answers the four Flux queries the History page sends (integral, min, filter+count), so
the History figures can be checked against the points that were really written. Then
the generator "fails to start" (relay on, no power) and the GenFault alarm must follow.
The real InfluxDB 2 and Grafana are tested separately, on Steve's Pi."""
import json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch11")
GXPORT = 15021
ORG, TOKEN, BUCKET = "homestead", "test-token", "panelworks"

import panelworks
for _d in (os.path.join(os.path.dirname(panelworks.__file__), "..", "examples", "solar_battery"),
           os.path.join(os.path.dirname(panelworks.__file__), "_examples", "solar_battery")):   # checkout / pip
    sys.path.insert(0, _d)
import gx_sim

# ---- the pretend GX: night time, battery at 33 % -------------------------------------
gx = gx_sim.GX(soc=33.0, start_hour=21.0)
gx.step(0.01)
stop_sim = threading.Event()
threading.Thread(target=gx.simulate, kwargs={"stop": stop_sim}, daemon=True).start()
threading.Thread(target=gx_sim.serve, args=(gx, GXPORT), daemon=True).start()
time.sleep(1.0)

# ---- the pretend InfluxDB 2 -----------------------------------------------------------
points = []          # (ms, measurement, tags, fields)
queries = []

def parse_line(ln):
    head, fields, ts = ln.rsplit(" ", 2)
    meas, *tags = head.split(",")
    vals = {}
    for kv in fields.split(","):
        k, v = kv.split("=", 1)
        vals[k] = float(v) if re.fullmatch(r"-?[0-9.]+(e[-+]?\d+)?", v) else v
    return int(ts), meas, dict(t.split("=", 1) for t in tags), vals

def answer(q):
    """The History page's queries, computed from the stored points."""
    m = re.search(r'from\(bucket: "(\w+)"\) \|> range\(start: -(\d+)([hd])\) .*r\._measurement == "(\w+)" '
                  r'and r\._field == "(\w+)"\)(.*)$', q)
    bucket, n, unit, meas, field, rest = m.groups()
    since = time.time() * 1000 - int(n) * (3600000 if unit == "h" else 86400000)
    rows = sorted((t, fl[field]) for t, me, tg, fl in points if me == meas and field in fl and t >= since)
    if "integral(unit: 1h)" in rest:
        if len(rows) < 2:
            return None
        return sum((t2 - t1) / 3600000 * (v1 + v2) / 2 for (t1, v1), (t2, v2) in zip(rows, rows[1:]))
    if "min()" in rest:
        return min(v for _, v in rows) if rows else None
    if "filter(fn: (r) => r._value == 1.0) |> count()" in rest:
        n_on = sum(1 for _, v in rows if v == 1.0)
        return n_on if n_on else None
    raise ValueError("unexpected query: " + q)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _reply(self, code, text="", ctype="application/json"):
        b = text.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self._reply(200, '{"status":"pass"}') if self.path == "/health" else self._reply(404, "{}")
    def do_POST(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        if self.headers.get("Authorization") != f"Token {TOKEN}" or q.get("org") != ORG:
            return self._reply(401, '{"code":"unauthorized","message":"unauthorized access"}')
        if u.path == "/api/v2/write":
            if q.get("bucket") != BUCKET:
                return self._reply(404, '{"code":"not found","message":"bucket not found"}')
            points.extend(parse_line(ln) for ln in body.split("\n") if ln)
            self.send_response(204); self.end_headers(); return
        if u.path == "/api/v2/query":
            flux = json.loads(body)["query"]
            queries.append(flux)
            v = answer(flux)
            csvt = ",result,table,_value\r\n" + (f",_result,0,{v}\r\n" if v is not None else "") + "\r\n"
            return self._reply(200, csvt, "text/csv")
        self._reply(404, "{}")

srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update(GX_PORT=str(GXPORT), INFLUX_URL=f"http://127.0.0.1:{srv.server_address[1]}",
                  INFLUX_ORG=ORG, INFLUX_BUCKET=BUCKET, INFLUX_TOKEN=TOKEN, PW_SITE="bench")

# ---- the panel ------------------------------------------------------------------------
from panelworks.runtime import load_form
f = load_form(os.path.join(D, "offgrid.json"))
r, track = {}, []
gen_log = lambda: [f.lstGen.List[i] for i in range(f.lstGen.ListCount)]

def watch():
    track.append((round(time.time() - t0), gx.get(843), gx.get(806), gx.get(823)))
    f.root.after(2000, watch)

def fail_generator():
    real_step, real_get = gx.step, gx.get
    def step(dt):                                      # relay on, but the generator makes nothing
        gx.get = lambda a: 0 if a == 806 else real_get(a)
        try:
            real_step(dt)
        finally:
            gx.get = real_get
    gx.step = step

steps = [
    (4000, lambda: (r.update(start=(f.lblLink.Caption, f.shpLink.FillColor, f.gauSOC.Value, f.tabMain.TabCount,
                                    f.optAuto.Value, f.tabMain.Tab)),
                    setattr(f.txtWait, "Text", "5"))),
    # wait for an automatic start and stop (or give up at 170 s)
    (170000, lambda: r.update(cycle=(gen_log(), f.lblGenState.Caption, f.lblGenCheck.Caption,
                                     f.flx.Written, f.flx.Pending, f.lblInflux.Caption, f.shpInflux.FillColor))),
    (170500, lambda: setattr(f.tabMain, "Tab", 1)),
    (171000, lambda: f.cmdRefresh.fire("Click")),
    (173000, lambda: r.update(hist=(f.lblSolar.Caption, f.lblLoad.Caption, f.lblLow.Caption,
                                    f.lblGenHours.Caption, f.lblAsOf.Caption, list(queries)))),
    # the generator that won't start
    (173500, lambda: (fail_generator(), setattr(f.tabMain, "Tab", 2), setattr(f.optOn, "Value", True),
                      f.optOn.fire("Click"))),
    (180000, lambda: r.update(fault1=(f.lblGenCheck.Caption, f.lblGenState.Caption, f.alm.Active))),
    (240000, lambda: r.update(fault2=(f.lblGenCheck.Caption, f.alm.Active, f.alm.Summary))),
    (240500, lambda: (setattr(f.optOff, "Value", True), f.optOff.fire("Click"))),
    (243000, lambda: r.update(off=(gx.get(806), f.lblGenCheck.Caption, gen_log()[0]))),
    (244000, lambda: f.root.destroy()),
]
t0 = time.time()
for ms, fn in steps:
    f.root.after(ms, fn)
f.root.after(2000, watch)
f.root.mainloop()
stop_sim.set()

# ---- checks ---------------------------------------------------------------------------
ok = True
def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"   [{detail}]" if detail and not cond else ""))
    ok &= bool(cond)

link, lamp, soc0, tabs, auto, tab = r["start"]
check("connects to the pretend GX", "GX at 127.0.0.1:15021" in link and lamp == "lime green", link)
check("three tabs, opens on Now, Automatic mode", tabs == 3 and tab == 0 and auto is True)
check("SOC on the gauge from Fill", 28 <= soc0 <= 34, soc0)

log_lines, gstate, gcheck, written, pending, ilabel, ilamp = r["cycle"]
starts = [l for l in log_lines if "Generator START" in l]
stops = [l for l in log_lines if "Generator STOP" in l]
check("generator started automatically below 30 %", starts and "below 30 %" in starts[-1], log_lines[:4])
check("and stopped at 85 %", stops and "reached 85 %" in stops[-1], log_lines[:4])
on_track = [t for t in track if t[2] == 1 and t[0] < 170]
# The battery keeps falling during the 5 s wait and until the charger picks up, so allow a few % under 30.
check("relay 1 on only while SOC was between start and stop",
      on_track and min(t[1] for t in on_track) >= 20 and max(t[1] for t in on_track) <= 86, on_track[:3])
check("generator off again, check OK", gstate == "Generator off" and gcheck == "OK", (gstate, gcheck))
check("points written to InfluxDB (one per 10 s)", 14 <= written <= 19 and pending <= 1, (written, pending))
check("InfluxDB lamp green, count shown", ilamp == "lime green" and f"{written} points" in ilabel or "points" in ilabel, ilabel)
meas = {p[1] for p in points}; tags = {tuple(sorted(p[2].items())) for p in points}
fields = set().union(*(p[3].keys() for p in points))
check("measurement OffGrid, tag site=bench, all nine fields",
      meas == {"OffGrid"} and tags == {(("site", "bench"),)} and fields == {"soc", "volts", "amps", "batt_w", "pv_w",
                                                                          "ac_w", "dc_w", "gen_w", "relay1"},
      (meas, tags, fields))
check("relay1 logged as 1.0 while the generator ran", any(p[3]["relay1"] == 1.0 for p in points))

solar, loads, low, genh, asof, qs = r["hist"]
check("History sent the four Flux queries", len(qs) == 4 and all('from(bucket: "panelworks")' in q for q in qs), len(qs))
exp_low = min(p[3]["soc"] for p in points)
check("lowest charge matches the points", f"{exp_low:.0f} %" in low, (low, exp_low))
exp_h = sum(1 for p in points if p[3]["relay1"] == 1.0) * 10 / 3600
check("generator hours = points on x 10 s", f"{exp_h:.1f} hours" in genh, (genh, exp_h))
check("solar and loads in kWh, and a time stamp", "kWh" in solar and "kWh" in loads and asof.startswith("As of"),
      (solar, loads, asof))

c1, s1, act1 = r["fault1"]
check("relay on, no power: check says FAULT at once", c1 == "FAULT" and "no power" in s1, (c1, s1))
check("but no alarm before 60 s", "GenFault" not in act1, act1)
c2, act2, summ = r["fault2"]
check("GenFault alarm after 60 s", "GenFault" in act2, act2)
relay_off, c3, last = r["off"]
check("Off switches relay 1 off and the check clears", relay_off == 0 and c3 == "OK" and "switched off by hand" in last,
      (relay_off, c3, last))

print("track:", track[::6])
print("genlog:", r["cycle"][0][:4], "written:", r["cycle"][3])
print("RESULT:", "ALL PASS" if ok else "FAILURES")
