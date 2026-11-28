# The Modbus control, reading PanelWorks' pretend power meter:
#     python -m panelworks --simulator power_meter        (Modbus TCP on port 5020)


def mb1_DataArrival(f, values):
    f.lblVolts.Caption = f"{values['volts']:.1f} V"
    f.lblAmps.Caption = f"{values['amps']:.2f} A"
    f.lblRelay.Caption = "Relay on" if values["relay"] else "Relay off"
    f.cmdRelay.Caption = "Relay off" if values["relay"] else "Relay on"


def cmdRelay_Click(f):
    f.mb1.Write("co 0", not f.mb1.Get("relay"))
    f.mb1.PollNow()


def mb1_Connected(f):
    f.lblLink.Caption = "Reading " + f.mb1.Target


def mb1_Error(f, message):
    f.lblLink.Caption = message[:60]
