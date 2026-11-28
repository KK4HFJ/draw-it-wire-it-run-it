# The Serial control. loop:// is a pretend port that sends back whatever you write, so
# this works with nothing plugged in. Set COOKBOOK_PORT to COM5 (or auto) for a board
# running chapter 5's relay_board sketch, which answers STATUS.
import os


def Form_Load(f):
    f.lblPort.Caption = "Port: " + os.environ.get("COOKBOOK_PORT", "loop://")


def cmdSend_Click(f):
    f.ser1.SendLine(f.txtSend.Text)          # adds the Terminator (a newline)


def ser1_DataArrival(f, line):
    f.lstIn.AddItem("< " + line.strip(), 0)


def ser1_Error(f, message):
    f.lblPort.Caption = message
