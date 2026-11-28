"""Chapter 12, the sketches: fake_esp32_garden.ino and garden_node.ino, compiled for the PC
(tests/host, with PubSubClient backed by the real libmosquitto) and run against real
Mosquitto with the garden panel.

  fake   the pretend node: readings, a hand run that closes itself, BOOT = a shower,
         power pulled = Last Will
  node   the real sketch (soil sensors read mid-scale, 50 %): the morning check finds
         every zone wet enough; a 0.05-minute hand run opens and closes valve 3"""
import json, os, signal, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch12")
HOST = os.path.join(HERE, "host")
PORT = 18853

if len(sys.argv) == 1:                                  # run both phases, each in its own process
    ok = True
    for phase in ("fake", "node", "probe", "fault"):
        ok &= subprocess.call([sys.executable, "-u", __file__, phase]) == 0
    print("ALL PASS" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)

phase = sys.argv[1]
sketches = {"fake": ["fake_esp32_garden"], "node": ["garden_node"], "probe": ["garden_node", "soil_probe"],
            "fault": ["garden_node", "soil_probe"]}[phase]
for sketch in sketches:
    subprocess.check_call([os.path.join(HOST, "build_sketch.sh"), os.path.join(D, sketch, sketch + ".ino"),
                           f"/tmp/{sketch}", os.path.join(HOST, "libs")], env={**os.environ, "SKETCH_LIBS": "-l:libmosquitto.so.1"})
