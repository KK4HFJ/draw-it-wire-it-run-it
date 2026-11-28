# The WebRequest control: the current weather from Open-Meteo (free, no key), every
# 10 minutes. Poll lines are paths into the JSON reply. With no internet, run
#     python -m panelworks --simulator weather
# and set WEATHER_URL=http://127.0.0.1:5023/v1/forecast first.
import time


def wx_DataArrival(f, values):
    f.lblTemp.Caption = f"{values['temp']:.0f} °F"
    f.lblWind.Caption = f"Wind {values['wind']:.0f} mph"
    f.lblWhen.Caption = "Fetched at " + time.strftime("%H:%M")


def wx_Error(f, message):
    f.lblWhen.Caption = message[:60]
