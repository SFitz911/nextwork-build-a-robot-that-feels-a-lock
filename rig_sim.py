"""Simulated touch rig: same TCP JSON-lines protocol and the same safety rules as firmware/TouchRobot.ino.
Physics: probe tip position follows the servo angle; past first contact a spring (the lock pin) resists; past the
pin's set point the force drops (the 'give'). HX711 noise + drift are added. Runs in-process or as a TCP server."""
import json, random, socket, threading, time
FORCE_LIMIT_G, ANGLE_PARK, ANGLE_MIN, ANGLE_MAX, CMD_TIMEOUT = 180.0, 20, 20, 75, 2.5
class Rig:
    def __init__(self, contact_angle=41.0, k=9.0, set_angle=52.0, seed=5):
        self.contact, self.k, self.set_angle, self.rng = contact_angle, k, set_angle, random.Random(seed)
        self.angle, self.fault, self.monitor_only, self.t, self.last_cmd = ANGLE_PARK, False, True, 0.0, 0.0
    def force(self):
        a = self.angle; f = 0.0
        if a > self.contact: f = self.k * (a - self.contact)
        if a > self.set_angle: f *= 0.45                        # pin sets: resistance drops
        return round(f + self.rng.gauss(0, 1.2) + 0.02 * self.t, 1)
    def step(self, dt=1 / 80):
        self.t += dt; g = self.force()
        if g > FORCE_LIMIT_G: self.fault = True; self.angle = ANGLE_PARK
        if self.t - self.last_cmd > CMD_TIMEOUT and self.angle > ANGLE_PARK: self.angle -= 1
        return dict(t=round(self.t, 3), g=g, angle=self.angle, fault=self.fault)
    def command(self, c):
        self.last_cmd = self.t
        if c == "MONITOR": self.monitor_only = True
        elif c == "SUPERVISED": self.monitor_only = False
        elif c == "RESET": self.fault = False
        elif not self.monitor_only and not self.fault:
            if c == "PUSH": self.angle = min(ANGLE_MAX, self.angle + 1)
            elif c == "BACKOFF": self.angle = max(ANGLE_MIN, self.angle - 2)
def serve(port=7777, **kw):
    rig = Rig(**kw); srv = socket.create_server(("127.0.0.1", port)); conn, _ = srv.accept(); conn.setblocking(False); buf = b""
    while True:
        try:
            buf += conn.recv(1024)
            while b"\n" in buf: line, buf = buf.split(b"\n", 1); rig.command(line.decode().strip())
        except BlockingIOError: pass
        except (ConnectionResetError, OSError): break
        try: conn.sendall((json.dumps(rig.step()) + "\n").encode())
        except OSError: break
        time.sleep(1 / 80 / 10)  # 10x faster than real time
if __name__ == "__main__": serve()
