# The SNMP control, reading the standard UPS-MIB from chapter 8's pretend UPS:
#     python book\ch08\fake_ups.py             (UPS 1 answers on UDP port 1611)

SOURCE = {3: "On mains", 5: "On battery"}          # upsOutputSource, RFC 1628


def ups_DataArrival(f, values):
    f.lblModel.Caption = str(values["model"])
    f.lblCharge.Caption = f"{values['charge']} %"
    f.lblRuntime.Caption = f"{values['runtime']} min left"
    f.lblSource.Caption = SOURCE.get(values["source"], f"Output source {values['source']}")


def ups_Disconnected(f):
    f.lblLink.Caption = "No answer from " + f.ups.Target
