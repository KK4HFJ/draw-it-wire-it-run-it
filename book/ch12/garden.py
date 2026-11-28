# Event procedures for Garden (PanelWorks book, chapter 12): four irrigation zones on
# an ESP32 over MQTT, watered each morning only if the soil is dry, the forecast
# isn't promising rain, and the cistern has water to spare.
#
# The soil readings, valve lamps and node lamp need no code: see their subscribe
# entries. This file makes the decision, runs the zones one at a time, and logs why.
#
# Forecast:  Open-Meteo, free, no key. Set WEATHER_LAT and WEATHER_LON.
#            No internet? python fake_forecast.py, then set
#            WEATHER_URL=http://127.0.0.1:5024/v1/forecast
# Testing:   GARDEN_MINUTE=1 makes a "minute" one second, here and in the fakes.

import json
import os
import time

ZONES = (1, 2, 3, 4)
MINUTE = float(os.environ.get("GARDEN_MINUTE", "60"))   # seconds in a minute (testing)
FORECAST_GOOD_FOR = 6 * 3600                            # a forecast older than this is ignored
CISTERN_GOOD_FOR = 10 * 60                              # ... and a cistern reading older than this

st = {"soil": {}, "faults": set(), "wx": None, "wx_at": 0.0, "cistern": None, "cistern_at": 0.0,
      "queue": [], "running": None, "run_until": 0.0, "last_day": None,
      "probe_at": None, "probe_every": 300}


def number(box, default):
    try:
        return float(box.Text)
    except ValueError:
        return default


def note(f, zone, minutes, text):
    """One row in the watering log: zone 0 means the whole garden."""
    minutes = int(minutes) if float(minutes).is_integer() else minutes     # 20, not 20.0
    f.datWater.Log({"zone": zone, "minutes": minutes, "note": text})
    f.lblDecision.Caption = text if zone == 0 else f"Zone {zone}: {text}"
    week(f)


def week(f):
    rows = f.datWater.Query(
        "SELECT COALESCE(SUM(minutes), 0) AS m, "
        "COUNT(DISTINCT CASE WHEN note LIKE 'Skipped%rain expected%' THEN date(time) END) AS rainy "
        "FROM watering WHERE time >= datetime('now', 'localtime', '-7 days')")
    m, rainy = rows[0]["m"], rows[0]["rainy"]
    f.lblWeek.Caption = (f"Last 7 days: {m:g} minutes of watering; "
                         f"skipped for rain on {rainy} {'day' if rainy == 1 else 'days'}")


def Form_Load(f):
    f.datWater.AddColumns("zone", "minutes", "note")    # so the Grid works on day one
    week(f)


# ---- the forecast ----------------------------------------------------------------------
def expected(v):
    """Rain we can count on: each day's amount times its chance."""
    return ((v["rain_today"] or 0) * (v["chance_today"] or 0) / 100
            + (v["rain_tomorrow"] or 0) * (v["chance_tomorrow"] or 0) / 100)


def wx_DataArrival(f, values):
    st["wx"], st["wx_at"] = values, time.time()
    f.lblToday.Caption = f"Today     {values['rain_today'] or 0:.2f} in, {values['chance_today'] or 0} % chance"
    f.lblTomorrow.Caption = (f"Tomorrow  {values['rain_tomorrow'] or 0:.2f} in, "
                             f"{values['chance_tomorrow'] or 0} % chance")
    f.lblExpected.Caption = f"Rain expected: {expected(values):.2f} in"
    f.lblWx.Caption = "Forecast at " + time.strftime("%H:%M")


def wx_Connected(f):
    f.shpWx.FillColor = "lime green"


def wx_Disconnected(f):
    f.shpWx.FillColor = "red"


def wx_Error(f, message):
    f.shpWx.FillColor = "red"
    f.lblWx.Caption = message[-40:]


# ---- messages from the garden (and the cistern) ---------------------------------------
def mq_MessageArrived(f, topic, payload, retained):
    if topic == "home/garden/telemetry":
        try:
            data = json.loads(payload)
        except ValueError:
            return
        for z in ZONES:
            if f"soil{z}" in data:
                st["soil"][z] = float(data[f"soil{z}"])
        bad = {int(z) for z in str(data.get("faults", "")).split(",") if z.strip()}
        for z in bad:                                    # the node says this sensor has failed
            st["soil"].pop(z, None)
            f.lblSoil(z).Caption = "fault"
            f.pbSoil(z).Value = 0                        # don't leave an old reading on the bar
        sensors(f, {z for z in st["faults"] if z == 5} | bad)
    elif topic == "home/garden/probe5":
        probe(f, payload, retained)
    elif topic == "home/cistern/telemetry":
        try:
            st["cistern"], st["cistern_at"] = float(json.loads(payload)["level"]), time.time()
        except (ValueError, KeyError, TypeError):
            return
        f.lblCistern.Caption = f"Cistern {st['cistern']:.0f} %"
        f.lblCistern.ForeColor = "black"
    elif topic.startswith("home/garden/valve/") and topic.endswith("/state"):
        z = int(topic.split("/")[3])
        if payload == "ON":
            st["running"] = z
        elif payload == "OFF" and st["running"] == z:
            st["running"] = None
            f.lblValveCheck.Caption = "Valves OK"
            if not retained:
                next_zone(f)
    elif topic == "home/garden/event" and not retained:
        f.lblDecision.Caption = "Node: " + payload


