"""Chapter 8: the UPS fleet panel.
  A. against fake_ups.py: models A, A and an unknown C; pull and restore a plug (traps),
     low-runtime alarm, Set sysLocation, then the fleet vanishes.
  B. against the compiled fake_esp32_ups sketch (model B): vendor temperature, BOOT -> trap.
Each part runs in its own process, so the trap port is free for the next."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch08")
H = os.path.join(HERE, "host")


def part_a():
    from panelworks.runtime import load_form
    fleet = subprocess.Popen([sys.executable, os.path.join(D, "fake_ups.py"), "--models", "AAC", "--drain", "4"],
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    time.sleep(1.5)
    f = load_form(os.path.join(D, "ups_fleet.json")); r = {}
    say = lambda w: (fleet.stdin.write(w + "\n"), fleet.stdin.flush())
    row = lambda i: (f.lblName(i).Caption, f.lblModel(i).Caption, f.lblSrc(i).Caption, f.segRun(i).Value,
                     f.lblBatt(i).Caption, f.shpSrc(i).FillColor)
    traps = lambda: list(f.lstTraps.List)
    steps = [(5000, lambda: (r.update(a=[row(i) for i in range(3)]), say("3"))),
             (10000, lambda: r.update(b=(row(2), traps(), f.alm1.Active))),
             (33000, lambda: (r.update(c=(row(2), f.alm1.Active)), say("3"))),
             (37000, lambda: (r.update(d=traps()), f.snmp(0).Set("sysLocation", "Pump house", "s"))),
             (41000, lambda: (r.update(e=f.lblModel(0).Caption), fleet.kill())),
             (62000, lambda: r.update(g=(row(0), f.alm1.Active)))]
    for at, fn in steps:
        f.root.after(at, fn)
    f.root.after(62500, f.root.quit); f.root.mainloop()
    fleet.kill()
    a = r["a"]
    yield "names come from the UPSes (sysName)", [x[0] for x in a] == ["ups1", "ups2", "ups3"], [x[0] for x in a]
    yield "model A: battery temperature from the standard OID", "°C" in a[0][4] and a[0][1].startswith("Model A"), a[0]
    yield "unknown model C: no extras, says so", "no extras known" in a[2][1] and "n/a" in a[2][4], a[2]
    b_row, b_traps, b_alarms = r["b"]
    yield "pulled plug: ON BATTERY, orange lamp", b_row[2].startswith("ON BATTERY") and b_row[5] == "orange", b_row
    yield "on-battery trap logged", any("on battery" in t for t in b_traps), b_traps
    yield "OnBatt3 alarm", "OnBatt3" in b_alarms, b_alarms
    c_row, c_alarms = r["c"]
    yield "runtime counts down; LowRun3 under 10 minutes", int(c_row[3]) < 10 and "LowRun3" in c_alarms, (c_row[3], c_alarms)
    yield "plug back in: 'back on mains' trap", any("back on mains" in t for t in r["d"]), r["d"]
    yield "Set sysLocation shows on the panel", "Pump house" in r["e"], r["e"]
    g_row, g_alarms = r["g"]
    yield "fleet gone: red lamp, No answer, Lost alarms", g_row[5] == "red" and g_row[2] == "No answer" and "Lost1" in g_alarms, (g_row[2], g_alarms)


def part_b():
    from panelworks.runtime import load_form
    subprocess.run([os.path.join(H, "build_sketch.sh"), os.path.join(D, "fake_esp32_ups", "fake_esp32_ups.ino"),
                    "/tmp/fake_ups_b", os.path.join(H, "libs")], check=True, env={**os.environ, "SKETCH_FLAGS": "-DMODEL='B'"})
    env = {**os.environ, "FAKE_UDP_PORT": "1671", "FAKE_TRAP_HOST": "127.0.0.1", "FAKE_TRAP_PORT": "1162", "FAKE_FD": "0"}
    ups = subprocess.Popen(["/tmp/fake_ups_b"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.environ.update(UPS1_PORT="1671", UPS2_PORT="1672", UPS3_PORT="1673")   # nothing on 2 and 3
    time.sleep(0.5)
    f = load_form(os.path.join(D, "ups_fleet.json")); r = {}
    row = lambda i: (f.lblName(i).Caption, f.lblModel(i).Caption, f.lblSrc(i).Caption, f.lblBatt(i).Caption)
    f.root.after(5000, lambda: (r.update(a=row(0)), ups.send_signal(10)))      # SIGUSR1: BOOT
    f.root.after(9000, lambda: r.update(b=(row(0), list(f.lstTraps.List), f.lblSrc(1).Caption)))
    f.root.after(9500, f.root.quit); f.root.mainloop()
    ups.kill()
    a = r["a"]
    yield "ESP32 model B: named, battery temperature from its own OID", a[0] == "ups-esp32" and "°C" in a[3] and a[1].startswith("Model B"), a
    b_row, b_traps, other = r["b"]
    yield "ESP32 BOOT: trap logged, ON BATTERY shown", any("on battery" in t for t in b_traps) and b_row[2].startswith("ON BATTERY"), (b_row[2], b_traps)
    yield "missing UPS shows No answer", other == "No answer", other


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ok = True
        for label, cond, detail in (part_a if sys.argv[1] == "a" else part_b)():
            ok &= bool(cond)
            print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}", flush=True)
        sys.exit(0 if ok else 1)
    rc = [subprocess.run([sys.executable, __file__, p]).returncode for p in ("a", "b")]
    print("ALL PASS" if not any(rc) else "SOME FAILED")
