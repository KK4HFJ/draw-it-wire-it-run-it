"""Run host-compiled ESP32 sketches on a pretend RS-485 bus the PC can reach.

    with FakeBus("/tmp/fake_meters") as bus:              # one device
        bus.url             # "socket://127.0.0.1:NNNNN" for pyserial / pymodbus / PanelWorks
        bus.press_boot()    # the BOOT button of the first device

    with FakeBus("/tmp/fake_meters", ("/tmp/gateway", {"GW_PORT": "5502"})) as bus:
        ...                 # two devices on the same two wires

Each sketch's Serial2 is one end of a pty. A thread copies every byte any device sends
to every other device, and to the socket client if one is connected: an RS-485 bus is
two shared wires, and everyone hears everything. (A pty can't take even parity, which
the meters use; a socket:// port takes any Settings, so tests use the book's 9600,e,8,1.)
"""
import os, pty, select, signal, socket, subprocess, threading, time, tty


class FakeBus:
    def __init__(self, *devices, log=None):
        self.devices = [d if isinstance(d, tuple) else (d, {}) for d in devices]
        self.log = log

    def __enter__(self):
        self.procs, self.ptys = [], []
        for binary, env in self.devices:
            m, s = pty.openpty()
            tty.setraw(m); tty.setraw(s)
            p = subprocess.Popen([binary], env={**os.environ, **env, "FAKE_FD": str(m)},
                                 pass_fds=[m], stdout=subprocess.DEVNULL,
                                 stderr=self.log or subprocess.DEVNULL, start_new_session=True)
            os.close(m)
            self.procs.append(p)
            self.ptys.append(s)
        self.srv = socket.socket()
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", 0)); self.srv.listen(4)
        self.url = f"socket://127.0.0.1:{self.srv.getsockname()[1]}"
        self.client = None
        self.stop = False
        threading.Thread(target=self._wire, daemon=True).start()
        time.sleep(0.4)
        return self

    def _wire(self):
        while not self.stop:
            watch = self.ptys + [self.srv] + ([self.client] if self.client else [])
            r, _, _ = select.select(watch, [], [], 0.2)
            for src in r:
                if src is self.srv:
                    if self.client:
                        self.client.close()
                    self.client, _ = self.srv.accept()
                    continue
                try:
                    data = src.recv(512) if src is self.client else os.read(src, 512)
                except OSError:
                    data = b""
                if not data:
                    if src is self.client:
                        self.client.close(); self.client = None
                    continue
                for dst in self.ptys:
                    if dst is not src:
                        os.write(dst, data)
                if self.client is not None and src is not self.client:
                    try:
                        self.client.sendall(data)
                    except OSError:
                        pass

    def press_boot(self, device=0):
        self.procs[device].send_signal(signal.SIGUSR1)
        time.sleep(0.4)

    def kill(self, device):
        self.procs[device].kill(); self.procs[device].wait()

    def __exit__(self, *a):
        self.stop = True
        for p in self.procs:
            p.kill(); p.wait()
        self.srv.close()
        if self.client:
            self.client.close()
