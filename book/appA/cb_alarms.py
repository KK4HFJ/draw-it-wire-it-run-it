# Alarms and an AlarmPanel: two rules on the slider. Warm waits 3 s (delay) and clears
# only below 8 (deadband 2). The AlarmPanel lists them; click a row to acknowledge it.


def alm1_Change(f):
    f.lblSummary.Caption = f.alm1.Summary


def cmdAck_Click(f):
    f.alm1.Ack()
