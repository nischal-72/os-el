"""
Data models for system and process snapshots.
"""
from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from datetime import datetime


@dataclass
class PSIMetrics:
    """Pressure Stall Information metrics."""
    avg10: float  # 10-second average
    avg60: float  # 60-second average
    avg300: float  # 300-second average
    total: int  # Total stall time (microseconds)


@dataclass
class SystemSnapshot:
    """System-wide metrics snapshot."""
    timestamp: float
    cpu_util_pct: float
    per_core_util: List[float]
    load_avg: Tuple[float, float, float]  # 1min, 5min, 15min
    runnable_tasks: int
    total_tasks: int
    ctx_switch_rate: float  # switches/sec
    psi_cpu: Optional[PSIMetrics] = None
    psi_io: Optional[PSIMetrics] = None
    psi_mem: Optional[PSIMetrics] = None


@dataclass
class ProcessSnapshot:
    """Per-process metrics snapshot."""
    pid: int
    comm: str
    state: str  # R, S, D, T, Z
    cpu_pct: float
    nice: int
    priority: int
    vol_ctxt_switches: int
    nonvol_ctxt_switches: int
    vol_ctxt_switches_delta: int
    nonvol_ctxt_switches_delta: int
    rq_wait_ns: int  # runqueue wait time (nanoseconds)
    rq_wait_ms: float  # runqueue wait delta since last snapshot (milliseconds)
    timeslices: int
    timeslices_delta: int
    io_read_bytes: int
    io_write_bytes: int
    io_read_rate_bps: float  # bytes/sec
    io_write_rate_bps: float  # bytes/sec
    utime: int  # user time (jiffies)
    stime: int  # system time (jiffies)
    
    # AMMWCS scoring fields
    ammwcs_score: float = 0.0
    ammwcs_reason: str = ""
    
    # Individual metric components (for debugging)
    metric_fairness: float = 0.0
    metric_shortness: float = 0.0
    metric_interactivity: float = 0.0
    metric_priority: float = 0.0
    metric_aging: float = 0.0
    
    # EMA tracking
    burst_est_ms: float = 10.0  # Initial CPU burst estimate


@dataclass
class MetricsCache:
    """Cache previous snapshots for delta computation."""
    system: Optional[SystemSnapshot] = None
    processes: dict = field(default_factory=dict)  # pid -> ProcessSnapshot
    prev_cpu_times: List[int] = field(default_factory=list)  # Full CPU times array
    prev_per_cpu_times: List[List[int]] = field(default_factory=list)  # Per-core times
    prev_stat_total: int = 0
    prev_stat_idle: int = 0
    prev_ctxt: int = 0
    prev_timestamp: float = 0.0
