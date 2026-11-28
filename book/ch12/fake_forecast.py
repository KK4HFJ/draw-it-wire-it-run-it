"""
fake_forecast.py - a pretend Open-Meteo for chapter 12, so the garden runs offline.

    python fake_forecast.py [port]                 (default 5024)

then, before starting the panel:

    set WEATHER_URL=http://127.0.0.1:5024/v1/forecast

It answers /v1/forecast with the same JSON shape as api.open-meteo.com for the
daily rain values the garden asks for (precipitation_sum and
precipitation_probability_max, today and tomorrow), in inches or mm as asked.

Type a word and Enter to change the forecast:

    dry       nothing coming                      (expected 0.00 in)
    showers   a chance of showers                 (expected about 0.24 in, just under 0.25)
    rain      a soaking tomorrow                  (expected about 0.71 in)
    down      the service fails (HTTP 503)
    up        it's back
"""
import json
import sys
import threading
import time
import urllib.parse
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5024
FORECASTS = {                                   # (inches, chance %) for today, tomorrow
    "dry":     [(0.00, 5), (0.02, 20)],
    "showers": [(0.15, 40), (0.30, 60)],
    "rain":    [(0.10, 30), (0.80, 85)],
}
now = {"name": "dry", "down": False, "requests": 0}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        now["requests"] += 1
        if now["down"]:
            return self.reply(503, {"error": True, "reason": "pretend outage"})
        if url.path != "/v1/forecast" or "latitude" not in q or "longitude" not in q:
            return self.reply(400, {"error": True, "reason": "latitude and longitude are required"})
        inch = q.get("precipitation_unit", ["mm"])[0] == "inch"
        days = FORECASTS[now["name"]]
        amount = [round(a if inch else a * 25.4, 2) for a, _ in days]
        self.reply(200, {
            "latitude": float(q["latitude"][0]), "longitude": float(q["longitude"][0]),
            "timezone": "America/Chicago", "daily_units": {
                "time": "iso8601", "precipitation_sum": "inch" if inch else "mm",
                "precipitation_probability_max": "%"},
            "daily": {"time": [str(date.today() + timedelta(days=i)) for i in range(2)],
                      "precipitation_sum": amount,
                      "precipitation_probability_max": [p for _, p in days]}})

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def commands():
    for line in sys.stdin:
        w = line.strip().lower()
        if w in FORECASTS:
            now["name"] = w
            print(f"Forecast now: {w}", flush=True)
        elif w == "down":
            now["down"] = True
            print("Answering 503", flush=True)
        elif w == "up":
            now["down"] = False
            print("Back up", flush=True)
        elif w:
            print("dry, showers, rain, down or up", flush=True)


server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
print(f"Pretend Open-Meteo on http://127.0.0.1:{PORT}/v1/forecast. "
      "Type dry, showers, rain, down or up.", flush=True)
commands()
while True:                       # no console (started by a test): keep running
    time.sleep(3600)
