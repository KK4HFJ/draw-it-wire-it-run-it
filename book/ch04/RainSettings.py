# RainSettings: a modal dialog that edits RainLog-settings.json.
# PanelWorks book, chapter 4.

import json
import os
import sys

if getattr(sys, "frozen", False):
    HERE = os.path.dirname(sys.executable)
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "RainLog-settings.json")


def Form_Load(f):
    s = {"units": "in", "gauge": "Garden gauge"}
    if os.path.exists(SETTINGS):
        with open(SETTINGS) as fh:
            s.update(json.load(fh))
    f.txtGauge.Text = s["gauge"]
    if s["units"] == "mm":
        f.optMm.Value = True
    else:
        f.optIn.Value = True
    f.Caption = "Settings for " + f.Owner.Caption.split(" - ")[-1]   # f.Owner: the form that opened us


def cmdOK_Click(f):
    s = {"gauge": f.txtGauge.Text.strip() or "Rain gauge",
         "units": "mm" if f.optMm.Value else "in"}
    with open(SETTINGS, "w") as fh:
        json.dump(s, fh)
    f.Unload()


def cmdCancel_Click(f):
    f.Unload()
