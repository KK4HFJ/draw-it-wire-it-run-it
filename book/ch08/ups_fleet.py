# A fleet of UPSes over SNMP. Every UPS answers the standard UPS-MIB, so most of the
# panel is the same for all of them. What a model keeps somewhere else goes in MODELS.
import time

COMMON = None                                   # the Poll list from the form file, read at Load

# One entry per model: the extra Poll lines that model needs. Key: its upsIdentModel.
MODELS = {
    "Model A": ["tempC = upsBatteryTemperature"],            # standard: degrees
    "Model B": ["tempC = 1.3.6.1.4.1.32473.2.1.3.0 /10"],    # its own: tenths
}

SOURCE = {1: "Other", 2: "No output", 3: "On mains", 4: "On bypass", 5: "ON BATTERY",
          6: "Boosting", 7: "Reducing"}
TRAPS = {"1.3.6.1.2.1.33.2.0.1": "on battery", "1.3.6.1.2.1.33.2.0.2": "self-test done",
         "1.3.6.1.2.1.33.2.0.3": "alarm raised", "1.3.6.1.2.1.33.2.0.4": "alarm cleared"}
ON_BATTERY_ALARM = "1.3.6.1.2.1.33.1.6.3.2"     # upsAlarmOnBattery
known = {}                                      # UPS index -> the model we set up for


def Form_Load(f):
    global COMMON
    COMMON = f.snmp(0).Poll


def snmp_DataArrival(f, index, values):
    model = values.get("model", "")
    if known.get(index) != model:               # first answer, or a UPS was swapped
        known[index] = model
        f.snmp(index).Poll = COMMON + MODELS.get(model, [])
    extras = "" if model in MODELS else "\n(no extras known)"
    f.lblName(index).Caption = values.get("name") or f"UPS {index + 1}"
    f.lblModel(index).Caption = f"{model}, {values.get('where', '')}{extras}"

    source = values.get("source")
    on_batt = source == 5
    text = SOURCE.get(source, "Unknown")
    if on_batt:
        s = values.get("onBatt", 0)
        text += f"\nfor {s // 60}:{s % 60:02d}"
    else:
        text += f"\n{values.get('inV', 0)} V in"
    f.lblSrc(index).Caption = text
    f.shpSrc(index).FillColor = "orange" if on_batt else ("lime green" if source == 3 else "gold")

    f.segRun(index).Value = values.get("runtime")
    load = values.get("load", 0)
    f.pbLoad(index).Value = min(100, load)
    f.lblLoad(index).Caption = f"Load {load} %"
    temp = values.get("tempC")
    temp_text = f"{temp:.0f} °C" if temp is not None else "temp. n/a"
    f.lblBatt(index).Caption = (f"{values.get('charge', 0)} % charged\n"
                                f"{values.get('battV', 0):.1f} V · {temp_text}")


def snmp_Disconnected(f, index):
    f.shpSrc(index).FillColor = "red"
    f.lblSrc(index).Caption = "No answer"
    f.segRun(index).Value = "---"


def snmp_Trap(f, index, source, values):
    what = TRAPS.get(values.get("snmpTrapOID"), values.get("snmpTrapOID"))
    if what == "alarm cleared" and ON_BATTERY_ALARM in values.values():
        what = "back on mains"
    f.lstTraps.AddItem(f"{time.strftime('%H:%M:%S')}  {source}: {what}", 0)
    for i in range(f.snmp.Count):               # don't wait for the next poll
        if f.snmp(i).Target.split(":")[0] == source:
            f.snmp(i).PollNow()
