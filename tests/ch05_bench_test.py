"""Bench meter: Fill drives gauges and chart, Data logs rows, with no event code."""
import os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "book", "ch05")
work = tempfile.mkdtemp(prefix="bench-")
for n in ("bench_meter.json", "bench_meter.py"):
    shutil.copy(os.path.join(SRC, n), work)
dev = subprocess.Popen([sys.executable, os.path.join(SRC, "fake_bench_meter.py"), "7001"])
time.sleep(0.8)
from panelworks.runtime import load_form

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")

f = load_form(os.path.join(work, "bench_meter.json"))
r = {}
def grab():
    r.update(t=f.gauTemp.Value, a=f.gauAmps.Value, n=f.chtBench.Count,
             rows=f.datLog.RecordCount, grid=f.grdLog.RowCount, csv=f.datLog.ExportCSV())
f.root.after(60000, grab)
if os.environ.get("SHOT"):
    f.root.after(60500, lambda: subprocess.run(["import", "-window", "root", "-crop", "520x470+0+0",
                                               os.path.join(HERE, "..", "img", "bench_meter.png")]))
f.root.after(61000, f.root.quit)
f.root.mainloop()
check("temp gauge filled", isinstance(r["t"], (int, float)) and r["t"] > 20, r["t"])
check("amps gauge filled", isinstance(r["a"], (int, float)) and 0 < r["a"] < 5, r["a"])
check("chart has points", r["n"] >= 15, r["n"])
check("Data logged rows every 10 s", r["rows"] >= 2, r["rows"])
check("Grid bound to Data", r["grid"] == r["rows"], (r["grid"], r["rows"]))
check("CSV export", os.path.exists(r["csv"]), r["csv"])
dev.kill()
print("ALL PASS" if ok else "SOME FAILED")
