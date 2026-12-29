"""Grid carbon intensity, detection, live refresh and eco-equivalents."""
import datetime
import json
import locale
import threading
import time
import urllib.request
from pathlib import Path

_DATA = json.loads((Path(__file__).with_name('data') / 'grid.json').read_text(encoding='utf-8'))
SOURCES = _DATA['sources']
REGIONS = {region['id']: region for region in _DATA['regions']}
_LOCALE_COUNTRIES = {
    'united states': 'usa', 'united kingdom': 'gbr', 'canada': 'can', 'australia': 'aus',
    'new zealand': 'nzl', 'ireland': 'irl', 'germany': 'deu', 'france': 'fra',
    'spain': 'esp', 'italy': 'ita', 'netherlands': 'nld', 'belgium': 'bel',
    'switzerland': 'che', 'austria': 'aut', 'sweden': 'swe', 'norway': 'nor',
    'denmark': 'dnk', 'finland': 'fin', 'poland': 'pol', 'portugal': 'prt',
    'czechia': 'cze', 'czech republic': 'cze', 'greece': 'grc', 'turkey': 'tur',
    'india': 'ind', 'china': 'chn', 'japan': 'jpn', 'south korea': 'kor',
    'brazil': 'bra', 'mexico': 'mex', 'singapore': 'sgp', 'israel': 'isr',
    'south africa': 'zaf', 'taiwan': 'twn', 'philippines': 'phl', 'indonesia': 'idn',
}

_ISO2 = {'us': 'usa', 'gb': 'gbr', 'uk': 'gbr', 'ca': 'can', 'au': 'aus', 'nz': 'nzl',
         'ie': 'irl', 'de': 'deu', 'fr': 'fra', 'es': 'esp', 'it': 'ita', 'nl': 'nld',
         'be': 'bel', 'ch': 'che', 'at': 'aut', 'se': 'swe', 'no': 'nor', 'dk': 'dnk',
         'fi': 'fin', 'pl': 'pol', 'pt': 'prt', 'cz': 'cze', 'gr': 'grc', 'tr': 'tur',
         'in': 'ind', 'cn': 'chn', 'jp': 'jpn', 'kr': 'kor', 'br': 'bra', 'mx': 'mex',
         'sg': 'sgp', 'il': 'isr', 'za': 'zaf', 'tw': 'twn', 'ph': 'phl', 'id': 'idn',
         'ru': 'rus', 'ar': 'arg', 'cl': 'chl', 'co': 'col', 'pe': 'per', 'vn': 'vnm',
         'th': 'tha', 'my': 'mys', 'pk': 'pak', 'bd': 'bgd', 'eg': 'egy', 'ng': 'nga',
         'ke': 'ken', 'sa': 'sau', 'ae': 'are'}

_TZ_HINTS = [
    ('australia', 'aus'), ('australian', 'aus'),
    ('united kingdom', 'gbr'), ('gmt standard time', 'gbr'),
    ('new zealand', 'nzl'), ('india', 'ind'), ('china', 'chn'), ('japan', 'jpn'),
    ('korea', 'kor'), ('singapore', 'sgp'), ('hong kong', 'hkg'),
    ('united states', 'usa'), ('eastern standard time', 'usa'), ('central standard time', 'usa'),
    ('mountain standard time', 'usa'), ('pacific standard time', 'usa'), ('alaska standard time', 'usa'),
    ('hawaii-aleutian', 'usa'),
    ('canada', 'can'), ('newfoundland standard time', 'can'), ('atlantic standard time', 'can'),
]


def detect_region_id():
    """Best-effort country detection from locale and timezone; never a network call."""
    hints = []
    try:
        hints.append(' '.join(str(part) for part in locale.getlocale()).lower())
    except (ValueError, TypeError):
        pass
    try:
        hints.extend(name.lower() for name in time.tzname if name)
    except (TypeError, ValueError):
        pass
    try:
        hints.append(str(datetime.datetime.now().astimezone().tzinfo).lower())
    except (ValueError, OSError):
        pass
    for hint in hints:
        for phrase, region_id in _LOCALE_COUNTRIES.items():
            if phrase in hint and region_id in REGIONS:
                return region_id
        for phrase, region_id in _TZ_HINTS:
            if phrase in hint and region_id in REGIONS:
                return region_id
        for token in hint.replace('-', '_').split('_'):
            if len(token) == 2 and token in _ISO2 and _ISO2[token] in REGIONS:
                return _ISO2[token]
    return 'world'


