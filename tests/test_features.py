import http.client
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from seagreen import apps, carbon, power
from seagreen.monitor import EnergyIntegrator
from seagreen.server import DashboardServer
from seagreen.settings import Settings


class AppIdentityTests(unittest.TestCase):
    def test_dev_runtimes_group_by_module_and_script(self):
        module = apps.describe('python.exe', '', ['python.exe', '-m', 'hermes_cli.main'], '', 101)
        self.assertEqual(module['runtime'], 'python')
        self.assertEqual(module['app'], 'Python · hermes_cli.main')
        self.assertEqual(module['category'], 'agent')
        self.assertEqual(module['appId'], 'dev:python:module:hermes_cli.main')
        script = apps.describe('python.exe', '', ['python.exe', 'C:\\work\\build.py'], '', 102)
        self.assertEqual(script['app'], 'Python · build.py')
        self.assertEqual(script['category'], 'dev')
        node = apps.describe('node.exe', '', ['node.exe', 'server.js'], '', 103)
        self.assertEqual(node['app'], 'Node.js · server.js')
        self.assertEqual(node['category'], 'dev')

    def test_friendly_names_ignore_junk_window_titles(self):
        with patch.object(apps, '_windows_version_info', return_value={}):
            chrome = apps.describe('chrome.exe', 'C:\\Apps\\Chrome\\chrome.exe', ['chrome.exe'], 'Inbox - Google Chrome', 104)
            self.assertEqual(chrome['app'], 'Google Chrome')
            self.assertEqual(chrome['appId'], 'c:\\apps\\chrome\\chrome.exe')
            self.assertEqual(chrome['category'], 'app')
            custom = apps.describe('notes.exe', 'C:\\Apps\\Notes\\notes.exe', ['notes.exe'], 'Project plan', 107)
            self.assertEqual(custom['app'], 'Project plan')
            svchost = apps.describe('svchost.exe', 'C:\\Windows\\System32\\svchost.exe', [], '', 105)
            self.assertEqual(svchost['category'], 'system')
            self.assertEqual(svchost['app'], 'Svchost')

    def test_version_description_wins_over_window_title(self):
        with patch.object(apps, '_windows_version_info', return_value={'FileDescription': 'Spotify', 'CompanyName': 'Spotify Ltd'}):
            meta = apps.describe('Spotify.exe', 'C:\\Users\\me\\Spotify\\Spotify.exe', ['Spotify.exe'], 'Song - player', 106)
        self.assertEqual(meta['app'], 'Spotify')
        self.assertEqual(meta['company'], 'Spotify Ltd')
        self.assertEqual(meta['category'], 'app')

    def test_grouping_aggregates_processes_and_shares(self):
        processes = [
            {'pid': 1, 'created': 10, 'name': 'chrome.exe', 'cpu': 30.0, 'memory': 100, 'readRate': 10, 'writeRate': 5,
             'app': 'Chrome', 'appId': 'c:\\chrome.exe', 'category': 'app', 'company': 'Google'},
            {'pid': 2, 'created': 11, 'name': 'chrome.exe', 'cpu': 10.0, 'memory': 50, 'readRate': 0, 'writeRate': 0,
             'app': 'Chrome', 'appId': 'c:\\chrome.exe', 'category': 'background', 'company': ''},
            {'pid': 3, 'created': 12, 'name': 'other.exe', 'cpu': 60.0, 'memory': 20, 'readRate': None, 'writeRate': None,
             'app': 'Other', 'appId': 'other', 'category': 'dev', 'company': ''},
        ]
        groups = apps.group_processes(processes, {'c:\\chrome.exe': 0.25})
        self.assertEqual(len(groups), 2)
        chrome = next(group for group in groups if group['name'] == 'Chrome')
        self.assertEqual(chrome['processCount'], 2)
        self.assertEqual(chrome['cpu'], 40.0)
        self.assertEqual(chrome['memory'], 150)
        self.assertEqual(chrome['category'], 'app')
        self.assertEqual(chrome['company'], 'Google')
        self.assertAlmostEqual(chrome['cpuShare'], 0.4)
        self.assertAlmostEqual(chrome['sessionWh'], 0.25)
        other = next(group for group in groups if group['name'] == 'Other')
        self.assertAlmostEqual(other['cpuShare'], 0.6)


