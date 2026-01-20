"""
CPU metrics collector - parses /proc/stat and /proc/loadavg.
"""
import time
from typing import Tuple, List, Optional
from ..models import SystemSnapshot, MetricsCache
from ..utils.parsing import safe_read_lines, get_num_cores


def parse_proc_stat() -> Optional[dict]:
    """
    Parse /proc/stat for CPU times and context switches.
    
    Returns dict with:
        - cpu_total: list of [user, nice, system, idle, iowait, irq, softirq, steal]
        - per_cpu: list of lists (per-core times)
        - ctxt: context switch count
    """
    lines = safe_read_lines('/proc/stat')
    if not lines:
        return None
    
    result = {
        'cpu_total': None,
        'per_cpu': [],
        'ctxt': 0
    }
    
    for line in lines:
        line = line.strip()
        
        if line.startswith('cpu '):  # Overall CPU
            parts = line.split()
            try:
                result['cpu_total'] = [int(x) for x in parts[1:9]]  # user through steal
            except (ValueError, IndexError):
                pass
        
        elif line.startswith('cpu') and line[3].isdigit():  # Per-core
            parts = line.split()
            try:
                result['per_cpu'].append([int(x) for x in parts[1:9]])
            except (ValueError, IndexError):
                pass
        
        elif line.startswith('ctxt '):
            try:
                result['ctxt'] = int(line.split()[1])
            except (ValueError, IndexError):
                pass
    
    return result if result['cpu_total'] else None


def parse_proc_loadavg() -> Optional[dict]:
    """
    Parse /proc/loadavg.
    
    Format: 0.52 0.58 0.59 2/157 12345
    
    Returns dict with:
        - load_1, load_5, load_15: float
        - runnable, total: int
    """
    lines = safe_read_lines('/proc/loadavg')
    if not lines or not lines[0]:
        return None
    
    parts = lines[0].strip().split()
    if len(parts) < 4:
        return None
    
    try:
        load_1 = float(parts[0])
        load_5 = float(parts[1])
        load_15 = float(parts[2])
        
        # Parse "runnable/total"
        tasks = parts[3].split('/')
        runnable = int(tasks[0])
        total = int(tasks[1])
        
        return {
            'load_1': load_1,
            'load_5': load_5,
            'load_15': load_15,
            'runnable': runnable,
            'total': total
        }
    except (ValueError, IndexError):
        return None


def compute_cpu_utilization(
    current_times: List[int],
    prev_times: List[int]
) -> float:
    """
    Compute CPU utilization percentage from delta times.
    
    Args:
        current_times: [user, nice, system, idle, iowait, irq, softirq, steal]
        prev_times: previous snapshot times
    
    Returns:
        CPU utilization as percentage (0-100)
    """
    if len(current_times) < 8 or len(prev_times) < 8:
        return 0.0
    
    # Calculate deltas
    deltas = [curr - prev for curr, prev in zip(current_times, prev_times)]
    
    total_delta = sum(deltas)
    if total_delta == 0:
        return 0.0
    
    # idle + iowait
    idle_delta = deltas[3] + deltas[4]
    
    cpu_util = 100.0 * (1.0 - idle_delta / total_delta)
    return max(0.0, min(100.0, cpu_util))


def collect_system_metrics(cache: MetricsCache) -> Optional[SystemSnapshot]:
    """
    Collect system-wide CPU and load metrics.
    
    Args:
        cache: MetricsCache for delta computation
    
    Returns:
        SystemSnapshot or None on error
    """
    stat_data = parse_proc_stat()
    loadavg_data = parse_proc_loadavg()
    
    if not stat_data or not loadavg_data:
        return None
    
    timestamp = time.time()
    
    # Compute overall CPU utilization
    cpu_util = 0.0
    if cache.prev_cpu_times:  # Check if we have previous snapshot
        cpu_util = compute_cpu_utilization(
            stat_data['cpu_total'],
            cache.prev_cpu_times
        )
    
    # Compute per-core utilization
    num_cores = len(stat_data['per_cpu'])
    per_core_util = [0.0] * num_cores
    if cache.prev_per_cpu_times and len(cache.prev_per_cpu_times) == num_cores:
        for i in range(num_cores):
            per_core_util[i] = compute_cpu_utilization(
                stat_data['per_cpu'][i],
                cache.prev_per_cpu_times[i]
            )
    
    # Compute context switch rate
    ctx_switch_rate = 0.0
    if cache.prev_timestamp > 0:
        time_delta = timestamp - cache.prev_timestamp
        if time_delta > 0:
            ctx_delta = stat_data['ctxt'] - cache.prev_ctxt
            ctx_switch_rate = ctx_delta / time_delta
    
    # Update cache with current values
    cache.prev_cpu_times = stat_data['cpu_total'].copy()
    cache.prev_per_cpu_times = [core.copy() for core in stat_data['per_cpu']]
    cache.prev_stat_total = sum(stat_data['cpu_total'])
    cache.prev_stat_idle = stat_data['cpu_total'][3] + stat_data['cpu_total'][4]
    cache.prev_ctxt = stat_data['ctxt']
    cache.prev_timestamp = timestamp
    
    return SystemSnapshot(
        timestamp=timestamp,
        cpu_util_pct=cpu_util,
        per_core_util=per_core_util,
        load_avg=(loadavg_data['load_1'], loadavg_data['load_5'], loadavg_data['load_15']),
        runnable_tasks=loadavg_data['runnable'],
        total_tasks=loadavg_data['total'],
        ctx_switch_rate=ctx_switch_rate,
        psi_cpu=None,  # Will be filled by PSI collector
        psi_io=None,
        psi_mem=None
    )
