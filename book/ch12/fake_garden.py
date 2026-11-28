"""
fake_garden.py - a pretend garden node for chapter 12, over MQTT.

    python fake_garden.py [broker] [port]          (default localhost 1883)

If your broker wants a login, set PW_MQTT_USER and PW_MQTT_PASS first.
A real node would log in with its own account (`device` on the book's server).
Set GARDEN_MINUTE=1 to make every "minute" one second, for quick tests.

It behaves like garden_node.ino:

    home/garden/telemetry        {"soil1": 31.2, "soil2": 44.0, ...}   every 2 s, retained
    home/garden/valve/N/state    ON | OFF                              retained
    home/garden/status           online | offline (Last Will)
    home/garden/event            text
    listens to home/garden/valve/N/cmd    "ON 20" (minutes) | "OFF"

    home/garden/probe5           {"soil": 38, "batt": 3.92, ...}       the far-bed probe, as
                                 soil_probe.ino: one reading every 5 "minutes", not retained

One valve at a time; each closes itself after its minutes (60 at most).
The soil dries slowly, and a running valve wets its zone about 1 % a minute.

Type a word and Enter:

    rain     a good shower: every zone gets wetter
    dry      a hot spell: every zone drops to about 20 %
    stuck    the next valve to open sticks: it won't close (a valve fault)
    ok       the stuck valve frees itself
    fault N  soil sensor N (1-5; 5 is the probe) fails: it's reported as a fault
    fix      every sensor works again
    probe    the far-bed probe's battery dies (type it again for a fresh battery)
    quit     the node drops off the network without saying goodbye (Last Will)
"""
import json
import os
import random
import sys
import threading
import time

import paho.mqtt.client as paho

HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 1883
MINUTE = float(os.environ.get("GARDEN_MINUTE", "60"))
T = "home/garden"
STEP = 2.0

soil = {1: 31.0, 2: 44.0, 3: 28.0, 4: 47.0}
valve = {"zone": None, "until": 0.0, "stuck": False, "stick_next": False}
probe = {"soil": 38.0, "batt": 3.95, "wake": 0, "alive": True, "next": 0.0}
faults = set()
PROBE_EVERY = 5 * MINUTE                       # five "minutes" between wakes
lock = threading.Lock()

c = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="fake-garden-node")
if os.environ.get("PW_MQTT_USER"):
    c.username_pw_set(os.environ["PW_MQTT_USER"], os.environ.get("PW_MQTT_PASS", ""))
c.will_set(f"{T}/status", "offline", retain=True)


def state(z, on):
    c.publish(f"{T}/valve/{z}/state", "ON" if on else "OFF", retain=True)


def close(why=None):
    z = valve["zone"]
    if z is None:
        return
    if valve["stuck"]:
        c.publish(f"{T}/event", f"Valve {z} won't close")
        return
    valve["zone"] = None
    state(z, False)
    if why:
        c.publish(f"{T}/event", why)


def on_connect(client, *a):
    client.publish(f"{T}/status", "online", retain=True)
    for z in soil:
        state(z, valve["zone"] == z)
    client.subscribe(f"{T}/valve/+/cmd")


def on_message(client, userdata, msg):
    try:
        z = int(msg.topic.split("/")[3])
    except ValueError:
        return
    if z not in soil:
        return
    words = msg.payload.decode(errors="replace").strip().upper().split()
    with lock:
        if words[:1] == ["ON"]:
            try:
                minutes = min(60.0, float(words[1])) if len(words) > 1 else 10.0
            except ValueError:
                c.publish(f"{T}/event", f"Refused: '{msg.payload.decode()}' isn't ON <minutes>")
                return
            if valve["zone"] not in (None, z):
                close(f"Valve {valve['zone']} closed: one zone at a time")
            valve.update(zone=z, until=time.time() + minutes * MINUTE)
            if valve["stick_next"]:
                valve.update(stuck=True, stick_next=False)
            state(z, True)
            c.publish(f"{T}/event", f"Valve {z} open for {minutes:g} min")
        elif words[:1] == ["OFF"] and valve["zone"] == z:
            close(f"Valve {z} closed: from the panel")


c.on_connect = on_connect
c.on_message = on_message


def step():
    with lock:
        for z in soil:
            soil[z] -= 0.02                                   # sun and wind
            if valve["zone"] == z:
                soil[z] += 1.0 * STEP / MINUTE                 # about 1 % a minute of watering
            soil[z] = max(5.0, min(70.0, soil[z]))
        if valve["zone"] is not None and time.time() >= valve["until"]:
            close(f"Valve {valve['zone']} closed: time's up")
        msg = {f"soil{z}": round(v + random.uniform(-0.3, 0.3), 1) for z, v in soil.items() if z not in faults}
        msg["faults"] = ",".join(str(z) for z in sorted(faults) if z <= 4)
        wake = probe["alive"] and time.time() >= probe["next"]
        if wake:
            probe["next"] = time.time() + PROBE_EVERY
            probe["wake"] += 1
            probe["soil"] = max(5.0, probe["soil"] - 0.3)
            probe["batt"] -= 0.002
            p = {"batt": round(probe["batt"], 2), "wake": probe["wake"], "every": round(PROBE_EVERY),
                 "rssi": random.randint(-82, -70)}
            if 5 in faults:
                p["fault"] = "soil sensor"
            else:
                p["soil"] = round(probe["soil"])
    msg["rssi"] = random.randint(-70, -55)
    c.publish(f"{T}/telemetry", json.dumps(msg), retain=True)
    if wake:
        c.publish(f"{T}/probe5", json.dumps(p))


def run():
    while True:
        step()
        time.sleep(STEP)


def commands():
    for line in sys.stdin:
        w = line.strip().lower()
        with lock:
            if w == "rain":
                for z in soil:
                    soil[z] += 25
                print("A good shower", flush=True)
            elif w == "dry":
                for z in soil:
                    soil[z] = 20 + random.uniform(-2, 2)
                print("Hot and dry", flush=True)
            elif w == "stuck":
                valve["stick_next"] = True
                print("The next valve to open will stick", flush=True)
            elif w == "ok":
                valve["stuck"] = False
                print("Valves free", flush=True)
            elif w.startswith("fault") and w[5:].strip() in ("1", "2", "3", "4", "5"):
                faults.add(int(w[5:]))
                print(f"Sensor {int(w[5:])} has failed", flush=True)
            elif w == "fix":
                faults.clear()
                print("All sensors working", flush=True)
            elif w == "probe":
                probe["alive"] = not probe["alive"]
                if probe["alive"]:
                    probe.update(batt=4.10, next=0.0)
                print("Probe " + ("back, fresh battery" if probe["alive"] else "battery dead"), flush=True)
            elif w == "quit":
                print("Gone (the broker will send the Last Will)", flush=True)
                os._exit(0)
            elif w:
                print("rain, dry, stuck, ok, fault N, fix, probe or quit", flush=True)


c.connect(HOST, PORT, keepalive=10)
c.loop_start()
threading.Thread(target=run, daemon=True).start()
print(f"Pretend garden on {HOST}:{PORT}, a minute is {MINUTE:g} s. "
      "Type rain, dry, stuck, ok, fault N, fix, probe or quit.", flush=True)
commands()
while True:                       # no console (started by a test): keep running
    time.sleep(3600)
