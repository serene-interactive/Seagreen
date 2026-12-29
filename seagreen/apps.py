"""Friendly application names, categories and app-level grouping.

The sampler supplies raw process data; this module caches the slow parts
(executable paths, command lines, Windows version resources, visible window
titles) so a 2-second sample stays cheap.
"""
import ctypes
import math
import os
import platform
import time

AGENT_PATTERNS = ('hermes', 'openclaw', 'langchain', 'crewai', 'autogen', 'ollama',
                  'lmstudio', 'lm studio', 'autogpt', 'aider')
KNOWN_APPS = {
    'explorer': 'File Explorer', 'code': 'Visual Studio Code', 'discord': 'Discord',
    'spotify': 'Spotify', 'telegram': 'Telegram', 'chrome': 'Google Chrome',
    'msedge': 'Microsoft Edge', 'firefox': 'Firefox', 'brave': 'Brave Browser',
    'steam': 'Steam', 'slack': 'Slack', 'zoom': 'Zoom', 'obs64': 'OBS Studio',
    'notion': 'Notion', 'winword': 'Microsoft Word', 'excel': 'Microsoft Excel',
    'powerpnt': 'Microsoft PowerPoint', 'outlook': 'Microsoft Outlook',
    'ms-teams': 'Microsoft Teams', 'msedgewebview2': 'Microsoft Edge WebView2',
    'windowsterminal': 'Windows Terminal', 'wt': 'Windows Terminal',
    'powershell': 'PowerShell', 'pwsh': 'PowerShell', 'cmd': 'Command Prompt',
    'python': 'Python', 'pythonw': 'Python', 'node': 'Node.js', 'java': 'Java',
    'javaw': 'Java', 'dotnet': '.NET', 'git-bash': 'Git Bash', 'docker': 'Docker',
}
GENERIC_DESCRIPTIONS = {
    '', 'application', 'setup', 'installer', 'launcher', 'microsoft® windows® operating system',
    'windows host process', 'microsoft windows operating system',
}
SYSTEM_NAMES = {
    'system', 'registry', 'system idle process', 'smss.exe', 'csrss.exe', 'wininit.exe',
    'winlogon.exe', 'services.exe', 'lsass.exe', 'svchost.exe', 'dwm.exe',
    'fontdrvhost.exe', 'sihost.exe', 'conhost.exe', 'taskhostw.exe', 'ctfmon.exe',
    'spoolsv.exe', 'searchindexer.exe', 'audiodg.exe', 'lsaiso.exe', 'csrss.exe',
    'launchd', 'kernel_task', 'windowserver', 'loginwindow', 'systemd',
    'applicationframehost.exe', 'runtimebroker.exe', 'shellexperiencehost.exe',
    'startmenuexperiencehost.exe', 'searchhost.exe', 'textinputhost.exe',
    'lockapp.exe', 'widgets.exe',
}
CATEGORY_PRIORITY = {'system': 0, 'background': 1, 'dev': 2, 'app': 3, 'agent': 4}

_VERSION_CACHE = {}
_TITLES = None


def _windows_version_info(path):
    if not path or os.name != 'nt':
        return {}
    key = path.lower()
    if key in _VERSION_CACHE:
        return _VERSION_CACHE[key]
    info = {}
    try:
        from ctypes import wintypes
        version = ctypes.windll.version
        version.GetFileVersionInfoSizeW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
        version.GetFileVersionInfoSizeW.restype = wintypes.DWORD
        version.GetFileVersionInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
        version.GetFileVersionInfoW.restype = wintypes.BOOL
        version.VerQueryValueW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
                                           ctypes.POINTER(wintypes.UINT)]
        version.VerQueryValueW.restype = wintypes.BOOL
        size = version.GetFileVersionInfoSizeW(path, None)
        if size:
            buffer = ctypes.create_string_buffer(size)
            if version.GetFileVersionInfoW(path, 0, size, buffer):
                pointer = ctypes.c_void_p()
                length = wintypes.UINT()
                translations = []
                if version.VerQueryValueW(buffer, r'\VarFileInfo\Translation', ctypes.byref(pointer), ctypes.byref(length)):
                    if length.value >= 4:
                        count = length.value // 2
                        values = (ctypes.c_uint16 * count).from_address(pointer.value)
                        for index in range(0, count - 1, 2):
                            translations.append('%04x%04x' % (values[index], values[index + 1]))
                if not translations:
                    translations = ['040904b0', '040904e4']
                for field in ('FileDescription', 'ProductName', 'CompanyName'):
                    for translation in translations:
                        if version.VerQueryValueW(buffer, r'\StringFileInfo\%s\%s' % (translation, field),
                                                  ctypes.byref(pointer), ctypes.byref(length)) and length.value:
                            value = ctypes.wstring_at(pointer.value).strip()
                            if value:
                                info[field] = value
                                break
    except (AttributeError, OSError, ValueError):
        pass
    _VERSION_CACHE[key] = info
    return info


