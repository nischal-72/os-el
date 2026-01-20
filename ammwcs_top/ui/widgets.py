"""
Custom Textual widgets for ammwcs_top UI.
"""
from textual.widgets import Static, DataTable, ProgressBar
from textual.containers import Container, Vertical, Horizontal
from rich.text import Text
from rich.table import Table as RichTable
from typing import Optional, List
from ..models import SystemSnapshot, ProcessSnapshot


class HeaderBar(Static):
    """Top header bar with title, refresh rate, and time."""
    
    def __init__(self, refresh_interval: float):
        super().__init__()
        self.refresh_interval = refresh_interval
    
    def update_header(self, current_time: str):
        """Update header with current time."""
        header_text = Text()
        header_text.append("AMMWCS Live Scheduler Monitor", style="bold cyan")
        header_text.append(f" │ {int(self.refresh_interval * 1000)}ms", style="yellow")
        header_text.append(f" │ {current_time}", style="green")
        self.update(header_text)


class SystemPanel(Static):
    """Left panel showing system summary."""
    
    def update_system(self, snapshot: Optional[SystemSnapshot]):
        """Update system metrics display."""
        if not snapshot:
            self.update("[red]No data[/red]")
            return
        
        table = RichTable.grid(padding=(0, 2))
        table.add_column(style="cyan", justify="left")
        table.add_column(style="white")
        
        # CPU Utilization
        cpu_bar = self._make_progress_bar(snapshot.cpu_util_pct, 100, 20)
        table.add_row("CPU:", f"{snapshot.cpu_util_pct:5.1f}% {cpu_bar}")
        
        # Load Average
        l1, l5, l15 = snapshot.load_avg
        table.add_row("Load:", f"{l1:.2f} {l5:.2f} {l15:.2f}")
        
        # Runnable/Total tasks
        table.add_row("Tasks:", f"{snapshot.runnable_tasks}/{snapshot.total_tasks}")
        
        # Context switch rate
        table.add_row("Ctx/s:", f"{snapshot.ctx_switch_rate:,.0f}")
        
        # PSI (if available)
        if snapshot.psi_cpu:
            psi_bar = self._make_progress_bar(snapshot.psi_cpu.avg10, 100, 15)
            table.add_row("PSI CPU:", f"{snapshot.psi_cpu.avg10:4.1f}% {psi_bar}")
        
        if snapshot.psi_io:
            psi_bar = self._make_progress_bar(snapshot.psi_io.avg10, 100, 15)
            table.add_row("PSI I/O:", f"{snapshot.psi_io.avg10:4.1f}% {psi_bar}")
        
        self.update(table)
    
    @staticmethod
    def _make_progress_bar(value: float, max_val: float, width: int) -> str:
        """Create a simple ASCII progress bar."""
        filled = int((value / max_val) * width)
        bar = "█" * filled + "░" * (width - filled)
        return bar


class PressurePanel(Static):
    """Right panel showing scheduling pressure metrics."""
    
    def update_pressure(
        self,
        snapshot: Optional[SystemSnapshot],
        max_rq_wait: float,
        max_rq_wait_pid: int
    ):
        """Update pressure metrics display."""
        if not snapshot:
            self.update("[red]No data[/red]")
            return
        
        table = RichTable.grid(padding=(0, 2))
        table.add_column(style="yellow", justify="left")
        table.add_column(style="white")
        
        # Runqueue proxy
        table.add_row("Runqueue:", f"{snapshot.runnable_tasks} tasks")
        
        # Max RQ wait
        if max_rq_wait > 0:
            table.add_row("Max RQ Wait:", f"{max_rq_wait:.1f}ms (PID {max_rq_wait_pid})")
        
        # CPU Pressure
        if snapshot.psi_cpu:
            cpu_bar = self._make_gauge(snapshot.psi_cpu.avg10)
            table.add_row("CPU Pressure:", cpu_bar)
        else:
            table.add_row("CPU Pressure:", "[dim]N/A[/dim]")
        
        # IO Pressure
        if snapshot.psi_io:
            io_bar = self._make_gauge(snapshot.psi_io.avg10)
            table.add_row("I/O Pressure:", io_bar)
        else:
            table.add_row("I/O Pressure:", "[dim]N/A[/dim]")
        
        self.update(table)
    
    @staticmethod
    def _make_gauge(value: float) -> str:
        """Create pressure gauge with color coding."""
        filled = int((value / 100) * 10)
        
        if value < 30:
            color = "green"
        elif value < 70:
            color = "yellow"
        else:
            color = "red"
        
        bar = f"[{color}]" + "█" * filled + "[/]" + "░" * (10 - filled)
        return f"{bar} {value:5.1f}%"


class ProcessTable(DataTable):
    """Bottom panel with sortable process table."""
    
    SORT_KEYS = ['cpu', 'rqwait', 'ctx', 'io']
    
    def __init__(self):
        super().__init__()
        self.current_sort = 'cpu'
        self.cursor_type = "row"
        
        # Add columns
        self.add_column("PID", width=7)
        self.add_column("COMM", width=20)
        self.add_column("S", width=3)
        self.add_column("CPU%", width=7)
        self.add_column("RQ_WAIT", width=10)
        self.add_column("CTX", width=8)
        self.add_column("I/O", width=15)
    
    def update_processes(self, processes: List[ProcessSnapshot], top_n: int = 30):
        """Update table with process data."""
        self.clear()
        
        # Sort by current key
        if self.current_sort == 'cpu':
            processes = sorted(processes, key=lambda p: p.cpu_pct, reverse=True)
        elif self.current_sort == 'rqwait':
            processes = sorted(processes, key=lambda p: p.rq_wait_ms, reverse=True)
        elif self.current_sort == 'ctx':
            ctx_total = lambda p: p.vol_ctxt_switches_delta + p.nonvol_ctxt_switches_delta
            processes = sorted(processes, key=ctx_total, reverse=True)
        elif self.current_sort == 'io':
            io_total = lambda p: p.io_read_rate_bps + p.io_write_rate_bps
            processes = sorted(processes, key=io_total, reverse=True)
        
        # Add top N
        for proc in processes[:top_n]:
            self.add_row(
                str(proc.pid),
                proc.comm[:19],  # Truncate long names
                proc.state,
                f"{proc.cpu_pct:6.1f}",
                f"{proc.rq_wait_ms:8.2f}ms",
                f"{proc.vol_ctxt_switches_delta + proc.nonvol_ctxt_switches_delta}",
                self._format_io(proc.io_read_rate_bps, proc.io_write_rate_bps)
            )
    
    def cycle_sort(self):
        """Cycle to next sort key."""
        idx = self.SORT_KEYS.index(self.current_sort)
        self.current_sort = self.SORT_KEYS[(idx + 1) % len(self.SORT_KEYS)]
    
    @staticmethod
    def _format_io(read_bps: float, write_bps: float) -> str:
        """Format I/O rates as human-readable."""
        def fmt_bytes(b):
            if b < 1024:
                return f"{int(b)}B"
            elif b < 1024 * 1024:
                return f"{b/1024:.0f}K"
            else:
                return f"{b/(1024*1024):.1f}M"
        
        return f"{fmt_bytes(read_bps)}/{fmt_bytes(write_bps)}"


class FooterBar(Static):
    """Bottom footer with keybinding hints."""
    
    def __init__(self):
        super().__init__()
        self.update(
            "[bold]q[/]=quit  [bold]r[/]=refresh  [bold]+/-[/]=interval  "
            "[bold]s[/]=sort  [bold]/[/]=filter  [bold]p[/]=pause  [bold]h[/]=help"
        )
