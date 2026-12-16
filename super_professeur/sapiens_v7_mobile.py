"""Read-only host thermal/power admission; no native mobile GPU runtime."""
from pathlib import Path
import re
import sys
from dataclasses import dataclass, asdict


class ThermalUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class MobileState:
    android: bool
    silicon_c: float | None
    battery_c: float | None
    charge_percent: int | None
    charging: bool | None


def _read(path):
    try:
        with path.open('r', encoding='ascii') as stream:
            return stream.read(128).strip()
    except (OSError, UnicodeError):
        return ''


def _integer(path, low, high):
    value = _read(path)
    if not re.fullmatch(r'-?[0-9]{1,9}', value):
        return None
    number = int(value)
    return number if low <= number <= high else None


def android_host():
    return sys.platform == 'android' or hasattr(sys, 'getandroidapilevel') or Path('/system/build.prop').is_file()


def read_state(thermal=Path('/sys/class/thermal'), power=Path('/sys/class/power_supply'), android=None):
    temps, batteries, charges, states = [], [], [], []
    for zone in sorted(thermal.glob('thermal_zone*'))[:128]:
        kind = _read(zone/'type').lower()
        if not re.search(r'(^|[-_])(cpu|soc|gpu|ap|x86_pkg_temp)([-_0-9]|$)', kind):
            continue
        value = _integer(zone/'temp', -20000, 150000)
        if value is not None:
            temps.append(value/1000)
    for entry in sorted(power.glob('*'))[:64]:
        if _read(entry/'type').lower() != 'battery':
            continue
        temp = _integer(entry/'temp', -200, 1000)
        charge = _integer(entry/'capacity', 0, 100)
        status = _read(entry/'status').lower()
        if temp is not None:batteries.append(temp/10)
        if charge is not None:charges.append(charge)
        states.append(True if status in ('charging','full') else False if status in ('discharging','not charging') else None)
    charging = False if False in states else True if states and all(x is True for x in states) else None
    return MobileState(android_host() if android is None else android,
                       max(temps, default=None), max(batteries, default=None), min(charges, default=None), charging)


def policy(s):
    reasons = []
    blocked = ((s.silicon_c is not None and s.silicon_c >= 80) or
               (s.battery_c is not None and s.battery_c >= 42))
    if blocked:reasons.append('thermal_limit')
    if s.charge_percent is not None and s.charge_percent <= 10 and s.charging is not True:
        blocked = True; reasons.append('low_battery')
    if s.android and (s.silicon_c is None or s.battery_c is None or s.charge_percent is None):
        blocked = True; reasons.append('mobile_telemetry_unknown')
    constrained = ((s.silicon_c is not None and s.silicon_c >= 70) or
                   (s.battery_c is not None and s.battery_c >= 38) or
                   (s.charge_percent is not None and s.charge_percent <= 20 and s.charging is not True))
    if constrained and not blocked:reasons.append('conserve_resources')
    return {'state': 'paused' if blocked else 'constrained' if constrained else 'normal',
            'allow_compute': not blocked, 'allow_warm_reuse': not blocked and not constrained,
            'reasons': reasons, 'telemetry': asdict(s), 'scope': 'server_host_not_client',
            'native_android_acceleration': False, 'hardware_qualified': False,
            'continuous_monitoring': False}


def require_thermal_admission(probe=None):
    report = policy((read_state if probe is None else probe)())
    if not report['allow_compute']:
        raise ThermalUnavailable('Local thermal or power admission refused')
    return report
