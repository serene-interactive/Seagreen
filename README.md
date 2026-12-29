<p align="center">
  <img src="docs/assets/seagreen-logo.png" width="116" height="116" alt="Seagreen — a sage-green water droplet with flowing contours on deep forest green">
</p>

<h1 align="center">Seagreen</h1>
<p align="center"><strong>A lighter footprint. A clearer picture.</strong></p>
<p align="center">Thoughtful tools for understanding your computer.<br>Observe your workloads, measure changes, and make every adjustment count.</p>
<p align="center">
  <a href="https://github.com/serene-interactive/Seagreen/releases/latest">Download</a> ·
  <a href="#windows--web-dashboard">Windows &amp; web dashboard</a> ·
  <a href="#terminal">Terminal</a> ·
  <a href="https://sereneinteractive.com">By Serene Interactive</a>
</p>

[![Made by Serene Interactive, Global](https://img.shields.io/badge/Made%20by-Serene%20Interactive-3d8b6f?style=for-the-badge)](https://sereneinteractive.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-4a9b6e?style=for-the-badge)](LICENSE)

## A considered workspace

- **Applications, not process noise.** Real names from version metadata, grouped by application, sorted into Apps, Background, Developers, Agents and System — with a live CPU / power / memory graph for any selected app or process.
- **A footprint with sources.** Measured hardware power first (Linux RAPL, discharging Windows battery), otherwise a clearly labelled CPU-load estimate; carbon from named grid datasets; eco-equivalents with visible assumptions.
- **Local dashboard** for Windows, Linux and macOS — loopback-only, per-launch token, no remote assets, bundled fonts.
- **Recordings, comparisons and exports.** Same device, same power source, same work unit and at least 90% coverage before savings are shown.
- **Efficiency launcher** for explicitly selected background jobs.
- **Green Mode** — lower a chosen process to idle priority and pin it to one CPU core, with a one-click Restore that puts the original priority and affinity back.
- **Terminal tools** — `seagreen run -- python train.py`, `seagreen list`, `seagreen monitor` and confirmed quit/force-quit controls.
- **Native SwiftUI app for macOS 13+** with a menu-bar monitor (its measurement core follows the same rules; see [measurement details](docs/measurement.md)).

No account, telemetry, remote UI assets, or administrator access for ordinary monitoring.

## Windows / web dashboard

Install Python, download or clone this repository, then run:

```bash
python -m pip install .
python -m seagreen web
```

On Windows, you can also double-click **Launch Seagreen.cmd**. It creates a local virtual environment, installs the package, and opens the dashboard. The initial install needs an internet connection for Python dependencies.

The dashboard binds only to `127.0.0.1` and opens with a private per-launch token. If port 8080 is taken, use `seagreen web --port 8081`.

Pages:

- **Overview** — live CPU, memory, power and carbon rate; five-minute chart (CPU, power or carbon); top applications; session footprint.
- **Applications** — grouped applications with publisher, process count, memory, disk I/O and CPU; expand for per-process actions (Quit / Force quit with confirmation and PID + start-time validation).
- **Footprint** — session energy, carbon footprint, power provenance, estimate profile, grid region picker (countries from Our World in Data / Ember plus all 27 U.S. EPA eGRID2023 subregions), eco-equivalents and a static README badge.
- **Experiments** — recordings, side-by-side comparisons, CSV/JSON exports.
- **Efficiency** — launch an explicit command with lower-impact scheduling (below-normal priority + EcoQoS on Windows, `taskpolicy` on macOS, `nice` on Linux).
- **Measurement** — every source, scope, assumption and privacy note.

Application rows stay in place while values update. Use **Refresh list** or change the sort to reorder and clear stopped apps.

## Terminal

```bash
seagreen                  # interactive slash commands
seagreen list python
seagreen monitor --pid 1234 --duration 60

# Measure a wrapped command over its full lifecycle and save it as a recording:
seagreen run --tag "train baseline" -- python train.py
seagreen run --json --duration 30 -- python server.py
seagreen run --help
```

`/list`, `/track`, `/web`, `/gui`, `/agents`, `/help`, and `/quit` remain available. Use `/stop <pid>` to request quit or `/kill <pid>` to force quit, with confirmation. `/green <pid>` lowers a process to idle priority and pins it to one CPU core; `/ungreen <pid>` restores it and `/green-list` shows active entries. Shell commands `seagreen stop <pid>`, `seagreen kill <pid>`, `seagreen green <pid>`, and `seagreen ungreen <pid>` work too. Background scheduling is in the explicit job launcher. Legacy estimate APIs remain in `tracker.py` for compatibility; the v3 interfaces do not use them.

## Measurement

Power readings always identify their scope and kind:

| Kind | Source |
| --- | --- |
| Measured | Linux RAPL CPU-package counters; Windows whole-device battery discharge while unplugged (`CallNtPowerInformation`) |
| Estimated | CPU-load model (`idle + (max − idle) × CPU%`) with laptop (2.5–35 W) or desktop (8–95 W) CPU-package profiles, when no measured source answers |

Carbon footprint = energy × grid CO₂e intensity. Country averages come from Our World in Data / Ember (latest year per country); U.S. subregions and the U.S. average come from EPA eGRID2023; when Great Britain is selected, the live national intensity from the Carbon Intensity API is requested every 30 minutes (no usage data is sent). Eco-equivalents list their assumptions next to each figure.

Per-application power and carbon are apportioned by CPU share — useful for comparison, not per-app metering. Savings comparisons require matching devices and sources, completed-work units, and at least 90% power coverage. See [measurement details](docs/measurement.md).

## Native macOS app

Download the macOS ZIP or DMG from [Releases](https://github.com/serene-interactive/Seagreen/releases), then move **Seagreen.app** into Applications. Python is not required. Universal packages support Apple silicon and Intel Macs running macOS 13 or later. It includes the process and system counters, battery and powermetrics power sources, recordings, comparisons and efficiency launcher. The 3.1 dashboard additions (application grouping, grid picker, footprint view, `seagreen run`) are specified for the Swift app in the Windows→macOS parity briefing.

Local builds are ad-hoc signed, not Apple-notarized. macOS may require an explicit **Open Anyway** action in Privacy & Security.

## Updating

Use **Get updates** in the dashboard footer or the Mac app's Seagreen menu to open the latest GitHub release. Updates are installed manually.

- **macOS:** quit Seagreen and replace the app in Applications with the latest download. Local recordings remain in place.
- **Windows / Python:** stop the monitor, pull the updated source, then run `Launch Seagreen.cmd` again (or `python -m pip install --upgrade .` and restart).

## Build & test

```bash
python -m unittest discover -s tests -v
node tests/test_web_rows.cjs        # needs Playwright; SEAGREEN_CHROME can point at a local browser
bash desktop/scripts/build.sh
bash desktop/scripts/test.sh
ARCH=x86_64 bash desktop/scripts/build.sh
bash desktop/scripts/package.sh
```

macOS builds require matching Apple Command Line Tools and SDK versions. `SDKROOT` can select an installed compatible SDK. Every build creates a fresh app bundle under `desktop/build/apps/`; it never overwrites an open app. ZIP/DMG packages are created under `desktop/build/releases/`.

MIT · Serene Interactive · [sereneinteractive.com](https://sereneinteractive.com)
