# A Grid you fill yourself: Columns, AddRow, and Cell to read one value back.


def Form_Load(f):
    f.grdTickets.AddRow("A101", "Red Mack", 16940)
    f.grdTickets.AddRow("A102", "Blue Pete", 22310)
    f.grdTickets.AddRow("A103", "Red Mack", 17020)


def grdTickets_Click(f):
    r = f.grdTickets.Row
    if r >= 0:
        f.lblPicked.Caption = f"{f.grdTickets.Cell(r, 'Truck')} delivered {int(f.grdTickets.Cell(r, 'Net lb')):,} lb"
