# Measurement

## Sources

| Data | Source | Scope |
| --- | --- | --- |
| Native Mac CPU | `proc_pidinfo`, converted from Mach ticks; host CPU tick deltas | Process or all cores |
| Web CPU | psutil cumulative user/system CPU time deltas | Process; 100% per logical core |
| Memory | Resident process counters | Shared pages may be counted more than once |
| Native system memory | Active + wired + compressed pages | Not Activity Monitor memory pressure |
| Web system memory | Total minus available memory | OS-specific definition |
| Disk I/O | OS process byte counters | May be unavailable on protected processes |
| Windows battery power | `CallNtPowerInformation(SystemBatteryState)` `Rate` when discharging | Whole-device battery discharge; unplugged only |
| Mac battery power | Optional AppleSmartBattery voltage and signed discharge current | Whole-device battery discharge; unplugged only |
| Apple power file | Known `processor.combined_power` or `cpu_power` fields, mW | CPU/GPU/ANE combined or CPU only; Apple estimate |
| Linux power | Top-level RAPL package energy counters | CPU packages, not wall-socket power |
| CPU-load estimate | `idle + (max − idle) × CPU%` | CPU package model, clearly labelled **estimated**; laptop 2.5–35 W, desktop 8–95 W |
| Grid carbon intensity | Our World in Data / Ember annual averages; U.S. EPA eGRID2023 subregions; Carbon Intensity API (GB) | g CO₂e per kWh, region and source attached |
| App power / energy | App's share of current CPU load × system power reading | Apportioned estimate, not per-app metering |

The dashboard never converts CPU percentage into watts silently. When no measured hardware source answers, it uses the CPU-load estimate only if the user has not turned estimates off, and marks every reading `estimated` with its profile and scope. Per-process CPU, memory and I/O are diagnostics, not direct energy attribution. Remote inference energy cannot be measured locally.

### Estimate profiles

- **Laptop:** 2.5 W idle → 35 W at full load (CPU package).
- **Desktop:** 8 W idle → 95 W at full load (CPU package).
- **Auto:** laptop on battery-equipped devices, desktop otherwise.
- **Off:** measured sources only.

Estimates exclude the display, drives, GPU and other components. They are useful for comparing runs under the same profile, not for billing or regulatory claims.

## Energy and comparisons

Energy is the trapezoidal integral of adjacent power readings, in Wh. Divide Wh by 1,000 for kWh. Gaps over 15 seconds, missing samples, counter decreases and source changes add no energy. Coverage is recorded separately; incomplete energy totals are not extrapolated to fill missing time. The session figure on the Footprint page integrates all valid contiguous readings regardless of source and shows coverage and each source label.

Recordings store the grid region and intensity in force when the session started. Comparisons require the same local device identifier, one matching power-source key, matching completed-work units, and at least 90% coverage. Energy per unit is recorded Wh divided by completed work. Repeat baseline and changed workloads under similar conditions; an observed difference is not proof of causation. Lower instantaneous power may take longer and consume more total energy.

Sessions stop after two hours and auto-save approximately every 30 seconds. A crash may lose the most recent unsaved samples. History is local and can be deleted or exported explicitly.

## Carbon and grid regions

- **Country averages:** carbon intensity of electricity from Our World in Data, based on Ember (latest available year; g CO₂e/kWh). Bundled in `seagreen/data/grid.json`.
- **U.S. subregions:** EPA eGRID2023 total output CO₂e emission rates for all 27 subregions plus the U.S. average, converted from lb/MWh to g/kWh. Choose the subregion that matches your utility area.
- **Live (Great Britain):** when the selected region is the United Kingdom, Seagreen requests the current national intensity from the Carbon Intensity API every 30 minutes and falls back to the annual average when offline. Only the grid-intensity request is made; no usage data is sent.
- **Auto-detect:** guessed from system locale and timezone only; never from IP geolocation. Change it on the Footprint page if it is wrong.

Eco-equivalents use fixed, visible assumptions:

