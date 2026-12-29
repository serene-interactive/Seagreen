"""Seagreen — terminal entry point and local web launcher."""
import argparse
import json
import shlex
import sys
import time
import webbrowser
from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Confirm
from rich.text import Text
import psutil
from . import __version__
from .control import inspect_target, control_process
from .greenmode import GREEN as green_mode
from .monitor import Monitor

console = Console()


def process_table(sample, name='', pid=None):
    table = Table(title='Seagreen · observed process counters', border_style='#4a8060')
    for title in ['PID', 'Process', 'CPU / core', 'Resident memory', 'Disk I/O']:
        table.add_column(title, justify='left' if title == 'Process' else 'right')
    if not sample:
        table.caption = 'Collecting the first sample… Run /list again in a moment.'
        return table
    for process in sample['processes']:
        label = process.get('app') or process['name']
        if name and name.lower() not in (process['name'] + ' ' + label).lower():
            continue
        if pid is not None and process['pid'] != pid:
            continue
        cpu = '—' if process['cpu'] is None else f"{process['cpu']:.1f}%"
        io = '—' if process['readRate'] is None and process['writeRate'] is None else f"{((process['readRate'] or 0) + (process['writeRate'] or 0)) / 1024:.0f} KB/s"
        table.add_row(str(process['pid']), Text(label), cpu, f"{process['memory'] / 1024**2:.1f} MB", io)
        if table.row_count >= 30:
            break
    table.caption = '100% CPU = one logical core. Power is measured where supported and otherwise a labelled estimate in the dashboard.'
    return table


