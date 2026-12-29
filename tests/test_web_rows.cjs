// Run with Playwright installed: node tests/test_web_rows.cjs
// Optional: SEAGREEN_CHROME=/path/to/chrome picks a local Chromium build.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require('playwright-core')); }

const ROOT = path.join(__dirname, '..', 'seagreen', 'web');
const ORIGIN = 'http://127.0.0.1:9876';
const nowSeconds = () => Math.floor(Date.now() / 1000);

const REGIONS = [
  { id: 'usa', name: 'United States', code: 'USA', gco2_kwh: 384.4, year: 2025, source: 'owid-ember', source_label: 'Our World in Data / Ember', group: 'world' },
  { id: 'egrid-erct', name: 'United States · ERCOT All (ERCT)', code: 'ERCT', gco2_kwh: 334.1, year: 2023, source: 'epa-egrid-2023', source_label: 'U.S. EPA eGRID2023', group: 'us-egrid' },
  { id: 'fra', name: 'France', code: 'FRA', gco2_kwh: 41.4, year: 2025, source: 'owid-ember', source_label: 'Our World in Data / Ember', group: 'world' }
];
const CARBON = {
  id: 'usa', name: 'United States', code: 'USA', gco2_kwh: 384.4, year: 2025, source: 'owid-ember',
  source_label: 'Our World in Data / Ember', source_url: 'https://ourworldindata.org/grapher/carbon-intensity-electricity',
  group: 'world', auto: true, live: false
};
const POWER = { watts: 14.0, key: 'estimate:cpu-package:desktop', source: 'CPU-load model (estimate)', scope: 'CPU package estimate · desktop profile (8–95 W)', kind: 'estimated', profile: 'desktop' };

function proc(pid, appName, cpu, created = 1000) {
  return {
    pid, created, name: appName + '.exe', cpu, memory: 100 * 1024 * 1024, readRate: 0, writeRate: 0,
    exe: `C:\\Apps\\${appName}\\${appName}.exe`, cmd: '', title: '', app: appName, appId: 'app:' + appName,
    company: appName + ' Inc.', category: 'app', runtime: null, protected: false, seagreen: false
  };
}
function group(id, appName, processes, category, overrides = {}) {
  const cpu = processes.reduce((sum, p) => sum + (p.cpu || 0), 0);
  return Object.assign({
    id, name: appName, exe: processes[0].exe, company: processes[0].company, category, runtime: null,
    processes, processCount: processes.length, cpu, memory: processes.length * 100 * 1024 * 1024,
    readRate: 0, writeRate: 0, sessionWh: 0.25, cpuShare: 0.25
  }, overrides);
}
function makeState(apps, extras = {}) {
  const date = nowSeconds();
  return Object.assign({
    version: '3.1.0', selfPid: 9999, active: null, paused: false, error: null,
    settings: { region: 'auto', power_estimate: 'auto' }, sources: {},
    sample: {
      date, cpu: 12.5, memory: 8 * 1024 ** 3, memoryTotal: 16 * 1024 ** 3, power: POWER, battery: null,
      processes: apps.flatMap(a => a.processes), inaccessible: 0, platform: 'Windows', cores: 8, collectionMS: 14
    },
    history: [
      { date: date - 8, cpu: 10, memoryGB: 8, watts: 13, powerKey: POWER.key },
      { date: date - 6, cpu: 20, memoryGB: 8, watts: 15, powerKey: POWER.key },
      { date: date - 4, cpu: 15, memoryGB: 8, watts: 14, powerKey: POWER.key }
    ],
    apps, carbon: { ...CARBON }, job: { running: false, name: null, status: 'No job running', output: '', policy: null },
    footprint: {
      energyWh: 0.5, coveredSeconds: 100, elapsedSeconds: 120, coverage: 0.83, averageWatts: 18,
      carbonGrams: 0.19, carbonRateGramsPerHour: 5.4,
      equivalents: [
        { id: 'phone', label: 'Smartphone charges', value: 0.04, unit: 'charges', note: 'Assumes 12 Wh per full charge.' },
        { id: 'led', label: 'LED bulb hours', value: 0.05, unit: 'hours', note: 'Assumes a 10 W LED bulb.' },
        { id: 'search', label: 'Google searches', value: 1.67, unit: 'searches', note: 'Assumes 0.3 Wh per search (Google disclosure).' },
        { id: 'car', label: 'Miles in a gas car', value: 0.0005, unit: 'miles', note: 'Assumes 404 g CO₂e per mile.' },
        { id: 'tree', label: 'Tree-days', value: 0.003, unit: 'days', note: 'Assumes one mature tree absorbs ~21.8 kg CO₂e per year.' }
      ]
    }
  }, extras);
}

