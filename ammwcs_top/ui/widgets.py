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
        header_text.append("AMMWCS Shadow Scheduler", style="bold cyan")
        header_text.append(" (Read-Only)", style="dim")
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


class WeightsPanel(Static):
    """Panel showing AMMWCS weights."""
    
    def update_weights(self, weights: dict, adaptive: bool = True):
        """Update weights display."""
        table = RichTable.grid(padding=(0, 1))
        table.add_column(style="yellow", justify="left")
        table.add_column(style="white")
        
        # Display each weight with bar
        weight_items = [
            ('Fair:', 'w_fair'),
            ('Short:', 'w_short'),
            ('Inter:', 'w_inter'),
            ('Prio:', 'w_prio'),
            ('Age:', 'w_age')
        ]
        
        for label, key in weight_items:
            value = weights.get(key, 0.0)
            bar = self._make_weight_bar(value)
            table.add_row(label, f"{value:.2f} {bar}")
        
        # Adaptive mode indicator
        mode_text = "[green]ON[/]" if adaptive else "[dim]OFF[/]"
        table.add_row("", f"[Adaptive: {mode_text}]")
        
        self.update(table)
    
    @staticmethod
    def _make_weight_bar(value: float, width: int = 10) -> str:
        """Create weight visualization bar."""
        filled = int(value * width)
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


class SchedulerBanner(Static):
    """Banner showing AMMWCS scheduling decision."""
    
    def update_decision(self, selected_proc: Optional[ProcessSnapshot]):
        """Update scheduler decision display."""
        if not selected_proc:
            self.update("[dim]→ No READY processes to schedule[/]")
            return
        
        text = Text()
        text.append("→ Would schedule: ", style="bold green")
        text.append(f"PID {selected_proc.pid}", style="bold cyan")
        text.append(f" ({selected_proc.comm})", style="white")
        text.append(f" │ Score: {selected_proc.ammwcs_score:.3f}", style="yellow")
        text.append(f" │ {selected_proc.ammwcs_reason}", style="magenta")
        
        self.update(text)


class ProcessTable(DataTable):
    """Bottom panel with sortable process table."""
    
    SORT_KEYS = ['score', 'cpu', 'rqwait', 'io']
    
    def __init__(self):
        super().__init__()
        self.current_sort = 'score'  # Default to AMMWCS score
        self.cursor_type = "row"
        
        # Add columns for AMMWCS
        self.add_column("PID", width=7)
        self.add_column("COMM", width=18)
        self.add_column("S", width=3)
        self.add_column("CPU%", width=7)
        self.add_column("RQ_WAIT", width=10)
        self.add_column("SCORE", width=7)
        self.add_column("REASON", width=20)
    
    def update_processes(self, processes: List[ProcessSnapshot], top_n: int = 30):
        """Update table with process data."""
        self.clear()
        
        # Sort by current key
        if self.current_sort == 'score':
            processes = sorted(processes, key=lambda p: p.ammwcs_score, reverse=True)
        elif self.current_sort == 'cpu':
            processes = sorted(processes, key=lambda p: p.cpu_pct, reverse=True)
        elif self.current_sort == 'rqwait':
            processes = sorted(processes, key=lambda p: p.rq_wait_ms, reverse=True)
        elif self.current_sort == 'io':
            io_total = lambda p: p.io_read_rate_bps + p.io_write_rate_bps
            processes = sorted(processes, key=io_total, reverse=True)
        
        # Add top N
        for i, proc in enumerate(processes[:top_n]):
            # Color code by state
            if proc.state == 'R':
                state_style = "green"
            elif proc.state == 'S':
                state_style = "dim"
            else:
                state_style = "white"
            
            self.add_row(
                str(proc.pid),
                proc.comm[:17],  # Truncate long names
                f"[{state_style}]{proc.state}[/]",
                f"{proc.cpu_pct:6.1f}",
                f"{proc.rq_wait_ms:8.2f}ms",
                f"{proc.ammwcs_score:.3f}",
                proc.ammwcs_reason[:19]  # Truncate reason
            )
    
    def cycle_sort(self):
        """Cycle to next sort key."""
        idx = self.SORT_KEYS.index(self.current_sort)
        self.current_sort = self.SORT_KEYS[(idx + 1) % len(self.SORT_KEYS)]
    



class FooterBar(Static):
    """Bottom footer with keybinding hints."""
    
    def __init__(self):
        super().__init__()
        self.update(
            "[bold]q[/]=quit  [bold]r[/]=refresh  [bold]+/-[/]=interval  "
            "[bold]s[/]=sort  [bold]a[/]=adaptive  [bold]p[/]=pause"
        )
