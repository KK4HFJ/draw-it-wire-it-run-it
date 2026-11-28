# Event procedures for OffGrid (PanelWorks book, chapter 11): a Victron GX over
# Modbus TCP, a generator on relay 1 started and stopped by the panel, and the
# readings logged to InfluxDB for Grafana.
#
# Pretend GX:  python -m panelworks --simulator solar_battery   (a day in 10 minutes)
# Real GX:     Settings > Services > Modbus TCP on; set GX_HOST and GX_PORT=502.
# InfluxDB:    INFLUX_URL, INFLUX_ORG, INFLUX_BUCKET and INFLUX_TOKEN (chapter 11).

import os
import time

STATES = {0: "idle", 1: "charging", 2: "discharging"}
LOG_EVERY = 10                      # seconds between points in InfluxDB
LOG_KEYS = ("soc", "volts", "amps", "batt_w", "pv_w", "ac_w", "dc_w", "gen_w", "relay1")
BUCKET = os.environ.get("INFLUX_BUCKET", "panelworks")   # the control's own default

state = {"quiet": False, "last_log": 0.0, "low_since": None}


def log(f, text):
    f.lstGen.AddItem(time.strftime("%H:%M:%S  ") + text, 0)      # newest on top
    if f.lstGen.ListCount > 200:
        f.lstGen.RemoveItem(200)


def Form_Load(f):
    f.tabMain.Tab = 0
    f.optAuto.Value = True          # fires optAuto_Click, which logs "Automatic mode"


# ---- the GX ---------------------------------------------------------------------------
def gx_Connected(f):
    f.shpLink.FillColor = "lime green"
    f.lblLink.Caption = f"GX at {f.gx.Target}"


def gx_Disconnected(f):
    f.shpLink.FillColor = "red"
    f.lblLink.Caption = "GX not answering"


def gx_Error(f, message):
    f.shpLink.FillColor = "red"
    f.lblLink.Caption = message[:40]


def gx_DataArrival(f, values):
    f.lblVolts.Caption = (f"Battery {values['volts']:.1f} V  {values['amps']:+.1f} A  "
                          f"{STATES.get(values['state'], '?')}")
    ttg = values["ttg_h"]
    f.lblTTG.Caption = f"Time to go {ttg:.1f} h" if values["state"] == 2 and ttg else "Time to go --"
    f.lblLoads.Caption = f"Loads  AC {values['ac_w']} W   DC {values['dc_w']} W"
    f.lblGen.Caption = f"Generator {values['gen_w']} W" if values["gen_w"] else "Generator off"

    now = time.time()
    if now - state["last_log"] >= LOG_EVERY:     # a point every LOG_EVERY s
        state["last_log"] = now
        f.flx.Log({k: values[k] for k in LOG_KEYS})

    generator(f, values)


# ---- the generator --------------------------------------------------------------------
def number(box, default):
    try:
        return float(box.Text)
    except ValueError:
        return default


def switch(f, on, why):
    try:
        f.gx.Write("hr 806", 1 if on else 0)          # relay 1
        log(f, f"Generator {'START' if on else 'STOP'}: {why}")
    except Exception as e:
        log(f, f"Relay 1 write failed: {e}")


def generator(f, v):
    soc, relay, gen_w = v["soc"], v["relay1"], v["gen_w"]
    if gen_w:
        f.lblGenState.Caption = f"Generator running, {gen_w} W"
    elif relay:
        f.lblGenState.Caption = "Generator called for, no power yet"
    else:
        f.lblGenState.Caption = "Generator off"
    f.lblGenCheck.Caption = "FAULT" if relay and not gen_w else "OK"  # GenFault rule

    if not f.optAuto.Value:
        state["low_since"] = None
        return
    start_at = number(f.txtStartAt, 30)
    stop_at = number(f.txtStopAt, 85)
    wait = number(f.txtWait, 30)
    if not relay and soc < start_at:
        if state["low_since"] is None:
            state["low_since"] = time.time()
        elif time.time() - state["low_since"] >= wait:
            state["low_since"] = None
            switch(f, True, f"battery {soc} %, below {start_at:g} %")
    else:
        state["low_since"] = None
    if relay and soc >= stop_at:
        switch(f, False, f"battery {soc} %, reached {stop_at:g} %")


def optAuto_Click(f):
    log(f, "Automatic mode")


def optOff_Click(f):
    switch(f, False, "switched off by hand")


def optOn_Click(f):
    switch(f, True, "switched on by hand")


# ---- InfluxDB -------------------------------------------------------------------------
def flx_Written(f, count):
    f.shpInflux.FillColor = "lime green"
    f.lblInflux.Caption = f"InfluxDB: {f.flx.Written} points"
    f.lblLogged.Caption = f"Logged: {f.flx.Written} points written, {f.flx.Pending} waiting"


def flx_Error(f, message):
    f.shpInflux.FillColor = "red"
    f.lblInflux.Caption = "InfluxDB: not writing"
    f.lblLogged.Caption = f"InfluxDB: {message}"[:90]


# ---- History: read it back -----------------------------------------------------------
def flux(field, since):
    return (f'from(bucket: "{BUCKET}") |> range(start: -{since}) '
            f'|> filter(fn: (r) => r._measurement == "OffGrid" and r._field == "{field}")')


def one(f, query):
    rows = f.flx.Query(query)
    return rows[0]["_value"] if rows else None


def show_history(f):
    try:
        solar = one(f, flux("pv_w", "24h") + " |> integral(unit: 1h)")      # watt-hours
        loads = one(f, flux("ac_w", "24h") + " |> integral(unit: 1h)")
        low = one(f, flux("soc", "24h") + " |> min()")
        on = one(f, flux("relay1", "7d") + " |> filter(fn: (r) => r._value == 1.0) |> count()")
    except Exception as e:
        f.lblAsOf.Caption = f"Query failed: {e}"[:70]
        return
    f.lblSolar.Caption = f"Solar, last 24 hours: {solar / 1000:.1f} kWh" if solar is not None else "Solar, last 24 hours: no data"
    f.lblLoad.Caption = f"Loads, last 24 hours: {loads / 1000:.1f} kWh" if loads is not None else "Loads, last 24 hours: no data"
    f.lblLow.Caption = f"Lowest charge, last 24 hours: {low:.0f} %" if low is not None else "Lowest charge, last 24 hours: no data"
    hours = (on or 0) * LOG_EVERY / 3600                 # each point stands for LOG_EVERY seconds
    f.lblGenHours.Caption = f"Generator, last 7 days: {hours:.1f} hours"
    f.lblAsOf.Caption = "As of " + time.strftime("%H:%M:%S")


def cmdRefresh_Click(f):
    show_history(f)


def tabMain_Click(f, previous_tab):
    if f.tabMain.Tab == 1:
        show_history(f)
