# A ComboBox: a list to pick from, with Click when an item is picked.

FT8 = {"80 m": 3.573, "40 m": 7.074, "20 m": 14.074, "10 m": 28.074}


def Form_Load(f):
    for band in FT8:
        f.cboBand.AddItem(band)


def cboBand_Click(f):
    f.lblFreq.Caption = f"FT8 on {FT8[f.cboBand.Text]:.3f} MHz"
