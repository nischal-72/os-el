"""
Per-process metrics collector - parses /proc/[pid]/* files.
"""
import os
import time
from typing import List, Optional, Dict
from ..models import ProcessSnapshot, MetricsCache
from ..utils.parsing import (
    parse_comm_from_stat,
    safe_read_file,
    parse_key_value_file,
    get_num_cores
)


def get_all_pids() -> List[int]:
    """
    Get list of all PIDs from /proc.
    
    Returns:
        List of PIDs (integers)
    """
    pids = []
    try:
        for entry in os.listdir('/proc'):
            if entry.isdigit():
                pids.append(int(entry))
    except Exception:
        pass
    
    return pids


def parse_pid_stat(pid: int) -> Optional[dict]:
    """
    Parse /proc/[pid]/stat.
    
    Returns dict with:
        - comm, state, utime, stime, nice, priority
    """
    content = safe_read_file(f'/proc/{pid}/stat')
    if not content:
        return None
    
    # Parse COMM safely
    comm, rest = parse_comm_from_stat(content)
    if not comm or not rest:
        return None
    
    try:
        fields = rest.split()
        
        # Field indices (after comm):
        # 0: state
        # 11: utime (13th field overall)
        # 12: stime (14th field overall)
        # 16: nice (18th field overall)
        # 17: priority (19th field overall)
        
        return {
            'comm': comm,
            'state': fields[0],
            'utime': int(fields[11]),
            'stime': int(fields[12]),
            'nice': int(fields[16]),
            'priority': int(fields[17])
        }
    except (ValueError, IndexError):
        return None


def parse_pid_status(pid: int) -> Optional[dict]:
    """
    Parse /proc/[pid]/status for context switches.
    
    Returns dict with:
        - voluntary_ctxt_switches
        - nonvoluntary_ctxt_switches
    """
    content = safe_read_file(f'/proc/{pid}/status')
    if not content:
        return None
    
    kv = parse_key_value_file(content)
    
    try:
        return {
            'voluntary_ctxt_switches': int(kv.get('voluntary_ctxt_switches', '0')),
            'nonvoluntary_ctxt_switches': int(kv.get('nonvoluntary_ctxt_switches', '0'))
        }
    except ValueError:
        return None


def parse_pid_schedstat(pid: int) -> Optional[dict]:
    """
    Parse /proc/[pid]/schedstat for runqueue wait time.
    
    Format: <time_on_cpu> <wait_time> <timeslices>
    All values in nanoseconds.
    
    Returns dict with:
        - time_on_cpu_ns
        - rq_wait_ns (runqueue wait time)
        - timeslices
    """
    content = safe_read_file(f'/proc/{pid}/schedstat')
    if not content:
        return None
    
    try:
        fields = content.strip().split()
        return {
            'time_on_cpu_ns': int(fields[0]),
            'rq_wait_ns': int(fields[1]),
            'timeslices': int(fields[2])
        }
    except (ValueError, IndexError):
        return None


def parse_pid_io(pid: int) -> Optional[dict]:
    """
    Parse /proc/[pid]/io for I/O bytes.
    
    Returns dict with:
        - read_bytes
        - write_bytes
    """
    content = safe_read_file(f'/proc/{pid}/io')
    if not content:
        return None
    
    kv = parse_key_value_file(content)
    
    try:
        return {
            'read_bytes': int(kv.get('read_bytes', '0')),
            'write_bytes': int(kv.get('write_bytes', '0'))
        }
    except ValueError:
        return None


def compute_process_cpu_pct(
    pid: int,
    utime: int,
    stime: int,
    prev_snapshot: Optional[ProcessSnapshot],
    total_cpu_delta: int,
    num_cores: int
) -> float:
    """
    Compute per-process CPU% like top does.
    
    Args:
        pid: Process ID
        utime: current utime (jiffies)
        stime: current stime (jiffies)
        prev_snapshot: previous ProcessSnapshot for this PID
        total_cpu_delta: delta of total system CPU jiffies
        num_cores: number of CPU cores
    
    Returns:
        CPU percentage (0-100 * num_cores for multi-core)
    """
    if not prev_snapshot or total_cpu_delta == 0:
        return 0.0
    
    proc_delta = (utime + stime) - (prev_snapshot.utime + prev_snapshot.stime)
    
    # CPU% = (proc_delta / total_delta) * 100 * num_cores
    cpu_pct = (proc_delta / total_cpu_delta) * 100.0 * num_cores
    
    return max(0.0, cpu_pct)