# ---- the far-bed probe: battery-powered, asleep most of the time --------------------
def sensors(f, faults):
    st["faults"] = faults
    f.lblSensorCheck.Caption = "FAULT" if faults else "Sensors OK"      # the SensorFault alarm


def probe(f, payload, retained):
    try:
        data = json.loads(payload)
    except ValueError:
        return
    if retained:
        return                       # an old reading of unknown age: wait for a fresh one
    st["probe_at"], st["probe_every"] = time.time(), float(data.get("every", 300))
    if "fault" in data:
        f.lblSoil(5).Caption = "fault"
        sensors(f, st["faults"] | {5})
    else:
        sensors(f, st["faults"] - {5})
    probe_age(f)


def probe_age(f):
    """How long since the probe last woke, and is it late? Its own wake interval says."""
    if st["probe_at"] is None:
        return
    age = time.time() - st["probe_at"]
    f.lblProbeAge.Caption = f"{age:.0f} s ago" if age < 120 else f"{age / 60:.0f} min ago"
    late = age > 3 * st["probe_every"]                          # three missed wakes
    f.shpProbe.FillColor = "red" if late else "lime green"
    f.lblProbeCheck.Caption = "LATE" if late else "OK"          # the ProbeLate alarm


# ---- the decision ----------------------------------------------------------------------
def decide(f, why):
    if st["running"] or st["queue"]:
        f.lblDecision.Caption = "Already watering"
        return
    if f.lblNode.Caption != "Node online":
        note(f, 0, 0, f"Skipped ({why}): the garden node is offline")
        return

    wx_ok = st["wx"] is not None and time.time() - st["wx_at"] < FORECAST_GOOD_FOR
    if wx_ok:
        rain, limit = expected(st["wx"]), number(f.txtSkipRain, 0.25)
        if rain >= limit:
            note(f, 0, 0, f"Skipped ({why}): {rain:.2f} in rain expected, limit {limit:g}")
            return

    if f.chkCistern.Value:
        fresh = st["cistern"] is not None and time.time() - st["cistern_at"] < CISTERN_GOOD_FOR
        low = number(f.txtCisternMin, 25)
        if not fresh:
            note(f, 0, 0, f"Skipped ({why}): no word from the cistern")
            return
        if st["cistern"] < low:
            note(f, 0, 0, f"Skipped ({why}): cistern at {st['cistern']:.0f} %, below {low:g} %")
            return

    for z in ZONES:
        soil, dry = st["soil"].get(z), number(f.txtDry(z), 35)
        if z in st["faults"]:
            note(f, z, 0, "soil sensor fault, skipped")
        elif soil is None:
            note(f, z, 0, "no soil reading, skipped")
        elif soil >= dry:
            note(f, z, 0, f"soil {soil:.0f} %, wet enough (waters below {dry:g} %)")
        else:
            st["queue"].append((z, number(f.txtMin(z), 20), f"soil {soil:.0f} %, below {dry:g} %"))
    if not wx_ok:
        f.lblDecision.Caption = "No forecast: deciding on the soil alone"
    next_zone(f)


def next_zone(f):
    if st["queue"]:
        z, minutes, why = st["queue"].pop(0)
        start(f, z, minutes, why)


def start(f, z, minutes, why):
    f.mq.Publish(f"home/garden/valve/{z}/cmd", f"ON {minutes:g}")
    st["running"], st["run_until"] = z, time.time() + (minutes + 2) * MINUTE
    note(f, z, minutes, why)


# ---- the clock: the morning check, and a watch on the valves --------------------------
def cistern_age(f):
    """Grey the cistern's level once it's too old to trust, so the panel doesn't contradict the log."""
    if st["cistern"] is not None and time.time() - st["cistern_at"] >= CISTERN_GOOD_FOR:
        f.lblCistern.Caption = f"Cistern: no word for {(time.time() - st['cistern_at']) / 60:.0f} min"
        f.lblCistern.ForeColor = "gray50"


def tmrClock_Timer(f):
    probe_age(f)
    cistern_age(f)
    today = time.strftime("%Y-%m-%d")
    if time.strftime("%H:%M") == f.txtStart.Text.strip() and st["last_day"] != today:
        st["last_day"] = today
        decide(f, "morning check")
    if st["running"] and time.time() > st["run_until"]:
        f.lblValveCheck.Caption = "STUCK"                    # the ValveStuck alarm
        f.mq.Publish(f"home/garden/valve/{st['running']}/cmd", "OFF")
        st["run_until"] = time.time() + 60                   # ask again in a minute


# ---- buttons ---------------------------------------------------------------------------
def cmdCheck_Click(f):
    decide(f, "by hand")


def cmdRun_Click(f, index):
    st["queue"] = []                                     # a hand run replaces any plan
    start(f, index, number(f.txtMin(index), 20), "run by hand")


def cmdStop_Click(f):
    st["queue"] = []
    for z in ZONES:
        f.mq.Publish(f"home/garden/valve/{z}/cmd", "OFF")
    note(f, 0, 0, "Stopped by hand")
