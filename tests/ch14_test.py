"""Chapter 14: the weighbridge panel (PanelWorks' truck_scale example, as the book ships it)
against its scale simulator, with the trucks driven by the test rather than at random."""
import os, subprocess, sys, time, glob
sys.stdout.reconfigure(encoding="utf-8")   # Windows consoles default to cp1252
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch14")
SIM = os.path.join(D, "truck_scale")
driver = ("import sys, threading; sys.path.insert(0, %r); import scale_sim as s\n"
          "sc = s.Scale(); threading.Thread(target=s.serve, args=(sc,), kwargs={'auto': False}, daemon=True).start()\n"
          "for line in sys.stdin: sc.put(float(line))\n") % SIM
sim = subprocess.Popen([sys.executable, "-c", driver], stdin=subprocess.PIPE, text=True)
put = lambda lb: (sim.stdin.write(f"{lb}\n"), sim.stdin.flush())
time.sleep(1)
for name in ("truck_scale.db",):
    if os.path.exists(os.path.join(D, name)):
        os.remove(os.path.join(D, name))
for old in glob.glob(os.path.join(D, "*.csv")):
    os.remove(old)

import panelworks.runtime as rt
msgs = []
rt.Form.m_MsgBox = lambda self, prompt, title=None, *a, **k: msgs.append((title, prompt))
f = rt.load_form(os.path.join(D, "truck_scale.json"))
r = {}
yard = lambda: f.datYard.Query("SELECT plate, customer, material, gross FROM yard ORDER BY id")
tickets = lambda: f.datTickets.Query("SELECT plate, material, gross, tare, net FROM tickets ORDER BY id")


def snap(k):
    r[k] = dict(w=f.segWeight.Value, lamp=f.shpState.FillColor, state=f.lblState.Caption, can_in=f.cmdIn.Enabled,
                can_out=f.cmdOut.Enabled, yard=yard(), list=f.lstYard.List, tickets=tickets(), link=f.lblLink.Caption,
                alert=f.lblAlert.Caption, msgs=list(msgs))


def weigh_in(plate, cust, mat):
    f.txtPlate.Text, f.txtCust.Text, f.cboMat.Text = plate, cust, mat
    f.cmdIn.Click()


def weigh_out(i):
    f.lstYard.ListIndex = i
    f.lstYard_Click() if hasattr(f, "lstYard_Click") else None
    f.cmdOut.Click()


def settled(lb):
    """The panel shows lb and calls it stable (the simulator ramps, so fixed delays are flaky)."""
    try:
        return f.lblState.Caption.startswith("stable") and float(f.segWeight.Value) == lb
    except (TypeError, ValueError):
        return False


def after_ms(ms):
    t = time.monotonic() + ms / 1000
    return lambda: time.monotonic() >= t


# (wait-for, action): each action runs once its condition holds, measured from the step before.
steps = [
    (lambda: settled(0),     lambda: (snap("empty"), put(41200))),
    (500,                    lambda: snap("moving")),
    (lambda: settled(41200), lambda: (snap("loaded"), weigh_in("", "", "Steel"))),       # no plate: refused
    (300,                    lambda: weigh_in("ABC123", "North Country Metals", "Steel")),
    (300,                    lambda: (snap("in"), put(0))),
    (lambda: settled(0),     lambda: put(28000)),
    (lambda: settled(28000), lambda: (snap("tare"), f.lstYard.__setattr__("ListIndex", 0))),
    (300,                    lambda: (snap("selected"), f.cmdOut.Click())),
    (300,                    lambda: (snap("out"), put(30000))),
    (lambda: settled(30000), lambda: weigh_in("XYZ9", "Demo Hauling", "Cardboard")),
    (300,                    lambda: put(35000)),
    (lambda: settled(35000), lambda: (f.lstYard.__setattr__("ListIndex", 0), f.cmdOut.Click())),
    (300,                    lambda: (snap("heavier"), put(130000))),
    (lambda: f.lblState.Caption == "OVERLOAD", lambda: (snap("overload"), sim.kill())),
    (4000,                   lambda: (snap("gone"), f.lblAlert.fire("Click"))),
    (1000,                   lambda: r.__setitem__("log", (f.Forms["ScaleLog"].lstLog.List if "ScaleLog" in f.Forms else None,
                                                           f.lblAlert.Caption))),
    (500,                    lambda: r.__setitem__("export", f.datTickets.ExportCSV())),
]
deadline = time.monotonic() + 120
state = {"i": 0, "cond": None}


