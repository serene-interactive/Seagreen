# Seagreen v3.1.0 — Footprint dashboard, application identity and `seagreen run`

## macOS native app — feature parity pass

- Ported the v3.1 dashboard features into the SwiftUI app: Footprint page (session energy, carbon, grid-region picker with OWID/Ember + EPA eGRID data, eco-equivalents, provenance), application category tabs, and live per-application/per-process telemetry charts (CPU, estimated power share, memory).
- Added Background Mode for individual processes using `taskpolicy` with restore; macOS has no public per-process CPU-affinity control, so this lowers scheduling priority without claiming one-core pinning.
- Grid region persists locally; the bundled grid dataset ships inside `Seagreen.app`.
- Added the Windows dashboard's continuity fallback: when no measured power source answers, a labelled CPU-load estimate (auto/laptop 2.5–35 W, desktop 8–95 W, or off) keeps energy and carbon populated. Measured battery/powermetrics readings always take priority and estimates keep their own source key.

- Rebuilt local dashboard with Serene Interactive's editorial identity (Instrument Serif + DM Sans, bundled locally; no remote assets).
- New **Applications** browser: friendly names from Windows version metadata, application grouping, category tabs (Apps, Background, Developers, Agents, System), search, sort and stable rows; per-process Quit / Force quit with confirmation.
- **Live telemetry graph** for the selected application or any selected process inside it (CPU / Power / Memory, five-minute window, hover values, avg and peak), served from compact in-memory histories.
- **Green Mode restored and reversible**: per-process Enable / Restore (idle priority + single CPU core, original values restored on disable), confirmation dialog, green chips/borders in the list, CLI `/green`, `/ungreen`, `/green-list` and `seagreen green|ungreen` commands.
- UI polish: cleaner top-bar labels, subtle transitions, styled scrollbars, accessible process rows, tick alignment, recording-state button.
- New **Footprint** page: session energy and carbon with provenance chips, CPU-load estimate profiles, grid region picker (Our World in Data / Ember countries + all 27 U.S. EPA eGRID2023 subregions), source-dated intensity, eco-equivalents with assumptions, README badge snippet.
- New **Measurement** page documenting power sources, estimates, grid data, naming, privacy and controls.
- Measured power: Linux RAPL CPU packages; Windows whole-device battery discharge via `CallNtPowerInformation` when unplugged. When no measured source answers, a labelled CPU-load estimate (laptop/desktop profiles) is used unless turned off.
- `seagreen run -- <command>` measures a wrapped command's lifecycle and saves it as a recording; `--json` and `--duration` supported.
- Settings persisted locally (`config.json` next to recordings): grid region and power estimate profile.
- Recordings now capture the grid region and intensity active at session start; comparison gating unchanged.
- Fixed: version strings now come from one source; `seagreen list` waits for a usable CPU sample instead of a fixed sleep; Windows idle pseudo-process excluded from sampling.
- Kept security model: loopback-only server, per-launch bearer token, host/origin checks, strict CSP, bundled fonts. No new runtime dependencies.

## v3.0.1

- Stable application lists and subtle CPU activity colours.

## v3.0.0 — macOS app + monitoring overhaul and redesigned web UI

- Native macOS app, refreshed Windows web UI, and a polished CLI.
- Resource monitoring, local recordings, workload comparisons, and exports.
- Quit / Force Quit, background-job controls, and the new Seagreen identity.

Mac: download the universal DMG or ZIP. Windows: extract the source ZIP and run **Launch Seagreen.cmd** with Python installed.
