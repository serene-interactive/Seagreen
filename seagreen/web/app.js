'use strict';

/* ---------- Small helpers ---------- */
const $ = id => document.getElementById(id);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const ICONS = {
  overview: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  apps: 'm12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5',
  chart: 'M2 12h4l3-8 5 16 3-8h5',
  leaf: 'M20 3C8 2 2 9 6 16c7 5 15-1 14-13ZM4 21 16 9',
  settings: 'M4 6h16M4 12h16M4 18h16M8 3v6M16 9v6M10 15v6',
  cpu: 'M6 6h12v12H6zM9 9h6v6H9zM9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4',
  memory: 'M4 5h16v14H4zM8 9v6M12 9v6M16 9v6',
  bolt: 'm13 2-9 12h7l-1 8L21 9h-8l0-7Z',
  arrow: 'M5 12h14m-5-5 5 5-5 5',
  record: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 6a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z',
  terminal: 'M3 4h18v16H3zM7 9l3 3-3 3M13 15h4',
  phone: 'M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Zm2 15h4',
  bulb: 'M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5.9 1.2.9 2h5.2c0-.8.3-1.5.9-2A6 6 0 0 0 12 3Z',
  searchglass: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm9 16-4.2-4.2',
  car: 'M5 16a2 2 0 1 0 4 0 2 2 0 0 0-4 0Zm10 0a2 2 0 1 0 4 0 2 2 0 0 0-4 0ZM3 16v-3l2-5h10l4 4h1a1 1 0 0 1 1 1v3h-2M5 16H3m4 0h8',
  tree: 'M12 3 7 10h3l-4 6h12l-4-6h3l-5-7Zm0 13v5',
  copy: 'M9 9h11v12H9zM5 15H3V3h11v2'
};
const EQ_ICONS = { phone: 'phone', led: 'bulb', search: 'searchglass', car: 'car', tree: 'tree' };
const PAGE_META = {
  overview: ['01 —', 'Overview'],
  applications: ['02 —', 'Applications'],
  footprint: ['03 —', 'Footprint'],
  experiments: ['04 —', 'Experiments'],
  efficiency: ['05 —', 'Efficiency'],
  measurement: ['06 —', 'Measurement']
};
const CATEGORY_LABELS = { app: 'Application', background: 'Background', dev: 'Developer', agent: 'Agent', system: 'System' };

function svgIcon(name, cls) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  if (cls) svg.classList.add(cls);
  const path = document.createElementNS(svg.namespaceURI, 'path');
  path.setAttribute('d', ICONS[name] || ICONS.terminal);
  svg.append(path);
  return svg;
}

