"""Transactional cooling latch shared by cooperating POSIX processes."""
import json
import math
import os
from pathlib import Path
import sqlite3
import stat
import time
from .sapiens_v7_mobile import read_state, ThermalUnavailable

SENSORS = {'silicon_c', 'battery_c', 'charge_percent'}


def boot_identity():
    try:
        value = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        return value if len(value) == 36 else None
    except OSError:
        return None


class SharedThermalGuard:
    def __init__(self, root, boot, probe=read_state, clock=time.monotonic, cooldown=10):
        if not isinstance(boot, str) or not 1 <= len(boot) <= 64:
            raise ValueError('Invalid boot identity')
        self.root, self.boot, self.probe, self.clock, self.cooldown = Path(root), boot, probe, clock, cooldown

    def _connect(self):
        self.root.mkdir(mode=0o700, exist_ok=True)
        dfd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(dfd)
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise ThermalUnavailable('Unsafe thermal state directory')
            fd = os.open('thermal.sqlite3', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=dfd)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1:
                    raise ThermalUnavailable('Unsafe thermal state file')
            finally:
                os.close(fd)
        finally:
            os.close(dfd)
        return sqlite3.connect(self.root/'thermal.sqlite3', timeout=0.5, isolation_level=None)

    def check(self):
        from .sapiens_v7_thermal_guard import ThermalGuard
        g = ThermalGuard(self.probe, self.clock, self.cooldown)
        error = None
        db = None
        try:
            db = self._connect()
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS cooling (id INTEGER PRIMARY KEY CHECK(id=1), boot TEXT NOT NULL, tripped INTEGER NOT NULL, normal_since REAL, required TEXT NOT NULL)')
            row = db.execute('SELECT boot,tripped,normal_since,required FROM cooling WHERE id=1').fetchone()
            if row is not None:
                boot, tripped, normal_since, raw = row
                required = json.loads(raw)
                if (not isinstance(boot,str) or not 1<=len(boot)<=64 or type(tripped) is not int or tripped not in (0,1)
                        or not isinstance(required,list) or any(not isinstance(x,str) or x not in SENSORS for x in required)
                        or (normal_since is not None and (type(normal_since) not in (int,float) or not math.isfinite(normal_since) or normal_since<0))
                        or (not tripped and (normal_since is not None or required))):
                    raise ThermalUnavailable('Invalid persisted thermal state')
                g.tripped, g.required = bool(tripped), set(required)
                g.normal_since = normal_since if boot==self.boot else None
            try:
                report = g.check()
            except ThermalUnavailable as exc:
                error = exc
            # Persist trips and refused cooling observations before raising.
            db.execute('INSERT OR REPLACE INTO cooling VALUES (1,?,?,?,?)',
                       (self.boot,int(g.tripped),g.normal_since,json.dumps(sorted(g.required))))
            db.commit()
        except (OSError, sqlite3.Error, ValueError, TypeError, ThermalUnavailable) as exc:
            if db is not None:
                db.rollback()
            raise ThermalUnavailable('Shared thermal state unavailable') from exc
        finally:
            if db is not None:
                db.close()
        if error is not None:
            raise error
        return report


def default_guard():
    from .sapiens_v7_thermal_guard import ThermalGuard
    boot = boot_identity() if os.name == 'posix' else None
    if boot is None:
        return ThermalGuard()
    from .sapiens_v7_host_lease import default_directory
    return SharedThermalGuard(default_directory(), boot)


def cpu_thread_budget(cpus, report):
    if report['state'] != 'normal':
        return 1
    return max(1, min(2, cpus))
