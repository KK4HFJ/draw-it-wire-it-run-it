"""Chapter 15: the House wall panel against a real Mosquitto, the pretend cistern and garden
nodes and PanelWorks' NUT simulator; the phone view over real HTTP; the link banner and the
Watchdog when the broker goes away; and the On phone flag on the truck scale's menu."""
import http.cookiejar, json, os, signal, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
BC = os.path.join(HERE, "..", "book")
D = os.path.join(BC, "ch15")
MQ, NUT, WEB, PIN = "18815", "13515", 18080, "4321"

def broker():
    return subprocess.Popen(["mosquitto", "-p", MQ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

mq = broker()
time.sleep(0.8)
env = dict(os.environ, PW_MQTT_PORT=MQ, GARDEN_MINUTE="1")
cistern = subprocess.Popen([sys.executable, os.path.join(BC, "ch06", "fake_cistern.py"), "localhost", MQ, "50"],
                           stdout=subprocess.DEVNULL, env=env)
garden = subprocess.Popen([sys.executable, os.path.join(BC, "ch12", "fake_garden.py"), "localhost", MQ],
                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, env=env, text=True)
nut = subprocess.Popen([sys.executable, "-m", "panelworks", "--simulator", "nut", "--port", NUT, "--no-auto"],
                       stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
time.sleep(1.5)
os.environ.update(PW_MQTT_PORT=MQ, NUT_PORT=NUT, NUT_UPS="pi-ups", PW_WEB_PORT=str(WEB), PANELWORKS_PIN=PIN)

from panelworks.runtime import load_form
f = load_form(os.path.join(D, "house.json"))
r = {}
BASE = f"http://127.0.0.1:{WEB}"


def opener():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def post(op, path, data=None, js=None, header=True):
    if js is not None:
        req = urllib.request.Request(BASE + path, json.dumps(js).encode(), {"Content-Type": "application/json"})
        if header:
            req.add_header("X-PanelWorks-Web", "1")
    else:
        req = urllib.request.Request(BASE + path, urllib.parse.urlencode(data or {}).encode())
    try:
        with op.open(req, timeout=10) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def get(op, path):
    try:
        with op.open(BASE + path, timeout=10) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def phone():                                    # runs in its own thread, like a phone would
    stranger, me = opener(), opener()
    r["no_login"] = get(stranger, "/state")[0]
    r["login_page"] = "enter the PIN" in get(stranger, "/")[1]
    post(me, "/login", {"pin": PIN})
    code, body = get(me, "/state")
    r["state_code"], r["state"] = code, body
    r["act_noheader"] = post(me, "/act", js={"object": "cmdPumpOn", "action": "click"}, header=False)[0]
    r["act"] = post(me, "/act", js={"object": "cmdPumpOn", "action": "click"})
    r["act_nut"] = post(me, "/act", js={"object": "nut1", "action": "click"})


def lockout():
    thief = opener()
    for _ in range(5):
        post(thief, "/login", {"pin": "0000"})
    r["lockout"] = post(thief, "/login", {"pin": PIN})[1]


def snap(k):
    r[k] = dict(level=f.segLevel.Value, cistern=f.lblCistern.Caption, pump=f.lblPump.Caption,
                soil=[f.lblSoil(z).Caption for z in range(1, 5)], garden=f.lblGarden.Caption,
                charge=f.gauCharge.Value, mains=f.lblMains.Caption, runtime=f.lblRuntime.Caption,
                ups=f.lblUps.Caption, wd=dict(f.wd1.Values), paused=f.wd1.Paused, down=list(f.LinksDown),
                alarms={e["name"]: e["state"] for e in f.alm1.Entries}, clock=f.lblClock.Caption)


def stop_broker():
    mq.send_signal(signal.SIGTERM); mq.wait()


def start_broker():
    global mq
    mq = broker()


steps = [
    (6000,  lambda: snap("a")),
    (6500,  lambda: threading.Thread(target=phone, daemon=True).start()),
    (10000, lambda: snap("b")),
    (10500, stop_broker),
    (17000, lambda: snap("c")),
    (17500, start_broker),
    (27000, lambda: snap("d")),
    (27100, lambda: garden.send_signal(signal.SIGKILL)),
    (27200, lambda: (nut.stdin.write("cut\n"), nut.stdin.flush())),
    (36000, lambda: snap("e")),
    (36500, lambda: threading.Thread(target=lockout, daemon=True).start()),
]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(40000, f.root.quit)
f.root.mainloop()
for p in (cistern, garden, nut, mq):
    p.kill()

# The On phone flag, on chapter 14's truck scale: File > Exit is unticked.
os.environ["PW_WEB_PORT"] = str(WEB + 1)
scale = subprocess.run([sys.executable, "-c", f"""
import json, os, sys, threading, urllib.request, http.cookiejar, urllib.parse
from panelworks.runtime import load_form
f = load_form({os.path.join(BC, 'ch14', 'truck_scale.json')!r})
f.start_web({{"port": {WEB + 1}, "pin": "{PIN}"}})
out = {{}}
def go():
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    op.open(urllib.request.Request("http://127.0.0.1:{WEB + 1}/login", urllib.parse.urlencode({{"pin": "{PIN}"}}).encode()))
    out["state"] = op.open("http://127.0.0.1:{WEB + 1}/state").read().decode()
    req = urllib.request.Request("http://127.0.0.1:{WEB + 1}/act",
          json.dumps({{"object": "mnuFileExit", "action": "click"}}).encode(), {{"X-PanelWorks-Web": "1"}})
    out["exit"] = json.loads(op.open(req).read().decode())
    f.root.after(0, f.root.quit)
f.root.after(1500, lambda: threading.Thread(target=go, daemon=True).start())
f.root.mainloop()
print(json.dumps(out))
"""], capture_output=True, text=True, timeout=60)

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

a = r["a"]
check("cistern level, node and pump arrive with no code", isinstance(a["level"], (int, float)) and 45 <= float(a["level"]) <= 55
      and a["cistern"] == "Node online" and a["pump"] == "Pump off", (a["level"], a["cistern"], a["pump"]))
check("garden beds and node", all(s.startswith(f"Bed {z}  ") and s.endswith(" %") for z, s in enumerate(a["soil"], 1))
      and a["garden"] == "Node online", a["soil"])
check("UPS through NUT: charge, mains, runtime", float(a["charge"]) > 50 and a["mains"] == "Mains OK"
      and a["runtime"].startswith("About ") and a["ups"] == "on mains", (a["charge"], a["mains"], a["runtime"], a["ups"]))
check("the clock and the Watchdog: both nodes OK", a["clock"][-3] == ":" and a["wd"] == {"cistern": "OK", "garden": "OK"},
      (a["clock"], a["wd"]))
check("phone: no PIN, no state; the login page asks for one", r.get("no_login") == 401 and r.get("login_page"), r.get("no_login"))
st = json.loads(r["state"]) if r.get("state_code") == 200 else {}
blob = json.dumps(st)
check("phone: after the PIN, the panel's controls come back", r.get("state_code") == 200 and "cmdPumpOn" in blob
      and "segLevel" in blob, r.get("state_code"))
check("phone: the invisible controls aren't on it", all(n not in blob for n in ('"nut1"', '"wd1"', '"tmrClock"', '"alm1"')))
check("phone: a page from another site (no header) can't press a button", r.get("act_noheader") == 403, r.get("act_noheader"))
check("phone: Start pump runs the same Click: the node starts", r.get("act", (0, ""))[0] == 200 and r["b"]["pump"] == "Pump running",
      (r.get("act"), r["b"]["pump"]))
check("phone: it can't reach a non-control", '"ok": false' in r.get("act_nut", (0, ""))[1], r.get("act_nut"))
c = r["c"]
check("broker stopped: the banner lists it and the Watchdog's clocks pause", any(x.startswith("MQTT") for x in c["down"])
      and c["paused"], (c["down"], c["paused"]))
# Mosquitto sends each client's Last Will as it shuts down. PanelWorks 1.0.0 took those as real
# (both nodes LOST); from 1.0.1 a Will that arrives just before the panel's own link drops is ignored.
import inspect, panelworks.devicewatch as dw
if "offline (Last Will)" in inspect.getsource(dw):          # 1.0.1 and later
    check("...and the Wills the stopping broker sent don't count: both nodes stay OK", c["wd"] == {"cistern": "OK", "garden": "OK"}
          and not c["alarms"].get("CisternLost"), (c["wd"], c["alarms"]))
else:                                                         # 1.0.0
    check("...but (1.0.0) the stopping broker's Last Wills make both nodes LOST", c["wd"] == {"cistern": "LOST", "garden": "LOST"}
          and c["alarms"].get("CisternLost") == "Active", (c["wd"], c["alarms"]))
d = r["d"]
check("broker back: the banner clears, the nodes report again", d["down"] == [] and not d["paused"]
      and d["wd"] == {"cistern": "OK", "garden": "OK"}, (d["down"], d["wd"]))
e = r["e"]
check("garden node killed: its Last Will makes it LOST, and GardenLost alarms", e["wd"]["garden"] == "LOST"
      and e["garden"] == "Node OFFLINE" and e["alarms"].get("GardenLost") == "Active", (e["wd"], e["alarms"]))
check("mains cut: on battery, and OnBattery after 5 s", e["mains"] == "On battery" and e["alarms"].get("OnBattery") == "Active",
      (e["mains"], e["ups"], e["alarms"].get("OnBattery")))
check("five wrong PINs lock the login out, even for the right one", "Too many wrong PINs" in r.get("lockout", ""))
try:
    s = json.loads(scale.stdout.strip().splitlines()[-1])
    menu = s["state"]
except Exception:
    s, menu = {}, ""
check("On phone unticked: File > Exit isn't in the phone's menu and can't be pressed",
      "mnuFileExport" in menu and "mnuFileExit" not in menu and s.get("exit", {}).get("ok") is False,
      (s.get("exit"), scale.stderr[-300:]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
