"""Sampled thermal supervision for local child operations, not hardware safety certification."""
from contextlib import contextmanager
from threading import Event, Lock, Thread
import time
from .sapiens_v7_mobile import read_state, policy, ThermalUnavailable


class ThermalGuard:
    def __init__(self, probe=read_state, clock=time.monotonic, cooldown=10):
        self.probe, self.clock, self.cooldown = probe, clock, cooldown
        self.lock = Lock()
        self.tripped = False
        self.normal_since = None
        self.required = set()

    def check(self):
        with self.lock:
            try:
                s = self.probe()
                report = policy(s)
            except Exception as exc:
                self.tripped = True
                self.normal_since = None
                raise ThermalUnavailable('Thermal probe failed') from exc
            observed = {k for k in ('silicon_c','battery_c','charge_percent') if getattr(s,k) is not None}
            if not report['allow_compute']:
                self.tripped = True
                self.required.update(observed)
                self.normal_since = None
                raise ThermalUnavailable('Thermal or power limit reached')
            if self.tripped:
                if report['state'] != 'normal' or not self.required.issubset(observed):
                    self.normal_since = None
                    raise ThermalUnavailable('Cooling admission pending')
                now = self.clock()
                if self.normal_since is None or now < self.normal_since:
                    self.normal_since = now
                if now-self.normal_since < self.cooldown:
                    raise ThermalUnavailable('Cooling admission pending')
                self.tripped = False
                self.normal_since = None
                self.required.clear()
            return report


from .sapiens_v7_shared_thermal import default_guard
THERMAL_GUARD = default_guard()


@contextmanager
def monitor(kill, guard=None, interval=1):
    """Poll while an exchange is active; owner must reap its own child."""
    guard = THERMAL_GUARD if guard is None else guard
    guard.check()
    stop, failed = Event(), Event()

    def watch():
        while not stop.wait(interval):
            try:
                guard.check()
            except ThermalUnavailable:
                failed.set()
                try:
                    kill()
                except (OSError, ValueError):
                    pass
                return

    thread = Thread(target=watch, name='sp-thermal-watch', daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()
        if failed.is_set():
            raise ThermalUnavailable('Operation interrupted by thermal guard')
    guard.check()
