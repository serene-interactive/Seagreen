"""Local monitoring engine. Resource counters are observed; power carries provenance."""
import copy
import json
import math
import os
import platform
import threading
import time
import uuid
from collections import deque
from pathlib import Path

import psutil

from . import apps as app_identity
from .power import PowerSource
from .settings import Settings


def counter_rate(previous, current, elapsed):
    if not 0 < elapsed <= 15 or current < previous:
        return None
    return (current - previous) / elapsed


class EnergyIntegrator:
    def __init__(self, require_same_key=True):
        self.require_same_key = require_same_key
        self.wh = 0.0
        self.covered_seconds = 0.0
        self.previous = None
        self.keys = []

    def add(self, timestamp, power):
        if not power or not math.isfinite(power['watts']) or power['watts'] < 0:
            self.previous = None
            return
        if power['key'] not in self.keys:
            self.keys.append(power['key'])
        if self.previous:
            old_time, old = self.previous
            delta = timestamp - old_time
            if 0 < delta <= 15 and (not self.require_same_key or old['key'] == power['key']):
                self.wh += (old['watts'] + power['watts']) / 2 * delta / 3600
                self.covered_seconds += delta
        self.previous = timestamp, power


class Monitor:
    def __init__(self, directory=None, interval=2, settings=None):
        if directory is None:
            base = Path(os.environ.get('LOCALAPPDATA', Path.home() / '.local' / 'share')) if os.name == 'nt' else Path.home() / '.local' / 'share'
            directory = base / 'Seagreen' / 'recordings'
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.settings = settings or Settings(self.directory.parent / 'config.json')
        self.interval = interval
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.previous = {}
        self.previous_time = None
        self.meta = {}
        self.latest = None
        self.history = deque(maxlen=150)
        self.active = None
        self.energy = EnergyIntegrator()
        self.session_energy = EnergyIntegrator(require_same_key=False)
        self.started_wall = time.time()
        self.started_monotonic = time.monotonic()
        self.app_energy = {}
        self.power_reader = PowerSource(self.settings)
        self.error = None
        self.thread = None
        self.paused = False
        # Local random ID, not a hardware identifier; used only to prevent cross-machine comparisons.
        identity_file = self.directory.parent / 'device-id'
        if not identity_file.exists():
            try:
                with identity_file.open('x') as stream:
                    stream.write(str(uuid.uuid4()))
            except FileExistsError:
                pass
        self.device_id = identity_file.read_text().strip()

    def start(self):
        self.thread = threading.Thread(target=self._run, name='Seagreen-monitor', daemon=True)
        self.thread.start()

    def _run(self):
        psutil.cpu_percent(None)
        while not self.stop_event.is_set():
            started = time.monotonic()
            try:
                if not self.paused:
                    self.sample()
            except Exception as error:
                with self.lock:
                    self.error = 'Monitoring interrupted: ' + str(error)
            self.stop_event.wait(max(0.1, self.interval - (time.monotonic() - started)))

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)
        with self.lock:
            if self.active:
                self.finish_recording()

    def sample(self):
        now = time.monotonic()
        elapsed = now - self.previous_time if self.previous_time is not None else 0
        processes, next_counters, next_meta = [], {}, {}
        titles = app_identity.window_titles()
        inaccessible = 0
        for proc in psutil.process_iter():
            try:
                with proc.oneshot():
                    created = proc.create_time()
                    key = (proc.pid, created)
                    name = proc.name()
                    if proc.pid == 0 or name in ('System Idle Process', 'Idle'):
                        continue
                    times = proc.cpu_times()
                    cpu_time = times.user + times.system
                    memory = proc.memory_info().rss
                    try:
                        io = proc.io_counters()
                        read, write = io.read_bytes, io.write_bytes
                    except (psutil.Error, AttributeError, NotImplementedError):
                        read = write = None
                    before = self.previous.get(key)
                    cpu = counter_rate(before[0], cpu_time, elapsed) if before else None
                    read_rate = counter_rate(before[1], read, elapsed) if before and before[1] is not None and read is not None else None
                    write_rate = counter_rate(before[2], write, elapsed) if before and before[2] is not None and write is not None else None
                    meta = self.meta.get(key)
                    if meta is None:
                        try:
                            exe = proc.exe() or ''
                        except (psutil.Error, OSError):
                            exe = ''
                        try:
                            cmdline = proc.cmdline() or []
                        except (psutil.Error, OSError):
                            cmdline = []
                        title = titles.get(proc.pid, '')
                        meta = app_identity.describe(name, exe, cmdline, title, proc.pid)
                        meta = dict(meta)
                        meta['exe'] = exe
                        meta['cmd'] = ' '.join(cmdline)[:240]
                        meta['title'] = title
                    next_counters[key] = (cpu_time, read, write)
                    next_meta[key] = meta
                    processes.append({'pid': proc.pid, 'created': created, 'name': name,
                                      'cpu': cpu * 100 if cpu is not None else None,
                                      'memory': memory, 'readRate': read_rate, 'writeRate': write_rate,
                                      'exe': meta.get('exe', ''), 'cmd': meta.get('cmd', ''),
                                      'title': meta.get('title', ''),
                                      'app': meta.get('app'), 'appId': meta.get('appId'),
                                      'company': meta.get('company', ''),
                                      'category': meta.get('category', 'background'),
                                      'runtime': meta.get('runtime')})
            except (psutil.Error, OSError):
                inaccessible += 1
        self.previous, self.previous_time, self.meta = next_counters, now, next_meta
        memory = psutil.virtual_memory()
        battery = psutil.sensors_battery()
        cpu = psutil.cpu_percent(None) if 0 < elapsed <= 15 else None
        power = self.power_reader.read(now, cpu)
        self.session_energy.add(now, power)
        if power and 0 < elapsed <= 15:
            total_cpu = sum(max(0.0, p['cpu']) for p in processes if isinstance(p.get('cpu'), (int, float)))
            if total_cpu > 0:
                for process in processes:
                    usage = process.get('cpu')
                    if isinstance(usage, (int, float)) and usage > 0:
                        app_id = process.get('appId') or process['name']
                        self.app_energy[app_id] = self.app_energy.get(app_id, 0.0) + power['watts'] * (usage / total_cpu) * elapsed / 3600
        timestamp = time.time()
        point = {'date': timestamp, 'cpu': cpu, 'memoryGB': (memory.total - memory.available) / 1024**3,
                 'watts': power['watts'] if power else None, 'powerKey': power['key'] if power else None}
        sample = {'date': timestamp, 'cpu': cpu, 'memory': memory.total - memory.available,
                  'memoryTotal': memory.total, 'power': power,
                  'battery': {'percent': battery.percent, 'pluggedIn': battery.power_plugged} if battery else None,
                  'processes': sorted(processes, key=lambda p: p['cpu'] if p['cpu'] is not None else -1, reverse=True),
                  'inaccessible': inaccessible, 'platform': platform.system(), 'cores': psutil.cpu_count(),
                  'collectionMS': (time.monotonic() - now) * 1000}
        with self.lock:
            self.latest = sample
            self.history.append(point)
            self.error = None
            if self.active:
                self.energy.add(now, power)
                self.active['points'].append(point)
                self.active['ended'] = timestamp
                self.active['energyWh'] = self.energy.wh
                self.active['coveredSeconds'] = self.energy.covered_seconds
                if power and power['key'] not in self.active['powerKeys']:
                    self.active['powerKeys'].append(power['key'])
                if len(self.active['points']) % 15 == 0:
                    self._save(self.active)
                if timestamp - self.active['started'] >= 7200:
                    self.finish_recording()

    def snapshot(self):
        with self.lock:
            return copy.deepcopy({'sample': self.latest, 'history': list(self.history), 'active': self.active,
                                  'paused': self.paused, 'error': self.error,
                                  'appEnergy': self.app_energy,
                                  'session': {'started': self.started_wall,
                                              'elapsedSeconds': max(0.0, time.monotonic() - self.started_monotonic),
                                              'energyWh': self.session_energy.wh,
                                              'coveredSeconds': self.session_energy.covered_seconds,
                                              'keys': list(self.session_energy.keys)}})

    def start_recording(self, title, notes='', units=1, unit_name='task', region=None, intensity=None):
        if not isinstance(title, str) or len(title) > 200 or not isinstance(notes, str) or len(notes) > 4000:
            raise ValueError('Use a name under 200 characters and notes under 4000 characters.')
        if not isinstance(unit_name, str) or not 1 <= len(unit_name) <= 50:
            raise ValueError('Enter a short unit name.')
        if isinstance(units, bool) or not isinstance(units, (int, float)) or not math.isfinite(units) or units <= 0:
            raise ValueError('Completed work must be a positive number.')
        with self.lock:
            if self.active:
                raise ValueError('A recording is already running.')
            self.paused = False
            self.energy = EnergyIntegrator()
            self.active = {'id': str(uuid.uuid4()), 'title': title.strip() or 'Untitled session', 'notes': notes,
                           'started': time.time(), 'ended': time.time(), 'points': [], 'energyWh': 0,
                           'coveredSeconds': 0, 'powerKeys': [], 'device': self.device_id,
                           'gridRegion': region, 'gridIntensity': intensity,
                           'completedUnits': units, 'unitName': unit_name, 'version': 3}
            self._save(self.active)
            return copy.deepcopy(self.active)

    def _save(self, recording):
        path = self.directory / (recording['id'] + '.json')
        temp = path.with_suffix('.tmp')
        try:
            descriptor = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
                json.dump(recording, stream, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, path)
        except OSError as error:
            self.error = 'Recording could not be saved: ' + str(error)
            raise

    def finish_recording(self):
        with self.lock:
            if not self.active:
                raise ValueError('No recording is running.')
            self.active['ended'] = time.time()
            self._save(self.active)
            result = copy.deepcopy(self.active)
            self.active = None
            return result

    def recordings(self):
        with self.lock:
            result = []
            for path in self.directory.glob('*.json'):
                try:
                    if path.stat().st_size > 10_000_000:
                        continue
                    record = json.loads(path.read_text(encoding='utf-8'))
                    if not self.active or record['id'] != self.active['id']:
                        result.append(record)
                except (OSError, ValueError, KeyError):
                    continue
            return sorted(result, key=lambda record: record['started'], reverse=True)

    def delete_recording(self, identifier):
        identifier = str(uuid.UUID(identifier))
        with self.lock:
            if self.active and self.active['id'] == identifier:
                raise ValueError('Finish this recording first.')
            (self.directory / (identifier + '.json')).unlink()