def collect_process(
    pid: int,
    cache: MetricsCache,
    total_cpu_delta: int,
    time_delta: float
) -> Optional[ProcessSnapshot]:
    """
    Collect metrics for a single process.
    
    Args:
        pid: Process ID
        cache: MetricsCache with previous snapshots
        total_cpu_delta: delta of total system CPU jiffies since last snapshot
        time_delta: wall-clock time delta (seconds)
    
    Returns:
        ProcessSnapshot or None if process gone or parse error
    """
    # Parse all sources
    stat = parse_pid_stat(pid)
    status = parse_pid_status(pid)
    schedstat = parse_pid_schedstat(pid)
    io = parse_pid_io(pid)
    
    if not stat:  # At minimum need stat
        return None
    
    # Get previous snapshot for deltas
    prev = cache.processes.get(pid)
    
    # Compute CPU%
    num_cores = get_num_cores()
    cpu_pct = compute_process_cpu_pct(
        pid,
        stat['utime'],
        stat['stime'],
        prev,
        total_cpu_delta,
        num_cores
    )
    
    # Compute context switch deltas
    vol_ctx_delta = 0
    nonvol_ctx_delta = 0
    if status and prev:
        vol_ctx_delta = status['voluntary_ctxt_switches'] - prev.vol_ctxt_switches
        nonvol_ctx_delta = status['nonvoluntary_ctxt_switches'] - prev.nonvol_ctxt_switches
    
    # Compute runqueue wait delta (ns -> ms)
    rq_wait_ms = 0.0
    timeslices_delta = 0
    if schedstat and prev:
        rq_wait_delta_ns = schedstat['rq_wait_ns'] - prev.rq_wait_ns
        rq_wait_ms = rq_wait_delta_ns / 1_000_000.0  # ns to ms
        timeslices_delta = schedstat['timeslices'] - prev.timeslices
    
    # Compute I/O rate (bytes/sec)
    io_read_rate = 0.0
    io_write_rate = 0.0
    if io and prev and time_delta > 0:
        io_read_delta = io['read_bytes'] - prev.io_read_bytes
        io_write_delta = io['write_bytes'] - prev.io_write_bytes
        io_read_rate = io_read_delta / time_delta
        io_write_rate = io_write_delta / time_delta
    
    return ProcessSnapshot(
        pid=pid,
        comm=stat['comm'],
        state=stat['state'],
        cpu_pct=cpu_pct,
        nice=stat['nice'],
        priority=stat['priority'],
        vol_ctxt_switches=status['voluntary_ctxt_switches'] if status else 0,
        nonvol_ctxt_switches=status['nonvoluntary_ctxt_switches'] if status else 0,
        vol_ctxt_switches_delta=vol_ctx_delta,
        nonvol_ctxt_switches_delta=nonvol_ctx_delta,
        rq_wait_ns=schedstat['rq_wait_ns'] if schedstat else 0,
        rq_wait_ms=rq_wait_ms,
        timeslices=schedstat['timeslices'] if schedstat else 0,
        timeslices_delta=timeslices_delta,
        io_read_bytes=io['read_bytes'] if io else 0,
        io_write_bytes=io['write_bytes'] if io else 0,
        io_read_rate_bps=io_read_rate,
        io_write_rate_bps=io_write_rate,
        utime=stat['utime'],
        stime=stat['stime']
    )


def collect_all_processes(
    cache: MetricsCache,
    total_cpu_delta: int,
    time_delta: float,
    filter_pids: Optional[List[int]] = None
) -> List[ProcessSnapshot]:
    """
    Collect metrics for all (or filtered) processes.
    
    Args:
        cache: MetricsCache with previous snapshots
        total_cpu_delta: delta of total system CPU jiffies
        time_delta: wall-clock time delta (seconds)
        filter_pids: optional list of PIDs to monitor (None = all)
    
    Returns:
        List of ProcessSnapshots
    """
    pids = filter_pids if filter_pids else get_all_pids()
    
    snapshots = []
    for pid in pids:
        snapshot = collect_process(pid, cache, total_cpu_delta, time_delta)
        if snapshot:
            snapshots.append(snapshot)
    
    return snapshots