class WindowTitles:
    """Shared, throttled map of visible top-level window titles by PID."""
    TTL = 8.0
    JUNK = {'default ime', 'msctfime ui', 'program manager', 'windows input experience',
            'dwm notification window', 'popuphost', 'systemresourcenotifywindow',
            'windows default lock screen', 'seagreen'}

    def __init__(self):
        self._titles = {}
        self._stamp = 0.0

    def map(self):
        if os.name != 'nt':
            return {}
        now = time.monotonic()
        if now - self._stamp < self.TTL:
            return self._titles
        self._stamp = now
        titles = {}
        try:
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.IsWindowVisible.argtypes = [wintypes.HWND]
            user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
            user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
            user32.GetWindow.restype = wintypes.HWND
            user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]

            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def callback(hwnd, _):
                try:
                    if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):  # GW_OWNER = 4
                        return True
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length <= 0 or length > 300:
                        return True
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buffer, length + 1)
                    title = ' '.join(buffer.value.split())
                    if not title or title.lower() in self.JUNK:
                        return True
                    class_buffer = ctypes.create_unicode_buffer(128)
                    user32.GetClassNameW(hwnd, class_buffer, 128)
                    if class_buffer.value in ('IME', 'MSCTFIME UI', 'Progman', 'WorkerW', 'Shell_TrayWnd'):
                        return True
                    pid = wintypes.DWORD()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if pid.value and pid.value not in titles:
                        titles[pid.value] = title
                except (OSError, ValueError):
                    pass
                return True

            user32.EnumWindows(callback, 0)
        except (AttributeError, OSError):
            titles = {}
        self._titles = titles
        return titles


def window_titles():
    global _TITLES
    if _TITLES is None:
        _TITLES = WindowTitles()
    return _TITLES.map()


def _stem(name):
    base = os.path.basename((name or '').replace('\\', '/'))
    if base.lower().endswith('.exe'):
        base = base[:-4]
    return base


def _runtime(stem):
    lower = stem.lower()
    if lower in ('python', 'pythonw', 'python3') or (lower.startswith('python3') and lower[7:].replace('.', '').isdigit()):
        return 'python'
    if lower == 'node':
        return 'node'
    if lower in ('java', 'javaw'):
        return 'java'
    if lower == 'dotnet':
        return 'dotnet'
    if lower in ('powershell', 'pwsh'):
        return 'powershell'
    if lower == 'cmd':
        return 'cmd'
    if lower in ('bash', 'sh', 'zsh', 'git-bash'):
        return 'shell'
    return None


def _entry_from_cmdline(cmdline, runtime):
    args = list(cmdline or [])
    # psutil usually includes argv[0]; drop it when it names the executable.
    if args and os.path.basename(args[0].replace('\\', '/')).lower().split('.')[0] in (
            'python', 'pythonw', 'node', 'java', 'javaw', 'dotnet', 'powershell', 'pwsh'):
        args = args[1:]
    for index, arg in enumerate(args):
        if runtime == 'python' and arg in ('-m', '-M') and index + 1 < len(args):
            return 'module', args[index + 1]
        if arg == '-c' and runtime == 'python':
            return 'eval', 'inline script'
    suffixes = {'python': ('.py', '.pyw'), 'node': ('.js', '.mjs', '.cjs'),
                'java': ('.jar',), 'dotnet': ('.dll',)}.get(runtime, ())
    for arg in args:
        if arg.lower().endswith(suffixes):
            return 'file', os.path.basename(arg.replace('\\', '/'))
    return None, None


def _humanize(stem):
    text = stem.replace('_', ' ').replace('-', ' ').strip()
    if not text:
        return 'Unknown process'
    return ' '.join(word[:1].upper() + word[1:] for word in text.split())


def _clean_title(title):
    for suffix in (' - Google Chrome', ' - Microsoft\u200b Edge', ' — Mozilla Firefox'):
        if title.endswith(suffix):
            return title[:-len(suffix)]
    return title


def _uwp_package(exe):
    lower = exe.replace('/', '\\')
    marker = '\\windowsapps\\'
    position = lower.lower().find(marker)
    if position < 0:
        return None
    rest = lower[position + len(marker):]
    package = rest.split('\\', 1)[0]
    return package.split('_', 1)[0] or None