class PowerModelTests(unittest.TestCase):
    def test_estimate_profile_bounds(self):
        self.assertEqual(power.estimate_watts(0, 'laptop'), 2.5)
        self.assertEqual(power.estimate_watts(100, 'laptop'), 35.0)
        self.assertAlmostEqual(power.estimate_watts(50, 'desktop'), 51.5)
        self.assertEqual(power.estimate_watts(150, 'desktop'), 95.0)
        self.assertIsNone(power.estimate_watts(None, 'desktop'))
        self.assertIsNone(power.estimate_watts(50, 'off'))
        self.assertIsNone(power.estimate_watts(50, 'nuclear'))

    def test_estimate_source_prefers_measured_then_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(Path(directory) / 'config.json')
            source = power.PowerSource.__new__(power.PowerSource)
            source.settings = settings
            source.rapl = None
            source.battery = None
            source.has_battery = False
            reading = source.read(0.0, 10.0)
            self.assertEqual(reading['kind'], 'estimated')
            self.assertNotAlmostEqual(reading['watts'], 0.0, delta=1.0)
            self.assertEqual(reading['key'], 'estimate:cpu-package:desktop')
            settings.update({'power_estimate': 'laptop'})
            self.assertEqual(source.read(0.0, 10.0)['key'], 'estimate:cpu-package:laptop')
            settings.update({'power_estimate': 'off'})
            self.assertIsNone(source.read(0.0, 10.0))

    def test_session_integrator_allows_source_changes(self):
        integrator = EnergyIntegrator(require_same_key=False)
        integrator.add(0, {'watts': 10, 'key': 'A'})
        integrator.add(2, {'watts': 20, 'key': 'B'})
        self.assertAlmostEqual(integrator.wh, 30 / 2 * 2 / 3600)
        self.assertEqual(integrator.covered_seconds, 2)
        self.assertEqual(integrator.keys, ['A', 'B'])
        strict = EnergyIntegrator()
        strict.add(0, {'watts': 10, 'key': 'A'})
        strict.add(2, {'watts': 20, 'key': 'B'})
        self.assertEqual(strict.wh, 0)
        self.assertEqual(strict.covered_seconds, 0)


class CarbonTests(unittest.TestCase):
    def test_carbon_math_and_equivalents(self):
        self.assertAlmostEqual(carbon.carbon_grams(1000, 384.4), 384.4)
        self.assertIsNone(carbon.carbon_grams(None, 384.4))
        items = {item['id']: item for item in carbon.equivalents(1000, 404)}
        self.assertAlmostEqual(items['phone']['value'], 1000 / 12)
        self.assertAlmostEqual(items['led']['value'], 100)
        self.assertAlmostEqual(items['search']['value'], 1000 / 0.3)
        self.assertAlmostEqual(items['car']['value'], 1.0)
        self.assertAlmostEqual(items['tree']['value'], 404 / 59.7)

    def test_region_catalog_has_countries_and_egrid(self):
        regions = {region['id']: region for region in carbon.region_catalog()}
        self.assertIn('usa', regions)
        self.assertIn('egrid-erct', regions)
        self.assertEqual(regions['egrid-erct']['year'], 2023)
        self.assertEqual(regions['egrid-erct']['source'], 'epa-egrid-2023')
        self.assertAlmostEqual(regions['egrid-erct']['gco2_kwh'], 334.1, delta=0.2)
        self.assertEqual(regions['usa']['source'], 'owid-ember')

    def test_resolution_and_auto_detection(self):
        model = carbon.CarbonModel(live=False)
        chosen = model.region('fra')
        self.assertEqual(chosen['id'], 'fra')
        self.assertFalse(chosen['auto'])
        self.assertFalse(chosen['live'])
        detected = carbon.detect_region_id()
        self.assertIn(detected, carbon.REGIONS)
        auto = model.region('auto')
        self.assertTrue(auto['auto'])
        fallback = model.region('not-a-region')
        self.assertIn(fallback['id'], carbon.REGIONS)


