# The pump house: readings arrive over MQTT with no code (the Connections tab);
# the Alarms control watches them; this file keeps the summary lamp and the log.

COLOURS = {0: "lime green", 1: "red", 2: "orange", 3: "gold"}


def Form_Load(f):
    # so the log's query works before the first alarm has made the table
    f.datAlarms.AddColumns("alarm", "event", "priority", "message", "value")


def alm1_Change(f):
    worst = f.alm1.HighestPriority     # 0 none, 1 critical, 2 high, 3 low
    f.shpAlarm.FillColor = COLOURS[worst]
    f.lblSummary.Caption = f.alm1.Summary
    # The title stays plain. Telegram uses the designed caption, so this would be safe:
    # f.Caption = "Pump house - " + f.alm1.Summary


def alm1_WebhookError(f, message):
    f.lblN8n.Caption = "n8n: " + message[:70]


def cmdAckAll_Click(f):
    f.alm1.Ack()


def cmdExport_Click(f):
    path = f.datAlarms.ExportCSV()
    f.MsgBox(f"Alarm log saved to\n{path}")
