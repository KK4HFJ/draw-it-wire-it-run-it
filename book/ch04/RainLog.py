# RainLog: daily rainfall into a database, totals by query, and a settings dialog.
# PanelWorks book, chapter 4.

import json
import os
import sys
import time

if getattr(sys, "frozen", False):
    HERE = os.path.dirname(sys.executable)
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "RainLog-settings.json")

settings = {"units": "in", "gauge": "Garden gauge"}


def load_settings():
    if os.path.exists(SETTINGS):
        with open(SETTINGS) as fh:
            settings.update(json.load(fh))


def save_settings():
    with open(SETTINGS, "w") as fh:
        json.dump(settings, fh)


def totals(f):
    u = settings["units"]
    month = time.strftime("%Y-%m")
    year = time.strftime("%Y")
    m = f.datRain.Query("SELECT SUM(amount) AS t, COUNT(*) AS n FROM rain WHERE date LIKE ?", [month + "%"])[0]
    y = f.datRain.Query("SELECT SUM(amount) AS t FROM rain WHERE date LIKE ?", [year + "%"])[0]
    f.lblMonth.Caption = f"This month: {m['t'] or 0:.2f} {u} on {m['n']} days"
    f.lblYear.Caption = f"This year: {y['t'] or 0:.2f} {u}"


def apply_settings(f):
    f.Caption = f"Rain Gauge Log - {settings['gauge']}"
    f.lblAmount.Caption = f"Rain ({settings['units']})"
    totals(f)


def Form_Load(f):
    load_settings()
    f.datRain.AddColumns("date", "amount")    # so the first query works on an empty database
    f.txtDate.Text = time.strftime("%Y-%m-%d")
    apply_settings(f)


def cmdAdd_Click(f):
    date = f.txtDate.Text.strip()
    try:
        time.strptime(date, "%Y-%m-%d")       # is it a real date?
    except ValueError:
        f.txtDate.BackColor = "misty rose"
        return
    try:
        amount = float(f.txtAmount.Text)
    except ValueError:
        f.txtAmount.BackColor = "misty rose"
        return
    f.txtDate.BackColor = f.txtAmount.BackColor = "white"
    f.datRain.Log({"date": date, "amount": amount})   # the Grid refreshes itself
    f.txtAmount.Text = ""
    totals(f)


def txtAmount_KeyPress(f, key_ascii):
    if key_ascii == 13:
        f.cmdAdd.Click()


def mnuFileSettings_Click(f):
    f.Show("RainSettings", modal=True)         # waits here until the dialog closes
    load_settings()                            # the dialog saved the file; read it again
    apply_settings(f)


def mnuFileExport_Click(f):
    path = f.datRain.ExportCSV(sql="SELECT date, amount FROM rain ORDER BY date")
    f.MsgBox(f"Saved {path}", "Export")


def mnuFileExit_Click(f):
    f.Unload()