class SettingsTests(unittest.TestCase):
    def test_persistence_and_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            settings = Settings(path)
            self.assertEqual(settings.snapshot(), {'region': 'auto', 'power_estimate': 'auto'})
            settings.update({'region': 'deu', 'power_estimate': 'laptop'})
            reloaded = Settings(path)
            self.assertEqual(reloaded.snapshot(), {'region': 'deu', 'power_estimate': 'laptop'})
            with self.assertRaises(ValueError):
                settings.update({'power_estimate': 'warp'})
            with self.assertRaises(ValueError):
                settings.update({})
            with self.assertRaises(ValueError):
                settings.update({'region': '../evil'})


class RunnerTests(unittest.TestCase):
    def test_run_measures_and_saves_recording(self):
        import sys
        from seagreen.monitor import Monitor
        from seagreen.runner import run_measured
        with tempfile.TemporaryDirectory() as directory:
            recordings = Path(directory) / 'recordings'
            report = run_measured([sys.executable, '-c', 'import time; sum(i*i for i in range(600000)); time.sleep(0.8)'],
                                  tag='Demo run', directory=recordings)
            self.assertEqual(report['exitCode'], 0)
            self.assertGreaterEqual(report['durationSeconds'], 0.7)
            self.assertGreater(report['samples'], 0)
            self.assertIn('energyWh', report)
            self.assertIn('carbonGrams', report)
            saved = Monitor(directory=recordings).recordings()
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]['unitName'], 'run')
            self.assertEqual(saved[0]['title'], 'Demo run')

    def test_run_validates_and_enforces_duration(self):
        import sys
        from seagreen.runner import run_measured
        with tempfile.TemporaryDirectory() as directory:
            recordings = Path(directory) / 'recordings'
            with self.assertRaises(ValueError):
                run_measured([], directory=recordings)
            report = run_measured([sys.executable, '-c', 'import time; time.sleep(5)'], duration=0.7, directory=recordings)
            self.assertEqual(report['exitCode'], 124)
            self.assertTrue(report['timedOut'])
            self.assertLess(report['durationSeconds'], 4.0)


