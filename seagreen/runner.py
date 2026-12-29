"""`seagreen run` — measure a wrapped command over its full lifecycle.

Energy is an apportioned estimate: the command tree's share of system CPU
load multiplied by the current system power reading (measured source first,
otherwise the labelled CPU-load estimate). The report keeps that provenance.
"""
import math
import os
import subprocess
import time
import uuid

import psutil

from .carbon import CarbonModel, carbon_grams
from .monitor import EnergyIntegrator, Monitor


def _tree_processes(process):
    try:
        root = psutil.Process(process.pid)
    except psutil.Error:
        return []
    try:
        return [root] + root.children(recursive=True)
    except psutil.Error:
        return [root]


def _stop_tree(process):
    try:
        root = psutil.Process(process.pid)
        children = root.children(recursive=True)
    except psutil.Error:
        children = []
        root = None
    for child in children:
        try:
            child.terminate()
        except psutil.Error:
            pass
    if root is not None:
        try:
            root.terminate()
        except psutil.Error:
            pass
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        time.sleep(0.05)
    for child in children:
        try:
            if child.is_running():
                child.kill()
        except psutil.Error:
            pass
    if process.poll() is None:
        try:
            process.kill()
        except OSError:
            pass


def run_measured(command, duration=None, tag=None, directory=None, sample_interval=0.2):
    if not command:
        raise ValueError('Usage: seagreen run [--duration N] [--tag NAME] [--json] -- <command> [args...]')
    monitor = Monitor(directory=directory)
    settings = monitor.settings
    power_source = monitor.power_reader
    cores = psutil.cpu_count() or 1
    psutil.cpu_percent(None)
    started_wall = time.time()
    started = time.monotonic()
    try:
        process = subprocess.Popen(command, shell=False)
    except OSError as error:
        raise ValueError('Could not launch command: %s' % error) from error

    integrator = EnergyIntegrator()
    previous_cpu = {}
    points = []
    cpu_values, memory_values = [], []
    total_cpu_seconds = 0.0
    energy_wh = 0.0
    last_time = time.monotonic()
    timed_out = False
    source_kinds = []

    def sample_once():
        nonlocal last_time, energy_wh, total_cpu_seconds
        now = time.monotonic()
        delta = now - last_time
        if delta <= 0:
            return
        tick_cpu_seconds = 0.0
        memory = 0
        for proc in _tree_processes(process):
            try:
                with proc.oneshot():
                    times = proc.cpu_times()
                    key = (proc.pid, proc.create_time())
                    cpu_time = times.user + times.system
                    memory += proc.memory_info().rss
            except psutil.Error:
                continue
            if key in previous_cpu:
                tick_cpu_seconds += max(0.0, cpu_time - previous_cpu[key])
            else:
                # First sight of a process tree member: its whole CPU time belongs to the command.
                tick_cpu_seconds += max(0.0, cpu_time)
            previous_cpu[key] = cpu_time
        total_cpu_seconds += tick_cpu_seconds
        tree_cpu = min(100.0, tick_cpu_seconds / delta / cores * 100.0)
        system_cpu = psutil.cpu_percent(None)
        power = power_source.read(now, system_cpu)
        integrator.add(now, power)
        watts = None
        if power:
            share = min(1.0, tree_cpu / system_cpu) if system_cpu > 0.01 else 0.0
            watts = power['watts'] * share
            energy_wh += watts * delta / 3600.0
            if power.get('kind') not in source_kinds:
                source_kinds.append(power.get('kind'))
        cpu_values.append(tree_cpu)
        memory_values.append(memory / 1024 ** 2)
        points.append({'date': time.time(), 'cpu': round(tree_cpu, 2), 'memoryGB': memory / 1024 ** 3,
                       'watts': watts, 'powerKey': power['key'] if power else None})
        last_time = now

    try:
        while True:
            if process.poll() is None:
                sample_once()
            if process.poll() is not None:
                break
            if duration is not None and time.monotonic() - started >= duration:
                timed_out = True
                _stop_tree(process)
                break
            sleep_for = sample_interval
            if duration is not None:
                sleep_for = min(sleep_for, max(0.02, duration - (time.monotonic() - started)))
            time.sleep(sleep_for)
    finally:
        if process.poll() is None:
            _stop_tree(process)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass

    ended_wall = time.time()
    exit_code = process.returncode if process.returncode is not None else 1
    if timed_out:
        exit_code = 124
    region_setting = settings.get('region')
    region = CarbonModel(live=False).region(region_setting)
    grams = carbon_grams(energy_wh, region['gco2_kwh'])
    duration_seconds = ended_wall - started_wall
    avg_cpu = min(100.0, total_cpu_seconds / max(duration_seconds, 0.001) / cores * 100.0)
    peak_cpu = max(cpu_values) if cpu_values else 0.0
    avg_memory = sum(memory_values) / len(memory_values) if memory_values else 0.0
    peak_memory = max(memory_values) if memory_values else 0.0
    label = os.path.basename(command[0])
    title = (tag or ('Run · ' + label))[:200]
    record = {
        'id': str(uuid.uuid4()), 'title': title,
        'notes': 'Command: %s\nExit code: %s' % (' '.join(command), exit_code),
        'started': started_wall, 'ended': ended_wall, 'points': points,
        'energyWh': round(energy_wh, 6), 'coveredSeconds': integrator.covered_seconds,
        'powerKeys': list(integrator.keys), 'device': monitor.device_id,
        'gridRegion': region.get('name'), 'gridIntensity': region.get('gco2_kwh'),
        'completedUnits': 1, 'unitName': 'run', 'version': 3,
    }
    try:
        monitor._save(record)
    except OSError:
        pass
    report = {
        'command': command,
        'exitCode': exit_code,
        'timedOut': timed_out,
        'durationSeconds': round(duration_seconds, 3),
        'avgCpuPercent': round(avg_cpu, 2),
        'peakCpuPercent': round(peak_cpu, 2),
        'avgMemoryMB': round(avg_memory, 1),
        'peakMemoryMB': round(peak_memory, 1),
        'energyWh': round(energy_wh, 6),
        'carbonGrams': round(grams, 6) if grams is not None else None,
        'powerKeys': list(integrator.keys),
        'powerKinds': source_kinds,
        'gridRegion': region.get('name'),
        'gridIntensityGPerKWh': region.get('gco2_kwh'),
        'recordId': record['id'],
        'samples': len(points),
    }
    return report
