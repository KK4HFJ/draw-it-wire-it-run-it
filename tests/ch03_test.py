"""Chapter 3 generator run log: run hours, load, fuel, oil warning, menus, settings."""
import json, os, shutil, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "book", "ch03")
work = tempfile.mkdtemp(prefix="genlog-")
for n in ("GenLog.json", "GenLog.py"):
    shutil.copy(os.path.join(SRC, n), work)
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")

f = load_form(os.path.join(work, "GenLog.json"))
c = f.code
c.SPEED = 3600 * 6          # each one-second tick = 6 hours
r = {}
def a():
    f.optHeavy.Value = True
    f.cmdStart.Click()
    r["started"] = (f.lblState.Caption, f.cmdStart.Enabled, f.cmdStop.Enabled)
f.root.after(200, a)
def b():
    f.cmdStop.Click()
    r["hours"] = c.hours; r["fuel"] = c.fuel_used
    r["oil"] = (f.lblOilDue.Caption, f.lblOilDue.ForeColor)
    f.txtFuel.Text = "abc"; f.cmdFuel.Click(); r["bad"] = f.txtFuel.BackColor
    f.txtFuel.Text = "5"; c.txtFuel_KeyPress(f, 13); r["fuel2"] = c.fuel_used
    c.oil_changed(f); r["oil2"] = f.lblOilDue.Caption
    f.mnuViewService.Click(); r["svc"] = (f.mnuViewService.Checked, f.fraService.Visible)
    f.mnuViewService.Click()
    r["log"] = list(f.lstLog.List)
    if os.environ.get("SHOT"):
        f.optMedium.Value = True; f.cmdStart.Click()
f.root.after(9300, b)    # 9 ticks = 54 h: past the 50 h oil change
if os.environ.get("SHOT"):
    f.root.after(11500, lambda: subprocess.run(["import","-window","root","-crop","520x450+0+0",
                                                os.path.join(HERE,"..","img","genlog.png")]))
f.root.after(12000, f.root.quit)
f.root.mainloop()
f.m_Unload(); f.root.update()
check("Start: label, buttons", r["started"] == ("RUNNING", False, True), r["started"])
check("run hours accumulate", 48 <= r["hours"] <= 60, round(r["hours"], 1))
check("heavy load burns 0.75 gal/h", abs(r["fuel"] - r["hours"] * 0.75) < 0.01, round(r["fuel"], 2))
check("oil overdue in red", "OVERDUE" in r["oil"][0] and r["oil"][1] == "red", r["oil"])
check("bad fuel entry turns box pink", r["bad"] == "misty rose")
check("Enter adds fuel and resets the count", r["fuel2"] == 0.0)
check("oil change resets the warning", "due in 50.0" in r["oil2"], r["oil2"])
check("View menu hides the Service frame", r["svc"] == (False, False), r["svc"])
check("log entries", any("Started, heavy" in x for x in r["log"]) and any("Oil changed" in x for x in r["log"]), r["log"][:3])
saved = json.load(open(os.path.join(work, "GenLog-settings.json")))
check("settings saved on unload", abs(saved["hours"] - r["hours"]) < 7, saved)
print("ALL PASS" if ok else "SOME FAILED")