def tick():
    i = state["i"]
    if i >= len(steps) or time.monotonic() > deadline:
        f.root.quit(); return
    when, action = steps[i]
    if state["cond"] is None:
        state["cond"] = after_ms(when) if isinstance(when, int) else when
    if state["cond"]():
        action(); state["i"] += 1; state["cond"] = None
    f.root.after(100, tick)


f.root.after(1500, tick)
f.root.mainloop()
sim.kill()
if state["i"] < len(steps):
    print(f"FAIL  timed out waiting at step {state['i']} (scale shows {f.segWeight.Value!r}, {f.lblState.Caption!r})")
    print("SOME FAILED"); sys.exit(1)

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

e = r["empty"]
check("empty platform: 0, stable, Weigh IN not offered", float(e["w"]) == 0 and e["state"] == "stable" and not e["can_in"],
      (e["w"], e["state"], e["can_in"]))
m = r["moving"]
check("a truck driving on: in motion, gold lamp, no weighing", m["state"] == "in motion: wait" and m["lamp"] == "gold"
      and not m["can_in"], (m["w"], m["state"]))
l = r["loaded"]
check("settled: 41,200 lb, stable, Weigh IN offered", float(l["w"]) == 41200 and l["lamp"] == "lime green" and l["can_in"],
      (l["w"], l["state"], l["can_in"]))
i = r["in"]
check("no plate: refused with a message; with one: on the yard list", ("Weigh in", "Enter the truck's plate first.") in i["msgs"]
      and i["yard"] == [{"plate": "ABC123", "customer": "North Country Metals", "material": "Steel", "gross": 41200}]
      and i["list"][0].startswith("ABC123"), (i["yard"], i["msgs"]))
check("back empty, but nothing picked from the yard list: Weigh OUT not offered", not r["tare"]["can_out"]
      and r["selected"]["can_out"] is not None, (r["tare"]["can_out"],))
o = r["out"]
tk = [x for x in msgs if x[0] == "Ticket"]
check("weigh out: a ticket, gross 41,200, tare 28,000, net 13,200; the yard is clear",
      o["tickets"] == [{"plate": "ABC123", "material": "Steel", "gross": 41200, "tare": 28000, "net": 13200}]
      and o["yard"] == [] and tk and "Net      13,200 lb" in tk[0][1], (o["tickets"], tk[:1]))
h = r["heavier"]
check("heavier going out than coming in: refused, still on the yard", any(t == "Weigh out" and "Still loaded?" in p
      for t, p in h["msgs"]) and len(h["yard"]) == 1 and len(h["tickets"]) == 1, [p for t, p in h["msgs"] if t == "Weigh out"])
ov = r["overload"]
check("130,000 lb: -OL-, red OVERLOAD, no weighing", ov["w"] == "-OL-" and ov["state"] == "OVERLOAD" and ov["lamp"] == "red"
      and not ov["can_in"], (ov["w"], ov["state"]))
g = r["gone"]
check("scale unplugged: grey 'no scale', waiting, and a problem counted", g["state"] == "no scale"
      and g["link"].startswith("Scale not connected") and "new problem" in g["alert"], (g["state"], g["link"], g["alert"]))
lg, alert = r.get("log", (None, None))
check("the error log window reads the main form's lstErrors through f.Owner", lg and any(x.endswith("Scale disconnected") for x in lg) and any("Scale connected on" in x for x in lg)
      and alert == "", (lg[:4] if lg else lg, alert))
check("tickets export to CSV", os.path.exists(r["export"]) and "ABC123" in open(r["export"], encoding="utf-8-sig").read(), r["export"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