class HistoryAndGreenTests(unittest.TestCase):
    def test_live_app_and_process_histories(self):
        import os
        from seagreen.monitor import Monitor
        with tempfile.TemporaryDirectory() as directory:
            monitor = Monitor(Path(directory) / 'recordings')
            monitor.sample()
            time.sleep(0.15)
            monitor.sample()
            sample = monitor.snapshot()['sample']
            own = next(process for process in sample['processes'] if process['pid'] == os.getpid())
            process_key = '%s:%s' % (own['pid'], own['created'])
            process_history = monitor.history_for_process(process_key)
            self.assertEqual(process_history['key'], process_key)
            self.assertGreaterEqual(len(process_history['points']), 2)
            self.assertIn('watts', process_history['points'][-1])
            app_history = monitor.history_for_app(own['appId'])
            self.assertEqual(app_history['id'], own['appId'])
            self.assertGreaterEqual(len(app_history['points']), 2)
            self.assertIn('memory', app_history['points'][-1])
            self.assertEqual(monitor.history_for_app('missing')['points'], [])

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'Root processes are protected')
    def test_green_mode_changes_and_restores(self):
        import os
        import subprocess
        import sys
        import psutil
        from seagreen.greenmode import GREEN
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
        try:
            proc = psutil.Process(child.pid)
            created = proc.create_time()
            before_nice = proc.nice()
            try:
                before_affinity = proc.cpu_affinity()
            except (AttributeError, NotImplementedError, psutil.Error):
                before_affinity = None
            result = GREEN.enable(child.pid, created)
            self.assertTrue(result['green'])
            self.assertTrue(GREEN.is_green(child.pid, created))
            after_nice = proc.nice()
            self.assertNotEqual(after_nice, before_nice)
            if hasattr(psutil, 'IDLE_PRIORITY_CLASS'):
                self.assertEqual(after_nice, psutil.IDLE_PRIORITY_CLASS)
            else:
                self.assertEqual(after_nice, 19)
            if before_affinity and len(before_affinity) > 1:
                self.assertEqual(proc.cpu_affinity(), [before_affinity[0]])
            rows = GREEN.status()
            self.assertTrue(any(row['pid'] == child.pid for row in rows))
            restored = GREEN.disable(child.pid, created)
            self.assertFalse(restored['green'])
            self.assertFalse(GREEN.is_green(child.pid, created))
            if 'could not be restored' in restored['message']:
                self.assertTrue(restored['ok'])
            else:
                self.assertEqual(proc.nice(), before_nice)
                if before_affinity is not None:
                    self.assertEqual(proc.cpu_affinity(), before_affinity)
            with self.assertRaises(ValueError):
                GREEN.enable(os.getpid(), psutil.Process().create_time())
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)
            with GREEN.lock:
                GREEN.active.clear()


class ServerFeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.server = DashboardServer(0, Path(cls.directory.name) / 'records', carbon_live=False)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            snapshot = cls.server.monitor.snapshot()
            if snapshot['sample'] and snapshot['sample']['cpu'] is not None:
                break
            time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.directory.cleanup()

    def request(self, path, method='GET', body=None):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=10)
        headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.server.token}
        connection.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = connection.getresponse()
        result = response.status, response.read(), dict(response.getheaders())
        connection.close()
        return result

    def test_state_exposes_apps_carbon_and_footprint(self):
        status, body, _ = self.request('/api/state')
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data['version'], '3.1.0')
        self.assertIn('apps', data)
        self.assertTrue(data['apps'])
        for app in data['apps']:
            self.assertIn('category', app)
            self.assertIsInstance(app['processes'], list)
        self.assertIn('gco2_kwh', data['carbon'])
        self.assertIn('equivalents', data['footprint'])
        self.assertIn('selfPid', data)
        self.assertTrue(data['sample']['processes'][0]['appId'])

    def test_regions_and_settings_round_trip(self):
        status, body, _ = self.request('/api/regions')
        self.assertEqual(status, 200)
        self.assertGreater(len(json.loads(body)['regions']), 200)
        status, body, _ = self.request('/api/settings', 'POST', {'region': 'egrid-erct', 'power_estimate': 'desktop'})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['carbon']['id'], 'egrid-erct')
        data = json.loads(self.request('/api/state')[1])
        self.assertEqual(data['settings']['region'], 'egrid-erct')
        self.assertEqual(data['carbon']['id'], 'egrid-erct')
        self.assertEqual(data['carbon']['source'], 'epa-egrid-2023')
        self.assertEqual(self.request('/api/settings', 'POST', {'region': 'nowhere'})[0], 400)
        self.assertEqual(self.request('/api/settings', 'POST', {'power_estimate': 'warp'})[0], 400)
        self.request('/api/settings', 'POST', {'region': 'auto', 'power_estimate': 'auto'})
        self.assertEqual(json.loads(self.request('/api/state')[1])['carbon']['id'], carbon.detect_region_id())

    def test_recording_captures_grid_context(self):
        status, body, _ = self.request('/api/record/start', 'POST', {'title': 'Baseline', 'units': 2, 'unitName': 'render'})
        self.assertEqual(status, 200)
        record = json.loads(body)
        self.assertIn('gridIntensity', record)
        self.assertIn('gridRegion', record)
        self.assertIsNotNone(record['gridIntensity'])
        self.assertEqual(self.request('/api/record/finish', 'POST', {})[0], 200)
        recordings = json.loads(self.request('/api/recordings')[1])
        self.assertEqual(recordings[0]['title'], 'Baseline')
        self.assertEqual(self.request('/api/record/delete', 'POST', {'id': record['id']})[0], 200)

    def test_state_returns_selected_app_and_process_histories(self):
        from urllib.parse import quote
        import psutil
        data = json.loads(self.request('/api/state')[1])
        own = next(process for process in data['sample']['processes'] if process['pid'] == data['selfPid'])
        app_id, process_key = own['appId'], '%s:%s' % (own['pid'], own['created'])
        status, body, _ = self.request('/api/state?app=' + quote(app_id) + '&process=' + quote(process_key))
        self.assertEqual(status, 200)
        selected = json.loads(body)
        self.assertEqual(selected['appHistory']['id'], app_id)
        self.assertTrue(selected['appHistory']['points'])
        self.assertEqual(selected['processHistory']['key'], process_key)
        self.assertTrue(selected['processHistory']['points'])
        self.assertNotIn('appHistory', json.loads(self.request('/api/state')[1]))
        self.assertEqual(self.request('/api/state?process=nonsense!')[0], 200)

    def test_green_mode_endpoint_and_state_flags(self):
        import os
        import subprocess
        import sys
        import psutil
        if hasattr(os, 'geteuid') and os.geteuid() == 0:
            self.skipTest('Root processes are protected')
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
        try:
            proc = psutil.Process(child.pid)
            created = proc.create_time()
            self.server.monitor.sample()
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if any(process['pid'] == child.pid for process in self.server.monitor.snapshot()['sample']['processes']):
                    break
                time.sleep(0.05)
            self.assertEqual(self.request('/api/process/green', 'POST', {'pid': child.pid, 'created': created, 'enabled': 'yes'})[0], 400)
            self.assertEqual(self.request('/api/process/green', 'POST', {'pid': os.getpid(), 'created': psutil.Process().create_time(), 'enabled': True})[0], 400)
            status, body, _ = self.request('/api/process/green', 'POST', {'pid': child.pid, 'created': created, 'enabled': True})
            self.assertEqual(status, 200)
            self.assertTrue(json.loads(body)['green'])
            self.server.monitor.sample()
            data = json.loads(self.request('/api/state')[1])
            entry = next(process for process in data['sample']['processes'] if process['pid'] == child.pid)
            self.assertTrue(entry['green'])
            status, body, _ = self.request('/api/process/green', 'POST', {'pid': child.pid, 'created': created, 'enabled': False})
            self.assertEqual(status, 200)
            self.assertFalse(json.loads(body)['green'])
            self.server.monitor.sample()
            data = json.loads(self.request('/api/state')[1])
            entry = next(process for process in data['sample']['processes'] if process['pid'] == child.pid)
            self.assertFalse(entry['green'])
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)

    def test_power_estimate_off_reports_no_power(self):
        self.request('/api/settings', 'POST', {'power_estimate': 'off'})
        try:
            self.server.monitor.sample()
            sample = self.server.monitor.snapshot()['sample']
            if power.PowerSource.__module__ and sample['power'] and sample['power'].get('kind') == 'measured':
                self.skipTest('A measured power source answered on this machine')
            self.assertIsNone(sample['power'])
            data = json.loads(self.request('/api/state')[1])
            self.assertIsNone(data['footprint']['carbonRateGramsPerHour'])
        finally:
            self.request('/api/settings', 'POST', {'power_estimate': 'auto'})


if __name__ == '__main__':
    unittest.main()
