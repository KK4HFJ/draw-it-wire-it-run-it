# Frames: each Frame's OptionButtons are a set of their own, so the pump and the fan
# each keep one choice. The starting choices are set in Form_Load.


def Form_Load(f):
    f.optPumpAuto.Value = True
    f.optFanAuto.Value = True


def show(f):
    pump = "Auto" if f.optPumpAuto.Value else "Off"
    fan = "Auto" if f.optFanAuto.Value else "Off"
    f.lblBoth.Caption = f"Pump {pump}, fan {fan}"


def optPumpAuto_Click(f): show(f)
def optPumpOff_Click(f): show(f)
def optFanAuto_Click(f): show(f)
def optFanOff_Click(f): show(f)
