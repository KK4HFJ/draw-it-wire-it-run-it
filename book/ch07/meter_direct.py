# One RS-485 temperature meter, read straight from a USB RS-485 adapter.
# The reading itself needs no code: the Fill line puts it on the display.

def mb1_Connected(f):
    f.lblStatus.Caption = f"Reading unit {f.mb1.UnitID} on {f.mb1.Target}"


def mb1_Error(f, message):
    f.segTemp.Value = "Err"                     # a dead meter shows Err, not its last reading
    f.lblStatus.Caption = message