conf = tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False)
conf.write(f"listener {PORT} 127.0.0.1\nallow_anonymous true\n"); conf.close()
broker = subprocess.Popen(["mosquitto", "-c", conf.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)
import paho.mqtt.client as paho
if phase in ("probe", "fault"):                         # wake every 5 s, not 300: the retained /set
    setter = paho.Client(paho.CallbackAPIVersion.VERSION2); setter.connect("localhost", PORT); setter.loop_start()
    setter.publish("home/garden/probe5/set", json.dumps({"every": 5}), retain=True).wait_for_publish(5)
    setter.loop_stop(); setter.disconnect()
adc = {"fault": "4095"}.get(phase, "2075")             # 4095: far beyond "dry", a broken sensor
boards = [subprocess.Popen([f"/tmp/{s}"], env={**os.environ, "FAKE_MQTT_HOST": "127.0.0.1", "FAKE_MQTT_PORT": str(PORT),
                                             "FAKE_ADC": adc}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
          for s in sketches]
board = boards[0]
os.environ.update(PW_MQTT_PORT=str(PORT), WEATHER_URL="http://127.0.0.1:9/v1/forecast")   # no forecast
if phase == "fake":
    os.environ["GARDEN_MINUTE"] = "1"

T0 = time.time()
events = []
mon = paho.Client(paho.CallbackAPIVersion.VERSION2)
mon.on_message = lambda c, u, m: events.append((round(time.time() - T0, 1), m.payload.decode()))
probe_msgs = []
mon.on_message = lambda c, u, m: (probe_msgs if m.topic == "home/garden/probe5" else events).append(
    (round(time.time() - T0, 1), m.payload.decode()) if m.topic != "home/garden/probe5" else (0, m.payload.decode()))
mon.connect("localhost", PORT); mon.subscribe([("home/garden/event", 0), ("home/garden/probe5", 0)]); mon.loop_start()
mon.publish("home/cistern/telemetry", json.dumps({"level": 70}), retain=True)
if os.path.exists(os.path.join(D, "Garden.db")):
    os.remove(os.path.join(D, "Garden.db"))

from panelworks.runtime import load_form
f = load_form(os.path.join(D, "garden.json"))
r = {}
soil = lambda: [f.pbSoil(z).Value for z in (1, 2, 3, 4)]
valves = lambda: [f.shpValve(z).FillColor for z in (1, 2, 3, 4)]
log = lambda: f.datWater.Query("SELECT zone, minutes, note FROM watering ORDER BY id")
if phase == "fake":
    steps = [
        (8000,  lambda: (r.update(a=(soil(), f.lblNode.Caption)), setattr(f.txtMin(1), "Text", "5"), f.cmdRun(1).Click())),
        (10000, lambda: r.update(b=valves())),
        (16000, lambda: (r.update(c=(valves(), soil())), board.send_signal(signal.SIGUSR1))),
        (19000, lambda: (r.update(d=soil()), board.kill())),
        (37000, lambda: r.update(e=(f.lblNode.Caption, {e["name"]: e["state"] for e in f.alm.Entries}))),
    ]
elif phase == "probe":
    steps = [
        (9000,  lambda: r.update(a=(f.pbSoil(5).Value, f.lblBatt.Caption, f.lblProbeCheck.Caption, f.lblProbeAge.Caption))),
        (10000, lambda: boards[1].kill()),
        (30000, lambda: r.update(b=(f.lblProbeCheck.Caption, {e["name"]: e["state"] for e in f.alm.Entries}))),
    ]
elif phase == "fault":
    steps = [
        (8000,  lambda: f.cmdCheck.Click()),
        (10000, lambda: r.update(a=([f.lblSoil(z).Caption for z in (1, 2, 3, 4, 5)], f.lblSensorCheck.Caption, log()))),
        (16000, lambda: r.update(b={e["name"]: e["state"] for e in f.alm.Entries})),
    ]
else:
    steps = [
        (8000,  lambda: (r.update(a=(soil(), f.lblNode.Caption)), f.cmdCheck.Click())),
        (9000,  lambda: (r.update(b=log()), setattr(f.txtMin(3), "Text", "0.05"), f.cmdRun(3).Click())),
        (10500, lambda: r.update(c=valves())),
        (14000, lambda: r.update(d=(valves(), f.lblValveCheck.Caption))),
    ]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(steps[-1][0] + 500, f.root.quit)
f.root.mainloop()
for p in boards + [broker]:
    p.kill()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  [{phase}] {label}  {detail}"[:300])

if phase == "fake":
    a_soil, a_node = r["a"]
    check("the pretend node's readings fill the panel", a_node == "Node online"
          and all(abs(s - e) < 1.5 for s, e in zip(a_soil, (31, 44, 28, 47))), r["a"])
    check("a hand run opens valve 1", r["b"] == ["deep sky blue", "gray", "gray", "gray"], r["b"])
    closes = [e for e in events if "closed" in e[1]]
    check("5 'minutes' later (5 s) it closes itself", r["c"][0] == ["gray"] * 4 and closes
          and closes[0][1] == "Valve 1 closed: time's up", (r["c"][0], events))
    check("watering raised zone 1 about 1 % a minute", r["c"][1][0] - a_soil[0] > 3, (a_soil, r["c"][1]))
    check("BOOT: a good shower, every zone wetter", all(d - c > 20 for d, c in zip(r["d"], r["c"][1])), (r["c"][1], r["d"]))
    e_node, e_alarms = r["e"]
    check("power pulled: Last Will, NodeLost", e_node == "Offline" and e_alarms.get("NodeLost") == "Active", r["e"])
elif phase == "probe":
    soil5, batt, chk, age = r["a"]
    check("soil_probe.ino: deep-sleeps, wakes, its reading and battery reach the panel",
          soil5 == 50 and batt == "3.92 V" and chk == "OK" and age.endswith("s ago"), r["a"])
    check("its /set (every 5 s) was read at a wake: the probe reports it", any('"every":5' in e[1] for e in probe_msgs), probe_msgs[:2])
    check("probe gone: LATE after three missed wakes (15 s), ProbeLate", r["b"][0] == "LATE"
          and r["b"][1].get("ProbeLate") == "Active", r["b"])
elif phase == "fault":
    labels, sens, rows = r["a"]
    check("broken sensors: each zone and the probe show 'fault', SensorFault", labels == ["fault"] * 5 and sens == "FAULT"
          and r["b"].get("SensorFault") == "Active", (labels, sens, r["b"]))
    check("the check waters nothing on a broken sensor", [row["note"] for row in rows][:4] == ["soil sensor fault, skipped"] * 4,
          [row["note"] for row in rows])
else:
    a_soil, a_node = r["a"]
    check("the real sketch's readings (mid-scale ADC = 50 %)", a_node == "Node online" and a_soil == [50] * 4, r["a"])
    notes = [row["note"] for row in r["b"]]
    check("no forecast: the morning check goes on the soil alone; all wet enough",
          len(notes) == 4 and all("wet enough" in n for n in notes) and f.lblDecision.Caption, notes)
    check("valve 3 opens for 0.05 min, closes itself after 3 s",
          r["c"] == ["gray", "gray", "deep sky blue", "gray"] and r["d"][0] == ["gray"] * 4 and r["d"][1] == "Valves OK"
          and any(e[1] == "Valve 3 open for 0.05 min" for e in events)
          and any(e[1] == "Valve 3 closed: time's up" for e in events), (r["c"], r["d"], events))
sys.exit(0 if ok else 1)
