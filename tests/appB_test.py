"""Appendix B: the PanelWorks side of the VB6 phrasebook, checked against the runtime:
control arrays (Load, Unload, UBound, Count, len), f.objects, PictureBox drawing in
arguments (Line box/fill, LineTo, Print), Forms[...] and Owner, MsgBox's import-free
cousins from tkinter, string idioms, and an error that doesn't end the program."""
import json, os, sys, tempfile
T = tempfile.mkdtemp()
main = {"name": "Form1", "caption": "Form1", "width": 300, "height": 200, "code": "Form1.py", "objects": {
    "Lamp(0)": {"type": "Shape", "FillColor": "gray", "Left": 10, "Top": 10, "Width": 20, "Height": 20},
    "Lamp(1)": {"type": "Shape", "FillColor": "gray", "Left": 40, "Top": 10, "Width": 20, "Height": 20},
    "Lamp(2)": {"type": "Shape", "FillColor": "gray", "Left": 70, "Top": 10, "Width": 20, "Height": 20},
    "Text1": {"type": "TextBox", "Text": "12.5", "Left": 10, "Top": 40, "Width": 80, "Height": 24},
    "Picture1": {"type": "PictureBox", "Left": 10, "Top": 80, "Width": 120, "Height": 80},
    "Command1": {"type": "CommandButton", "Caption": "Go", "Left": 150, "Top": 40, "Width": 80, "Height": 26}}}
form2 = {"name": "Form2", "caption": "Form2", "width": 200, "height": 100, "code": "Form2.py", "objects": {
    "Text1": {"type": "TextBox", "Text": "from Form2", "Left": 10, "Top": 10, "Width": 120, "Height": 24}}}
json.dump(main, open(os.path.join(T, "Form1.json"), "w")); json.dump(form2, open(os.path.join(T, "Form2.json"), "w"))
open(os.path.join(T, "Form2.py"), "w").write("def Form_Load(f):\n    f.Text1.Text = 'owner says ' + f.Owner.Text1.Text\n")
open(os.path.join(T, "Form1.py"), "w").write('''
from tkinter import messagebox, simpledialog          # VB's MsgBox with buttons, InputBox
r = {}
count = 0

def Lamp_Click(f, index):
    r["clicked"] = index

def Command1_Click(f):
    global count
    count += 1
    r["count"] = count
    1 / 0                                             # an error: this procedure stops, the panel doesn't

def Form_Load(f):
    r["val"] = float(f.Text1.Text) * 2
    s = "Level: 61 %"
    r["str"] = (s[:5], s[7:9], s.upper(), s.find("%"), "61" in s, f"{3.14159:.1f}")
    f.Lamp.Load(3)
    f.Lamp(3).Left = 100
    r["arr"] = (f.Lamp.UBound, f.Lamp.Count, len(f.Lamp))
    f.Lamp.Unload(3)
    r["arr2"] = (f.Lamp.UBound, f.Lamp.Count)
    for i in f.Lamp.Indexes:
        f.Lamp(i).FillColor = "red"
    r["names"] = sorted(n for n, c in f.objects.items() if c.Type == "Shape")
    p = f.Picture1
    p.Line(0, 0, 50, 50, "red", box=True, fill=True)
    p.LineTo(100, 10)
    p.Print("Hi")
    r["draw"] = p.DrawCount
    r["msg"] = callable(messagebox.askyesno) and callable(simpledialog.askstring)
    f2 = f.Show("Form2")
    r["form2"] = (f2.Text1.Text, f.Forms["Form2"].Text1.Text)

def Form_Unload(f):
    import json, os
    json.dump(r, open(os.environ["APPB_OUT"], "w"))
''')
sys.path.insert(0, T)
from panelworks.runtime import load_form
f = load_form(os.path.join(T, "Form1.json"))
out = {}
def later():
    f.fire("Lamp", "Click", 2)
    f.Command1.Click()
    f.Command1.Click()
    f.Unload()
os.environ["APPB_OUT"] = os.path.join(T, "out.json")
f.root.after(800, later)
f.root.mainloop()
r = json.load(open(os.environ["APPB_OUT"])) if os.path.exists(os.environ["APPB_OUT"]) else {}
for k in ("str", "arr", "arr2", "form2"):
    if k in r: r[k] = tuple(r[k])
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])
check("Val(Text1.Text) is float(f.Text1.Text)", r.get("val") == 25.0, r.get("val"))
check("Left, Mid, UCase, InStr, Format", r.get("str") == ("Level", "61", "LEVEL: 61 %", 10, True, "3.1"), r.get("str"))
check("Load Lamp(3): UBound 3, Count 4", r.get("arr") == (3, 4, 4), r.get("arr"))
check("Unload Lamp(3): back to UBound 2, Count 3", r.get("arr2") == (2, 3), r.get("arr2"))
check("For Each over f.objects", r.get("names") == ["Lamp(0)", "Lamp(1)", "Lamp(2)"], r.get("names"))
check("an error stops the procedure, not the panel: Command1 ran twice", r.get("count") == 2, r.get("count"))
check("Lamp_Click gets the index", r.get("clicked") == 2, r.get("clicked"))
check("PictureBox: Line box/fill, LineTo, Print", r.get("draw") == 3, r.get("draw"))
check("tkinter's messagebox and simpledialog import", r.get("msg") is True)
check("Show, Owner and Forms[...]", r.get("form2") == ("owner says 12.5", "owner says 12.5"), r.get("form2"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
