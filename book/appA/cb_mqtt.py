# The MQTT control: subscribe to cookbook/#, publish a note there, and see it come back.
import os, time


def mq_Connected(f):
    f.shpLink.FillColor = "lime green"
    # Broker reads back as written, ${...} and all, so show the address it really used
    f.lblLink.Caption = "Connected to " + os.environ.get("PW_MQTT_HOST", "localhost")


def mq_Disconnected(f):
    f.shpLink.FillColor = "red"
    f.lblLink.Caption = "Lost the broker; retrying"


def cmdSend_Click(f):
    f.mq.Publish("cookbook/note", f.txtNote.Text)


def mq_MessageArrived(f, topic, payload, retained):
    f.lstIn.AddItem(time.strftime("%H:%M:%S  ") + f"{topic}  {payload}", 0)
