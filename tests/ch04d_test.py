import os, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")
f = load_form(os.path.join(HERE, "..", "book", "ch04", "Tank.json")); r = {}
def a():
    r["start"] = (f.lblLevel.Caption, f.lblGal.Caption, f.pbLevel.Value, f.picTank.DrawCount)
    f.code.picTank_MouseDown(f, 50, 15.4)
    r["click"] = (f.sldLevel.Value, f.lblLevel.Caption, f.lblLevel.ForeColor)
    f.sldLevel.Value = 80
f.root.after(300, a)
f.root.after(3300, lambda: r.update(n=f.chtLevel.Count, last=f.chtLevel.Value))
f.root.after(3400, f.root.quit); f.root.mainloop()
check("opens at 62 %", r["start"][:3] == ("62 %", "930 of 1,500 gallons", 62), r["start"])
check("tank drawn", r["start"][3] >= 6, r["start"][3])
check("click in tank sets level, low turns red", r["click"] == (15, "15 %", "firebrick"), r["click"])
check("chart plots each second", r["n"] >= 2 and r["last"] == 80, (r["n"], r["last"]))
if os.environ.get("SHOT"):
    f2 = load_form(os.path.join(HERE, "..", "book", "ch04", "Tank.json"))
    def shot():
        for v in (62, 58, 52, 47, 41, 36, 33): pass
        subprocess.run(["import","-window","root","-crop","480x290+0+0",os.path.join(HERE,"..","img","tank.png")])
        f2.root.quit()
    seq = [62, 61, 60, 58, 57, 55, 54, 52, 51, 49, 47, 46, 44, 43, 41, 40, 39, 38, 37, 37]
    for i, v in enumerate(seq):
        f2.root.after(1000 * i + 200, lambda v=v: setattr(f2.sldLevel, "Value", v))
    f2.root.after(1000 * len(seq) + 1200, shot); f2.root.mainloop()
print("ALL PASS" if ok else "SOME FAILED")