const appOneProcesses = [proc(101, 'App One', 70), { ...proc(102, 'App One', 20, 1001), protected: true }];
const baseApps = [
  group('app:App One', 'App One', appOneProcesses, 'app', { cpuShare: 0.6, cpu: 90 }),
  group('app:App Two', 'App Two', [proc(201, 'App Two', 10, 2000)], 'app', { cpuShare: 0.07 }),
  group('dev:Dev Tool', 'Dev Tool', [proc(301, 'Dev Tool', 4, 3000)], 'dev', { cpuShare: 0.03 }),
  group('agent:Agent Harness', 'Agent Harness', [proc(401, 'Agent Harness', 3, 4000)], 'agent', { cpuShare: 0.02 }),
  group('bg:Background Service', 'Background Service', [proc(501, 'Background Service', 2, 5000)], 'background', { cpuShare: 0.015 }),
  group('sys:System Host', 'System Host', [proc(601, 'System Host', 1, 6000)], 'system', { cpuShare: 0.008 })
];
const makeRecord = (id, title, energyWh, started, ended, extra = {}) => ({
  id, title, notes: '', started, ended, points: [{ date: started, cpu: 20, memoryGB: 8, watts: 14, powerKey: POWER.key }],
  energyWh, coveredSeconds: ended - started, powerKeys: [POWER.key], device: 'device-1',
  completedUnits: 1, unitName: 'task', version: 3, gridRegion: 'United States', gridIntensity: 384.4, ...extra
});

