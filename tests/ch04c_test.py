"""RainLog: Data/Grid, queries, validation, settings dialog."""
import json, os, shutil, subprocess, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "book", "ch04")
work = tempfile.mkdtemp(prefix="rain-")
for n in ("RainLog.json", "RainLog.py", "RainSettings.json", "RainSettings.py"):
    shutil.copy(os.path.join(SRC, n), work)
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")
f = load_form(os.path.join(work, "RainLog.json")); f.root.update()
check("empty database: zero totals", f.lblMonth.Caption.startswith("This month: 0.00 in on 0 days"), f.lblMonth.Caption)
today = time.strftime("%Y-%m-%d"); ym = time.strftime("%Y-%m")
for d, a in ((f"{ym}-01", "0.4"), (f"{ym}-02", "1.25"), (today, "0.1")):
    f.txtDate.Text = d; f.txtAmount.Text = a; f.code.txtAmount_KeyPress(f, 13)
f.root.update()
check("month total by SQL", f.lblMonth.Caption.startswith("This month: 1.75 in on 3 days"), f.lblMonth.Caption)
check("grid shows rows, newest date first", f.grdRain.RowCount == 3 and str(f.grdRain.Cell(0, "date")) >= f"{ym}-02", f.grdRain.Rows)
f.txtDate.Text = "2026-13-40"; f.txtAmount.Text = "1"; f.cmdAdd.Click()
check("bad date rejected", f.txtDate.BackColor == "misty rose" and f.grdRain.RowCount == 3)
f.txtDate.Text = today; f.txtAmount.Text = "lots"; f.cmdAdd.Click()
check("bad amount rejected", f.txtAmount.BackColor == "misty rose" and f.grdRain.RowCount == 3)
# settings dialog (opened modeless here so the test can drive it)
d = f.Show("RainSettings"); f.root.update()
check("dialog loads defaults; Owner works", d.txtGauge.Text == "Garden gauge" and d.optIn.Value and d.Caption.endswith("Garden gauge"), d.Caption)
d.txtGauge.Text = "Barn roof"; d.optMm.Value = True; d.cmdOK.Click(); f.root.update()
f.code.load_settings(); f.code.apply_settings(f)
check("settings saved and applied", f.Caption.endswith("Barn roof") and f.lblAmount.Caption == "Rain (mm)", (f.Caption, f.lblAmount.Caption))
check("settings file written", json.load(open(os.path.join(work, "RainLog-settings.json")))["units"] == "mm")
csv = f.datRain.ExportCSV(sql="SELECT date, amount FROM rain ORDER BY date")
check("CSV export", open(csv, encoding="utf-8-sig").read().splitlines()[0].strip() == "date,amount", open(csv).read()[:40])
if os.environ.get("SHOT"):
    f.code.settings.update(units="in", gauge="Garden gauge"); f.code.apply_settings(f)
    f.txtDate.Text = today; f.txtAmount.Text = ""; f.txtDate.BackColor = f.txtAmount.BackColor = "white"; f.root.update(); time.sleep(0.3); f.root.update()
    subprocess.run(["import","-window","root","-crop","440x385+0+0",os.path.join(HERE,"..","img","rainlog.png")])
print("ALL PASS" if ok else "SOME FAILED")
