import os
HERE = os.path.dirname(os.path.abspath(__file__))
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")
f = load_form(os.path.join(HERE, "..", "book", "ch04", "BatteryCalc.json"))
f.root.update()
check("opens with a result", f.lblRuntime.Caption == "Runs about 17 h 17 min", f.lblRuntime.Caption)
check("stored/usable with thousands separator", f.lblStored.Caption == "Stored 1,280 Wh, usable 1,152 Wh", f.lblStored.Caption)
f.cboChem.ListIndex = 2; f.root.update()
check("AGM: half usable", f.lblRuntime.Caption == "Runs about 9 h 36 min", f.lblRuntime.Caption)
f.txtLoad.Text = "abc"; f.root.update()
check("bad entry: pink box, message, no result", f.txtLoad.BackColor == "misty rose" and f.lblRuntime.Caption == "" and "pink" in f.lblMsg.Caption)
f.txtLoad.Text = "-5"; f.root.update()
check("negative rejected", f.txtLoad.BackColor == "misty rose")
f.txtLoad.Text = "300"; f.root.update()
check("recovers when fixed", f.txtLoad.BackColor == "white" and f.lblRuntime.Caption == "Runs about 1 h 55 min", f.lblRuntime.Caption)
import subprocess
if os.environ.get("SHOT"):
    f.cboChem.ListIndex = 0; f.txtLoad.Text = "60"; f.root.update(); f.root.after(300, lambda: None)
    f.root.update_idletasks(); import time; time.sleep(0.3); f.root.update()
    subprocess.run(["import","-window","root","-crop","400x300+0+0",os.path.join(HERE,"..","img","batterycalc.png")])
print("ALL PASS" if ok else "SOME FAILED")
