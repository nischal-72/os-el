#!/usr/bin/env python3
"""
AMMWCS Top - Live TUI scheduler monitor.

A real-time terminal-based process and scheduling metrics monitor.
"""
import argparse
import json
import time  # Added for time.sleep() in sanity check
from datetime import datetime
from typing import Optional, List
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer
from textual import work

from .models import MetricsCache, SystemSnapshot, ProcessSnapshot
from .collectors import collect_system_metrics, collect_all_processes, collect_all_psi
from .collectors.cpu import parse_proc_stat
from .ui import HeaderBar, SystemPanel, WeightsPanel, PressurePanel, SchedulerBanner, ProcessTable, FooterBar
from .scheduler import AMMWCSEngine


class AMMWCSTopApp(App):
    """AMMWCS Top live monitor application."""
    
    CSS = """
    Screen {
        layout: vertical;
    }
    
    #header_bar {
        height: 1;
        background: $surface;
        color: $text;
        padding: 0 1;
    }
    
    #main_container {
        layout: horizontal;
        height: 1fr;
    }
    
    #system_panel {
        width: 40;
        background: $surface;
        padding: 1;
        border: solid $primary;
    }
    
    #pressure_panel {
        width: 1fr;
        background: $surface;
        padding: 1;
        border: solid $primary;
    }
    
    #weights_panel {
        width: 40;
        background: $surface;
        padding: 1;
        border: solid $primary;
    }
    
    #scheduler_banner {
        height: 3;
        background: $surface;
        padding: 1;
        border: solid green;
    }
    
    #process_table {
        height: 1fr;
        background: $surface;
    }
    
    #footer_bar {
        height: 1;
        background: $surface;
        padding: 0 1;
    }
    """
    
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh_now", "Refresh"),
        ("plus", "increase_interval", "Faster"),
        ("minus", "decrease_interval", "Slower"),
        ("s", "cycle_sort", "Sort"),
        ("a", "toggle_adaptive", "Adaptive"),
        ("p", "toggle_pause", "Pause"),
    ]
    
    def __init__(
        self,
        refresh_interval: float = 0.5,
        top_n: int = 30,
        filter_pids: Optional[List[int]] = None,
        no_psi: bool = False,
        log_file: Optional[str] = None,
        debug_mode: bool = False,
        auto_top: bool = False,
        cpu_scale_cores: bool = False
    ):
        super().__init__()
        self.refresh_interval = refresh_interval
        self.top_n = top_n
        self.filter_pids = filter_pids
        self.no_psi = no_psi
        self.log_file = log_file
        self.debug_mode = debug_mode
        self.auto_top = auto_top
        self.cpu_scale_cores = cpu_scale_cores
        self.paused = False
        
        # Data cache
        self.cache = MetricsCache()
        
        # AMMWCS Scheduler Engine
        self.ammwcs = AMMWCSEngine(adaptive=True)
        
        # Widgets (will be initialized in compose)
        self.header_bar = None
        self.system_panel = None
        self.weights_panel = None
        self.pressure_panel = None
        self.scheduler_banner = None
        self.process_table = None
        self.footer_bar = None
    
    def compose(self) -> ComposeResult:
        """Compose the UI layout."""
        self.header_bar = HeaderBar(self.refresh_interval)
        self.system_panel = SystemPanel()
        self.weights_panel = WeightsPanel()
        self.pressure_panel = PressurePanel()
        self.scheduler_banner = SchedulerBanner()
        self.process_table = ProcessTable()
        self.footer_bar = FooterBar()
        
        yield self.header_bar
        with Horizontal(id="main_container"):
            with Vertical():
                yield self.system_panel
                yield self.weights_panel
            yield self.pressure_panel
        yield self.scheduler_banner
        yield self.process_table
        yield self.footer_bar
    
    def on_mount(self) -> None:
        """Start the refresh loop when app mounts."""
        self.refresh_data()
        self.set_interval(self.refresh_interval, self.refresh_data)
    
    @work(exclusive=True)
    async def refresh_data(self) -> None:
        """Collect and update all metrics."""
        if self.paused:
            return
        
        # Update header with current time
        current_time = datetime.now().strftime("%H:%M:%S")
        self.header_bar.update_header(current_time)
        
        # Save previous CPU total BEFORE collecting new metrics
        prev_cpu_total = sum(self.cache.prev_cpu_times) if self.cache.prev_cpu_times else 0
        prev_timestamp = self.cache.prev_timestamp
        
        # Collect system metrics (this updates cache.prev_cpu_times)
        system_snapshot = collect_system_metrics(self.cache)
        
        if not system_snapshot:
            return
        
        # Collect PSI if enabled
        if not self.no_psi:
            psi_data = collect_all_psi()
            system_snapshot.psi_cpu = psi_data['cpu']
            system_snapshot.psi_io = psi_data['io']
            system_snapshot.psi_mem = psi_data['memory']
        
        # Compute deltas for process CPU% calculation
        current_cpu_total = sum(self.cache.prev_cpu_times) if self.cache.prev_cpu_times else 0
        total_cpu_delta = current_cpu_total - prev_cpu_total
        time_delta = system_snapshot.timestamp - prev_timestamp
        
        # Collect process metrics using proper deltas
        process_snapshots = collect_all_processes(
            self.cache,
            total_cpu_delta,
            time_delta,
            self.filter_pids
        )
        
        # Update cache with current snapshots
        self.cache.system = system_snapshot
        self.cache.processes = {p.pid: p for p in process_snapshots}
        
        # Score processes with AMMWCS
        scored_processes = self.ammwcs.score_processes(process_snapshots, system_snapshot)
        
        # Update weights if adaptation window elapsed
        self.ammwcs.update_weights(system_snapshot, scored_processes)
        
        # Select next process to schedule
        next_proc = self.ammwcs.select_next(scored_processes)
        
        # Find max runqueue wait
        max_rq_wait = 0.0
        max_rq_wait_pid = 0
        if process_snapshots:
            max_proc = max(process_snapshots, key=lambda p: p.rq_wait_ms)
            max_rq_wait = max_proc.rq_wait_ms
            max_rq_wait_pid = max_proc.pid
        
        # Debug output if enabled
        if self.debug_mode:
            self._print_debug(system_snapshot, scored_processes, total_cpu_delta, time_delta)
        
        # Update UI
        self.system_panel.update_system(system_snapshot)
        self.weights_panel.update_weights(self.ammwcs.get_weights(), self.ammwcs.is_adaptive())
        self.pressure_panel.update_pressure(system_snapshot, max_rq_wait, max_rq_wait_pid)
        self.scheduler_banner.update_decision(next_proc)
        self.process_table.update_processes(scored_processes, self.top_n)
        
        # Log to file if enabled
        if self.log_file:
            self._log_snapshot(system_snapshot, scored_processes)
    
    def _print_debug(self, system: SystemSnapshot, processes: List[ProcessSnapshot], total_delta: int, time_delta: float):
        """Print debug information."""
        print(f"\n=== DEBUG SNAPSHOT ===")
        print(f"Current time: {datetime.now().strftime('%H:%M:%S')}")
        print(f"Time delta: {time_delta:.3f}s")
        print(f"Total CPU jiffies delta: {total_delta}")
        print(f"System CPU util: {system.cpu_util_pct:.1f}%")
        print(f"Context switch rate: {system.ctx_switch_rate:.0f}/s")
        print(f"Runnable/Total tasks: {system.runnable_tasks}/{system.total_tasks}")
        print(f"Process count: {len(processes)}")
        print(f"PIDs reused from cache: {sum(1 for p in processes if self.cache.processes.get(p.pid))}")
        
        # Sample top 3 processes
        top3 = sorted(processes, key=lambda p: p.cpu_pct, reverse=True)[:3]
        print(f"\nTop 3 by CPU%:")
        for p in top3:
            print(f"  PID {p.pid} ({p.comm}): CPU={p.cpu_pct:.1f}% RQ_WAIT={p.rq_wait_ms:.2f}ms")
        print("======================\n")
    
    def _log_snapshot(self, system: SystemSnapshot, processes: List[ProcessSnapshot]):
        """Log snapshot to file in JSON Lines format."""
        try:
            with open(self.log_file, 'a') as f:
                data = {
                    'timestamp': system.timestamp,
                    'system': {
                        'cpu_util_pct': system.cpu_util_pct,
                        'load_avg': system.load_avg,
                        'runnable_tasks': system.runnable_tasks,
                        'total_tasks': system.total_tasks,
                        'ctx_switch_rate': system.ctx_switch_rate
                    },
                    'processes': [
                        {
                            'pid': p.pid,
                            'comm': p.comm,
                            'cpu_pct': p.cpu_pct,
                            'rq_wait_ms': p.rq_wait_ms
                        }
                        for p in processes[:10]  # Top 10 only
                    ]
                }
                f.write(json.dumps(data) + '\n')
        except Exception:
            pass
    
    def action_quit(self) -> None:
        """Quit the application."""
        self.exit()
    
    def action_refresh_now(self) -> None:
        """Force immediate refresh."""
        self.refresh_data()
    
    def action_increase_interval(self) -> None:
        """Increase refresh interval (faster updates)."""
        self.refresh_interval = max(0.1, self.refresh_interval - 0.1)
        self.header_bar.refresh_interval = self.refresh_interval
    
    def action_decrease_interval(self) -> None:
        """Decrease refresh interval (slower updates)."""
        self.refresh_interval = min(2.0, self.refresh_interval + 0.1)
        self.header_bar.refresh_interval = self.refresh_interval
    
    def action_cycle_sort(self) -> None:
        """Cycle through sort keys."""
        self.process_table.cycle_sort()
        self.refresh_data()
    
    def action_toggle_pause(self) -> None:
        """Pause/resume updates."""
        self.paused = not self.paused
    
    def action_toggle_adaptive(self) -> None:
        """Toggle adaptive weight adjustment."""
        self.ammwcs.toggle_adaptive()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="AMMWCS Top - Live TUI scheduler monitor",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--interval',
        type=float,
        default=0.5,
        help='Refresh interval in seconds (default: 0.5)'
    )
    
    parser.add_argument(
        '--top',
        type=int,
        default=30,
        help='Show top N processes (default: 30)'
    )
    
    parser.add_argument(
        '--sort',
        choices=['cpu', 'rqwait', 'ctx', 'io'],
        default='cpu',
        help='Initial sort key (default: cpu)'
    )
    
    parser.add_argument(
        '--pids',
        type=str,
        help='Monitor only these PIDs (comma-separated)'
    )
    
    parser.add_argument(
        '--no-psi',
        action='store_true',
        help='Disable PSI even if available'
    )
    
    parser.add_argument(
        '--log',
        type=str,
        help='Log snapshots to file (JSON Lines format)'
    )
    
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug output (prints metrics to stdout)'
    )
    
    parser.add_argument(
        '--auto-top',
        action='store_true',
        help='Auto-scan all PIDs and show top N by CPU%'
    )
    
    parser.add_argument(
        '--cpu-scale-cores',
        action='store_true',
        help='Scale CPU% by core count (htop-style, default: off)'
    )
    
    parser.add_argument(
        '--sanity-check',
        action='store_true',
        help='Take 2 snapshots 1s apart, print metrics, and exit'
    )
    
    args = parser.parse_args()
    
    # Parse PIDs if provided
    filter_pids = None
    if args.pids:
        try:
            filter_pids = [int(p.strip()) for p in args.pids.split(',')]
        except ValueError:
            print(f"Error: Invalid PID list: {args.pids}")
            return 1
    
    # Sanity check mode - take 2 snapshots 1 second apart
    if args.sanity_check:
        print("=== AMMWCS Top Sanity Check ===")
        print("Taking snapshot 1...")
        
        cache = MetricsCache()
        
        # First snapshot
        system1 = collect_system_metrics(cache)
        if not system1:
            print("Error: Failed to collect first snapshot")
            return 1
        
        prev_cpu_total = sum(cache.prev_cpu_times) if cache.prev_cpu_times else 0
        prev_timestamp = cache.prev_timestamp
        
        processes1 = collect_all_processes(cache, 0, 0.0, filter_pids)
        
        print(f"Snapshot 1: {len(processes1)} processes found")
        print(f"Waiting 1 second...\n")
        
        # Wait 1 second
        time.sleep(1.0)
        
        # Second snapshot
        print("Taking snapshot 2...")
        system2 = collect_system_metrics(cache)
        if not system2:
            print("Error: Failed to collect second snapshot")
            return 1
        
        current_cpu_total = sum(cache.prev_cpu_times) if cache.prev_cpu_times else 0
        total_cpu_delta = current_cpu_total - prev_cpu_total
        time_delta = system2.timestamp - prev_timestamp
        
        processes2 = collect_all_processes(cache, total_cpu_delta, time_delta, filter_pids)
        
        # Display results
        data = {
            'interval': f"{time_delta:.3f}s",
            'total_cpu_delta': total_cpu_delta,
            'system': {
                'cpu_util_pct': system2.cpu_util_pct,
                'load_avg': system2.load_avg,
                'runnable_tasks': system2.runnable_tasks,
                'total_tasks': system2.total_tasks,
                'ctx_switch_rate': system2.ctx_switch_rate
            },
            'process_stats': {
                'total_scanned': len(processes2),
                'with_cpu_activity': sum(1 for p in processes2 if p.cpu_pct > 0)
            },
            'top_5_by_cpu': [
                {
                    'pid': p.pid,
                    'comm': p.comm,
                    'state': p.state,
                    'cpu_pct': round(p.cpu_pct, 2),
                    'rq_wait_ms': round(p.rq_wait_ms, 2)
                }
                for p in sorted(processes2, key=lambda x: x.cpu_pct, reverse=True)[:5]
            ]
        }
        print(json.dumps(data, indent=2))
        print("\n=== Validation Tips ===")
        print(f"1. CPU util should be > 0 if system is active")
        print(f"2. Compare top processes to 'top' command")
        print(f"3. Total tasks ({system2.total_tasks}) should match system")
        print(f"4. Runnable tasks: {system2.runnable_tasks}")
        return 0
    
    # Run TUI app
    app = AMMWCSTopApp(
        refresh_interval=args.interval,
        top_n=args.top,
        filter_pids=filter_pids,
        no_psi=args.no_psi,
        log_file=args.log,
        debug_mode=args.debug,
        auto_top=args.auto_top,
        cpu_scale_cores=args.cpu_scale_cores
    )
    
    app.run()
    return 0


if __name__ == '__main__':
    exit(main())
