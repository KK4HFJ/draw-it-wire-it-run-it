"""Run the chapter 5 relay panel against fake_relay_board.py and check it."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "..", "book", "ch05")
board = subprocess.Popen([sys.executable, os.path.join(CODE, "fake_relay_board.py"), "7000"])
time.sleep(0.8)
from panelworks.runtime import load_form

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")

f = load_form(os.path.join(CODE, "relay_panel.json"))
after = f.root.after
results = {}

def click(n, v):   # what a user tick does: Value change fires Click
    f.chkRelay(n).Value = v

after(1500, lambda: results.update(link=f.lblLink.Caption))
after(1600, lambda: click(1, 1))
after(2600, lambda: results.update(r1=f.shpRelay(1).FillColor))
after(2700, lambda: click(2, 1))                       # interlock should refuse
after(3800, lambda: results.update(r2=f.shpRelay(2).FillColor, c2=f.chkRelay(2).Value,
                                   log=list(f.lstLog.List)))
after(3900, lambda: setattr(f.tmrPing, "Enabled", False))   # panel goes quiet
after(15500, lambda: results.update(wd=list(f.lstLog.List), r1b=f.shpRelay(1).FillColor,
                                    c1=f.chkRelay(1).Value))
after(15700, lambda: (subprocess.run(["import", "-window", "root", "-crop", "480x330+0+0",
                                     os.path.join(HERE, "..", "img", "relay_panel.png")]) if os.environ.get("SHOT") else None))
after(16000, f.root.quit)
# for the screenshot: get relays 1 and 3 on again before the shot
if os.environ.get("SHOT"):
    after(14000, lambda: (setattr(f.tmrPing, "Enabled", True), click(1, 1), click(3, 1)))
f.root.mainloop()

check("connects over socket://", results.get("link", "").startswith("On "), results.get("link"))
check("R1 lamp follows the board", results.get("r1") == "lime green", results.get("r1"))
check("interlock: R2 lamp stays gray", results.get("r2") == "gray", results.get("r2"))
check("interlock: R2 box put back", results.get("c2") == 0, results.get("c2"))
check("interlock ERR logged", any("interlock" in x for x in results.get("log", [])), results.get("log"))
if not os.environ.get("SHOT"):
    check("watchdog dropped relays", any("WATCHDOG" in x for x in results.get("wd", [])), results.get("wd"))
    check("R1 lamp and box off after watchdog", results.get("r1b") == "gray" and results.get("c1") == 0)
board.kill()
print("ALL PASS" if ok else "SOME FAILED")
