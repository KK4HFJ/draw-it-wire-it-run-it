"""Chapter 8, the UPS behind the Pi: the book's ups_pi panel (PanelWorks' nut example plus four
alarms) against NUT's real upsd, with the dummy-ups driver playing the Back-UPS XS 700U that the
book's test Pi reported: mains, mains failure, low battery, back on mains; then upsd stops."""
import os, shutil, signal, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch08", "ups_pi")
T = tempfile.mkdtemp(prefix="ch08nut_")
PORT = 13494
ok = True


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])


for f in ("dummy-ups.conf", "back-ups-xs700u.seq"):
    shutil.copy(os.path.join(D, f), T)
os.rename(f"{T}/dummy-ups.conf", f"{T}/ups.conf")
os.makedirs(f"{T}/state")
open(f"{T}/upsd.conf", "w").write(f"LISTEN 127.0.0.1 {PORT}\n")
open(f"{T}/upsd.users", "w").write("")
open(f"{T}/nut.conf", "w").write("MODE=standalone\n")
env = {**os.environ, "NUT_CONFPATH": T, "NUT_STATEPATH": f"{T}/state", "NUT_ALTPIDPATH": f"{T}/state"}
user = os.environ.get("USER", "root")
subprocess.run(["/lib/nut/dummy-ups", "-a", "pi-ups", "-u", user], env=env, check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
subprocess.run(["/lib/nut/upsd", "-u", user], env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()                                      # the driver's 12 s steps start about now

os.environ.update(NUT_HOST="127.0.0.1", NUT_PORT=str(PORT), NUT_UPS="pi-ups")
from panelworks.runtime import load_form
f = load_form(os.path.join(D, "ups_pi.json"))
r = {}


def state():
    return dict(mains=(f.shpMains.FillColor, f.lblMains.Caption), status=f.lblStatus.Caption,
                charge=f.gauCharge.Value, runtime=f.gauRuntime.Value, volts=f.lblVolts.Caption,
                load=f.lblLoad.Caption, model=f.lblModel.Caption, link=f.shpLink.FillColor,
                alarms={e["name"]: e["state"] for e in f.alm1.Entries})


def at(sec, fn):
    f.root.after(max(0, int((t0 + sec - time.time()) * 1000)), fn)


at(6, lambda: (r.update(a=state()), f.cmdVars.Click(), r.update(vars=list(f.lstVars.List))))
at(21, lambda: r.update(b=state()))                  # on battery for ~9 s (OnBattery has delay=5)
at(33, lambda: r.update(c=state()))                  # low battery
at(45, lambda: (r.update(d=state()), os.system("pkill -f /lib/nut/upsd")))
at(52, lambda: r.update(e=state()))                  # upsd gone, 7 s
at(82, lambda: r.update(f=state()))                  # 37 s: UpsLost (delay=30)
at(83, f.root.quit)
try:
    f.root.mainloop()
finally:
    os.system("pkill -f /lib/nut/upsd; pkill -f /lib/nut/dummy-ups")
    shutil.rmtree(T, ignore_errors=True)

a, b, c, d, e, g = (r.get(k, {}) for k in "abcdef")
check("on mains: green lamp, 100 %, runtime 150.8 min, 226 V, load 0 %",
      a.get("mains") == ("lime green", "Mains OK") and a.get("charge") == 100
      and abs(a.get("runtime", 0) - 150.8) < 0.1 and a.get("volts") == "Input 226.0 V" and a.get("load") == "Load 0 %", a)
check("the model comes from ups.model", a.get("model") == "Back-UPS XS 700U", a.get("model"))
check("What does it report? lists every variable, serials hidden",
      any(v.startswith("battery.runtime = ") for v in r.get("vars", []))
      and "device.serial = (hidden)" in r.get("vars", []) and not any("0000BOOK" in v for v in r.get("vars", [])),
      [v for v in r.get("vars", []) if "serial" in v])
check("mains fails: orange lamp, 'on battery, discharging', no input voltage shown, OnBattery alarm",
      b.get("mains") == ("orange", "On battery") and b.get("status") == "on battery, discharging"
      and b.get("volts") == "Input: none"
      and b.get("alarms", {}).get("OnBattery") == "Active", (b.get("mains"), b.get("status"), b.get("alarms")))
check("low battery: red lamp, LowBattery alarm (priority 1)",
      c.get("mains") == ("red", "On battery") and "LOW BATTERY" in c.get("status", "")
      and c.get("alarms", {}).get("LowBattery") == "Active", (c.get("mains"), c.get("status"), c.get("alarms")))
check("mains back: green, 'on mains, charging', 12 %, OnBattery and LowBattery clear",
      d.get("mains") == ("lime green", "Mains OK") and d.get("status") == "on mains, charging" and d.get("charge") == 12
      and d.get("alarms", {}).get("OnBattery") != "Active" and d.get("alarms", {}).get("LowBattery") != "Active",
      (d.get("mains"), d.get("status"), d.get("charge"), d.get("alarms")))
check("upsd stops: the link lamp goes red", e.get("link") == "red", e.get("link"))
check("and after 30 s, UpsLost", g.get("alarms", {}).get("UpsLost") == "Active", g.get("alarms"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
