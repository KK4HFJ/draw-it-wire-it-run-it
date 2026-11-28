# The Data control: a SQLite database next to the form (CbData.db). LogFields say what
# a row holds; the Grid shows RecordSource with no code.


def cmdLog_Click(f):
    f.datLog.Log()                                   # one row, from LogFields


def datLog_Logged(f, row):
    f.lblCount.Caption = f"{f.datLog.RecordCount} rows; the last one: {row['level']:.0f}"
