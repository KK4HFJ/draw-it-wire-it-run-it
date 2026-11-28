# BatteryCalc: how long will the battery run this load?
# PanelWorks book, chapter 4: text, numbers, validation, formatting.

# How much of the rated capacity you should plan to use.
USABLE = {"LiFePO4": 0.90, "Lead-acid (flooded)": 0.50, "AGM": 0.50}
INVERTER_EFF = 0.90          # a typical inverter loses about 10 %


def number(f, box):
    """The number in a TextBox, or None (and a pink box) if it isn't one."""
    try:
        value = float(box.Text)
    except ValueError:
        box.BackColor = "misty rose"
        return None
    if value <= 0:
        box.BackColor = "misty rose"
        return None
    box.BackColor = "white"
    return value


def hours_minutes(h):
    whole = int(h)
    return f"{whole} h {round((h - whole) * 60):02d} min"


def calc(f):
    volts = number(f, f.txtVolts)
    ah = number(f, f.txtAh)
    watts = number(f, f.txtLoad)
    if None in (volts, ah, watts):
        f.lblMsg.Caption = "Enter a positive number in the pink box."
        f.lblRuntime.Caption = ""
        return
    f.lblMsg.Caption = ""
    stored = volts * ah                               # watt-hours on the label
    usable = stored * USABLE.get(f.cboChem.Text, 0.5)
    runtime = usable * INVERTER_EFF / watts           # hours
    f.lblStored.Caption = f"Stored {stored:,.0f} Wh, usable {usable:,.0f} Wh"
    f.lblRuntime.Caption = f"Runs about {hours_minutes(runtime)}"


def Form_Load(f):
    calc(f)


# Every box recalculates as you type: one helper, four one-line events.
def txtVolts_Change(f): calc(f)
def txtAh_Change(f):    calc(f)
def txtLoad_Change(f):  calc(f)
def cboChem_Click(f):   calc(f)
