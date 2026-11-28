"""Appendix A, part 1: every small example panel for the form, the visual controls, the
Timer and menus loads, and does what its section says when driven the way a person would.
Each panel runs in its own process (one Tk per process).
Run: xvfb-run -a python appA_test.py            (all)   or   ... appA_test.py label (one)"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "appA")

# Each case: a list of (ms, action) steps run in the panel, then checks on r (a dict the
# steps fill). Actions are Python source run with f and r in scope.
CASES = {
    "form": ([(500, "r['cap'] = f.lblStarted.Caption; r['path'] = f.AppPath"),
              (600, "f.cmdQuit.Click()")],
             [("Form_Load ran", "r['cap'].startswith('Started at ')"),
              ("AppPath is the form's folder", "os.path.samefile(r['path'], D)"),
              ("Quit unloaded it, and Form_Unload printed", "'Closing at' in OUT")]),
    "label": ([(1500, "r['a'] = f.lblClock.Caption; f.fire('lblClock', 'Click'); r['b'] = f.lblClock.Caption")],
              [("the clock runs", "len(r['a']) == 8 and r['a'][2] == ':'"),
               ("a click switches to 12 hours", "r['b'].endswith(('AM', 'PM'))")]),
    "button": ([(300, "[f.cmdPress.Click() for _ in range(7)]; r['c'] = f.lblCount.Caption; "
                      "r['e'] = f.cmdPress.Enabled; r['cap'] = f.cmdPress.Caption")],
               [("five presses count, then it's disabled (Click does nothing)",
                 "r['c'] == 'Pressed 5 times' and r['e'] is False and r['cap'] == \"That's enough\"")]),
    "textbox": ([(300, "f.txtF.Text = '212'; r['a'] = f.lblC.Caption; f.txtF.Text = 'abc'; r['b'] = f.lblC.Caption; "
                       "f.txtF.Text = '32'; f.fire('txtF', 'KeyPress', 13); r['c'] = (f.txtF.Text, f.lblC.Caption)")],
                [("212 °F is 100 °C", "r['a'] == '= 100.0 °C'"), ("text that isn't a number", "r['b'] == 'not a number'"),
                 ("Enter clears it", "r['c'] == ('', '')")]),
    "checkbox": ([(300, "f.chkMetric.Value = 1; r['a'] = f.lblRain.Caption; f.chkMetric.Value = 0; r['b'] = f.lblRain.Caption")],
                 [("ticked: millimetres", "r['a'] == 'Rain today: 12.7 mm'"), ("unticked: inches", "r['b'] == 'Rain today: 0.50 in'")]),
    "option": ([(300, "f.optHigh.Value = True; r['a'] = (f.lblFan.Caption, f.optOff.Value)")],
               [("High selected: the others clear", "r['a'] == ('Fan on high', False)")]),
    "listbox": ([(300, "r['n'] = f.lstJobs.ListCount; f.txtJob.Text = 'Oil the hinge'; f.cmdAdd.Click(); "
                       "f.lstJobs.ListIndex = 1; r['p'] = f.lblPicked.Caption; f.cmdDone.Click(); r['l'] = f.lstJobs.List")],
                [("three jobs at start", "r['n'] == 3"), ("picking shows it", "r['p'] == 'Grease the pump'"),
                 ("Add then Done", "r['l'] == ['Check the cistern', 'Clean the filter', 'Oil the hinge']")]),
    "combobox": ([(300, "f.cboBand.ListIndex = 1; r['a'] = f.lblFreq.Caption")],
                 [("40 m picked", "r['a'] == 'FT8 on 7.074 MHz'")]),
    "frame": ([(200, "r['start'] = (f.optPumpAuto.Value, f.optFanAuto.Value, f.lblBoth.Caption)"),
               (300, "f.optPumpOff.Value = True; f.optFanOff.Value = True; f.optFanAuto.Value = True; "
                     "r['a'] = (f.lblBoth.Caption, f.optPumpOff.Value, f.optFanAuto.Value)")],
              [("both start on Auto", "r['start'] == (True, True, 'Pump Auto, fan Auto')"),
               ("each frame is its own set", "r['a'] == ('Pump Off, fan Auto', True, True)")]),
    "tabstrip": ([(300, "f.txtLimit.Text = '85'; f.fire('tabMain', 'Click', 0); f.tabMain.Tab = 1; "
                        "f.fire('tabMain', 'Click', 0); f.tabMain.Tab = 0; f.fire('tabMain', 'Click', 1); "
                        "r['a'] = (f.lblPage.Caption, f.lblStatus.Caption, f.tabMain.TabCount)")],
                 [("pages and Click(previous_tab)", "r['a'] == ('Left page 1, now on 0', 'All quiet (alarm at 85)', 2)")]),
    "shape": ([(300, "f.fire('shpLamp', 'Click'); r['a'] = (f.shpLamp.FillColor, f.lblLamp.Caption); f.fire('shpLamp', 'Click'); r['b'] = f.shpLamp.FillColor")],
              [("click: on", "r['a'] == ('lime green', 'On')"), ("click again: off", "r['b'] == 'gray'")]),
    "progressbar": ([(300, "[f.cmdFill.Click() for _ in range(12)]; r['a'] = (f.pbTank.Value, f.lblTank.Caption)")],
                    [("fills to Max and stops", "r['a'] == (100, '100 %')")]),
    "slider": ([(300, "f.sldSet.Value = 72; r['a'] = f.lblSet.Caption")],
               [("Change follows the value", "r['a'] == 'Heat to 72 °F'")]),
    "gauge": ([(300, "r['a'] = f.gauPsi.Value; f.sldPsi.Value = 20; r['b'] = f.gauPsi.Value")],
              [("starts at the slider's 45", "r['a'] == 45"), ("follows the slider", "r['b'] == 20")]),
    "segment": ([(300, "[f.cmdUp.Click() for _ in range(3)]; r['a'] = f.segCount.Text; "
                       "[f.cmdUp.Click() for _ in range(40)]; r['b'] = f.segCount.Value; f.cmdReset.Click(); r['c'] = f.segCount.Value")],
                [("750 shown", "r['a'].strip() == '750'"), ("past 9999: -OL-", "r['b'] == '-OL-'"), ("reset", "r['c'] == 0")]),
    "picturebox": ([(500, "r['n'] = f.picBars.DrawCount; f.fire('picBars', 'Click', 3.4, 0.5); r['a'] = f.lblClick.Caption")],
                   [("bars, labels and the circle drawn", "r['n'] >= 16"), ("click in your own units", "r['a'] == 'Day 4: 1.1 in'")]),
    "chart": ([(2200, "r['n'] = f.chtTemp.Count; r['s'] = f.chtTemp.Series")],
              [("two lines filling", "r['s'] == ['Inside', 'Outside'] and r['n'] >= 3")]),
    "grid": ([(300, "r['n'] = f.grdTickets.RowCount; f.grdTickets.Row = 1; f.fire('grdTickets', 'Click'); r['a'] = f.lblPicked.Caption")],
             [("three rows", "r['n'] == 3"), ("Cell by heading", "r['a'] == 'Blue Pete delivered 22,310 lb'")]),
    "timer": ([(300, "f.cmdGo.Click()"), (1400, "f.cmdGo.Click(); r['a'] = float(f.lblTime.Caption.split()[0])"),
               (2000, "r['b'] = float(f.lblTime.Caption.split()[0]); f.cmdReset.Click(); r['c'] = f.lblTime.Caption")],
              [("it ran about a second", "0.8 <= r['a'] <= 1.4"), ("stopped means stopped", "r['b'] == r['a']"),
               ("reset", "r['c'] == '0.0 s'")]),
    "menu": ([(300, "f.mnuViewBig.Click(); r['a'] = (f.mnuViewBig.Checked, f.lblMode.Caption, f.lblMode.FontSize); "
                    "r['ph'] = f.mnuFileExit.Phone; r['sc'] = f.mnuViewBig.Shortcut")],
             [("Click ticks it and the code acts", "r['a'] == (True, 'Big text', 20)"),
              ("Exit is kept off the phone; Ctrl+B chooses Big text", "r['ph'] is False and r['sc'] == 'Ctrl+B'")]),
}


def child(stem):
    steps, _ = CASES[stem]
    from panelworks.runtime import load_form
    f = load_form(os.path.join(D, f"cb_{stem}.json"))
    r = {}
    last = 0
    for at, code in steps:
        f.root.after(at, lambda code=code: exec(code, {"f": f, "r": r, "os": os}))
        last = max(last, at)
    f.root.after(last + 400, f.root.quit)
    f.root.mainloop()
    print("RESULT", repr(r))


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    child(sys.argv[2]); sys.exit(0)

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

for stem in (sys.argv[1:] or CASES):
    p = subprocess.run([sys.executable, __file__, "--child", stem], capture_output=True, text=True, timeout=60)
    OUT = p.stdout + p.stderr
    line = [l for l in p.stdout.splitlines() if l.startswith("RESULT ")]
    r = eval(line[-1][7:]) if line else {}
    for label, cond in CASES[stem][1]:
        try:
            good = eval(cond, {"r": r, "OUT": OUT, "os": os, "D": D})
        except Exception as e:
            good = False
        check(f"{stem}: {label}", good, "" if good else (repr(r)[:150] + " " + OUT[-200:]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