_CATALOG = None


def region_catalog():
    """Full region list for the dashboard picker, with source labels attached."""
    global _CATALOG
    if _CATALOG is None:
        items = []
        for region in _DATA['regions']:
            item = dict(region)
            item['source_label'] = SOURCES.get(region['source'], {}).get('label', region['source'])
            items.append(item)
        items.sort(key=lambda item: (item.get('group') != 'world', item['name'].lower()))
        _CATALOG = items
    return _CATALOG


class CarbonModel:
    """Resolves a grid region, optional live intensity and footprint maths."""
    LIVE_TTL = 1800
    LIVE_URL = 'https://api.carbonintensity.org.uk/intensity'

    def __init__(self, live=True):
        self.live = live
        self.lock = threading.Lock()
        self._gb = None  # (monotonic_time, value)
        self._gb_thread = None

    def _refresh_gb_live(self):
        with self.lock:
            if self._gb_thread is not None and self._gb_thread.is_alive():
                return
            def fetch():
                try:
                    request = urllib.request.Request(self.LIVE_URL, headers={'Accept': 'application/json', 'User-Agent': 'Seagreen'})
                    with urllib.request.urlopen(request, timeout=5) as response:
                        payload = json.loads(response.read(60000))
                    point = payload['data'][0]['intensity']
                    value = point.get('actual') if point.get('actual') is not None else point.get('forecast')
                    if value is not None and 0 <= float(value) <= 2000:
                        with self.lock:
                            self._gb = (time.monotonic(), float(value))
                except Exception:
                    pass
            self._gb_thread = threading.Thread(target=fetch, name='Seagreen-carbon-live', daemon=True)
            self._gb_thread.start()

    def region(self, region_setting):
        auto = region_setting not in REGIONS
        region_id = detect_region_id() if auto else region_setting
        base = REGIONS.get(region_id) or REGIONS['world']
        result = dict(base)
        result['source_label'] = SOURCES.get(base['source'], {}).get('label', base['source'])
        result['source_url'] = SOURCES.get(base['source'], {}).get('url', '')
        result['auto'] = auto
        result['live'] = False
        if region_id == 'gbr' and self.live:
            with self.lock:
                cached = self._gb
            fresh = cached and time.monotonic() - cached[0] <= self.LIVE_TTL
            if not fresh:
                self._refresh_gb_live()
            if cached:
                result.update({'gco2_kwh': round(cached[1], 1), 'year': datetime.date.today().year,
                               'source': 'gb-live', 'source_label': SOURCES['gb-live']['label'],
                               'source_url': SOURCES['gb-live']['url'], 'live': True})
        return result


def carbon_grams(energy_wh, intensity_g_kwh):
    if energy_wh is None or intensity_g_kwh is None:
        return None
    try:
        return max(0.0, float(energy_wh) / 1000.0 * float(intensity_g_kwh))
    except (TypeError, ValueError):
        return None


def equivalents(energy_wh, grams):
    """Illustrative comparisons. Constants live in one place with assumptions."""
    energy_wh = max(0.0, float(energy_wh or 0))
    grams = max(0.0, float(grams or 0))
    return [
        {'id': 'phone', 'label': 'Smartphone charges', 'value': energy_wh / 12.0, 'unit': 'charges',
         'note': 'Assumes 12 Wh per full charge.'},
        {'id': 'led', 'label': 'LED bulb hours', 'value': energy_wh / 10.0, 'unit': 'hours',
         'note': 'Assumes a 10 W LED bulb.'},
        {'id': 'search', 'label': 'Google searches', 'value': energy_wh / 0.3, 'unit': 'searches',
         'note': 'Assumes 0.3 Wh per search (Google disclosure).'},
        {'id': 'car', 'label': 'Miles in a gas car', 'value': grams / 404.0, 'unit': 'miles',
         'note': 'Assumes 404 g CO₂e per mile (U.S. EPA: 8.887 kg/gal ÷ 22 mpg).'},
        {'id': 'tree', 'label': 'Tree-days', 'value': grams / 59.7, 'unit': 'days',
         'note': 'Assumes one mature tree absorbs ~21.8 kg CO₂e per year.'},
    ]
