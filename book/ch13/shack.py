# Event procedures for Shack (PanelWorks book, chapter 13): a ham shack panel with a
# page each for the HF radio (Yaesu CAT), the GPS (NMEA) and the packet TNC (KISS).
#
# Where each device is, set before starting the panel (the defaults are the pretend ones;
# each serial control's Port reads its variable, e.g. ${RIG_PORT:-socket://127.0.0.1:7013}):
#     RIG_PORT  socket://127.0.0.1:7013   or COM5, /dev/ttyUSB0 ... (the radio's CAT port)
#     GPS_PORT  socket://127.0.0.1:7014   or the GPS module's port
#     TNC_PORT  socket://127.0.0.1:7015   or socket://127.0.0.1:8001 for Dire Wolf
#     HAM_CALL  your callsign, for the beacon and the title (the beacon refuses without it)

import os
import time
from datetime import datetime, timezone

MODES = {"1": "LSB", "2": "USB", "3": "CW", "4": "FM", "5": "AM", "6": "RTTY-L", "7": "CW-L",
         "8": "DATA-L", "9": "RTTY-U", "A": "DATA-FM", "B": "FM-N", "C": "DATA-U", "D": "AM-N", "E": "C4FM"}
POLL = "FA;MD0;SM0;TX;"              # what the panel asks the radio, twice a second
FEND, FESC, TFEND, TFESC = 0xC0, 0xDB, 0xDC, 0xDD

st = {"last_answer": 0.0, "confused_until": 0.0, "fix": False}


def Form_Load(f):
    call = os.environ.get("HAM_CALL", "").strip().upper()
    f.lblCall.Caption = call or "Shack"
    f.datHeard.AddColumns("station", "via", "info")


def tmrClock_Timer(f):
    f.lblUTC.Caption = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
    if time.time() - st["last_answer"] > 3:
        f.lblRig.Caption = "Silent"              # the RigSilent alarm
        f.lblRig.ForeColor = "red"


# ---- the radio: Yaesu CAT, where every message ends with ";" ----------------------------
def tmrCAT_Timer(f):
    if f.rig.PortOpen:
        f.rig.Write(POLL)


def rig_DataArrival(f, answer):
    """Terminator is ";": one call per answer, however the bytes arrived."""
    cat_answer(f, answer.strip())


def cat_answer(f, a):
    st["last_answer"] = time.time()
    if time.time() > st["confused_until"]:          # keep "Confused" on show for a few seconds
        f.lblRig.Caption = "Answering"
        f.lblRig.ForeColor = "dark green"
    if a.startswith("FA") and len(a) == 11 and a[2:].isdigit():
        mhz = int(a[2:]) / 1e6
        f.segFreq.Value = mhz                       # Decimals=5: 7.07400
        f.lblFreqTop.Caption = f"{mhz:.6f} MHz"
    elif a.startswith("MD0") and len(a) == 4:
        f.lblMode.Caption = MODES.get(a[3], "?")
    elif a.startswith("SM0") and len(a) == 6 and a[3:].isdigit():
        level = int(a[3:])
        f.pbS.Value = level
        f.lblS.Caption = s_units(level)
    elif a.startswith("TX") and len(a) == 3:
        on = a[2] != "0"
        f.lblTX.Caption = "TX" if on else "RX"
        f.shpTX.FillColor = "red" if on else "gray"
    elif a == "?":                                 # it didn't understand a command
        f.lblRig.Caption = "Confused"
        f.lblRig.ForeColor = "dark orange"
        st["confused_until"] = time.time() + 5


def s_units(level):
    """The FT-991A's 0-255 S meter to S units, roughly: S9 at about 130, then dB over."""
    if level < 130:
        return f"S{round(level / 130 * 9)}"
    return f"S9+{round((level - 130) / 125 * 60 / 10) * 10}"


def cmdBand_Click(f, index):
    hz = round(float(f.cmdBand(index).Tag) * 1e6)
    f.rig.Write(f"FA{hz:09d};MD0C;")            # the FT8 frequency, DATA-USB


def cmdMode_Click(f, index):
    f.rig.Write(f"MD0{f.cmdMode(index).Tag};")


def rig_Disconnected(f):
    f.lblRig.Caption = "Silent"


# ---- GPS: NMEA sentences, one per line ----------------------------------------------------
def gps_DataArrival(f, line):
    line = line.strip()
    f.lstNmea.AddItem(line)
    while f.lstNmea.ListCount > 12:
        f.lstNmea.RemoveItem(0)
    if not nmea_ok(line):
        return
    fields = line[1:line.index("*")].split(",")
    kind = fields[0][2:]                         # GPRMC, GNRMC ... -> RMC
    if kind == "RMC":
        rmc(f, fields)
    elif kind == "GGA":
        gga(f, fields)


def nmea_ok(line):
    """$...*hh: the two hex digits are the XOR of every character between $ and *."""
    if not line.startswith("$") or "*" not in line:
        return False
    body, _, given = line[1:].partition("*")
    calc = 0
    for ch in body:
        calc ^= ord(ch)
    return given[:2].upper() == f"{calc:02X}"


def degrees(value, hemi):
    """NMEA's ddmm.mmm (or dddmm.mmm) and N/S/E/W to signed decimal degrees."""
    if not value:
        return None
    dot = value.index(".")
    deg, minutes = int(value[:dot - 2]), float(value[dot - 2:])
    d = deg + minutes / 60
    return -d if hemi in ("S", "W") else d