def describe(name, exe, cmdline, title='', pid=0):
    """Return stable identity metadata for one process."""
    exe = exe or ''
    cmdline = list(cmdline or [])
    stem = _stem(exe or name)
    runtime = _runtime(stem)
    lower_full = (name + ' ' + ' '.join(cmdline) + ' ' + stem).lower()
    agent_match = next((pattern for pattern in AGENT_PATTERNS if pattern in lower_full), None)
    version = _windows_version_info(exe) if exe else {}
    description = (version.get('FileDescription') or '').strip()
    product = (version.get('ProductName') or '').strip()
    company = (version.get('CompanyName') or '').strip()
    known = KNOWN_APPS.get(stem.lower())

    bundle = None
    normalized = exe.replace('\\', '/')
    marker = '.app/'
    if marker in normalized:
        bundle = normalized[:normalized.index(marker) + 4]
    bundle_name = os.path.basename(bundle)[:-4] if bundle else None

    app_id = None
    entry_kind = entry = None
    if runtime:
        entry_kind, entry = _entry_from_cmdline(cmdline, runtime)
        labels = {'python': 'Python', 'node': 'Node.js', 'java': 'Java', 'dotnet': '.NET',
                  'powershell': 'PowerShell', 'cmd': 'Command Prompt', 'shell': 'Shell'}
        label = labels.get(runtime, runtime.title())
        if entry:
            app_name = '%s · %s' % (label, entry)
            app_id = 'dev:%s:%s:%s' % (runtime, entry_kind, entry.lower())
        else:
            app_name = label
            app_id = 'dev:%s:pid:%s' % (runtime, pid)
    else:
        uwp = _uwp_package(exe)
        if bundle:
            app_name = bundle_name
            app_id = 'bundle:' + bundle.lower()
        elif uwp:
            app_name = description if description.lower() not in GENERIC_DESCRIPTIONS else _humanize(uwp)
            app_id = 'uwp:' + uwp.lower()
        else:
            if known:
                app_name = known
            elif description.lower() not in GENERIC_DESCRIPTIONS:
                app_name = description
            elif product.lower() not in GENERIC_DESCRIPTIONS:
                app_name = product
            elif title:
                app_name = _clean_title(title)
            else:
                app_name = _humanize(stem)
            app_id = exe.lower() if exe else 'name:' + (name or 'unknown').lower()

    # Category: conservative and explicit.
    system_path = False
    if os.name == 'nt':
        windir = (os.environ.get('SystemRoot') or r'C:\Windows').replace('/', '\\').lower().rstrip('\\') + '\\'
        system_path = exe.replace('/', '\\').lower().startswith(windir)
    elif platform.system() == 'Darwin':
        system_path = exe.startswith(('/System/Library/', '/usr/libexec/', '/usr/sbin/'))
    else:
        system_path = exe.startswith(('/lib/systemd/', '/usr/lib/systemd/', '/usr/libexec/')) or pid <= 2

    name_lower = (name or '').lower()
    if agent_match:
        category = 'agent'
    elif runtime in ('python', 'node', 'java', 'dotnet', 'powershell', 'cmd', 'shell'):
        category = 'dev'
    elif stem.lower() in SYSTEM_NAMES or name_lower in SYSTEM_NAMES:
        category = 'system'
    elif bundle:
        category = 'app'
    elif title and not system_path:
        category = 'app'
    elif title and stem.lower() not in SYSTEM_NAMES:
        category = 'app'
    elif system_path:
        category = 'system'
    else:
        category = 'background'

    if agent_match and runtime is None:
        # Tag apps that embed an agent harness too, but keep dev names intact.
        category = 'agent'

    return {'app': app_name, 'appId': app_id, 'company': company, 'category': category,
            'runtime': runtime, 'agent': agent_match}


def group_processes(processes, app_energy=None):
    """Collapse processes into app rows with aggregates."""
    app_energy = app_energy or {}
    groups = {}
    total_cpu = 0.0
    for process in processes:
        cpu = process.get('cpu')
        if isinstance(cpu, (int, float)) and math.isfinite(cpu) and cpu > 0:
            total_cpu += cpu
    for process in processes:
        group_id = process.get('appId') or 'pid:%s:%s' % (process['pid'], process.get('created'))
        group = groups.get(group_id)
        category = process.get('category') or 'background'
        if group is None:
            group = {'id': group_id, 'name': process.get('app') or process.get('name') or 'Unknown',
                     'exe': process.get('exe') or '', 'company': process.get('company') or '',
                     'category': category, 'runtime': process.get('runtime'),
                     'processes': []}
            groups[group_id] = group
        else:
            if CATEGORY_PRIORITY.get(category, 0) > CATEGORY_PRIORITY.get(group['category'], 0):
                group.update(name=process.get('app') or group['name'], category=category,
                             runtime=process.get('runtime') or group.get('runtime'))
            if not group.get('company') and process.get('company'):
                group['company'] = process['company']
        group['processes'].append(process)
    rows = []
    for group in groups.values():
        processes = sorted(group['processes'],
                           key=lambda p: (-(p.get('cpu') or 0), p.get('name') or '', p['pid']))
        cpus = [p['cpu'] for p in processes if isinstance(p.get('cpu'), (int, float))]
        reads = [p['readRate'] for p in processes if isinstance(p.get('readRate'), (int, float))]
        writes = [p['writeRate'] for p in processes if isinstance(p.get('writeRate'), (int, float))]
        cpu_sum = sum(cpus) if cpus else None
        group.update({
            'processes': processes,
            'cpu': cpu_sum,
            'memory': sum(p.get('memory') or 0 for p in processes),
            'readRate': sum(reads) if reads else None,
            'writeRate': sum(writes) if writes else None,
            'sessionWh': float(app_energy.get(group['id'], 0.0)),
            'cpuShare': (max(0.0, cpu_sum) / total_cpu) if (cpu_sum is not None and total_cpu > 0) else 0.0,
            'processCount': len(processes),
        })
        rows.append(group)
    rows.sort(key=lambda g: (-(g['cpu'] if g['cpu'] is not None else -1), g['name'].lower()))
    return rows
