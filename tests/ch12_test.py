"""Chapter 12: the garden irrigation panel, end to end.

Real Mosquitto, the pretend garden node and the pretend Open-Meteo, with a "minute"
of one second (GARDEN_MINUTE=1). A morning check waters the two dry zones one after
the other; then rain is forecast, showers just under the limit, the cistern runs
low, a valve sticks, the forecast service fails, and the node vanishes."""
import json, os, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch12")
PORT, WX = 18852, 5025

conf = tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False)
conf.write(f"listener {PORT} 127.0.0.1\nallow_anonymous true\n"); conf.close()
broker = subprocess.Popen(["mosquitto", "-c", conf.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)
env = {**os.environ, "GARDEN_MINUTE": "1"}
node = subprocess.Popen([sys.executable, os.path.join(D, "fake_garden.py"), "localhost", str(PORT)],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, env=env)
wx = subprocess.Popen([sys.executable, os.path.join(D, "fake_forecast.py"), str(WX)],
                      stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
os.environ.update(PW_MQTT_PORT=str(PORT), GARDEN_MINUTE="1", WEATHER_LAT="36.55", WEATHER_LON="-85.5",
                  WEATHER_URL=f"http://127.0.0.1:{WX}/v1/forecast")

T0 = time.time()
import paho.mqtt.client as paho
events, cmds = [], []
pub = paho.Client(paho.CallbackAPIVersion.VERSION2)
pub.on_message = lambda c, u, m: (cmds if m.topic.endswith("/cmd") else events).append(
    (round(time.time() - T0, 1), m.topic, m.payload.decode()))
pub.connect("localhost", PORT)
pub.subscribe([("home/garden/event", 0), ("home/garden/valve/+/cmd", 0)])
pub.loop_start()
cistern = lambda level: pub.publish("home/cistern/telemetry", json.dumps({"level": level}), retain=True)
cistern(70)
time.sleep(1.0)

while time.localtime().tm_sec > 40:              # the morning check must fire in this minute
    time.sleep(1)
for name in ("Garden.db",):
    if os.path.exists(os.path.join(D, name)):
        os.remove(os.path.join(D, name))
from panelworks.runtime import load_form
T0 = time.time()
f = load_form(os.path.join(D, "garden.json"))
r = {}
say = lambda p, w: (p.stdin.write(w + "\n"), p.stdin.flush())
entries = lambda: {e["name"]: e["state"] for e in f.alm.Entries}
log = lambda: f.datWater.Query("SELECT zone, minutes, note FROM watering ORDER BY id")
valves = lambda: [f.shpValve(z).FillColor for z in (1, 2, 3, 4)]
soil = lambda: [f.pbSoil(z).Value for z in (1, 2, 3, 4)]


def snap(key, extra=None):
    r[key] = dict(valves=valves(), soil=soil(), decision=f.lblDecision.Caption, log=log(),
                  check=f.lblValveCheck.Caption, alarms=entries(), extra=extra)


steps = [
    (4000,  lambda: (snap("a", dict(soil_lbl=[f.lblSoil(z).Caption for z in (1, 2, 3, 4)], node=f.lblNode.Caption,
                                    today=f.lblToday.Caption, tomorrow=f.lblTomorrow.Caption,
                                    expected=f.lblExpected.Caption, wx=f.shpWx.FillColor,
                                    cistern=f.lblCistern.Caption)),
                     setattr(f.txtStart, "Text", time.strftime("%H:%M")))),
    (11000, lambda: snap("b", dict(soil5=f.pbSoil(5).Value, batt=f.lblBatt.Caption, age=f.lblProbeAge.Caption,
                                   probe=f.lblProbeCheck.Caption, lamp=f.shpProbe.FillColor))),
    (45000, lambda: (snap("c", f.lblWeek.Caption), say(wx, "rain"), f.wx.PollNow())),
    (47000, lambda: (snap("c2", f.lblExpected.Caption), f.cmdCheck.Click())),
    (48000, lambda: (snap("d"), say(wx, "showers"), f.wx.PollNow())),
    (50000, lambda: (snap("e0", f.lblExpected.Caption), say(node, "dry"))),
    (53000, lambda: f.cmdCheck.Click()),                     # dry soil, 0.24 in: waters
    (56000, lambda: (snap("e"), f.cmdStop.Click())),
    (58000, lambda: (snap("f"), cistern(18))),
    (59000, lambda: f.cmdCheck.Click()),
    (60000, lambda: (snap("g"), cistern(70), say(node, "stuck"), setattr(f.txtMin(2), "Text", "5"))),
    (61000, lambda: f.cmdRun(2).Click()),                    # 5 "minutes"; it sticks
    (77000, lambda: (snap("h"), say(node, "ok"))),
    (81000, lambda: (snap("i"), say(wx, "down"), f.wx.PollNow())),
    (84000, lambda: (snap("j", (f.shpWx.FillColor, f.lblWx.Caption)), say(node, "fault 2"), say(node, "probe"))),
    (88000, lambda: f.cmdCheck.Click()),
    (90000, lambda: (snap("p1", (f.lblSoil(2).Caption, f.lblSensorCheck.Caption, f.pbSoil(2).Value)), f.cmdStop.Click())),
    (96000, lambda: r.update(p1_alarms=entries())),            # the alarm control checks every 5 s
    (106000, lambda: snap("p2", (f.lblProbeAge.Caption, f.lblProbeCheck.Caption, f.shpProbe.FillColor))),
    (107000, lambda: (say(node, "fix"), say(node, "probe"))),
    (116000, lambda: (snap("p3", (f.lblProbeCheck.Caption, f.lblSensorCheck.Caption, f.lblSoil(2).Caption)),
                      say(node, "quit"))),
    (136000, lambda: (f.cmdCheck.Click())),
    (140000, lambda: snap("k", (f.lblNode.Caption, f.shpNode.FillColor))),
]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(140500, f.root.quit)
f.root.mainloop()
for p in (node, wx, broker):
    p.kill()
pub.loop_stop()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

a = r["a"]; x = a["extra"]
check("soil readings and lamps arrive with no code", all(abs(s - e) < 3 for s, e in zip(a["soil"], (31, 44, 28, 47)))
      and x["soil_lbl"][0].endswith("%") and x["node"] == "Node online" and a["valves"] == ["gray"] * 4, (a["soil"], x))
check("the forecast is read and shown", x["wx"] == "lime green" and "0.00 in, 5 %" in x["today"]
      and "0.02 in, 20 %" in x["tomorrow"] and x["expected"] == "Rain expected: 0.00 in", x)
check("the cistern's level arrives from chapter 6's topic", x["cistern"] == "Cistern 70 %", x["cistern"])
b = r["b"]
notes = [(row["zone"], row["minutes"], row["note"]) for row in b["log"]]
check("the morning check waters zones 1 and 3 only, one at a time", b["valves"][0] == "deep sky blue"
      and b["valves"][1:] == ["gray"] * 3 and any(n[0] == 1 and n[1] == 20 and "morning" not in n[2] for n in notes)
      and any(n[0] == 2 and "wet enough" in n[2] for n in notes) and any(n[0] == 4 and "wet enough" in n[2] for n in notes),
      notes)
starts = [(t, tp) for t, tp, p in cmds if p.startswith("ON")]
closes = [(t, p) for t, tp, p in events if "closed" in p]
c = r["c"]
check("zone 1 runs 20 s, closes itself, then zone 3 runs 10 s", [tp for _, tp in starts[:2]] ==
      ["home/garden/valve/1/cmd", "home/garden/valve/3/cmd"] and len(closes) >= 2
      and "Valve 1 closed: time's up" in closes[0][1] and "Valve 3 closed: time's up" in closes[1][1]
      and 18 <= closes[0][0] - starts[0][0] <= 24 and c["valves"] == ["gray"] * 4, (starts[:2], closes[:2]))
check("watering raised zones 1 and 3", c["soil"][0] > a["soil"][0] + 12 and c["soil"][2] > a["soil"][2] + 6
      and c["soil"][1] < a["soil"][1] + 1, (a["soil"], c["soil"]))   # zone 2 unwatered: dries, or stays within noise
check("the week line counts the minutes", c["extra"].startswith("Last 7 days: 30 minutes"), c["extra"])
d = r["d"]
check("rain forecast: 0.71 in expected, everything skipped", r["c2"]["extra"] == "Rain expected: 0.71 in"
      and d["log"][-1]["zone"] == 0 and "0.71 in rain expected, limit 0.25" in d["log"][-1]["note"]
      and d["valves"] == ["gray"] * 4, d["log"][-1])
e = r["e"]
check("showers, 0.24 in: under the limit, so dry soil is watered", r["e0"]["extra"] == "Rain expected: 0.24 in"
      and "deep sky blue" in e["valves"] and not any("Skipped" in row["note"] for row in e["log"][len(d["log"]):]),
      (e["valves"], e["log"][len(d["log"]):]))
fz = r["f"]
check("Stop all closes the valve and logs it", fz["valves"] == ["gray"] * 4 and fz["log"][-1]["note"] == "Stopped by hand"
      and any("closed: from the panel" in p for _, _, p in events), (fz["valves"], [e for e in events if 50 < e[0] < 60]))
g = r["g"]
check("cistern at 18 %: skipped", "cistern at 18 %, below 25 %" in g["log"][-1]["note"], g["log"][-1])
h = r["h"]
check("a stuck valve: STUCK, a critical alarm, the panel asks it to close",
      h["valves"][1] == "deep sky blue" and h["check"] == "STUCK" and h["alarms"].get("ValveStuck") == "Active"
      and any(tp == "home/garden/valve/2/cmd" and p == "OFF" for t, tp, p in cmds if t > 62), (h["check"], h["alarms"]))
i = r["i"]
check("freed, it closes and the check says OK", i["valves"][1] == "gray" and i["check"] == "Valves OK", (i["valves"], i["check"]))
j = r["j"]["extra"]
check("the forecast service fails: red lamp, the reason shown", j[0] == "red" and "busy or down" in j[1], j)
bx = r["b"]["extra"]
check("the far-bed probe: a fresh reading, its battery, its age, OK", 30 < bx["soil5"] < 45 and bx["batt"].endswith(" V")
      and bx["age"].endswith("s ago") and bx["probe"] == "OK" and bx["lamp"] == "lime green", bx)
p1 = r["p1"]
check("sensor 2 fails: 'fault' on the panel, its bar at 0, SensorFault alarm, zone 2 skipped",
      p1["extra"][:2] == ("fault", "FAULT") and p1["extra"][2] == 0 and r["p1_alarms"].get("SensorFault") == "Active"
      and any(row["zone"] == 2 and row["note"] == "soil sensor fault, skipped" for row in p1["log"]),
      (p1["extra"], p1["alarms"], [row for row in p1["log"] if row["zone"] == 2][-1:]))
p2 = r["p2"]
check("probe battery dead: LATE after three missed wakes, ProbeLate alarm",
      p2["extra"][1] == "LATE" and p2["extra"][2] == "red" and p2["alarms"].get("ProbeLate") == "Active", (p2["extra"], p2["alarms"]))
p3 = r["p3"]
check("fresh battery and the sensor mended: OK again", p3["extra"][0] == "OK" and p3["extra"][1] == "Sensors OK"
      and p3["extra"][2].endswith("%"), p3["extra"])
k = r["k"]
check("node gone: Last Will, NodeLost critical, the check refuses", k["extra"] == ("Offline", "red")
      and k["alarms"].get("NodeLost") == "Active" and "garden node is offline" in k["log"][-1]["note"], (k["extra"], k["alarms"]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