| Equivalent | Assumption |
| --- | --- |
| Smartphone charges | 12 Wh per full charge |
| LED bulb hours | 10 W LED bulb |
| Google searches | 0.3 Wh per search (Google disclosure) |
| Miles in a gas car | 404 g CO₂e per mile (U.S. EPA: 8.887 kg CO₂/gal ÷ 22 mpg) |
| Tree-days | One mature tree absorbs about 21.8 kg CO₂e per year |

## Application identity

Names come from executable version metadata (FileDescription, then ProductName, then CompanyName), curated known-app mappings, then visible top-level window titles, then a cleaned executable name. Hidden system windows and titles such as "Default IME" or "DWM Notification Window" are ignored. Script and module runtimes (Python, Node.js, Java, .NET, shells) are named from the script or `-m` module.

Processes sharing an application executable, `.app` bundle or UWP package become one application row. Categories: applications (windowed or bundled), background, developers (runtimes and shells), agents (known harness-name heuristic — not proof), and system. Grouping and naming are deterministic and cached per process lifetime.

## `seagreen run`

`seagreen run -- <command>` launches the command without a shell, samples its process tree every 0.2 s, and records duration, CPU, memory and an apportioned energy/carbon estimate from the command tree's share of system CPU multiplied by the current power reading. It saves the run as a recording so it appears in Experiments. Average CPU uses total CPU time over wall duration normalised across all cores; peak CPU is the highest sampled interval. The report names the power kinds and grid source used.

## Optional Mac power file

The app does not run itself as root. On supported Apple silicon hardware, a user can run Apple's tool in Terminal:

```bash
sudo /usr/bin/powermetrics --samplers cpu_power,gpu_power -i 2000 -f plist -o /tmp/seagreen-power.plist
```

Use **Measurement → Connect power file** to select the output. Stop the Terminal sampler with Control-C when finished. Sampler availability and schemas vary by hardware and OS; unknown schemas are rejected. Files older than 10 seconds are ignored, and supported battery readings become the fallback. Only the most recent 1 MiB is read. Power files are never uploaded.

Apple describes powermetrics power as estimates, useful for optimization on the same device, not for comparisons across different Macs. CPU/GPU/ANE readings exclude the display and other components. Battery sensor fields are optional and need validation on each supported MacBook family.

## Controls and privacy

The launcher starts a user-selected executable with literal arguments, without a shell. Windows requests below-normal priority and EcoQoS; errors are shown. macOS uses `/usr/sbin/taskpolicy -b`. Linux uses `nice -n 10`. Scheduling changes can affect performance and do not guarantee energy savings.

The Efficiency stop button targets only the launched process. Applications and the CLI also offer explicit quit and force-quit controls for current-user processes, with confirmation and PID/start-time validation. Native Mac apps receive their normal Quit request; Windows GUI processes receive WM_CLOSE; other processes receive SIGTERM. Force Quit sends SIGKILL on Unix or uses Windows process termination. Unsaved work can be lost. Seagreen, its ancestors, and known critical system/session processes are blocked. Children may continue independently; use a workload's own shutdown mechanism where available. Closing a browser tab does not stop the server or a job. Stopping the web server requests termination of its launched process.

Green Mode uses the same target validation (PID + start time, current user, protected processes refused) and requires confirmation before enabling. It lowers scheduling priority to idle (Windows `IDLE_PRIORITY_CLASS`, POSIX `nice` 19) and, when the process has more than one CPU core available, pins it to its first core. The original priority and affinity are remembered in memory and restored by Disable Green Mode; on Unix a non-root user may lack permission to raise another process back to a higher priority, and the result message says which part could not be restored. Changes persist after Seagreen exits unless restored; a restart forgets the saved originals. Children are not changed.

The dashboard keeps five minutes of in-memory history per application and per process (CPU, memory and apportioned estimated watts) so the selected app or process can be charted live. Nothing from those histories is written to disk unless it is part of a recording.

The web UI requires a per-launch bearer token for every API request. It binds only to IPv4 loopback and rejects foreign Host/Origin headers. Static assets and fonts are bundled; the page CSP forbids remote scripts, styles, fonts and frames. The only outbound network requests are optional: the Great Britain live carbon-intensity fetch described above. Exported recordings contain measurements and user-entered notes, so review them before sharing.