def rmc(f, x):
    st["fix"] = x[2] == "A"
    f.shpFix.FillColor = "lime green" if st["fix"] else "red"
    f.lblFix.Caption = "Fix" if st["fix"] else "Lost"
    if len(x[1]) >= 6:
        f.lblGpsTime.Caption = f"{x[1][0:2]}:{x[1][2:4]}:{x[1][4:6]} UTC"
    if not st["fix"]:
        return
    lat, lon = degrees(x[3], x[4]), degrees(x[5], x[6])
    f.lblLat.Caption = f"{abs(lat):.5f}° {x[4]}"
    f.lblLon.Caption = f"{abs(lon):.5f}° {x[6]}"
    g = grid(lat, lon)
    f.lblGrid.Caption = g
    f.lblGridTop.Caption = "Grid " + g
    st["lat"], st["lon"] = lat, lon


def gga(f, x):
    if x[6] != "0":
        f.lblSats.Caption = str(int(x[7] or 0))
        f.lblAlt.Caption = f"{float(x[9]):.0f} m" if x[9] else "--"
    else:
        f.lblSats.Caption = "0"


def grid(lat, lon):
    """Latitude and longitude to a six-character Maidenhead locator, e.g. EM66od."""
    lon, lat = lon + 180, lat + 90
    return (chr(65 + int(lon // 20)) + chr(65 + int(lat // 10))
            + str(int(lon % 20 // 2)) + str(int(lat % 10))
            + chr(97 + int(lon % 2 * 12)) + chr(97 + int(lat % 1 * 24)))


# ---- the TNC: AX.25 frames inside KISS frames -------------------------------------------
def tnc_Connected(f):
    f.shpTNC.FillColor = "lime green"
    f.lblTNC.Caption = "Connected"


def tnc_Disconnected(f):
    f.shpTNC.FillColor = "red"
    f.lblTNC.Caption = "Lost"                    # the TncLost alarm


def tnc_DataArrival(f, frame):
    """KISS: Terminator is FEND (\\xC0) and Encoding is bytes, so each call is one whole
    frame, FENDs removed: a command byte, then the data with FEND and FESC escaped."""
    if len(frame) > 1 and frame[0] == 0x00:             # a data frame, from port 0
        ax25 = frame[1:].replace(bytes([FESC, TFEND]), bytes([FEND])).replace(bytes([FESC, TFESC]), bytes([FESC]))
        heard(f, ax25)


def call_of(a):
    """7 address bytes to 'DEMO-9': six characters shifted left one bit, then the SSID."""
    call = "".join(chr(c >> 1) for c in a[:6]).strip()
    ssid = (a[6] >> 1) & 0x0F
    return call + (f"-{ssid}" if ssid else "")


def heard(f, ax):
    calls, i = [], 0
    while i + 7 <= len(ax):
        a = ax[i:i + 7]
        calls.append(call_of(a) + ("*" if i >= 14 and a[6] & 0x80 else ""))   # * = digipeated
        i += 7
        if a[6] & 1:                                 # last address
            break
    if len(calls) < 2 or ax[i:i + 2] != b"\x03\xf0":  # not a UI frame we can read: noise
        return
    src, dest, path = calls[1], calls[0], calls[2:]
    info = ax[i + 2:].decode("ascii", "replace").strip()
    f.datHeard.Log({"station": src, "via": ",".join(path) or "direct", "info": f"{dest}: {info}"})
    f.lblHeard.Caption = f"Last heard: {src} at {datetime.now(timezone.utc):%H:%M} UTC"


# ---- the beacon: transmits, so only when the operator clicks ---------------------------
def address(call, last=False):
    name, _, ssid = call.partition("-")
    return bytes((ord(c) << 1) for c in name.upper().ljust(6)[:6]) + \
        bytes([0x60 | (int(ssid or 0) << 1) | (1 if last else 0)])


def cmdBeacon_Click(f):
    call = os.environ.get("HAM_CALL", "").strip().upper()
    if not call or call == "N0CALL":
        f.lblBeacon.Caption = "Set HAM_CALL to your callsign first: the beacon carries it."
        return
    if not st["fix"]:
        f.lblBeacon.Caption = "No GPS fix, so no position to send."
        return
    lat, lon = st["lat"], st["lon"]
    pos = (f"!{int(abs(lat)):02d}{abs(lat) % 1 * 60:05.2f}{'N' if lat >= 0 else 'S'}/"
           f"{int(abs(lon)):03d}{abs(lon) % 1 * 60:05.2f}{'E' if lon >= 0 else 'W'}-")
    ax = (address("APRS") + address(call) + address("WIDE1-1") + address("WIDE2-1", last=True)
          + b"\x03\xf0" + (pos + f.txtComment.Text[:40]).encode("ascii", "replace"))
    body = ax.replace(bytes([FESC]), bytes([FESC, TFESC])).replace(bytes([FEND]), bytes([FESC, TFEND]))
    f.tnc.Write(bytes([FEND, 0x00]) + body + bytes([FEND]))
    f.lblBeacon.Caption = f"Beacon sent at {datetime.now(timezone.utc):%H:%M:%S} UTC: {pos}"
