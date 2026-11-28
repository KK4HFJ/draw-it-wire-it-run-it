"""Chapter 7. Every device here is a compiled sketch or the book's Python stand-in:
  A. meter_direct.json reads the compiled fake_esp32_meters sketch over Modbus RTU,
     9600,e,8,1 (through a socket:// port, since a pty can't do parity).
  B. transformers.json reads the compiled transformer_gateway sketch over Modbus TCP;
     the gateway reads the fake meters over a pretend RS-485 bus.
  C. transformers.json against fake_gateway.py, the no-hardware route."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch07")
H = os.path.join(HERE, "host")
sys.path.insert(0, H)
from rtu_bridge import FakeBus
for ino, out, libs in (("fake_esp32_meters/fake_esp32_meters.ino", "/tmp/fake_meters", ""),
                       ("transformer_gateway/transformer_gateway.ino", "/tmp/gateway", os.path.join(H, "libs"))):
    subprocess.run([os.path.join(H, "build_sketch.sh"), os.path.join(D, ino), out] + ([libs] if libs else []), check=True)
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")

def run(form_file, steps, quit_at):
    f = load_form(os.path.join(D, form_file)); r = {}
    for at, fn in steps:
        f.root.after(at, lambda fn=fn: fn(f, r))
    f.root.after(quit_at, f.root.quit); f.root.mainloop()
    try:
        f.mb1.Close()
    except Exception:
        pass
    return r

# ---- A: one meter, direct RTU ----
with FakeBus("/tmp/fake_meters") as bus:
    os.environ["METER_PORT"] = bus.url
    def unplug(f, r):
        r["a"] = (f.segTemp.Value, f.lblStatus.Caption)
        f.mb1.UnitID = 2
    r = run("meter_direct.json", [(3000, unplug),
                                  (4500, lambda f, r: (r.update(b=f.segTemp.Value), bus.press_boot())),
                                  (8000, lambda f, r: r.update(c=(f.segTemp.Value, f.lblStatus.Caption)))], 8200)
a = r["a"]
check("RTU 9600,e,8,1: unit 1 reads ~52 C on the display", 48 <= float(a[0]) <= 56, a)
check("UnitID changed in code: unit 2 reads ~58 C", 52 <= float(r["b"]) <= 63, r["b"])
check("unplugged meter: display shows Err and the error says why", r["c"][0] == "Err" and r["c"][1] != "", r["c"])

# ---- B: the compiled gateway, reading the fake meters over RS-485 ----
os.environ["GW_PORT"] = "5532"
with FakeBus(("/tmp/fake_meters", {"FAKE_START_MS": "140000"}), ("/tmp/gateway", {"GW_PORT": "5532"})) as bus:
    time.sleep(1.5)
    def b1(f, r):
        r["b1"] = ([f.segTemp(i).Value for i in range(4)], [f.lblFan(i).Caption for i in range(4)],
                   f.txtFanStart.Text, f.lblGw.Caption, f.lblAge.Caption)
        f.txtFanStart.Text = "150"; f.cmdSet.Click()          # refused by the panel (MsgBox)
    def b2(f, r):
        f.txtFanStart.Text = "40"; f.cmdSet.Click()
    def b3(f, r):
        r["b3"] = ([f.lblFan(i).Caption for i in range(4)], f.mb1.Get("fanStart"))
        f.mb1.Write("hr 20", 1500)                              # around the panel: the gateway refuses
    def b4(f, r):
        r["b4"] = f.mb1.Get("fanStart")
        f.chkOverride.Value = 1
    def b5(f, r):
        r["b5"] = ([f.lblFan(i).Caption for i in range(4)], f.mb1.Get("override"))
        bus.press_boot(0)                                        # unplug meter 2
    def b6(f, r):
        r["b6"] = (f.segTemp(1).Value, f.mb1.Get("s2"), f.alm1.Active, f.pnlAlarms is not None)
    import panelworks.runtime as rt
    msgs = []
    rt.Form.m_MsgBox = lambda self, prompt, title=None: msgs.append(prompt)
    r = run("transformers.json", [(4000, b1), (5000, b2), (8000, b3), (11000, b4), (14000, b5), (32000, b6)], 32200)
b1v = r["b1"]
temps = [float(x) for x in b1v[0]]
check("gateway relays four meters: T3 near 90 C, others 45-63", 85 <= temps[2] <= 91 and all(45 <= t <= 63 for t in temps[:2] + temps[3:]), b1v[0])
check("fans follow fan-start 65: only T3 running", b1v[1] == ["Fans off", "Fans off", "Fans running", "Fans off"], b1v[1])
check("fan start read once into the box", b1v[2] == "65.0", b1v[2])
check("panel refuses 150 C before sending", any("30 to 100" in m for m in msgs), msgs)
check("40 C accepted: every fan runs", r["b3"][0] == ["Fans running"] * 4 and r["b3"][1] == 40.0, r["b3"])
check("gateway itself refuses 150.0 C (puts 40.0 back)", r["b4"] == 40.0, r["b4"])
check("override checkbox writes co 10", r["b5"][1] is True, r["b5"])
b6 = r["b6"]
check("unplugged meter 2: status 1, display Err", b6[0] == "Err" and b6[1] == 1, b6[:2])
check("alarms: T3 hot and T2 meter alarms active", "HotT3" in b6[2] and "MeterT2" in b6[2], b6[2])

# ---- C: no hardware: fake_gateway.py ----
gw = subprocess.Popen([sys.executable, os.path.join(D, "fake_gateway.py"), "--port", "5533", "--start", "140"],
                      stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
os.environ["GW_PORT"] = "5533"
time.sleep(1.5)
def c1(f, r):
    r["c1"] = ([f.segTemp(i).Value for i in range(4)], [f.lblFan(i).Caption for i in range(4)], f.lblGw.Caption)
    gw.stdin.write("2\n"); gw.stdin.flush()
def c2(f, r):
    r["c2"] = (f.segTemp(1).Value, f.alm1.Active)
    gw.stdin.write("f\n"); gw.stdin.flush()               # freeze the scan; TCP still answers
def c3(f, r):
    r["c3"] = (f.lblAge.Caption, f.alm1.Active, f.shpGw.FillColor)
    gw.kill()
def c4(f, r):
    r["c4"] = (f.lblGw.Caption, f.shpGw.FillColor, f.alm1.Active)
r = run("transformers.json", [(3000, c1), (11000, c2), (30000, c3), (38000, c4)], 38200)
c1v = r["c1"]
check("fake_gateway.py: same map, T3 hot, its fans running", 85 <= float(c1v[0][2]) <= 91 and c1v[1][2] == "Fans running", c1v[:2])
check("fake_gateway.py: '2' unplugs meter 2", r["c2"][0] == "Err" and "MeterT2" in r["c2"][1], r["c2"])
check("frozen scan: still connected, but the Stale alarm fires", r["c3"][2] == "lime green" and "Stale" in r["c3"][1], r["c3"])
check("gateway gone: lamp red and NoGateway alarm", r["c4"][1] == "red" and "NoGateway" in r["c4"][2], r["c4"])
print("ALL PASS" if ok else "SOME FAILED")