function mountIcons(root = document) {
  $$('[data-icon]', root).forEach(element => {
    if (!element.firstChild) element.append(svgIcon(element.dataset.icon));
    element.removeAttribute('data-icon');
  });
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function fmt(value, digits = 1) {
  return (value === null || value === undefined || !Number.isFinite(Number(value))) ? '—' : Number(value).toFixed(digits);
}
function fmtAuto(value) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
  const number = Number(value);
  if (number === 0) return '0';
  if (Math.abs(number) >= 1000) return Math.round(number).toLocaleString();
  if (Math.abs(number) >= 100) return number.toFixed(0);
  if (Math.abs(number) >= 10) return number.toFixed(1);
  if (Math.abs(number) >= 1) return number.toFixed(2);
  return number.toFixed(3);
}
function bytesText(bytes) {
  if (bytes === null || bytes === undefined || !Number.isFinite(Number(bytes))) return '—';
  const number = Number(bytes);
  if (number >= 1024 ** 3) return (number / 1024 ** 3).toFixed(1) + ' GB';
  return (number / 1024 ** 2).toFixed(1) + ' MB';
}
function durationText(seconds) {
  const total = Math.max(0, Math.floor(seconds || 0));
  const h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), s = total % 60;
  if (h > 0) return `${h}h ${String(m).padStart(2, '0')}m`;
  return `${m}m ${String(s).padStart(2, '0')}s`;
}
function dateText(epochSeconds) {
  if (!Number.isFinite(Number(epochSeconds))) return '—';
  return new Date(epochSeconds * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}
function initials(name) {
  const cleaned = String(name || '?').replace(/[^\p{L}\p{N} ]+/gu, ' ').trim();
  const parts = cleaned.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return (parts[0] || '?').slice(0, 2).toUpperCase();
}
function tintMonogram(node, name) {
  let hash = 0;
  for (const ch of String(name || '')) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  const hue = 128 + (hash % 48);
  node.style.background = `hsl(${hue} 34% 90%)`;
  node.style.color = `hsl(${hue} 38% 25%)`;
}
function monogramNode(name) {
  const node = el('span', initials(name), 'monogram');
  tintMonogram(node, name);
  return node;
}

/* ---------- Token & API ---------- */
let token = sessionStorage.getItem('seagreen-access') || '';
if (location.hash.length > 30) {
  token = location.hash.slice(1);
  sessionStorage.setItem('seagreen-access', token);
  history.replaceState(null, '', location.pathname);
}

async function api(path, body, blob = false) {
  const options = { headers: { Authorization: 'Bearer ' + token }, cache: 'no-store' };
  if (body !== undefined) {
    options.method = 'POST';
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  const response = await fetch('/api/' + path, options);
  if (!response.ok) {
    let data;
    try { data = await response.json(); } catch { data = { error: 'Local request failed.' }; }
    throw Error(data.error || 'Local request failed.');
  }
  return blob ? response.blob() : response.json();
}

function notice(message, isError = false) {
  const node = $('notice');
  node.textContent = message || '';
  node.hidden = !message;
  node.classList.toggle('error', !!isError);
}

function toast(message) {
  const node = el('div', message, 'toast');
  $('toast-root').append(node);
  setTimeout(() => node.remove(), 3600);
}

async function action(fn) {
  try {
    notice('');
    await fn();
    await refresh(true);
  } catch (error) {
    notice(error.message, true);
  }
}

function ask(title, body, label = 'Confirm', danger = true) {
  return new Promise(resolve => {
    const dialog = $('confirm-dialog');
    $('confirm-title').textContent = title;
    $('confirm-body').textContent = body;
    const ok = $('confirm-ok');
    ok.textContent = label;
    ok.classList.toggle('danger', !!danger);
    let answered = false;
    const finish = value => {
      if (answered) return;
      answered = true;
      dialog.close();
      resolve(value);
    };
    ok.onclick = () => finish(true);
    $('confirm-cancel').onclick = () => finish(false);
    dialog.onclose = () => { if (!answered) { answered = true; resolve(false); } };
    dialog.showModal();
  });
}

/* ---------- Global state ---------- */
let state = null;
let regionsData = null;
let records = [];
let recordsLoaded = false;
let comparisons = new Set();
let page = 'overview';
let chartMetric = 'cpu';
let chartGeometry = null;
let refreshInFlight = false;

let appFilter = 'app';
let reorderApps = true;
let appOrder = [];
const appRows = new Map();
const lastApps = new Map();
let currentApps = new Map();
let selectedApp = null;
let selectedProcessKey = null;
let detailMetric = 'cpu';
let detailSignature = '';
let detailRefs = null;

function processKeyOf(process) {
  return `${process.pid}:${process.created}`;
}

/* ---------- Navigation & connection ---------- */
function setConnection(text, cls) {
  const status = $('connection');
  status.replaceChildren(el('i'), document.createTextNode(text));
  status.className = 'status' + (cls ? ' ' + cls : '');
}

function go(next) {
  page = next;
  $$('.page').forEach(section => { section.hidden = section.id !== page; });
  $$('nav button').forEach(button => button.classList.toggle('selected', button.dataset.page === page));
  const meta = PAGE_META[page] || ['', page];
  $('page-kicker').textContent = meta[0];
  $('page-title').textContent = meta[1];
  if (page === 'overview' && state) renderOverview();
  if (page === 'applications' && state) renderApplications();
  if (page === 'footprint' && state) renderFootprint();
  if (page === 'experiments') { renderExperimentState(); loadRecords().catch(e => notice(e.message, true)); }
  if (page === 'efficiency' && state) renderEfficiency();
  if (page === 'measurement' && state) renderMeasurement();
  if (window.scrollY > 0) window.scrollTo({ top: 0, behavior: 'instant' });
}

/* ---------- Refresh & render ---------- */
function statePath() {
  const params = [];
  if (selectedApp) params.push('app=' + encodeURIComponent(selectedApp));
  if (selectedProcessKey) params.push('process=' + encodeURIComponent(selectedProcessKey));
  return 'state' + (params.length ? '?' + params.join('&') : '');
}

let refreshTicket = 0;
async function refresh(force = false) {
  if (refreshInFlight && !force) return;
  refreshInFlight = true;
  const ticket = ++refreshTicket;
  try {
    const nextState = await api(statePath());
    if (ticket !== refreshTicket) return;
    state = nextState;
    if (!regionsData) loadRegions().catch(() => {});
    render();
  } catch (error) {
    if (ticket !== refreshTicket) return;
    setConnection('Disconnected', 'offline');
    notice(error.message, true);
  } finally {
    if (ticket === refreshTicket) refreshInFlight = false;
  }
}

async function loadRegions() {
  regionsData = await api('regions');
  populateRegionSelect();
  if (state && page === 'footprint') renderFootprint();
}

function render() {
  if (!state) return;
  const version = state.version || '';
  if (version) {
    $('sidebar-version').textContent = 'v' + version;
    $('footer-version').textContent = version;
    $('measurement-version').textContent = version;
  }
  if (state.paused) setConnection('Monitoring paused', 'paused');
  else setConnection('Local monitoring · every 2 seconds', '');
  const recordButton = $('record-button');
  const label = state.active ? 'Recording in progress' : 'Record session';
  const currentLabel = recordButton.lastChild ? recordButton.lastChild.textContent : '';
  if (currentLabel !== label) recordButton.replaceChildren(svgIcon('record'), document.createTextNode(label));
  recordButton.classList.toggle('recording', !!state.active);
  if (state.error && $('notice').hidden) notice(state.error, true);
  if (page === 'overview') renderOverview();
  else if (page === 'applications') renderApplications();
  else if (page === 'footprint') renderFootprint();
  else if (page === 'experiments') renderExperimentState();
  else if (page === 'efficiency') renderEfficiency();
  else if (page === 'measurement') renderMeasurement();
}

/* ---------- Overview ---------- */
function powerKindText(power) {
  if (!power) return 'No power reading';
  return (power.kind === 'measured' ? 'Measured' : 'Estimated') + ' · ' + (power.source || '');
}
function topApps() {
  return (state.apps || []).filter(group => group.category !== 'system' && !(group.processes || []).every(process => process.seagreen));
}
function renderOverview() {
  const sample = state.sample;
  const footprint = state.footprint || {};
  const carbon = state.carbon || {};
  $('cpu-value').textContent = sample ? fmt(sample.cpu) : '—';
  $('cpu-detail').textContent = sample ? `All logical cores · ${sample.cores} logical cores observed` : 'All logical cores · observed counters';
  $('memory-value').textContent = sample ? fmt(sample.memory / 1024 ** 3, 1) : '—';
  $('memory-detail').textContent = sample ? `of ${fmt(sample.memoryTotal / 1024 ** 3, 1)} GB total · total minus available` : 'Total minus available memory';

  const power = sample && sample.power;
  $('power-value').textContent = power ? fmt(power.watts, 1) : '—';
  const kind = $('power-kind');
  kind.hidden = !power;
  if (power) {
    kind.textContent = power.kind === 'measured' ? 'Measured' : 'Estimated';
    kind.className = 'chip ' + (power.kind === 'measured' ? 'measured' : 'estimated');
    $('power-scope').textContent = power.scope || power.source;
    $('power-scope').title = power.source || '';
  } else {
    $('power-scope').textContent = 'No power source — see Footprint → Power source';
    $('power-scope').title = '';
  }

  const rate = footprint.carbonRateGramsPerHour;
  $('carbon-rate-value').textContent = rate === null || rate === undefined ? '—' : fmt(rate, 1);
  $('carbon-rate-detail').textContent = carbon.name
    ? `${carbon.name}${carbon.year ? ' · ' + carbon.year : ''} · ${fmt(carbon.gco2_kwh, 0)} g CO₂e/kWh${carbon.live ? ' · live' : ''}`
    : 'Based on the selected grid region';

  const energy = footprint.energyWh || 0;
  $('session-energy').textContent = fmtAuto(energy);
  $('session-carbon').textContent = fmtAuto(footprint.carbonGrams || 0);
  const coveragePct = Math.round((footprint.coverage || 0) * 100);
  $('session-meta').textContent = (footprint.elapsedSeconds || 0) < 1
    ? 'Collecting the first readings…'
    : `${coveragePct}% power coverage · ${durationText(footprint.elapsedSeconds)} elapsed · ${power ? (power.kind === 'measured' ? 'measured' : 'estimated') + ' power' : 'no power source'}`;

  const mini = $('session-equivalents');
  mini.replaceChildren();
  (footprint.equivalents || []).slice(0, 3).forEach(item => {
    const row = el('li');
    row.append(el('span', item.label));
    const value = el('strong', `${fmtAuto(item.value)} ${item.unit}`);
    row.append(value);
    mini.append(row);
  });

  const apps = topApps().slice(0, 4);
  const top = $('top-apps');
  top.replaceChildren();
  if (!apps.length) {
    top.append(el('p', 'No application data yet.', 'subtle'));
  } else {
    apps.forEach(app => {
      const row = el('div', undefined, 'mini-row');
      row.append(monogramNode(app.name));
      const info = el('div', undefined, 'mini-info');
      info.append(el('strong', app.name));
      const meta = app.company || (app.exe ? app.exe.split(/[\\/]/).pop() : '') || (app.category || '');
      info.append(el('small', `${meta} · ${app.processCount || (app.processes || []).length} process${(app.processCount || 1) === 1 ? '' : 'es'}`));
      row.append(info);
      row.append(el('span', app.cpu === null || app.cpu === undefined ? '—' : fmt(app.cpu, 1) + '%', 'mini-value'));
      top.append(row);
    });
  }

  if (state.active) {
    $('insight-title').textContent = 'A recording is running.';
    $('insight-body').textContent = 'Keep the workload consistent, then finish the session in Experiments to compare it later.';
  } else if (sample && sample.cpu !== undefined && sample.cpu !== null && sample.cpu > 70) {
    $('insight-title').textContent = 'There is substantial work in progress.';
    $('insight-body').textContent = 'Check which applications are busy. High CPU may be useful work; it does not by itself mean energy is being wasted.';
  } else if (power && power.kind === 'estimated') {
    $('insight-title').textContent = 'Know which numbers are estimates.';
    $('insight-body').textContent = 'This device has no live hardware power counter, so power is modelled from CPU load. Record a workload to compare runs under the same model.';
  } else {
    $('insight-title').textContent = 'Start with a baseline.';
    $('insight-body').textContent = 'Record a typical task before changing its settings. Repeat the same task afterwards to compare runtime, resource use and available energy data.';
  }
  $('platform-tag').textContent = sample ? `${sample.platform} · ${sample.cores} logical cores` : 'Local monitoring';
  drawChart();
}

/* ---------- Chart ---------- */
function niceMax(value) {
  if (!Number.isFinite(value) || value <= 0) return 1;
  const power = Math.pow(10, Math.floor(Math.log10(value)));
  const fraction = value / power;
  const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
  return nice * power;
}
function chartSeries() {
  const points = state.history || [];
  const intensity = (state.carbon && state.carbon.gco2_kwh) || 0;
  return points.map(point => {
    let value = null;
    if (chartMetric === 'cpu') value = point.cpu;
    else if (chartMetric === 'power') value = point.watts;
    else value = point.watts === null || point.watts === undefined ? null : point.watts * intensity;
    return { date: point.date, value, key: chartMetric === 'cpu' ? null : point.powerKey };
  });
}
function setChartControls() {
  [['chart-cpu', 'cpu'], ['chart-power', 'power'], ['chart-carbon', 'carbon']].forEach(([id, metric]) => {
    const button = $(id);
    const active = chartMetric === metric;
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
}
function drawChart() {
  const canvas = $('history-chart');
  if (!canvas || !state) return;
  setChartControls();
  const carbon = state.carbon || {};
  const power = state.sample && state.sample.power;
  if (chartMetric === 'cpu') {
    $('chart-caption').textContent = 'System utilization, sampled every two seconds';
    canvas.setAttribute('aria-label', 'System CPU history, percent of all cores');
  } else if (chartMetric === 'power') {
    $('chart-caption').textContent = power ? `${power.kind === 'measured' ? 'Measured' : 'Estimated'} power · ${power.source}` : 'Power history in watts';
    canvas.setAttribute('aria-label', 'Power history in watts');
  } else {
    $('chart-caption').textContent = `Carbon rate in g CO₂e/h · ${carbon.name || 'current grid region'}`;
    canvas.setAttribute('aria-label', 'Carbon rate history in grams CO2e per hour');
  }
  const box = canvas.getBoundingClientRect();
  if (!box.width || !box.height) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(box.width * dpr);
  canvas.height = Math.round(box.height * dpr);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = box.width, h = box.height;
  ctx.clearRect(0, 0, w, h);
  const series = chartSeries();
  const valid = series.filter(point => point.value !== null && point.value !== undefined && Number.isFinite(point.value));
  const empty = valid.length === 0;
  $('chart-empty').hidden = !empty;
  if (empty) {
    chartGeometry = null;
    $('chart-tooltip').hidden = true;
    return;
  }
  const left = 42, right = 10, top = 12, bottom = 24;
  const end = (state.sample && state.sample.date) || Math.max(...series.map(p => p.date));
  const earliest = Math.min(...series.map(p => p.date));
  const span = Math.max(12, Math.min(300, end - earliest + 1));
  const start = end - span;
  const maxRaw = Math.max(...valid.map(point => point.value));
  const yMax = chartMetric === 'cpu' ? 100 : niceMax(maxRaw * 1.25 || 1);
  const x = time => left + ((time - start) / span) * (w - left - right);
  const y = value => top + (1 - value / yMax) * (h - top - bottom);

  ctx.font = '10px "DM Sans", system-ui, sans-serif';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const py = top + ((h - top - bottom) * i) / 4;
    ctx.strokeStyle = 'rgba(206, 211, 197, 0.7)';
    ctx.beginPath(); ctx.moveTo(left, py); ctx.lineTo(w - right, py); ctx.stroke();
    ctx.fillStyle = '#64766b';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.fillText(fmtAuto(yMax * (1 - i / 4)), left - 7, py);
  }
  ctx.textAlign = 'center';
  ctx.textBaseline = 'bottom';
  const tickOptions = span <= 90 ? { hour: '2-digit', minute: '2-digit', second: '2-digit' } : { hour: '2-digit', minute: '2-digit' };
  for (let i = 0; i <= 4; i++) {
    const stamp = start + (span * i) / 4;
    ctx.textAlign = i === 0 ? 'left' : i === 4 ? 'right' : 'center';
    ctx.fillText(new Date(stamp * 1000).toLocaleTimeString([], tickOptions), x(stamp), h - 4);
  }

  const visible = series.filter(point => point.date >= start && point.value !== null && point.value !== undefined && Number.isFinite(point.value));
  const segments = [];
  let segment = [];
  let previous = null;
  for (const point of visible) {
    let breakSegment = !previous || (point.date - previous.date) > 15 || (chartMetric !== 'cpu' && point.key !== previous.key);
    if (breakSegment && segment.length) { segments.push(segment); segment = []; }
    segment.push(point);
    previous = point;
  }
  if (segment.length) segments.push(segment);

  segments.forEach(points => {
    if (points.length === 1) {
      ctx.beginPath();
      ctx.arc(x(points[0].date), y(points[0].value), 2.5, 0, Math.PI * 2);
      ctx.fillStyle = '#216950';
      ctx.fill();
      return;
    }
    const fillPath = new Path2D();
    fillPath.moveTo(x(points[0].date), y(0));
    points.forEach(point => fillPath.lineTo(x(point.date), y(point.value)));
    fillPath.lineTo(x(points[points.length - 1].date), y(0));
    fillPath.closePath();
    const gradient = ctx.createLinearGradient(0, top, 0, h - bottom);
    gradient.addColorStop(0, 'rgba(33, 105, 80, 0.18)');
    gradient.addColorStop(1, 'rgba(33, 105, 80, 0.01)');
    ctx.fillStyle = gradient;
    ctx.fill(fillPath);
    ctx.beginPath();
    points.forEach((point, index) => {
      const px = x(point.date), py = y(point.value);
      if (index === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.strokeStyle = '#216950';
    ctx.lineWidth = 2;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.stroke();
  });
  chartGeometry = { left, right, top, bottom, w, h, start, end, yMax, points: visible.map(point => ({ x: x(point.date), y: y(point.value), point })) };
}
function onChartMove(event) {
  if (!chartGeometry) return;
  const canvas = $('history-chart');
  const rect = canvas.getBoundingClientRect();
  const px = event.clientX - rect.left;
  const geometry = chartGeometry;
  if (px < geometry.left - 8 || px > geometry.w - geometry.right + 8) { $('chart-tooltip').hidden = true; return; }
  let nearest = geometry.points[0];
  for (const point of geometry.points) if (Math.abs(point.x - px) < Math.abs(nearest.x - px)) nearest = point;
  if (!nearest) return;
  const unit = chartMetric === 'cpu' ? '%' : chartMetric === 'power' ? 'W' : 'g CO₂e/h';
  const tooltip = $('chart-tooltip');
  tooltip.textContent = `${fmtAuto(nearest.point.value)} ${unit} · ${new Date(nearest.point.date * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}`;
  tooltip.hidden = false;
  tooltip.style.left = Math.min(geometry.w - 70, Math.max(60, nearest.x)) + 'px';
  tooltip.style.top = Math.max(24, nearest.y) + 'px';
}

/* ---------- Applications ---------- */
function isSelfGroup(group) {
  return (group.processes || []).length > 0 && group.processes.every(process => process.seagreen);
}
function appMatchesFilter(group, query) {
  if (appFilter !== 'all' && group.category !== appFilter) return false;
  if (!query) return true;
  const haystack = [group.name, group.company, group.exe, ...(group.processes || []).map(p => p.name)].join(' ').toLowerCase();
  return haystack.includes(query);
}
function compareApps(a, b, sort) {
  if (sort === 'name') return a.name.localeCompare(b.name);
  if (sort === 'memory') return (b.memory || 0) - (a.memory || 0) || a.name.localeCompare(b.name);
  if (sort === 'io') return (((b.readRate || 0) + (b.writeRate || 0)) - ((a.readRate || 0) + (a.writeRate || 0))) || a.name.localeCompare(b.name);
  return ((b.cpu ?? -1) - (a.cpu ?? -1)) || a.name.localeCompare(b.name);
}
function appRowFor(id) {
  if (appRows.has(id)) return appRows.get(id).row;
  const row = document.createElement('button');
  row.type = 'button';
  row.className = 'app-row';
  const main = el('span', undefined, 'app-main');
  const monogram = el('span', '', 'monogram');
  const text = el('span', undefined, 'app-text');
  const name = el('span', undefined, 'app-name');
  const meta = el('span', undefined, 'app-meta');
  text.append(name); text.append(meta);
  main.append(monogram); main.append(text);
  const memory = el('span', '—', 'app-stat');
  const io = el('span', '—', 'app-stat');
  const cpuWrap = el('span', undefined, 'app-stat');
  const cpu = el('span', '—', 'app-cpu');
  cpuWrap.append(cpu);
  row.append(main, memory, io, cpuWrap);
  row.addEventListener('click', () => {
    if (selectedApp === id) return;
    selectedApp = id;
    selectedProcessKey = null;
    detailSignature = '';
    renderApplications();
    refresh(true);
  });
  appRows.set(id, { row, monogram, name, meta, memory, io, cpu });
  return row;
}
function renderApplications() {
  if (!state) return;
  const sample = state.sample;
  currentApps = new Map();
  (state.apps || []).forEach(group => { if (!isSelfGroup(group)) currentApps.set(group.id, group); });
  currentApps.forEach((group, id) => lastApps.set(id, group));
  const sort = $('app-sort').value;
  if (reorderApps) {
    appRows.forEach(entry => entry.row.remove());
    appRows.clear();
    appOrder = [...currentApps.keys()].sort((a, b) => compareApps(currentApps.get(a), currentApps.get(b), sort));
    for (const id of [...lastApps.keys()]) if (!currentApps.has(id)) lastApps.delete(id);
    appOrder = appOrder.filter(id => currentApps.has(id));
    reorderApps = false;
  } else {
    for (const id of currentApps.keys()) if (!appOrder.includes(id)) appOrder.push(id);
    appOrder = appOrder.filter(id => currentApps.has(id) || lastApps.has(id));
    const known = new Set(appOrder);
    [...currentApps.keys()].filter(id => !known.has(id)).sort((a, b) => compareApps(currentApps.get(a), currentApps.get(b), sort)).forEach(id => appOrder.push(id));
  }

  const counts = { app: 0, background: 0, dev: 0, agent: 0, system: 0, all: currentApps.size };
  currentApps.forEach(group => { if (counts[group.category] !== undefined) counts[group.category]++; });
  $$('.tab').forEach(tab => {
    const key = tab.dataset.filter;
    const badge = tab.querySelector('.count');
    if (badge) badge.textContent = counts[key] ?? 0;
    const active = key === appFilter;
    tab.classList.toggle('selected', active);
    tab.setAttribute('aria-selected', active ? 'true' : 'false');
  });

  const list = $('app-list');
  const query = $('app-search').value.trim().toLowerCase();
  let shown = 0;
  appOrder.forEach(id => {
    const current = currentApps.get(id);
    const app = current || lastApps.get(id);
    if (!app) return;
    const row = appRowFor(id);
    if (row.parentNode !== list) list.append(row);
    const entry = appRows.get(id);
    const visible = appMatchesFilter(app, query);
    row.hidden = !visible;
    if (visible) shown++;
    row.classList.toggle('selected', id === selectedApp);
    row.classList.toggle('stopped', !current);
    entry.monogram.textContent = initials(app.name);
    tintMonogram(entry.monogram, app.name);
    if (entry.name.textContent !== app.name) entry.name.textContent = app.name;
    const processCount = app.processCount || (app.processes || []).length;
    const publisher = app.company || (app.exe ? app.exe.split(/[\\/]/).pop() : '') || 'Local';
    const greenCount = current ? app.processes.filter(p => p.green).length : 0;
    const metaText = current
      ? `${publisher} · ${processCount} process${processCount === 1 ? '' : 'es'}${greenCount ? ' · Green mode' + (greenCount > 1 ? ' ×' + greenCount : '') : ''}`
      : 'Stopped · refresh list to clear';
    entry.meta.textContent = metaText;
    entry.memory.textContent = current ? bytesText(app.memory) : '—';
    const ioBytes = current ? ((app.readRate || 0) + (app.writeRate || 0)) : null;
    entry.io.textContent = current && (app.readRate !== null || app.writeRate !== null) ? fmt(ioBytes / 1024, 0) + ' KB/s' : '—';
    const cpuValue = current ? app.cpu : null;
    const validCpu = cpuValue !== null && cpuValue !== undefined && Number.isFinite(cpuValue);
    entry.cpu.textContent = current ? (validCpu ? fmt(cpuValue, 1) + '%' : '—') : 'Stopped';
    if (validCpu) {
      const load = Math.min(100, Math.max(0, cpuValue)) / 100;
      entry.cpu.style.backgroundColor = `hsl(${145 - 110 * load} 55% 40% / 0.12)`;
    } else {
      entry.cpu.style.backgroundColor = 'transparent';
    }
  });
  $('app-empty').hidden = shown !== 0;
  $('apps-note').textContent = sample
    ? `${shown} shown · ${sample.inaccessible} process${sample.inaccessible === 1 ? '' : 'es'} could not be read. Values update live; rows stay in place. Refresh list to sort again and clear stopped apps.`
    : 'Collecting the first sample…';

  renderApplicationDetail();
}

function buildDetailPlaceholder() {
  const box = $('app-detail');
  const wrap = el('div', undefined, 'detail-placeholder');
  const icon = el('span', undefined, 'metric-icon');
  icon.append(svgIcon('apps'));
  wrap.append(icon);
  wrap.append(el('h2', 'Select an application'));
  wrap.append(el('p', 'Choose an app row to inspect its processes, live telemetry graph, estimated share of energy and actions. Select a process row inside to chart and manage that process.', 'subtle'));
  box.replaceChildren(wrap);
  detailRefs = null;
}
function statTile(label) {
  const tile = el('div', undefined, 'detail-stat');
  tile.append(el('span', label, 'stat-label'));
  const value = el('strong', '—');
  const note = el('small', '');
  tile.append(value); tile.append(note);
  return { tile, value, note };
}
const DETAIL_METRICS = {
  cpu: { label: 'CPU', value: point => point.cpu, format: value => fmtAuto(value) + '%' },
  power: { label: 'Power', value: point => point.watts, format: value => fmtAuto(value) + ' W' },
  memory: { label: 'Memory', value: point => point.memory === null || point.memory === undefined ? null : point.memory / 1024 ** 3, format: value => fmtAuto(value) + ' GB' }
};

function detailHistoryPoints() {
  if (selectedProcessKey) {
    const history = state.processHistory;
    if (history && history.key === selectedProcessKey) return history.points || [];
    return [];
  }
  const history = state.appHistory;
  if (history && history.id === selectedApp) return history.points || [];
  return [];
}
function drawDetailChart() {
  if (!detailRefs || !detailRefs.chartCanvas || !state) return;
  const refs = detailRefs;
  Object.entries(refs.metricButtons).forEach(([key, button]) => {
    const active = key === detailMetric;
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
  const meta = DETAIL_METRICS[detailMetric];
  const series = detailHistoryPoints().map(point => ({ date: point.date, value: meta.value(point) }))
    .filter(point => point.value !== null && point.value !== undefined && Number.isFinite(point.value));
  const canvas = refs.chartCanvas;
  const box = canvas.getBoundingClientRect();
  if (!box.width || !box.height) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(box.width * dpr);
  canvas.height = Math.round(box.height * dpr);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = box.width, h = box.height;
  ctx.clearRect(0, 0, w, h);
  refs.chartEmpty.hidden = series.length > 0;
  if (!series.length) {
    refs.chartStats.textContent = 'Samples appear here every two seconds while this item is running.';
    refs.chartGeometry = null;
    refs.chartTooltip.hidden = true;
    return;
  }
  const average = series.reduce((sum, point) => sum + point.value, 0) / series.length;
  const peak = Math.max(...series.map(point => point.value));
  refs.chartStats.textContent = `now ${meta.format(series[series.length - 1].value)} · avg ${meta.format(average)} · peak ${meta.format(peak)}`;
  const left = 36, right = 6, top = 10, bottom = 20;
  const end = (state.sample && state.sample.date) || Math.max(...series.map(point => point.date));
  const earliest = Math.min(...series.map(point => point.date));
  const span = Math.max(12, Math.min(300, end - earliest + 1));
  const start = end - span;
  const maxRaw = Math.max(...series.map(point => point.value));
  const yMax = niceMax(maxRaw * 1.25 || 1);
  const x = time => left + ((time - start) / span) * (w - left - right);
  const y = value => top + (1 - value / yMax) * (h - top - bottom);
  ctx.font = '9.5px "DM Sans", system-ui, sans-serif';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 3; i++) {
    const py = top + ((h - top - bottom) * i) / 3;
    ctx.strokeStyle = 'rgba(206, 211, 197, 0.65)';
    ctx.beginPath(); ctx.moveTo(left, py); ctx.lineTo(w - right, py); ctx.stroke();
    ctx.fillStyle = '#64766b';
    ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    ctx.fillText(fmtAuto(yMax * (1 - i / 3)), left - 5, py);
  }
  ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
  const tickOptions = span <= 90 ? { hour: '2-digit', minute: '2-digit', second: '2-digit' } : { hour: '2-digit', minute: '2-digit' };
  for (let i = 0; i <= 2; i++) {
    const stamp = start + (span * i) / 2;
    ctx.textAlign = i === 0 ? 'left' : i === 2 ? 'right' : 'center';
    ctx.fillText(new Date(stamp * 1000).toLocaleTimeString([], tickOptions), x(stamp), h - 3);
  }
  ctx.textAlign = 'center';
  const visible = series.filter(point => point.date >= start);
  const segments = [];
  let segment = [], previous = null;
  for (const point of visible) {
    if (!previous || point.date - previous.date > 15) { if (segment.length) segments.push(segment); segment = []; }
    segment.push(point);
    previous = point;
  }
  if (segment.length) segments.push(segment);
  segments.forEach(points => {
    if (points.length === 1) {
      ctx.beginPath();
      ctx.arc(x(points[0].date), y(points[0].value), 2.2, 0, Math.PI * 2);
      ctx.fillStyle = '#216950';
      ctx.fill();
      return;
    }
    const fill = new Path2D();
    fill.moveTo(x(points[0].date), y(0));
    points.forEach(point => fill.lineTo(x(point.date), y(point.value)));
    fill.lineTo(x(points[points.length - 1].date), y(0));
    fill.closePath();
    const gradient = ctx.createLinearGradient(0, top, 0, h - bottom);
    gradient.addColorStop(0, 'rgba(33, 105, 80, 0.16)');
    gradient.addColorStop(1, 'rgba(33, 105, 80, 0.01)');
    ctx.fillStyle = gradient;
    ctx.fill(fill);
    ctx.beginPath();
    points.forEach((point, index) => {
      const px = x(point.date), py = y(point.value);
      if (index === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.strokeStyle = '#216950';
    ctx.lineWidth = 1.8;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.stroke();
  });
  refs.chartGeometry = { left, right, top, bottom, w, h, points: visible.map(point => ({ x: x(point.date), y: y(point.value), point })) };
}
function detailChartMove(event) {
  if (!detailRefs || !detailRefs.chartGeometry) return;
  const canvas = detailRefs.chartCanvas, geometry = detailRefs.chartGeometry, tooltip = detailRefs.chartTooltip;
  const rect = canvas.getBoundingClientRect();
  const px = event.clientX - rect.left;
  if (px < geometry.left - 8 || px > geometry.w - geometry.right + 8) { tooltip.hidden = true; return; }
  let nearest = geometry.points[0];
  for (const point of geometry.points) if (Math.abs(point.x - px) < Math.abs(nearest.x - px)) nearest = point;
  if (!nearest) return;
  const meta = DETAIL_METRICS[detailMetric];
  tooltip.textContent = `${meta.format(nearest.point.value)} · ${new Date(nearest.point.date * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}`;
  tooltip.hidden = false;
  tooltip.style.left = Math.min(geometry.w - 60, Math.max(50, nearest.x)) + 'px';
  tooltip.style.top = Math.max(20, nearest.y) + 'px';
}
function setDetailMetric(metric) {
  detailMetric = metric;
  drawDetailChart();
}
function selectProcess(processKey) {
  selectedProcessKey = selectedProcessKey === processKey ? null : processKey;
  detailSignature = '';
  renderApplications();
  refresh(true);
}

function buildApplicationDetail(app, live) {
  const box = $('app-detail');
  box.replaceChildren();
  const head = el('div', undefined, 'detail-head');
  const mono = monogramNode(app.name);
  head.append(mono);
  const title = el('div', undefined, 'detail-title');
  const h2 = el('h2', app.name);
  const sub = el('p', (app.company || '') + (app.company && app.exe ? ' · ' : '') + (app.exe ? app.exe.split(/[\\/]/).pop() : ''), 'detail-sub');
  title.append(h2); title.append(sub);
  head.append(title);
  box.append(head);

  const tags = el('div', undefined, 'tag-row');
  tags.append(el('span', CATEGORY_LABELS[app.category] || app.category || 'Process', 'chip'));
  if (app.runtime) tags.append(el('span', app.runtime, 'chip'));
  if (!live) tags.append(el('span', 'Stopped', 'chip'));
  const greenCount = app.processes.filter(p => p.green).length;
  if (greenCount) tags.append(el('span', greenCount === 1 ? 'Green mode' : `Green mode ×${greenCount}`, 'chip green-mode'));
  tags.append(el('span', `${app.processCount || app.processes.length} process${(app.processCount || 1) === 1 ? '' : 'es'}`, 'chip'));
  box.append(tags);
  if (app.exe) box.append(el('p', app.exe, 'detail-path'));

  const refs = {};
  const sel = selectedProcessKey ? app.processes.find(p => processKeyOf(p) === selectedProcessKey) : null;
  const chartCard = el('div', undefined, 'detail-chart-card');
  const chartHead = el('div', undefined, 'detail-chart-head');
  const chartInfo = el('div', undefined, 'detail-chart-title');
  chartInfo.append(el('strong', sel ? 'Process telemetry' : 'Application telemetry'));
  chartInfo.append(el('span', sel ? `${sel.name} · PID ${sel.pid} · last 5 minutes` : `${app.name} · last 5 minutes`, 'subtle'));
  chartHead.append(chartInfo);
  const segments = el('div', undefined, 'segmented small');
  segments.setAttribute('role', 'group');
  segments.setAttribute('aria-label', 'Telemetry metric');
  const metricButtons = {};
  ['cpu', 'power', 'memory'].forEach(key => {
    const button = el('button', DETAIL_METRICS[key].label);
    button.type = 'button';
    button.addEventListener('click', () => setDetailMetric(key));
    metricButtons[key] = button;
    segments.append(button);
  });
  chartHead.append(segments);
  chartCard.append(chartHead);
  const chartWrap = el('div', undefined, 'detail-chart-wrap');
  const canvas = document.createElement('canvas');
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label', sel ? `Live telemetry for ${sel.name}` : `Live telemetry for ${app.name}`);
  const tooltip = el('div', undefined, 'chart-tooltip');
  tooltip.hidden = true;
  const empty = el('div', undefined, 'chart-empty small');
  empty.hidden = true;
  empty.textContent = 'Collecting live samples…';
  chartWrap.append(canvas, tooltip, empty);
  chartCard.append(chartWrap);
  const foot = el('div', undefined, 'detail-chart-foot');
  if (sel) {
    const back = el('button', '← Back to application', 'link-btn detail-back');
    back.type = 'button';
    back.addEventListener('click', () => {
      selectedProcessKey = null;
      detailSignature = '';
      renderApplications();
      refresh(true);
    });
    foot.append(back);
  }
  const statsLine = el('p', '', 'detail-chart-stats');
  foot.append(statsLine);
  chartCard.append(foot);
  canvas.addEventListener('mousemove', detailChartMove);
  canvas.addEventListener('mouseleave', () => { tooltip.hidden = true; });
  refs.chartCanvas = canvas;
  refs.chartTooltip = tooltip;
  refs.chartEmpty = empty;
  refs.chartStats = statsLine;
  refs.metricButtons = metricButtons;
  refs.chartGeometry = null;
  box.append(chartCard);

  const stats = el('div', undefined, 'detail-stats');
  refs.cpu = statTile('CPU total'); stats.append(refs.cpu.tile);
  refs.mem = statTile('Memory'); stats.append(refs.mem.tile);
  refs.io = statTile('Disk I/O'); stats.append(refs.io.tile);
  refs.power = statTile('Est. power now'); stats.append(refs.power.tile);
  refs.energy = statTile('Est. session energy'); stats.append(refs.energy.tile);
  refs.carbon = statTile('Est. session carbon'); stats.append(refs.carbon.tile);
  box.append(stats);
  box.append(el('p', 'Power and carbon for an app are apportioned by its share of current CPU load — a comparison estimate, not per-app metering.', 'fine'));

  box.append(el('p', `Processes (${app.processes.length}) · select one to chart it`, 'detail-section-title'));
  const list = el('div', undefined, 'process-list');
  refs.processes = new Map();
  [...app.processes].sort((a, b) => (b.cpu ?? -1) - (a.cpu ?? -1) || a.pid - b.pid).forEach(process => {
    const key = processKeyOf(process);
    const row = el('div', undefined, 'process-row');
    row.classList.toggle('selected-process', key === selectedProcessKey);
    row.classList.toggle('is-green', !!process.green);
    const info = document.createElement('button');
    info.type = 'button';
    info.className = 'process-info';
    info.title = 'Show live graph for this process';
    info.setAttribute('aria-pressed', key === selectedProcessKey ? 'true' : 'false');
    const name = el('strong', process.name || process.app || 'Process');
    const small = el('small', '');
    info.append(name); info.append(small);
    info.addEventListener('click', () => selectProcess(key));
    row.append(info);
    const actions = el('div', undefined, 'process-actions');
    const quit = el('button', 'Quit', 'process-action');
    quit.type = 'button';
    const force = el('button', 'Force quit', 'process-action force');
    force.type = 'button';
    const green = el('button', process.green ? 'Restore' : 'Green mode', 'process-action green' + (process.green ? ' active' : ''));
    green.type = 'button';
    const disabled = !live || process.protected;
    quit.disabled = disabled; force.disabled = disabled; green.disabled = disabled;
    const reason = !live ? 'Process stopped' : process.protected ? 'Protected system or Seagreen process' : '';
    quit.title = reason; force.title = reason;
    green.title = reason || (process.green ? 'Disable Green Mode and restore original priority and CPU affinity' : 'Lower priority to idle and pin to one CPU core (reversible)');
    quit.setAttribute('aria-label', `Quit ${process.name} PID ${process.pid}`);
    force.setAttribute('aria-label', `Force quit ${process.name} PID ${process.pid}`);
    green.setAttribute('aria-label', `${process.green ? 'Disable' : 'Enable'} Green Mode for ${process.name} PID ${process.pid}`);
    quit.addEventListener('click', () => controlProcess(process, 'quit'));
    force.addEventListener('click', () => controlProcess(process, 'force'));
    green.addEventListener('click', () => controlGreen(process, !process.green));
    actions.append(quit); actions.append(force); actions.append(green);
    row.append(actions);
    list.append(row);
    refs.processes.set(key, { row, small, info, process });
  });
  box.append(list);
  detailRefs = refs;
}
function renderApplicationDetail() {
  if (!selectedApp) { buildDetailPlaceholder(); return; }
  const current = currentApps.get(selectedApp);
  const app = current || lastApps.get(selectedApp);
  if (!app) { selectedApp = null; selectedProcessKey = null; buildDetailPlaceholder(); return; }
  if (selectedProcessKey && !app.processes.some(p => processKeyOf(p) === selectedProcessKey)) {
    selectedProcessKey = null;
  }
  const live = !!current;
  const signature = [app.id, live ? '1' : '0', selectedProcessKey || '', app.processes.map(p => `${p.pid}:${p.created}:${p.protected ? 1 : 0}:${p.seagreen ? 1 : 0}:${p.green ? 1 : 0}`).join(','), app.company || ''].join('|');
  if (signature !== detailSignature) {
    buildApplicationDetail(app, live);
    detailSignature = signature;
  }
  if (!detailRefs) return;
  const sample = state.sample;
  const intensity = (state.carbon && state.carbon.gco2_kwh) || 0;
  detailRefs.cpu.value.textContent = app.cpu === null || app.cpu === undefined ? '—' : fmt(app.cpu, 1) + '%';
  detailRefs.cpu.note.textContent = `share of CPU ${fmt((app.cpuShare || 0) * 100, 1)}%`;
  detailRefs.mem.value.textContent = live ? bytesText(app.memory) : '—';
  detailRefs.mem.note.textContent = 'resident memory, summed';
  const hasIo = live && (app.readRate !== null || app.writeRate !== null);
  detailRefs.io.value.textContent = hasIo ? fmt(((app.readRate || 0) + (app.writeRate || 0)) / 1024, 1) + ' KB/s' : '—';
  detailRefs.io.note.textContent = 'read + write counters';
  const power = sample && sample.power;
  const estimatedWatts = live && power && app.cpuShare > 0 ? app.cpuShare * power.watts : null;
  detailRefs.power.value.textContent = estimatedWatts === null ? '—' : fmt(estimatedWatts, 2) + ' W';
  detailRefs.power.note.textContent = estimatedWatts === null ? 'no power reading' : `CPU share of ${power.kind === 'measured' ? 'measured' : 'estimated'} power`;
  const sessionWh = app.sessionWh || 0;
  detailRefs.energy.value.textContent = live ? fmtAuto(sessionWh) + ' Wh' : '—';
  detailRefs.energy.note.textContent = 'since monitor start, apportioned';
  detailRefs.carbon.value.textContent = live ? fmtAuto(sessionWh / 1000 * intensity) + ' g' : '—';
  detailRefs.carbon.note.textContent = 'at current grid intensity';
  detailRefs.processes.forEach((entry, key) => {
    const process = current ? (app.processes.find(p => p.pid === entry.process.pid && p.created === entry.process.created) || entry.process) : entry.process;
    const cpu = current ? (process.cpu === null || process.cpu === undefined ? '—' : fmt(process.cpu, 1) + '%') : 'stopped';
    entry.small.textContent = `PID ${process.pid} · ${cpu} · ${current ? bytesText(process.memory) : '—'}${process.green ? ' · Green mode' : ''}`;
    entry.row.classList.toggle('selected-process', key === selectedProcessKey);
    entry.info.setAttribute('aria-pressed', key === selectedProcessKey ? 'true' : 'false');
  });
  drawDetailChart();
}

function controlProcess(process, mode) {
  action(async () => {
    const force = mode === 'force';
    const label = process.app || process.name;
    const body = `PID ${process.pid}. ` + (force
      ? 'Unsaved work will be lost. Only this process is targeted; child processes may remain.'
      : 'Requests that this process close. On Windows, the app may prompt to save. On other systems, SIGTERM is sent. Child processes may remain.');
    if (!await ask((force ? 'Force quit ' : 'Quit ') + label + '?', body, force ? 'Force quit' : 'Request quit', force)) return;
    const result = await api('process/control', { pid: process.pid, created: process.created, mode });
    toast(result.message);
  });
}

function controlGreen(process, enable) {
  action(async () => {
    const label = process.app || process.name;
    const body = `PID ${process.pid}. ` + (enable
      ? 'Lowers scheduling priority to idle and pins the process to one CPU core. It stays that way until you disable Green Mode or close Seagreen, and the app may slow down. Only this process is targeted; children are not changed.'
      : 'Restores the scheduling priority and CPU affinity saved when Green Mode was enabled.');
    if (!await ask((enable ? 'Enable Green Mode for ' : 'Disable Green Mode for ') + label + '?', body, enable ? 'Enable Green Mode' : 'Disable Green Mode', false)) return;
    const result = await api('process/green', { pid: process.pid, created: process.created, enabled: enable });
    toast(result.message);
  });
}

/* ---------- Footprint ---------- */
function populateRegionSelect() {
  const select = $('region-select');
  if (!select || !regionsData) return;
  const previous = select.value;
  select.replaceChildren();
  const auto = el('option', 'Auto-detect from locale and timezone', undefined);
  auto.value = 'auto';
  select.append(auto);
  const egrid = el('optgroup', undefined, undefined);
  egrid.label = 'United States · eGRID2023 subregions';
  const countries = el('optgroup', undefined, undefined);
  countries.label = 'Countries · annual average (OWID / Ember)';
  (regionsData.regions || []).forEach(region => {
    const option = el('option', `${region.name} · ${Math.round(region.gco2_kwh)} g/kWh`);
    option.value = region.id;
    (region.group === 'us-egrid' ? egrid : countries).append(option);
  });
  select.append(egrid); select.append(countries);
  select.value = previous || (state && state.settings && state.settings.region) || 'auto';
}
function eqValueText(value) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  if (value >= 10000) return Math.round(value).toLocaleString();
  if (value >= 100) return Math.round(value).toLocaleString();
  if (value >= 10) return value.toFixed(1);
  if (value >= 1) return value.toFixed(2);
  return value.toFixed(3);
}
function renderFootprint() {
  const footprint = state.footprint || {};
  const carbon = state.carbon || {};
  const sample = state.sample;
  const power = sample && sample.power;
  const kind = $('fp-kind');
  kind.hidden = !power;
  if (power) {
    kind.textContent = power.kind === 'measured' ? 'Measured' : 'Estimated';
    kind.className = 'chip ' + (power.kind === 'measured' ? 'measured' : 'estimated');
  }
  const energy = footprint.energyWh || 0;
  $('fp-energy').textContent = fmtAuto(energy);
  $('fp-energy-note').textContent = `since launch · ${durationText(footprint.elapsedSeconds)} ago`;
  $('fp-carbon').textContent = fmtAuto(footprint.carbonGrams || 0);
  $('fp-carbon-note').textContent = carbon.name ? `${carbon.name} · ${fmt(carbon.gco2_kwh, 1)} g CO₂e/kWh` : '';
  $('fp-power').textContent = power ? fmt(power.watts, 1) + ' W' : '—';
  $('fp-avg').textContent = footprint.averageWatts === null || footprint.averageWatts === undefined ? '—' : fmt(footprint.averageWatts, 1) + ' W';
  $('fp-coverage').textContent = `${Math.round((footprint.coverage || 0) * 100)}%`;
  $('fp-elapsed').textContent = durationText(footprint.elapsedSeconds);
  $('fp-disclosure').textContent = power
    ? (power.kind === 'measured'
      ? `Energy is integrated from measured readings (${power.source}). ${power.scope}.`
      : `Energy is integrated from a CPU-load estimate (${power.scope}). It is not a hardware measurement and excludes the display, drives and GPU.`)
    : 'No power readings yet. Choose an estimate profile unless a measured source becomes available.';

  const profile = $('power-profile');
  if (state.settings && profile.value !== state.settings.power_estimate) profile.value = state.settings.power_estimate;
  $('power-source-detail').textContent = power
    ? `Now: ${power.source} · ${fmt(power.watts, 1)} W. Scope: ${power.scope}.`
    : 'Now: no power reading.';

  if (regionsData) {
    const select = $('region-select');
    const autoOption = select.querySelector('option[value="auto"]');
    if (autoOption) autoOption.textContent = `Auto-detect (currently ${carbon.auto ? carbon.name : (regionsData.regions.find(r => r.id === carbon.id) || carbon).name || 'World'})`;
    const wanted = (state.settings && state.settings.region) || 'auto';
    if (select.value !== wanted) select.value = wanted;
  }
  $('region-intensity').textContent = fmt(carbon.gco2_kwh, 1);
  const meta = [carbon.name, carbon.year, carbon.source_label, carbon.live ? 'live' : null, carbon.auto ? 'auto-detected' : null].filter(Boolean);
  $('region-meta').textContent = meta.join(' · ');
  $('region-note').textContent = carbon.source === 'gb-live'
    ? `Source: ${carbon.source_label} (${carbon.source_url}). Updated automatically; falls back to the annual average when offline.`
    : carbon.source === 'epa-egrid-2023'
      ? `Source: ${carbon.source_label}. Total output CO₂e emission rate converted from lb/MWh; pick your subregion for a sharper number than the U.S. average. ${carbon.source_url}`
      : carbon.source === 'owid-ember'
        ? `Source: ${carbon.source_label}. Latest available annual average for ${carbon.name} (${carbon.year}). ${carbon.source_url}`
        : (carbon.source_url || '');

  const container = $('equivalents');
  container.replaceChildren();
  (footprint.equivalents || []).forEach(item => {
    const card = el('div', undefined, 'eq-card');
    const icon = el('span', undefined, 'eq-icon');
    icon.append(svgIcon(EQ_ICONS[item.id] || 'leaf'));
    card.append(icon);
    const value = el('p', undefined, 'eq-value');
    value.append(document.createTextNode(eqValueText(item.value)));
    value.append(el('small', item.unit));
    card.append(value);
    card.append(el('p', item.label, 'eq-label'));
    card.append(el('p', item.note, 'eq-note'));
    card.title = item.note;
    container.append(card);
  });

  const rate = footprint.carbonRateGramsPerHour;
  const message = rate === null || rate === undefined ? 'no power data' : `${fmt(rate, 1)} g CO2e/h`;
  const color = rate === null || rate === undefined ? '64766b' : '216950';
  const badge = $('badge-preview');
  badge.replaceChildren(buildBadge(message, color));
  const markdown = `![Seagreen carbon rate](https://img.shields.io/badge/Seagreen-${encodeURIComponent(message).replace(/-/g, '--').replace(/_/g, '__')}-${color})`;
  if ($('badge-markdown').value !== markdown) $('badge-markdown').value = markdown;
}
function buildBadge(message, color) {
  const ns = 'http://www.w3.org/2000/svg';
  const label = 'Seagreen';
  const labelWidth = 62, messageWidth = Math.max(72, Math.round(message.length * 6.2 + 14));
  const width = labelWidth + messageWidth;
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', `0 0 ${width} 20`);
  svg.setAttribute('width', String(width));
  svg.setAttribute('height', '20');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', `${label}: ${message}`);
  const radius = 3;
  const left = document.createElementNS(ns, 'rect');
  left.setAttribute('x', '0'); left.setAttribute('y', '0'); left.setAttribute('height', '20'); left.setAttribute('width', String(labelWidth));
  left.setAttribute('fill', '#153c32');
  const right = document.createElementNS(ns, 'rect');
  right.setAttribute('x', String(labelWidth)); right.setAttribute('y', '0'); right.setAttribute('height', '20'); right.setAttribute('width', String(messageWidth));
  right.setAttribute('fill', '#' + color);
  const mask = document.createElementNS(ns, 'rect');
  mask.setAttribute('width', String(width)); mask.setAttribute('height', '20'); mask.setAttribute('rx', String(radius)); mask.setAttribute('fill', '#fff');
  const defs = document.createElementNS(ns, 'defs');
  const clip = document.createElementNS(ns, 'clipPath'); clip.setAttribute('id', 'badge-clip');
  clip.append(mask.cloneNode()); defs.append(clip);
  svg.append(defs);
  const group = document.createElementNS(ns, 'g'); group.setAttribute('clip-path', 'url(#badge-clip)');
  group.append(left); group.append(right);
  const text = (x, value) => {
    const node = document.createElementNS(ns, 'text');
    node.setAttribute('x', String(x)); node.setAttribute('y', '14'); node.setAttribute('text-anchor', 'middle');
    node.setAttribute('font-family', 'Verdana, DejaVu Sans, sans-serif'); node.setAttribute('font-size', '10');
    node.setAttribute('fill', '#ffffff'); node.textContent = value; return node;
  };
  group.append(text(labelWidth / 2, label));
  group.append(text(labelWidth + messageWidth / 2, message));
  svg.append(group);
  return svg;
}

/* ---------- Experiments ---------- */
async function loadRecords() {
  records = await api('recordings');
  recordsLoaded = true;
  renderRecords();
  renderComparison();
}
function renderExperimentState() {
  if (!state) return;
  const active = state.active;
  $('active-recording').hidden = !active;
  if (active) {
    $('active-title').textContent = active.title;
    const elapsed = Math.max(0, active.ended - active.started);
    const coverage = elapsed > 0 ? Math.min(1, active.coveredSeconds / elapsed) : 0;
    const grams = active.gridIntensity ? active.energyWh / 1000 * active.gridIntensity : null;
    $('active-stats').textContent = `${durationText(elapsed)} elapsed · ${Math.round(coverage * 100)}% power coverage · ${(active.points || []).length} samples · ${fmtAuto(active.energyWh)} Wh${grams === null ? '' : ' · ' + fmtAuto(grams) + ' g CO₂e'}`;
  }
  if (!recordsLoaded && page === 'experiments') loadRecords().catch(error => notice(error.message, true));
}
function renderRecords() {
  const list = $('recordings-list');
  list.replaceChildren();
  if (!records.length) {
    const box = el('div', undefined, 'empty-box');
    box.append(el('h3', 'Your first baseline.'));
    box.append(el('p', 'Record a build, a render, or a local-model workload to begin.', 'subtle'));
    list.append(box);
    return;
  }
  records.forEach(record => {
    const row = el('div', undefined, 'record-row');
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.checked = comparisons.has(record.id);
    check.setAttribute('aria-label', 'Compare ' + record.title);
    check.addEventListener('change', () => {
      if (check.checked) {
        if (comparisons.size >= 2) comparisons.clear();
        comparisons.add(record.id);
      } else {
        comparisons.delete(record.id);
      }
      renderRecords();
      renderComparison();
    });
    row.append(check);
    const info = el('div', undefined, 'record-info');
    info.append(el('h3', record.title));
    const elapsed = Math.max(0, record.ended - record.started);
    const coverage = elapsed > 0 ? Math.min(1, record.coveredSeconds / elapsed) : 0;
    info.append(el('small', `${dateText(record.started)} · ${durationText(elapsed)} · ${Math.round(coverage * 100)}% power coverage`, 'subtle'));
    if (record.notes) info.append(el('p', record.notes, 'subtle'));
    row.append(info);
    const metrics = el('div', undefined, 'record-metrics');
    const metric = (label, value) => {
      const span = el('span');
      span.append(document.createTextNode(label + ' '));
      span.append(el('strong', value));
      return span;
    };
    metrics.append(metric('Energy', fmtAuto(record.energyWh) + ' Wh'));
    const grams = record.gridIntensity ? record.energyWh / 1000 * record.gridIntensity : null;
    metrics.append(metric('Carbon', grams === null ? '—' : fmtAuto(grams) + ' g'));
    metrics.append(metric('Work', `${fmtAuto(record.completedUnits || 0)} ${record.unitName || 'task'}`));
    row.append(metrics);
    const actions = el('div', undefined, 'record-actions');
    ['csv', 'json'].forEach(format => {
      const button = el('button', format.toUpperCase());
      button.type = 'button';
      button.addEventListener('click', () => action(async () => {
        const blob = await api('record/export', { id: record.id, format }, true);
        const url = URL.createObjectURL(blob);
        const anchor = el('a');
        anchor.href = url; anchor.download = `Seagreen-${record.id}.${format}`;
        anchor.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }));
      actions.append(button);
    });
    const remove = el('button', 'Delete', 'danger');
    remove.type = 'button';
    remove.addEventListener('click', () => action(async () => {
      if (!await ask('Delete this recording?', record.title + ' will be permanently removed from local history.', 'Delete recording')) return;
      await api('record/delete', { id: record.id });
      comparisons.delete(record.id);
      await loadRecords();
    }));
    actions.append(remove);
    row.append(actions);
    list.append(row);
  });
}
function renderComparison() {
  const box = $('comparison');
  const selected = records.filter(record => comparisons.has(record.id));
  box.hidden = selected.length !== 2;
  if (selected.length !== 2) { box.replaceChildren(); return; }
  const [a, b] = selected;
  box.replaceChildren();
  box.append(el('p', 'Session comparison', 'eyebrow'));
  box.append(el('h2', b.title + ' → ' + a.title, 'comparison-head'));
  const coverage = record => {
    const elapsed = Math.max(0, record.ended - record.started);
    return elapsed > 0 ? Math.min(1, record.coveredSeconds / elapsed) : 0;
  };
  let issue = null;
  if (a.device !== b.device) issue = 'Use recordings from the same device.';
  else if (coverage(a) < 0.9 || coverage(b) < 0.9) issue = 'At least 90% power coverage is needed in both recordings.';
  else if (!a.powerKeys || a.powerKeys.length !== 1 || JSON.stringify(a.powerKeys) !== JSON.stringify(b.powerKeys)) issue = 'Use matching power sources and measurement scopes.';
  else if (!a.completedUnits || !b.completedUnits || a.completedUnits <= 0 || b.completedUnits <= 0 || a.unitName !== b.unitName) issue = 'Use the same completed-work unit for both recordings.';
  if (issue) {
    box.append(el('p', issue + ' Energy savings are not calculated for this pair.', 'subtle'));
  } else {
    const av = a.energyWh / a.completedUnits, bv = b.energyWh / b.completedUnits;
    const change = bv > 0 ? (av - bv) / bv * 100 : null;
    const grid = el('div', undefined, 'comparison-grid');
    const tile = (label, value, note) => {
      const node = el('div', undefined, 'detail-stat');
      node.append(el('span', label, 'stat-label'));
      node.append(el('strong', value));
      if (note) node.append(el('small', note));
      return node;
    };
    grid.append(tile(`Energy per ${a.unitName}`, `${fmtAuto(bv)} → ${fmtAuto(av)} Wh`, 'same source & scope'));
    grid.append(tile('Observed change', change === null ? 'No positive baseline' : `${change >= 0 ? '+' : ''}${fmt(change, 1)}%`, 'not a causal guarantee'));
    grid.append(tile('Runtime', `${durationText(Math.max(0, b.ended - b.started))} → ${durationText(Math.max(0, a.ended - a.started))}`, ''));
    box.append(grid);
    box.append(el('p', 'Observed difference, not a causal guarantee. Repeat the workload and account for background activity. These readings cover: ' + (a.powerKeys[0] || 'the selected source') + '.', 'fine'));
  }
}
function openRecordDialog() {
  if (state && state.active) { go('experiments'); return; }
  if (!$('record-dialog').open) $('record-dialog').showModal();
}

/* ---------- Efficiency ---------- */
function renderEfficiency() {
  if (!state) return;
  const job = state.job || {};
  $('job-name').textContent = job.name || 'Ready when you are';
  $('job-status').textContent = job.status || 'No job running';
  $('job-policy').textContent = job.policy || '';
  $('job-output').textContent = job.output || '';
  $('job-output').hidden = !job.output;
  $('stop-job').hidden = !job.running;
  $('launch-button').disabled = !!job.running;
}

/* ---------- Measurement ---------- */
function renderMeasurement() {
  const sample = state.sample;
  $('collection-detail').textContent = sample
    ? `Last collection: ${fmt(sample.collectionMS, 0)} ms · sample interval: 2 seconds · live chart: 5 minutes`
    : 'Sampling every 2 seconds. The live chart keeps five minutes.';
  const pause = $('pause-monitor');
  pause.textContent = state.paused ? 'Resume monitoring' : 'Pause monitoring';
  pause.disabled = !!state.active;
  pause.title = state.active ? 'Finish the recording before pausing monitoring.' : '';
}

/* ---------- Event wiring ---------- */
function bindEvents() {
  $$('nav button').forEach(button => button.addEventListener('click', () => go(button.dataset.page)));
  $$('[data-goto]').forEach(button => button.addEventListener('click', () => go(button.dataset.goto)));
  const brand = document.querySelector('.brand');
  brand.addEventListener('click', event => { event.preventDefault(); go('overview'); });
  $('record-button').addEventListener('click', openRecordDialog);

  $('chart-cpu').addEventListener('click', () => { chartMetric = 'cpu'; drawChart(); });
  $('chart-power').addEventListener('click', () => { chartMetric = 'power'; drawChart(); });
  $('chart-carbon').addEventListener('click', () => { chartMetric = 'carbon'; drawChart(); });
  const canvas = $('history-chart');
  canvas.addEventListener('mousemove', onChartMove);
  canvas.addEventListener('mouseleave', () => { $('chart-tooltip').hidden = true; });

  $$('.tab').forEach(tab => tab.addEventListener('click', () => { appFilter = tab.dataset.filter; renderApplications(); }));
  $('app-search').addEventListener('input', () => renderApplications());
  $('app-sort').addEventListener('change', () => { reorderApps = true; renderApplications(); });
  $('refresh-apps').addEventListener('click', () => { reorderApps = true; renderApplications(); });

  $('region-select').addEventListener('change', event => action(async () => {
    await api('settings', { region: event.target.value });
  }));
  $('power-profile').addEventListener('change', event => action(async () => {
    await api('settings', { power_estimate: event.target.value });
  }));
  $('badge-copy').addEventListener('click', async () => {
    const input = $('badge-markdown');
    input.select();
    try {
      await navigator.clipboard.writeText(input.value);
      toast('Badge Markdown copied.');
    } catch {
      try { document.execCommand('copy'); toast('Badge Markdown copied.'); } catch { notice('Could not copy automatically — select the text and copy it.', true); }
    }
  });

  $('new-recording').addEventListener('click', openRecordDialog);
  $('cancel-recording').addEventListener('click', () => $('record-dialog').close());
  $('record-form').addEventListener('submit', event => {
    event.preventDefault();
    action(async () => {
      await api('record/start', {
        title: $('record-title').value,
        notes: $('record-notes').value,
        units: Number($('record-units').value),
        unitName: $('record-unit-name').value
      });
      $('record-dialog').close();
      $('record-form').reset();
      $('record-units').value = '1';
      $('record-unit-name').value = 'task';
      go('experiments');
    });
  });
  $('finish-recording').addEventListener('click', () => action(async () => {
    await api('record/finish', {});
    recordsLoaded = false;
    await loadRecords();
  }));

  $('job-form').addEventListener('submit', event => {
    event.preventDefault();
    action(async () => {
      const executable = $('executable').value.trim();
      const argumentsList = $('arguments').value.split(/\r?\n/).filter(line => line !== '');
      if (!await ask('Launch this executable?', executable + ' will run with your user permissions. Arguments are passed directly, without a shell. Only run programs you trust.', 'Launch job', false)) return;
      await api('job/launch', { executable, arguments: argumentsList, efficient: $('efficient').checked });
    });
  });
  $('stop-job').addEventListener('click', () => action(async () => {
    if (!await ask('Stop the launched process?', 'Only the process launched by Seagreen receives the termination request. Independently running child processes may continue.', 'Request termination')) return;
    await api('job/stop', {});
  }));

  $('pause-monitor').addEventListener('click', () => action(async () => {
    await api('monitor/pause', { paused: !(state && state.paused) });
  }));

  window.addEventListener('resize', () => { if (page === 'overview') drawChart(); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  $('record-dialog').addEventListener('click', event => { if (event.target === $('record-dialog')) $('record-dialog').close(); });
  $('confirm-dialog').addEventListener('click', event => { if (event.target === $('confirm-dialog')) $('confirm-dialog').close(); });
}

function buildHeroContours() {
  const group = $('hero-contours');
  if (!group) return;
  const ns = 'http://www.w3.org/2000/svg';
  for (let i = 0; i < 18; i++) {
    const ellipse = document.createElementNS(ns, 'ellipse');
    ellipse.setAttribute('cx', '250'); ellipse.setAttribute('cy', '140');
    ellipse.setAttribute('rx', String(190 - i * 9.4));
    ellipse.setAttribute('ry', String(132 - i * 6.6));
    ellipse.setAttribute('fill', 'none');
    ellipse.setAttribute('stroke', '#d3e0aa');
    ellipse.setAttribute('stroke-width', '0.8');
    ellipse.setAttribute('opacity', String(0.1 + i * 0.03));
    ellipse.setAttribute('transform', 'rotate(-14 250 140)');
    group.append(ellipse);
  }
}

function init() {
  mountIcons();
  buildHeroContours();
  bindEvents();
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 2000);
}

init();
