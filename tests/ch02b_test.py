import os
HERE = os.path.dirname(os.path.abspath(__file__))
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")
f = load_form(os.path.join(HERE, "..", "book", "ch02", "Hello2.json"))
r = {}
def a():
    r["dis"] = f.cmdGreet.Enabled
    f.cmdGreet.Click(); r["nogreet"] = f.lblHello.Caption
    f.txtName.Text = "Rick"; r["en"] = f.cmdGreet.Enabled
    f.code.txtName_KeyPress(f, 13); r["greet"] = f.lblHello.Caption
    f.chkBlink.Value = 1
f.root.after(300, a)
colors = []
f.root.after(900, lambda: colors.append(f.shpLamp.FillColor))
f.root.after(1400, lambda: colors.append(f.shpLamp.FillColor))
def b():
    f.chkBlink.Value = 0; r["after"] = f.shpLamp.FillColor
f.root.after(1500, b)
f.root.after(1700, f.root.quit)
f.root.mainloop()
check("Greet disabled while empty", r["dis"] is False and r["nogreet"].startswith("Type"), r)
check("typing enables Greet", r["en"] is True)
check("time-of-day greeting", r["greet"].startswith("Good ") and r["greet"].endswith("Rick!"), r["greet"])
check("lamp blinks", set(colors) == {"orange", "gray"}, colors)
check("blink off restores lamp", r["after"] == "gray", r["after"])
print("ALL PASS" if ok else "SOME FAILED")
