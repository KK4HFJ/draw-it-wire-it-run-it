"""Chapter 2 Hello panel: greet, clock, lamp, Enter key."""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__))
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")
f = load_form(os.path.join(HERE, "..", "book", "ch02", "Hello.json"))
r = {}
def go():
    f.txtName.Text = "Steve"
    f.cmdGreet.Click(); r["greet"] = f.lblHello.Caption
    f.txtName.Text = "Gail"
    f.code.txtName_KeyPress(f, 13); r["enter"] = f.lblHello.Caption
    f.chkLamp.Value = 1; r["lamp"] = f.shpLamp.FillColor
    f.chkLamp.Value = 0; r["lamp0"] = f.shpLamp.FillColor
f.root.after(300, go)
f.root.after(1600, lambda: r.update(clock=f.lblClock.Caption))
f.root.after(1700, f.root.quit)
f.root.mainloop()
check("Greet button", r["greet"] == "Hello, Steve!", r["greet"])
check("Enter key presses Greet", r["enter"] == "Hello, Gail!", r["enter"])
check("CheckBox lights the lamp", r["lamp"] == "lime green" and r["lamp0"] == "gray")
check("Timer ticks the clock", re.fullmatch(r"\d\d:\d\d:\d\d", r["clock"]), r["clock"])
print("ALL PASS" if ok else "SOME FAILED")
