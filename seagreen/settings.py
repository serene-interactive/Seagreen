"""Small, validated local settings store shared by the CLI and dashboard."""
import json
import threading
from pathlib import Path

POWER_PROFILES = ('auto', 'laptop', 'desktop', 'off')
DEFAULT_SETTINGS = {'region': 'auto', 'power_estimate': 'auto'}


class Settings:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.data = dict(DEFAULT_SETTINGS)
        self._load()

    def _load(self):
        try:
            raw = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return
        if isinstance(raw, dict):
            self.data.update(self._validate(raw, strict=False))

    def _validate(self, incoming, strict=True):
        result = {}
        if 'region' in incoming:
            region = incoming['region']
            if not isinstance(region, str) or not 1 <= len(region) <= 64 or not all(c.isalnum() or c in '-_' for c in region):
                raise ValueError('Choose a valid grid region.')
            result['region'] = region
        if 'power_estimate' in incoming:
            profile = incoming['power_estimate']
            if profile not in POWER_PROFILES:
                raise ValueError('Choose a valid power profile.')
            result['power_estimate'] = profile
        if strict and not result:
            raise ValueError('No settings to change.')
        return result

    def snapshot(self):
        with self.lock:
            return dict(self.data)

    def get(self, key):
        with self.lock:
            return self.data.get(key)

    def update(self, patch):
        if not isinstance(patch, dict):
            raise ValueError('Expected a settings object.')
        clean = self._validate(patch)
        with self.lock:
            merged = dict(self.data)
            merged.update(clean)
            self.data = merged
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                temp = self.path.with_suffix('.tmp')
                temp.write_text(json.dumps(merged, indent=2), encoding='utf-8')
                temp.replace(self.path)
            except OSError:
                pass
            return dict(self.data)
