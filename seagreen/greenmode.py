"""Explicit, reversible Green Mode: lowest scheduling priority + one CPU core.

Only current-user, non-protected processes are accepted; original priority and
CPU affinity are remembered in memory so the change can be undone. The same
validation as process control applies (PID + start time, same user, never
Seagreen/ancestors/critical system processes).
"""
import threading

import psutil

from .control import inspect_target


class GreenMode:
    def __init__(self):
        self.lock = threading.RLock()
        self.active = {}

    @staticmethod
    def _key(pid, created):
        return int(pid), float(created)

    def is_green(self, pid, created):
        try:
            key = self._key(pid, created)
        except (TypeError, ValueError):
            return False
        with self.lock:
            return key in self.active

    def enable(self, pid, created):
        proc = inspect_target(pid, created)
        key = self._key(pid, created)
        name = proc.name()
        with self.lock:
            if key in self.active:
                return {'ok': True, 'green': True, 'message': '%s (PID %s) is already in Green Mode.' % (name, pid)}
            saved = {'name': name, 'nice': None, 'affinity': None}
            priority_changed = False
            try:
                original_nice = proc.nice()
                if hasattr(psutil, 'IDLE_PRIORITY_CLASS'):
                    proc.nice(psutil.IDLE_PRIORITY_CLASS)
                else:
                    proc.nice(19)
                saved['nice'] = original_nice
                priority_changed = True
            except (psutil.Error, AttributeError, NotImplementedError):
                pass
            affinity_changed = False
            pinned_core = None
            try:
                current = proc.cpu_affinity()
                if current and len(current) > 1:
                    saved['affinity'] = current
                    proc.cpu_affinity([current[0]])
                    affinity_changed = True
                    pinned_core = current[0]
            except (psutil.Error, AttributeError, NotImplementedError):
                pass
            if not priority_changed and not affinity_changed:
                raise ValueError('Green Mode could not change this process’s priority or CPU affinity.')
            self.active[key] = saved
            parts = []
            if priority_changed:
                parts.append('lowest scheduling priority')
            if pinned_core is not None:
                parts.append('pinned to CPU core %s' % pinned_core)
            message = 'Green Mode enabled for %s (PID %s) · %s. It stays that way until you disable it or exit Seagreen.' % (
                name, pid, ' and '.join(parts))
            return {'ok': True, 'green': True, 'message': message}

    def disable(self, pid, created):
        key = self._key(pid, created)
        with self.lock:
            saved = self.active.get(key)
        if saved is None:
            raise ValueError('This process is not in Green Mode.')
        try:
            proc = inspect_target(pid, created)
        except ValueError:
            with self.lock:
                self.active.pop(key, None)
            raise
        errors = []
        with self.lock:
            if saved.get('nice') is not None:
                try:
                    proc.nice(saved['nice'])
                except (psutil.Error, AttributeError, OSError):
                    errors.append('priority')
            if saved.get('affinity') is not None:
                try:
                    proc.cpu_affinity(saved['affinity'])
                except (psutil.Error, AttributeError, OSError):
                    errors.append('CPU affinity')
            self.active.pop(key, None)
        message = 'Green Mode disabled for %s (PID %s).' % (saved['name'], pid)
        if errors:
            message += ' The original %s could not be restored (permission denied); it stays at the throttled setting.' % ' and '.join(errors)
        else:
            message += ' Priority and CPU affinity restored.'
        return {'ok': True, 'green': False, 'message': message}

    def status(self):
        rows = []
        with self.lock:
            items = list(self.active.items())
        for key, saved in items:
            pid, created = key
            try:
                proc = psutil.Process(pid)
                if proc.create_time() != created:
                    raise psutil.NoSuchProcess(pid)
                alive = True
                name = proc.name()
                try:
                    core = 'one core (core %s)' % proc.cpu_affinity()[0] if len(proc.cpu_affinity()) == 1 else 'original affinity'
                except (psutil.Error, AttributeError, NotImplementedError):
                    core = '—'
                nice = saved.get('nice') is not None
            except psutil.Error:
                with self.lock:
                    self.active.pop(key, None)
                alive = False
                name = saved.get('name', str(pid))
                core = ''
                nice = False
            if alive:
                rows.append({'pid': pid, 'created': created, 'name': name, 'priority_changed': nice, 'affinity': core})
        return rows


GREEN = GreenMode()
