"""Power readings with explicit provenance.

Measured sources come first: Linux RAPL package counters, or a discharging
Windows battery via CallNtPowerInformation. When no measured source answers
and the user has not disabled estimates, a clearly labelled CPU-load model is
used. Every reading carries `kind` ('measured' or 'estimated'), a stable key,
its scope, and a human-readable source.
"""
import ctypes
import math
import platform
from pathlib import Path

import psutil

ESTIMATE_PROFILES = {
    'laptop': (2.5, 35.0),
    'desktop': (8.0, 95.0),
}


class LinuxPackagePower:
    """Read top-level RAPL packages only, avoiding double-counted subdomains."""
    def __init__(self):
        self.previous = None

    def read(self, now):
        readings = {}
        for path in Path('/sys/class/powercap').glob('intel-rapl:*'):
            if path.name.count(':') != 1:
                continue
            try:
                if not (path / 'name').read_text().strip().startswith('package'):
                    continue
                readings[path.name] = (int((path / 'energy_uj').read_text()), int((path / 'max_energy_range_uj').read_text()))
            except (OSError, ValueError):
                continue
        old = self.previous
        self.previous = now, readings
        if not readings or not old or set(old[1]) != set(readings) or not 0 < now - old[0] <= 15:
            return None
        energy = 0
        for key, (value, maximum) in readings.items():
            before = old[1][key][0]
            # A decreasing counter is ambiguous (wrap or device reset); skip it.
            if maximum <= 0 or not 0 <= before <= value < maximum:
                return None
            energy += value - before
        watts = energy / 1_000_000 / (now - old[0])
        if not math.isfinite(watts) or not 0 <= watts <= 10000:
            return None
        return {'watts': watts, 'key': 'rapl:cpu-packages', 'source': 'Hardware energy counter',
                'scope': 'CPU packages · excludes the rest of the device', 'kind': 'measured'}


class _SystemBatteryState(ctypes.Structure):
    _fields_ = [
        ('AcOnLine', ctypes.c_ubyte), ('BatteryPresent', ctypes.c_ubyte),
        ('Charging', ctypes.c_ubyte), ('Discharging', ctypes.c_ubyte),
        ('Spare1', ctypes.c_ubyte * 3), ('Tag', ctypes.c_uint32),
        ('MaxCapacity', ctypes.c_uint32), ('RemainingCapacity', ctypes.c_uint32),
        ('Rate', ctypes.c_int32), ('EstimatedTime', ctypes.c_uint32),
        ('DefaultAlert1', ctypes.c_uint32), ('DefaultAlert2', ctypes.c_uint32),
    ]


def windows_battery_rate():
    """Return (present, discharging, rate_mW) from CallNtPowerInformation."""
    try:
        state = _SystemBatteryState()
        status = ctypes.windll.powrprof.CallNtPowerInformation(
            5, None, 0, ctypes.byref(state), ctypes.sizeof(state))
        if status != 0:
            return False, False, 0
        return bool(state.BatteryPresent), bool(state.Discharging), int(state.Rate)
    except (AttributeError, OSError):
        return False, False, 0


class WindowsBatteryPower:
    """Whole-device battery discharge while unplugged on Windows."""
    def __init__(self):
        present, _, _ = windows_battery_rate()
        self.present = present

    def read(self, now):
        present, discharging, rate = windows_battery_rate()
        if not present or not discharging or rate >= 0:
            return None
        watts = -rate / 1000
        if not math.isfinite(watts) or not 0 < watts <= 500:
            return None
        return {'watts': watts, 'key': 'battery:windows-whole-device',
                'source': 'Windows battery discharge',
                'scope': 'Whole-device battery discharge · unplugged', 'kind': 'measured'}


def estimate_watts(cpu_percent, profile):
    """CPU-load model: idle + (max - idle) * normalized CPU percent."""
    if profile not in ESTIMATE_PROFILES:
        return None
    if cpu_percent is None or not isinstance(cpu_percent, (int, float)) or not math.isfinite(cpu_percent):
        return None
    idle, maximum = ESTIMATE_PROFILES[profile]
    load = min(100.0, max(0.0, float(cpu_percent))) / 100
    watts = idle + (maximum - idle) * load
    return watts if math.isfinite(watts) else None


class PowerSource:
    def __init__(self, settings):
        self.settings = settings
        self.system = platform.system()
        self.rapl = LinuxPackagePower() if self.system == 'Linux' else None
        self.battery = WindowsBatteryPower() if self.system == 'Windows' else None
        self.has_battery = self._detect_battery()

    def _detect_battery(self):
        if self.battery is not None and self.battery.present:
            return True
        try:
            return psutil.sensors_battery() is not None
        except (AttributeError, OSError):
            return False

    def profile(self):
        choice = self.settings.get('power_estimate')
        if choice == 'auto':
            return 'laptop' if self.has_battery else 'desktop'
        return choice

    def read(self, now, cpu_percent):
        if self.rapl is not None:
            reading = self.rapl.read(now)
            if reading:
                return reading
        if self.battery is not None:
            reading = self.battery.read(now)
            if reading:
                return reading
        profile = self.profile()
        if profile not in ESTIMATE_PROFILES:
            return None
        watts = estimate_watts(cpu_percent, profile)
        if watts is None:
            return None
        idle, maximum = ESTIMATE_PROFILES[profile]
        return {'watts': watts, 'key': 'estimate:cpu-package:' + profile,
                'source': 'CPU-load model (estimate)',
                'scope': 'CPU package estimate · %s profile (%g–%g W)' % (profile, idle, maximum),
                'kind': 'estimated', 'profile': profile}
