# The NUT control, against PanelWorks' pretend upsd (type cut and back in its window):
#     python -m panelworks --simulator nut           (port 13493; a real upsd is 3493)


def nut1_StatusChange(f, old, new):
    f.shpMains.FillColor = "orange" if f.nut1.OnBattery else "lime green"
    f.lblStatus.Caption = "On battery" if f.nut1.OnBattery else "On mains"


def nut1_DataArrival(f, values):
    f.lblCharge.Caption = f"Charge {values['charge']:.0f} %"
    f.lblRuntime.Caption = f"About {values['runtime']:.0f} min on battery"