(async () => {
  let state = makeState(baseApps);
  const start = nowSeconds() - 100;
  const records = [makeRecord('rec-after', 'After change', 8, start + 60, start + 120), makeRecord('rec-baseline', 'Baseline', 10, start, start + 60)];
  let posted = [];

  const launchOptions = { headless: true };
  if (process.env.SEAGREEN_CHROME) launchOptions.executablePath = process.env.SEAGREEN_CHROME;
  const browser = await chromium.launch(launchOptions);
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    const failures = [];
    page.on('pageerror', error => failures.push(error.message));
    page.on('console', message => { if (message.type() === 'error') failures.push('console: ' + message.text()); });

    await page.route(ORIGIN + '/**', async route => {
      const request = route.request();
      const url = new URL(request.url());
      const name = url.pathname;
      if (name === '/api/state') return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(state) });
      if (name === '/api/regions') return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ regions: REGIONS, sources: {}, detected: 'usa' }) });
      if (name === '/api/recordings') return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(records) });
      if (name === '/api/settings' && request.method() === 'POST') {
        const body = JSON.parse(request.postData() || '{}');
        posted.push({ path: name, body });
        Object.assign(state.settings, body);
        if (body.region) {
          if (body.region === 'auto') state.carbon = { ...CARBON };
          else {
            const region = REGIONS.find(item => item.id === body.region);
            state.carbon = { ...CARBON, ...region, auto: false, live: false, source_url: 'https://www.epa.gov/egrid/summary-data' };
          }
        }
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ settings: state.settings, carbon: state.carbon }) });
      }
      if (name === '/api/record/start' && request.method() === 'POST') {
        const body = JSON.parse(request.postData() || '{}');
        posted.push({ path: name, body });
        const date = nowSeconds();
        state.active = { id: 'rec-active', title: body.title, notes: body.notes, started: date, ended: date, points: [], energyWh: 0, coveredSeconds: 0, powerKeys: [], device: 'device-1', completedUnits: body.units, unitName: body.unitName, gridIntensity: 384.4, gridRegion: 'United States' };
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(state.active) });
      }
      if (name === '/api/record/finish' && request.method() === 'POST') {
        const finished = state.active;
        state.active = null;
        records.push({ ...finished, ended: finished.started + 30, energyWh: 0.2, coveredSeconds: 30 });
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(finished) });
      }
      if (name.startsWith('/api/')) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true }) });
      const relative = name === '/' ? 'index.html' : name.replace(/^\//, '');
      const file = path.join(ROOT, relative);
      if (!fs.existsSync(file)) return route.fulfill({ status: 404, body: 'missing' });
      return route.fulfill({ status: 200, path: file });
    });

    await page.goto(ORIGIN + '/');
    await page.waitForFunction(() => document.getElementById('cpu-value').textContent !== '—');
    await page.click('nav button[data-page="applications"]');
    await page.waitForSelector('#app-list .app-row:not([hidden])');
    await page.waitForTimeout(200);

    const visibleNames = () => page.locator('#app-list .app-row:not([hidden]) .app-name').allTextContents();
    const visibleCpu = () => page.locator('#app-list .app-row:not([hidden]) .app-cpu').allTextContents();
    assert.deepEqual(await visibleNames(), ['App One', 'App Two']);
    assert.deepEqual(await visibleCpu(), ['90.0%', '10.0%']);
    assert.deepEqual(await page.locator('.tab .count').allTextContents(), ['2', '1', '1', '1', '1', '6']);

    // Live updates keep row order until an explicit refresh.
    const swapped = makeState([
      group('app:App One', 'App One', [{ ...appOneProcesses[0], cpu: 5 }, { ...appOneProcesses[1], cpu: 0 }], 'app', { cpu: 5 }),
      ...baseApps.slice(1)
    ]);
    state = swapped;
    await page.evaluate(() => refresh());
    await page.waitForTimeout(300);
    assert.deepEqual(await visibleNames(), ['App One', 'App Two']);
    assert.deepEqual(await visibleCpu(), ['5.0%', '10.0%']);
    assert.equal(await page.locator('#app-list .app-row:not([hidden])').first().evaluate(node => node === document.querySelector('#app-list .app-row:not([hidden])')), true);

    // Detail panel: identity, protected action, estimates.
    await page.locator('#app-list .app-row:not([hidden])').first().click();
    await page.waitForTimeout(200);
    assert.equal(await page.locator('#app-detail .detail-title h2').textContent(), 'App One');
    assert.equal(await page.locator('#app-detail .process-row').count(), 2);
    assert.equal(await page.locator('#app-detail .process-row').nth(0).locator('button').first().isDisabled(), false);
    assert.equal(await page.locator('#app-detail .process-row').nth(1).locator('button').first().isDisabled(), true);
    assert.match(await page.locator('#app-detail .detail-stats').textContent(), /Wh/);

    // Stopped rows stay until refresh, then are cleared and re-ordered.
    state = makeState(baseApps.slice(1), { settings: state.settings, carbon: state.carbon });
    await page.evaluate(() => refresh());
    await page.waitForTimeout(300);
    assert.equal(await page.locator('#app-list .app-row:not([hidden]).stopped .app-cpu').first().textContent(), 'Stopped');
    assert.equal(await page.locator('#app-detail .process-row button').first().isDisabled(), true);
    await page.click('#refresh-apps');
    await page.waitForTimeout(150);
    assert.deepEqual(await visibleNames(), ['App Two']);
    assert.equal(await page.locator('#app-list .app-name', { hasText: 'App One' }).count(), 0);

    // Tabs, search and sorting over the full set.
    await page.click('.tab[data-filter="agent"]');
    assert.deepEqual(await visibleNames(), ['Agent Harness']);
    await page.click('.tab[data-filter="all"]');
    assert.deepEqual((await visibleNames()).sort(), ['Agent Harness', 'App Two', 'Background Service', 'Dev Tool', 'System Host']);
    await page.fill('#app-search', 'agent');
    assert.deepEqual(await visibleNames(), ['Agent Harness']);
    await page.fill('#app-search', '');
    await page.selectOption('#app-sort', 'name');
    await page.waitForTimeout(150);
    assert.deepEqual(await visibleNames(), ['Agent Harness', 'App Two', 'Background Service', 'Dev Tool', 'System Host']);
    await page.click('#refresh-apps');
    await page.waitForTimeout(100);
    assert.deepEqual(await visibleNames(), ['Agent Harness', 'App Two', 'Background Service', 'Dev Tool', 'System Host']);

    // Footprint: grid data, equivalents, badge, settings round trip.
    await page.click('nav button[data-page="footprint"]');
    await page.waitForTimeout(300);
    assert.equal(await page.locator('#equivalents .eq-card').count(), 5);
    assert.equal(await page.locator('#region-select option[value="egrid-erct"]').count(), 1);
    assert.equal(await page.locator('#region-intensity').textContent(), '384.4');
    await page.selectOption('#region-select', 'egrid-erct');
    await page.waitForTimeout(400);
    assert.equal(posted.some(item => item.path === '/api/settings' && item.body.region === 'egrid-erct'), true);
    assert.equal(await page.locator('#region-intensity').textContent(), '334.1');
    assert.match(await page.locator('#region-meta').textContent(), /eGRID2023/);
    assert.equal(await page.locator('#badge-preview svg').count(), 1);
    assert.match(await page.locator('#badge-markdown').inputValue(), /^!\[Seagreen carbon rate\]\(https:\/\/img\.shields\.io\/badge\//);

    // Experiments: list, comparison gating, recording flow.
    await page.click('nav button[data-page="experiments"]');
    await page.waitForSelector('#recordings-list .record-row');
    assert.equal(await page.locator('#recordings-list .record-row').count(), 2);
    assert.equal(await page.locator('#comparison').isHidden(), true);
    await page.locator('#recordings-list .record-row input[type="checkbox"]').nth(0).check();
    await page.locator('#recordings-list .record-row input[type="checkbox"]').nth(1).check();
    await page.waitForTimeout(150);
    assert.equal(await page.locator('#comparison').isVisible(), true);
    assert.match(await page.locator('#comparison').textContent(), /Energy per task/);
    await page.click('#new-recording');
    await page.waitForSelector('#record-dialog[open]');
    await page.fill('#record-title', 'Render baseline');
    await page.click('#record-form button[type="submit"]');
    await page.waitForTimeout(300);
    assert.equal(posted.some(item => item.path === '/api/record/start' && item.body.title === 'Render baseline'), true);
    assert.equal(await page.locator('#active-recording').isVisible(), true);
    assert.equal(await page.locator('#active-title').textContent(), 'Render baseline');
    await page.click('#finish-recording');
    await page.waitForTimeout(300);
    assert.equal(await page.locator('#recordings-list .record-row').count(), 3);

    // No horizontal overflow at desktop and narrow widths.
    for (const width of [1280, 390]) {
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(120);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, `overflow at ${width}px`);
    }
    assert.deepEqual(failures, []);
    console.log('PASS: stable app rows, live values, grouped detail, stopped rows, filters, footprint settings, badge, recordings, comparison, responsive overflow.');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exit(1); });