def wait_for_sample(monitor, timeout=15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = monitor.snapshot()
        if state['sample'] and state['sample'].get('cpu') is not None:
            return state['sample']
        time.sleep(0.1)
    return monitor.snapshot()['sample']


def live_monitor(monitor, pid=None, seconds=None):
    started = time.monotonic()
    try:
        with Live(console=console, refresh_per_second=1) as display:
            while seconds is None or time.monotonic() - started < seconds:
                state = monitor.snapshot()
                display.update(process_table(state['sample'], pid=pid))
                time.sleep(1)
    except KeyboardInterrupt:
        pass


def terminate_prompt(pid, force=False):
    try:
        created = psutil.Process(pid).create_time()
        proc = inspect_target(pid, created)
        name = proc.name()
    except psutil.Error as error:
        raise ValueError('Process unavailable. Refresh the process list.') from error
    mode = 'Force quit' if force else 'Request quit'
    detail = 'Unsaved work will be lost.' if force else 'The app may handle or ignore this request. Save work first.'
    console.print(Panel(Text(f'{name} · PID {pid}\n{detail}\nOnly this process is targeted; children may remain.'), title=mode, border_style='#4a8060'))
    if not sys.stdin.isatty():
        raise ValueError('An interactive terminal is required to confirm process control.')
    if Confirm.ask('Continue?', default=False):
        console.print(control_process(pid, created, 'force' if force else 'quit')['message'], markup=False)
    else:
        console.print('[dim]Cancelled. Nothing was changed.[/dim]')


def print_run_summary(report):
    table = Table(box=None, show_header=False, padding=(0, 2))
    table.add_column(style='#4a8060', no_wrap=True)
    table.add_column(justify='right')
    exit_text = str(report['exitCode']) + (' (timed out)' if report.get('timedOut') else '')
    table.add_row('Command', ' '.join(report['command']))
    table.add_row('Exit code', exit_text)
    table.add_row('Duration', f"{report['durationSeconds']:.2f} s")
    table.add_row('CPU · % of all cores', f"{report['avgCpuPercent']:.1f}% avg · {report['peakCpuPercent']:.1f}% peak")
    table.add_row('Memory', f"{report['avgMemoryMB']:.1f} MB avg · {report['peakMemoryMB']:.1f} MB peak")
    if report['powerKeys']:
        kinds = ', '.join(kind or 'unknown' for kind in report['powerKinds']) or 'source'
        table.add_row('Energy · apportioned estimate', f"{report['energyWh']:.4f} Wh ({kinds})")
    else:
        table.add_row('Energy', 'No power reading available')
    if report['carbonGrams'] is not None:
        table.add_row('Carbon · estimate', f"{report['carbonGrams']:.4f} g CO₂e")
        table.add_row('Grid', f"{report['gridRegion']} · {report['gridIntensityGPerKWh']} g CO₂e/kWh")
    console.print(Panel(table, title='Seagreen run', border_style='#4a8060'))
    console.print(f"[dim]Saved as a recording ({report['recordId']}) — open Experiments in the dashboard to compare it.[/dim]")


def green_prompt(pid, enable=True):
    try:
        proc = psutil.Process(pid)
        created = proc.create_time()
        name = proc.name()
    except psutil.Error as error:
        raise ValueError('Process unavailable. Refresh the process list.') from error
    if enable:
        detail = 'Lowest scheduling priority and pinned to one CPU core. The process may slow down. It stays that way until you disable Green Mode or exit Seagreen.'
        console.print(Panel(Text(f'{name} · PID {pid}\n{detail}\nOnly this process is targeted; children are not changed.'), title='Green Mode', border_style='#4a8060'))
        if not sys.stdin.isatty():
            raise ValueError('An interactive terminal is required to confirm Green Mode.')
        if not Confirm.ask('Enable Green Mode?', default=False):
            console.print('[dim]Cancelled. Nothing was changed.[/dim]')
            return
    try:
        result = green_mode.enable(pid, created) if enable else green_mode.disable(pid, created)
    except ValueError as error:
        raise ValueError(str(error)) from error
    console.print(result['message'], markup=False)


def green_list():
    rows = green_mode.status()
    if not rows:
        console.print('[dim]No processes in Green Mode.[/dim]')
        return
    table = Table(title='Green Mode processes', border_style='#4a8060')
    table.add_column('PID', justify='right'); table.add_column('Process'); table.add_column('Priority'); table.add_column('CPU affinity', justify='right')
    for row in rows:
        table.add_row(str(row['pid']), row['name'], 'lowest' if row['priority_changed'] else '—', row['affinity'])
    console.print(table)


def show_help():
    table = Table(box=None, padding=(0, 2), show_header=False)
    table.add_column(style='#79ab8b'); table.add_column()
    for command, detail in [('/list [name]', 'Browse resource usage'), ('/track [pid] [seconds]', 'Live monitoring · Ctrl+C returns here'), ('/stop <pid>', 'Request a process to quit'), ('/kill <pid>', 'Force quit · confirmation required'), ('/green <pid>', 'Lowest priority + one CPU core · reversible'), ('/ungreen <pid>', 'Restore a process from Green Mode'), ('/green-list', 'Show processes in Green Mode'), ('/web or /gui', 'Open the local dashboard'), ('/agents [runtime]', 'Filter by runtime name'), ('/quit', 'Exit Seagreen')]:
        table.add_row(Text(command), Text(detail))
    console.print(Panel(table, title='Your workspace', border_style='#4a8060'))
    console.print('[dim]Recordings, exports and background scheduling are available in /web.[/dim]')


def interactive():
    console.print(Panel(f'[bold #79ab8b]SEAGREEN {__version__}[/bold #79ab8b]  ·  BY SERENE INTERACTIVE\n\nA lighter footprint. A clearer picture.\n[dim]Local monitoring · no account · no telemetry[/dim]', border_style='#4a8060', padding=(1, 2)))
    show_help()
    monitor = Monitor()
    monitor.start()
    web = None
    try:
        while True:
            try:
                command = shlex.split(console.input('[#397956]seagreen > [/#397956]'))
                if not command:
                    continue
                name, args = command[0].lstrip('/'), command[1:]
                if name in ('quit', 'exit'):
                    break
                if name in ('web', 'gui'):
                    from .server import start_web_server
                    if web is None:
                        for port in range(8080, 8091):
                            web = start_web_server(port)
                            if web:
                                break
                    if web:
                        console.print('Opening your private local dashboard. Keep this terminal running.')
                        webbrowser.open(web.launch_url)
                    else:
                        console.print('Local ports 8080–8090 are busy.')
                elif name == 'list':
                    console.print(process_table(monitor.snapshot()['sample'], name=' '.join(args)))
                elif name in ('track', 'agent-track', 'monitor', 'agent-monitor'):
                    pid = int(args[0]) if args else None
                    seconds = float(args[1]) if len(args) > 1 else None
                    live_monitor(monitor, pid, seconds)
                elif name == 'agents':
                    console.print('Runtime name filtering is not proof that a process is an AI agent.')
                    console.print(process_table(monitor.snapshot()['sample'], name=args[0] if args else 'python'))
                elif name in ('stop', 'kill'):
                    if len(args) != 1:
                        raise ValueError('Usage: /' + name + ' <pid>')
                    terminate_prompt(int(args[0]), force=name == 'kill')
                elif name in ('green', 'ungreen'):
                    if len(args) != 1:
                        raise ValueError('Usage: /' + name + ' <pid>')
                    green_prompt(int(args[0]), enable=name == 'green')
                elif name == 'green-list':
                    green_list()
                elif name == 'help':
                    show_help()
                else:
                    console.print('Unknown command. Type /help.')
            except (ValueError, OSError) as error:
                console.print(str(error), markup=False)
            except (EOFError, KeyboardInterrupt):
                break
    finally:
        monitor.stop()
        if web:
            web.shutdown(); web.server_close()


def main():
    if len(sys.argv) == 1:
        interactive()
        return
    if sys.argv[1] in ('web', '--web', 'gui'):
        from .server import main as web_main
        del sys.argv[1]
        web_main()
        return
    parser = argparse.ArgumentParser(description='Seagreen v%s — local monitoring' % __version__)
    parser.add_argument('--version', action='version', version='Seagreen ' + __version__)
    sub = parser.add_subparsers(dest='command', required=True)
    listing = sub.add_parser('list', help='List observed processes')
    listing.add_argument('name', nargs='?', default='')
    tracking = sub.add_parser('monitor', help='Live process resource counters')
    tracking.add_argument('--pid', type=int)
    tracking.add_argument('--duration', type=float)
    sub.add_parser('web', help='Open the local web UI')
    running = sub.add_parser('run', help='Run and measure a command, saving a recording')
    running.add_argument('--duration', type=float, help='Stop the command after this many seconds')
    running.add_argument('--tag', help='Title for the saved recording')
    running.add_argument('--json', action='store_true', dest='json_output', help='Print the report as JSON')
    running.add_argument('arguments', nargs=argparse.REMAINDER, metavar='command', help='Command and arguments (use -- before them)')
    for name, description in [('stop', 'Request a process to quit'), ('kill', 'Force quit a process'),
                              ('green', 'Put a process in Green Mode (lowest priority + one core)'),
                              ('ungreen', 'Restore a process from Green Mode')]:
        control = sub.add_parser(name, help=description + (' (confirmation required)' if name in ('stop', 'kill', 'green') else ''))
        control.add_argument('pid', type=int)
    args = parser.parse_args()
    if args.command in ('stop', 'kill'):
        try:
            terminate_prompt(args.pid, force=args.command == 'kill')
        except (ValueError, OSError) as error:
            parser.exit(1, str(error) + '\n')
        except (KeyboardInterrupt, EOFError):
            parser.exit(1, 'Cancelled.\n')
        return
    if args.command in ('green', 'ungreen'):
        try:
            green_prompt(args.pid, enable=args.command == 'green')
        except (ValueError, OSError) as error:
            parser.exit(1, str(error) + '\n')
        except (KeyboardInterrupt, EOFError):
            parser.exit(1, 'Cancelled.\n')
        return
    if args.command == 'run':
        command = list(args.arguments)
        if command and command[0] == '--':
            command = command[1:]
        try:
            from .runner import run_measured
            report = run_measured(command, duration=args.duration, tag=args.tag)
        except (ValueError, OSError) as error:
            parser.exit(1, str(error) + '\n')
        except KeyboardInterrupt:
            parser.exit(130, 'Interrupted.\n')
        if args.json_output:
            print(json.dumps(report, indent=2))
        else:
            print_run_summary(report)
        return report['exitCode']
    monitor = Monitor()
    monitor.start()
    try:
        if args.command == 'list':
            console.print(process_table(wait_for_sample(monitor), name=args.name))
        elif args.command == 'monitor':
            live_monitor(monitor, args.pid, args.duration)
    finally:
        monitor.stop()


if __name__ == '__main__':
    sys.exit(main())
