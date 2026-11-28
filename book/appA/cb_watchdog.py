# The Watchdog: the kettle should report every 5 seconds. Here the button stands in for
# the device: its publish entry (no code) sends to cookbook/kettle/beat. On a real panel
# the device's own messages count.


def tmrShow_Timer(f):
    f.lblState.Caption = "Kettle: " + f.wd1.State("kettle")    # WAITING, OK, LATE or LOST


def wd1_DeviceLost(f, name, seconds, why):
    print(f"{name} lost after {seconds} s ({why})")   # DeviceLate and DeviceBack work the same way
