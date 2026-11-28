"""Chapter 6, MQTT over TLS: certificates from make-certs.sh, Mosquitto with the book's tls.conf
(TLS only, logins required), fake_esp32_cistern.ino built for the PC with MQTT_TLS and the CA
pasted into secrets.h, and the ch 6 panel switched to TLS. Then the ways it must fail: a board
with another CA, a certificate for another name, and plain MQTT on the TLS port."""
import json, os, shutil, signal, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch06")
T = tempfile.mkdtemp(prefix="ch06tls_")
PORT = 18883
ok = True
procs = []


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])


def certs(sub, *names):
    out = os.path.join(T, sub)
    subprocess.run([os.path.join(D, "mosquitto", "make-certs.sh"), *names], check=True,
                   env={**os.environ, "CERT_DIR": out}, stdout=subprocess.DEVNULL)
    return out


def broker(certdir):
    conf = os.path.join(T, "mosquitto.conf")
    tls = open(os.path.join(D, "mosquitto", "tls.conf")).read()
    tls = tls.replace("listener 8883", f"listener {PORT}").replace("/etc/mosquitto/certs", certdir)
    with open(conf, "w") as c:
        c.write(tls + f"\nallow_anonymous false\npassword_file {T}/passwd\nuser {os.environ.get('USER', 'root')}\n")
    p = subprocess.Popen(["mosquitto", "-c", conf], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(p)
    time.sleep(0.8)
    return p


def build(name, host, ca_pem):
    sec = os.path.join(T, "sec_" + name)
    os.makedirs(sec)
    with open(os.path.join(sec, "secrets.h"), "w") as s:
        s.write(f'#pragma once\nconst char* WIFI_SSID = "x";\nconst char* WIFI_PASS = "x";\n'
                f'const char* MQTT_HOST = "{host}";\nconst char* MQTT_USER = "cistern";\n'
                f'const char* MQTT_PASS = "tank-pw";\nconst int MQTT_PORT = {PORT};\n'
                f'#define MQTT_TLS\nconst char* MQTT_CA = R"({ca_pem})";\n')
    exe = os.path.join(T, "node_" + name)
    r = subprocess.run(["sh", os.path.join(HERE, "host", "build_sketch.sh"),
                        os.path.join(D, "fake_esp32_cistern", "fake_esp32_cistern.ino"), exe,
                        os.path.join(HERE, "host", "libs")],
                       env={**os.environ, "SKETCH_SECRETS": sec, "SKETCH_LIBS": "-l:libmosquitto.so.1"},
                       capture_output=True, text=True)
    return exe if r.returncode == 0 else (print(r.stderr[-1500:]) or None)


def run(exe):
    p = subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    procs.append(p)
    return p


def listen(ca, seconds, port=PORT, tls=True):
    """What a subscriber (the panel's login) sees on home/cistern/# for a few seconds."""
    import paho.mqtt.client as mqtt
    got = []
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.username_pw_set("panelworks", "panel-pw")
    if tls:
        c.tls_set(ca_certs=ca)
    c.on_message = lambda cl, u, m: got.append((m.topic, m.payload.decode(errors="replace"))) if not m.retain else None
    try:
        c.connect("127.0.0.1", port, 10)
    except Exception as e:
        return None, str(e)
    c.subscribe("home/cistern/#")
    c.loop_start()
    time.sleep(seconds)
    c.loop_stop()
    c.disconnect()
    return got, ""


try:
    subprocess.run(["mosquitto_passwd", "-c", "-b", f"{T}/passwd", "cistern", "tank-pw"], check=True)
    subprocess.run(["mosquitto_passwd", "-b", f"{T}/passwd", "panelworks", "panel-pw"], check=True)
    good = certs("good", "localhost", "127.0.0.1")
    other = certs("other", "localhost", "127.0.0.1")          # a second CA: same names, not ours
    wrong = certs("wrongname", "somewhere-else.example")      # a certificate for another name
    ca = open(f"{good}/ca.crt").read()
    srv = broker(good)

    # 1. The board with our CA, by address: it connects, and the readings arrive encrypted.
    exe = build("good", "127.0.0.1", ca)
    check("the sketch builds with MQTT_TLS and a pasted CA", exe)
    node = run(exe)
    got, err = listen(f"{good}/ca.crt", 6)
    tele = [p for t, p in (got or []) if t == "home/cistern/telemetry"]
    check("board with our CA connects over TLS: fresh readings arrive",
          tele and json.loads(tele[-1])["level"] > 0,
          (err, got[:3] if got else got))

    # 2. Plain MQTT on the TLS port: refused (nothing in clear text).
    got2, err2 = listen(None, 2, tls=False)
    check("plain MQTT to port 8883 gets nothing", not got2, (err2, got2[:2] if got2 else got2))

    # 3. The panel over TLS: the ch 6 form with "tls": true and caFile, on both MQTT links.
    form = json.load(open(os.path.join(D, "cistern_mqtt.json")))
    form["mqtt"].update(tls=True, caFile=f"{good}/ca.crt")
    form["objects"]["mqtt1"].update(TLS=True, CAFile=f"{good}/ca.crt")
    fpath = os.path.join(T, "cistern_mqtt.json")      # beside a copy of its code file
    json.dump(form, open(fpath, "w"))
    shutil.copy(os.path.join(D, "cistern_mqtt.py"), os.path.join(T, "cistern_mqtt.py"))
    os.environ.update(PW_MQTT_HOST="localhost", PW_MQTT_PORT=str(PORT),
                      PW_MQTT_USER="panelworks", PW_MQTT_PASS="panel-pw")
    from panelworks.runtime import load_form
    f = load_form(fpath)
    r = {}
    f.root.after(4000, lambda: r.update(a=(f.lblLevel.Caption, f.lblNode.Caption)))
    f.root.after(4100, f.cmdPumpOn.Click)
    f.root.after(6500, lambda: r.update(b=f.lblPump.Caption))
    f.root.after(6600, f.root.quit)
    f.root.mainloop()
    f.root.destroy()                           # stop its links before the broker changes
    check("the panel reads the tank over TLS (host name 'localhost' checked)",
          r["a"][0].endswith(" %") and r["a"][0] != "-- %" and r["a"][1] == "Node online", r["a"])
    check("and its Start reaches the node over TLS", r["b"] == "Pump running", r["b"])
    os.killpg(node.pid, signal.SIGKILL)

    # 4. A board with someone else's CA: the broker's certificate isn't trusted, no connection.
    os.system(f"mosquitto_pub -h 127.0.0.1 -p {PORT} --cafile {good}/ca.crt -u panelworks -P panel-pw "
              f"-t home/cistern/status -r -n")       # clear the retained 'online' first
    exe2 = build("othercat", "127.0.0.1", open(f"{other}/ca.crt").read())
    node2 = run(exe2)
    got4, _ = listen(f"{good}/ca.crt", 7)
    check("board with another CA never connects", not [1 for t, p in (got4 or []) if t == "home/cistern/telemetry"],
          got4[:2] if got4 else got4)
    os.killpg(node2.pid, signal.SIGKILL)

    # 5. Our CA, but the broker's certificate is for another name: refused.
    srv.terminate(); srv.wait()
    broker(wrong)
    exe3 = build("wrongname", "127.0.0.1", open(f"{wrong}/ca.crt").read())
    node3 = run(exe3)
    time.sleep(7)                              # let it try a connect or two
    import paho.mqtt.client as mqtt
    seen = []
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.username_pw_set("panelworks", "panel-pw")
    c.tls_set(ca_certs=f"{wrong}/ca.crt")
    c.tls_insecure_set(True)                   # the test's own listener skips the name check
    c.on_message = lambda cl, u, m: seen.append(m.topic) if not m.retain else None
    c.connect("127.0.0.1", PORT, 10)
    c.subscribe("home/cistern/#")
    c.loop_start(); time.sleep(4); c.loop_stop(); c.disconnect()
    check("certificate for another name: the board refuses the broker", "home/cistern/telemetry" not in seen, seen[:3])
    os.killpg(node3.pid, signal.SIGKILL)

    check("make-certs.sh leaves its keys private (mode 600)",
          oct(os.stat(f"{good}/ca.key").st_mode & 0o777) == "0o600"
          and oct(os.stat(f"{good}/server.key").st_mode & 0o777) == "0o600")
finally:
    for p in procs:
        try:
            os.killpg(p.pid, signal.SIGKILL) if p.poll() is None and os.getpgid(p.pid) == p.pid else p.kill()
        except Exception:
            pass
    shutil.rmtree(T, ignore_errors=True)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
