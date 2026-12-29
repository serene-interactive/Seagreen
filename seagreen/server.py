"""Loopback-only dashboard with per-launch authorization and no remote assets."""
import argparse
import csv
import hmac
import io
import json
import mimetypes
import os
import secrets
import socket
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import psutil

from . import __version__
from .apps import group_processes
from .carbon import (CarbonModel, REGIONS, SOURCES, carbon_grams, detect_region_id,
                     equivalents, region_catalog)
from .control import control_process, PROTECTED
from .greenmode import GREEN as green_mode
from .jobs import JobManager
from .monitor import Monitor

ASSETS = Path(__file__).with_name('web')
FONT_FILES = ('dmsans-normal.woff2', 'dmsans-italic.woff2',
              'instrumentserif-normal.woff2', 'instrumentserif-italic.woff2')
STATIC_FILES = {'/': 'index.html', '/index.html': 'index.html', '/app.js': 'app.js',
                '/style.css': 'style.css', '/mark.svg': 'mark.svg'}
CONTENT_TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
                 '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml',
                 '.woff2': 'font/woff2'}


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'

    def server_bind(self):
        if os.name == 'nt' and hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, port, directory=None, carbon_live=True):
        self.token = secrets.token_urlsafe(32)
        self.monitor = Monitor(directory=directory)
        self.carbon = CarbonModel(live=carbon_live)
        self.jobs = JobManager()
        super().__init__(('127.0.0.1', port), DashboardHandler)
        self.origin = 'http://127.0.0.1:' + str(self.server_address[1])
        self.launch_url = self.origin + '/#' + self.token

    def server_close(self):
        try:
            self.monitor.stop()
        finally:
            try:
                if self.jobs.snapshot()['running']:
                    self.jobs.stop()
            finally:
                super().server_close()

    def state(self, app_id=None, process_key=None):
        snapshot = self.monitor.snapshot()
        if app_id:
            snapshot['appHistory'] = self.monitor.history_for_app(app_id)
        if process_key:
            snapshot['processHistory'] = self.monitor.history_for_process(process_key)
        settings = self.monitor.settings.snapshot()
        carbon = self.carbon.region(settings.get('region', 'auto'))
        sample = snapshot.get('sample')
        self_pid = os.getpid()
        protected_pids = {self_pid, *(p.pid for p in psutil.Process().parents())}
        app_energy = snapshot.pop('appEnergy', {})
        if sample:
            for process in sample['processes']:
                process['protected'] = (process['pid'] in protected_pids or process['pid'] <= 1
                                        or process['name'].lower() in PROTECTED)
                process['seagreen'] = process['pid'] == self_pid
                process['green'] = green_mode.is_green(process['pid'], process['created'])
            snapshot['apps'] = group_processes(sample['processes'], app_energy)
        else:
            snapshot['apps'] = []
        session = snapshot.get('session') or {}
        energy_wh = float(session.get('energyWh') or 0.0)
        covered = float(session.get('coveredSeconds') or 0.0)
        elapsed = max(0.0, float(session.get('elapsedSeconds') or 0.0))
        coverage = min(1.0, covered / elapsed) if elapsed > 0.5 else 0.0
        grams = carbon_grams(energy_wh, carbon['gco2_kwh'])
        power = sample.get('power') if sample else None
        rate = (float(power['watts']) * float(carbon['gco2_kwh']) / 1000.0) if power and carbon.get('gco2_kwh') is not None else None
        footprint = {
            'energyWh': energy_wh,
            'coveredSeconds': covered,
            'elapsedSeconds': elapsed,
            'coverage': coverage,
            'averageWatts': (energy_wh / (covered / 3600)) if covered > 0 else None,
            'carbonGrams': grams,
            'carbonRateGramsPerHour': rate,
            'equivalents': equivalents(energy_wh, grams if grams is not None else 0.0),
        }
        snapshot.update({'version': __version__, 'selfPid': self_pid, 'settings': settings,
                         'carbon': carbon, 'footprint': footprint, 'job': self.jobs.snapshot(),
                         'sources': SOURCES})
        return snapshot


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = 'Seagreen/' + __version__

    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def reply(self, status, data, content_type='application/json; charset=utf-8', filename=None):
        if not isinstance(data, bytes):
            data = json.dumps(data, allow_nan=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")
        if filename:
            self.send_header('Content-Disposition', 'attachment; filename="' + filename + '"')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def allowed(self, api=False):
        if self.headers.get('Host') != urlsplit(self.server.origin).netloc:
            self.reply(403, {'error': 'Invalid local host.'})
            return False
        origin = self.headers.get('Origin')
        if origin and origin != self.server.origin:
            self.reply(403, {'error': 'Foreign origin rejected.'})
            return False
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.reply(403, {'error': 'Cross-site requests are not allowed.'})
            return False
        if api:
            credential = self.headers.get('Authorization', '')
            expected = 'Bearer ' + self.server.token
            if not hmac.compare_digest(credential.encode(), expected.encode()):
                self.reply(401, {'error': 'Open the authorized URL shown by Seagreen in your terminal.'})
                return False
        return True

    def static_file(self, path):
        if path in STATIC_FILES:
            return ASSETS / STATIC_FILES[path]
        if path.startswith('/fonts/'):
            name = path[len('/fonts/'):]
            if name in FONT_FILES:
                return ASSETS / 'fonts' / name
        return None

    def do_GET(self):
        split = urlsplit(self.path)
        path = split.path
        if not self.allowed(path.startswith('/api/')):
            return
        if path == '/api/state':
            query = parse_qs(split.query)
            app_id = (query.get('app') or [None])[0]
            process_key = (query.get('process') or [None])[0]
            if isinstance(app_id, str) and len(app_id) > 600:
                app_id = None
            if isinstance(process_key, str) and (not all(ch.isdigit() or ch in '.:' for ch in process_key) or len(process_key) > 64):
                process_key = None
            self.reply(200, self.server.state(app_id, process_key))
        elif path == '/api/recordings':
            self.reply(200, self.server.monitor.recordings())
        elif path == '/api/regions':
            self.reply(200, {'regions': region_catalog(), 'sources': SOURCES,
                             'detected': detect_region_id()})
        elif self.static_file(path) is not None:
            file = self.static_file(path)
            try:
                data = file.read_bytes()
            except OSError:
                self.reply(404, {'error': 'Asset not found.'})
                return
            self.reply(200, data, CONTENT_TYPES.get(file.suffix, mimetypes.guess_type(str(file))[0] or 'application/octet-stream'))
        else:
            self.reply(404, {'error': 'Not found.'})

    def do_POST(self):
        if not self.allowed(api=True):
            return
        if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
            self.reply(415, {'error': 'JSON required.'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 65536:
                self.reply(413, {'error': 'Invalid request size.'})
                return
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError('Expected a JSON object.')
            path = urlsplit(self.path).path
            monitor = self.server.monitor
            if path == '/api/record/start':
                settings = monitor.settings.snapshot()
                carbon = self.server.carbon.region(settings.get('region', 'auto'))
                result = monitor.start_recording(payload.get('title', ''), payload.get('notes', ''),
                                                 payload.get('units', 1), payload.get('unitName', 'task'),
                                                 region=carbon.get('name'), intensity=carbon.get('gco2_kwh'))
            elif path == '/api/record/finish':
                result = monitor.finish_recording()
            elif path == '/api/record/delete':
                monitor.delete_recording(payload.get('id', ''))
                result = {'ok': True}
            elif path == '/api/record/export':
                record = next((r for r in monitor.recordings() if r['id'] == payload.get('id')), None)
                if not record:
                    raise ValueError('Recording not found.')
                if payload.get('format') == 'csv':
                    output = io.StringIO()
                    writer = csv.writer(output)
                    writer.writerow(['timestamp', 'cpu_percent', 'memory_gb', 'power_watts', 'power_source_scope'])
                    for point in record['points']:
                        writer.writerow([point['date'], point['cpu'], point['memoryGB'], point['watts'], point['powerKey']])
                    self.reply(200, output.getvalue().encode(), 'text/csv; charset=utf-8', 'Seagreen-' + record['id'] + '.csv')
                else:
                    self.reply(200, record, filename='Seagreen-' + record['id'] + '.json')
                return
            elif path == '/api/monitor/pause':
                with monitor.lock:
                    if monitor.active:
                        raise ValueError('Finish the recording before pausing monitoring.')
                    if not isinstance(payload.get('paused'), bool):
                        raise ValueError('Invalid paused state.')
                    monitor.paused = payload['paused']
                result = {'ok': True}
            elif path == '/api/settings':
                patch = {}
                if 'region' in payload:
                    region = payload['region']
                    if region != 'auto' and region not in REGIONS:
                        raise ValueError('Choose a supported grid region.')
                    patch['region'] = region
                if 'power_estimate' in payload:
                    patch['power_estimate'] = payload['power_estimate']
                settings = monitor.settings.update(patch)
                result = {'settings': settings, 'carbon': self.server.carbon.region(settings['region'])}
            elif path == '/api/process/control':
                result = control_process(payload.get('pid'), payload.get('created'), payload.get('mode'))
            elif path == '/api/process/green':
                enabled = payload.get('enabled')
                if not isinstance(enabled, bool):
                    raise ValueError('Choose enable or disable.')
                if enabled:
                    result = green_mode.enable(payload.get('pid'), payload.get('created'))
                else:
                    result = green_mode.disable(payload.get('pid'), payload.get('created'))
            elif path == '/api/job/launch':
                result = self.server.jobs.launch(payload.get('executable'), payload.get('arguments', []), payload.get('efficient', True))
            elif path == '/api/job/stop':
                self.server.jobs.stop()
                result = {'ok': True}
            else:
                self.reply(404, {'error': 'Not found.'})
                return
            self.reply(200, result)
        except (ValueError, TypeError, KeyError) as error:
            self.reply(400, {'error': str(error)})
        except OSError as error:
            self.reply(409, {'error': str(error)})


def start_web_server(port=8080, directory=None):
    try:
        server = DashboardServer(port, directory=directory)
    except OSError:
        return None
    server.monitor.start()
    threading.Thread(target=server.serve_forever, name='Seagreen-web', daemon=True).start()
    return server


def main():
    parser = argparse.ArgumentParser(description='Seagreen v%s local web UI' % __version__)
    parser.add_argument('--port', type=int, default=8080)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    server = start_web_server(args.port)
    if not server:
        parser.error('Could not bind to the local port. Try --port 8081.')
    print('Seagreen v%s - Local monitoring. Press Ctrl+C to stop.' % __version__)
    print('Open this private local URL:\n' + server.launch_url)
    if not args.no_browser:
        webbrowser.open(server.launch_url)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        if server.jobs.snapshot()['running']:
            print('Requesting termination of the process launched by Seagreen.')
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
