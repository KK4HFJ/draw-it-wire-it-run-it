# The InfluxDB control: every 5 s, the slider's value goes to InfluxDB 2 for Grafana.
# The settings come from the variables the test server's setx file sets (chapter 15).


def influx_Connected(f):
    f.shpLink.FillColor = "lime green"
    f.lblLink.Caption = "InfluxDB is taking points"


def influx_Disconnected(f):
    f.shpLink.FillColor = "red"
    f.lblLink.Caption = f"Server away: {f.influx.Pending} points waiting"


def influx_Written(f, count):
    f.lblWritten.Caption = f"{f.influx.Written} points written"
