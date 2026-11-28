# Transformer temperatures, through the chapter 7 ESP32 gateway (or fake_gateway.py).
import time

FAN_ON, FAN_OFF = "lime green", "gray"
state = {"beat": None, "beat_at": time.monotonic(), "start_shown": False, "updating": False}


def mb1_DataArrival(f, values):
    for i in range(4):
        n = i + 1
        if values.get(f"s{n}") == 1:
            f.segTemp(i).Value = "Err"             # never show a stale reading as live
        elif f"t{n}" in values:
            f.segTemp(i).Value = values[f"t{n}"]
            # chart line i: a dead meter's line just stops
            f.chtTemps.AddPoint(values[f"t{n}"], i)
        on = values.get(f"fan{n}")
        f.shpFan(i).FillColor = FAN_ON if on else FAN_OFF
        f.lblFan(i).Caption = "Fans running" if on else "Fans off"

    # The heartbeat counts up once per scan. If it stops, the gateway is answering
    # the network but no longer reading its meters.
    now = time.monotonic()
    if values.get("beat") != state["beat"]:
        state["beat"], state["beat_at"] = values.get("beat"), now
    f.lblAge.Caption = f"{now - state['beat_at']:.0f} s ago"

    if not state["start_shown"] and "fanStart" in values:   # once: don't fight the typing
        f.txtFanStart.Text = f"{values['fanStart']:.1f}"
        state["start_shown"] = True

    state["updating"] = True                    # so the Click below knows it was us
    f.chkOverride.Value = 1 if values.get("override") else 0
    state["updating"] = False


def cmdSet_Click(f):
    try:
        c = float(f.txtFanStart.Text)
    except ValueError:
        f.MsgBox("Type a temperature, like 65 or 65.5")
        return
    if not 30 <= c <= 100:
        f.MsgBox("The gateway takes 30 to 100 °C")
        return
    try:
        f.mb1.Write("hr 20 i16 *0.1", c)        # sends c x 10: 65.5 goes as 655
    except Exception as e:
        f.MsgBox(f"The gateway didn't take it: {e}")


def chkOverride_Click(f):
    if state["updating"]:
        return                                  # the gateway's value, not a click
    try:
        f.mb1.Write("co 10", f.chkOverride.Value == 1)
    except Exception as e:
        f.MsgBox(f"The gateway didn't take it: {e}")


def mb1_Connected(f):
    f.shpGw.FillColor = FAN_ON
    f.lblGw.Caption = f"Gateway at {f.mb1.Target}"


def mb1_Disconnected(f):
    f.shpGw.FillColor = "red"
    f.lblGw.Caption = "Gateway not answering"


def mb1_Error(f, message):
    f.lblGw.Caption = message[:60]
