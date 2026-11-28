"""Timers, ZoneBoard, Fetch."""
import os, subprocess, threading, time, http.server
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch04")
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")

# --- Timers
f = load_form(os.path.join(D, "Timers.json")); r = {}
def t1():
    f.cmdPrime.Click(); r["open"] = (f.shpValve.FillColor, f.cmdPrime.Enabled)
    f.txtMin.Text = "0.05"; f.cmdGo.Click(); r["start"] = f.lblLeft.Caption
f.root.after(100, t1)
f.root.after(1600, lambda: r.update(mid=f.lblLeft.Caption, pb=f.pbLeft.Value))
f.root.after(3400, lambda: r.update(closed=(f.shpValve.FillColor, f.cmdPrime.Enabled), done=f.lblLeft.Caption, go=f.cmdGo.Enabled))
f.root.after(3500, f.root.quit); f.root.mainloop()
check("prime opens valve, disables button", r["open"] == ("orange", False), r["open"])
check("one-shot closes after 3 s", r["closed"] == ("gray", True), r["closed"])
check("countdown shows mm:ss", r["start"] == "00:03" and r["mid"] in ("00:02", "00:01"), (r["start"], r["mid"]))
check("progress bar falls", 0 < r["pb"] < 100, r["pb"])
check("countdown finishes", r["done"] == "Done!" and r["go"] is True, r["done"])
f.m_Unload(); f.root.update()

# --- ZoneBoard
f = load_form(os.path.join(D, "ZoneBoard.json")); f.root.update()
check("array grown to 8 at run time", len(f.shpZone) == 8 and f.shpZone.UBound == 7 and f.lblZone(7).Caption == "Z8", (len(f.shpZone), f.lblZone(7).Caption))
check("loaded lamps placed and visible", f.shpZone(3).Left == 26 + 3 * 48 and f.shpZone(3).Visible)
f.cmdOdd.Click()
check("odd zones lit", [f.shpZone(i).FillColor for i in (0, 1, 2)] == ["lime green", "gray", "lime green"])
check("count loops over the array", f.lblCount.Caption == "4 on", f.lblCount.Caption)
f.code.shpZone_Click(f, 1)
check("one Click procedure, told apart by index", f.shpZone(1).FillColor == "lime green" and f.lblCount.Caption == "5 on", f.lblCount.Caption)
f.shpZone(1).FillColor = "gray"; f.code.count(f)
f.cmdAllOn.Click(); check("all on", f.lblCount.Caption == "8 on")
if os.environ.get("SHOT"):
    f.cmdOdd.Click(); f.root.update(); time.sleep(0.3); f.root.update()
    subprocess.run(["import","-window","root","-crop","420x190+0+0",os.path.join(HERE,"..","img","zoneboard.png")])
f.m_Unload(); f.root.update()

# --- Fetch, against a deliberately slow local web server
class Slow(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(1.5); self.send_response(200); self.end_headers(); self.wfile.write(b"Potsdam: +3C\n")
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), Slow)
threading.Thread(target=srv.serve_forever, daemon=True).start()
f = load_form(os.path.join(D, "Fetch.json")); r = {}; ticks = []
def tick():
    ticks.append(time.time()); f.root.after(100, tick)
def go():
    f.txtUrl.Text = f"http://127.0.0.1:{srv.server_port}/"; f.cmdFetch.Click(); r["during"] = (f.lblStatus.Caption, f.cmdFetch.Enabled)
f.root.after(100, go); f.root.after(100, tick)
f.root.after(2600, lambda: r.update(after=(f.lblResult.Caption, f.lblStatus.Caption, f.cmdFetch.Enabled)))
def bad():
    f.txtUrl.Text = "http://127.0.0.1:1/"; f.cmdFetch.Click()
f.root.after(2700, bad)
f.root.after(3700, lambda: r.update(err=f.lblStatus.Caption))
f.root.after(3800, f.root.quit); f.root.mainloop()
gaps = [b - a for a, b in zip(ticks, ticks[1:])]
check("button disabled while fetching", r["during"] == ("Fetching...", False), r["during"])
check("window kept running during the 1.5 s fetch", max(gaps) < 0.5, round(max(gaps), 2))
check("result posted back", r["after"][0] == "Potsdam: +3C" and r["after"][2] is True, r["after"])
check("error shown", r["err"].startswith("Failed:"), r["err"])
print("ALL PASS" if ok else "SOME FAILED")
