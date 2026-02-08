"""
Per-process metric computation for AMMWCS.

Computes normalized metrics in [0,1] from raw telemetry:
- Fairness (F): runqueue wait time
- Shortness (S): inverse of CPU burst estimate
- Interactivity (I): I/O intensity
- Priority (P): nice value
- Aging (A): starvation prevention boost
"""
from typing import List
from ..models import ProcessSnapshot

# Constants (match C simulator)
EPSILON = 1e-6
HARD_WAIT_LIMIT = 200.0  # ms
IO_THRESHOLD_BPS = 1024 * 1024  # 1 MB/s for high I/O
MAX_PRIORITY = 40.0  # nice range: -20 to +19


def compute_fairness(proc: ProcessSnapshot, max_wait: float) -> float:
    """
    Compute fairness metric based on runqueue wait time.
    
    Args:
        proc: Process snapshot
        max_wait: Maximum wait time across all processes (for normalization)
    
    Returns:
        Fairness score in [0,1], higher for longer wait
    """
    if max_wait < EPSILON:
        return 0.0
    
    # Normalize by max wait
    fairness = proc.rq_wait_ms / max_wait
    return min(1.0, max(0.0, fairness))


def compute_shortness(proc: ProcessSnapshot) -> float:
    """
    Compute shortness metric based on CPU burst estimate.
    
    Uses inverse of burst estimate (shorter bursts = higher score).
    
    Args:
        proc: Process snapshot with burst_est_ms
    
    Returns:
        Shortness score in [0,1], higher for shorter bursts
    """
    # Use EMA burst estimate (default 10ms if not set)
    burst_est = getattr(proc, 'burst_est_ms', 10.0)
    
    # Inverse relationship: shorter burst = higher score
    # Normalize by typical burst range (0-100ms)
    shortness = 100.0 / (burst_est + EPSILON)
    return min(1.0, max(0.0, shortness))


def compute_interactivity(proc: ProcessSnapshot) -> float:
    """
    Compute interactivity metric based on I/O intensity.
    
    Higher I/O rate indicates more interactive/I/O-bound process.
    
    Args:
        proc: Process snapshot with I/O rates
    
    Returns:
        Interactivity score in [0,1], higher for I/O-heavy processes
    """
    # Total I/O rate (bytes/sec)
    total_io = proc.io_read_rate_bps + proc.io_write_rate_bps
    
    # Normalize by threshold
    interactivity = total_io / IO_THRESHOLD_BPS
    return min(1.0, max(0.0, interactivity))


def compute_priority(proc: ProcessSnapshot) -> float:
    """
    Compute priority metric based on nice value.
    
    Nice ranges from -20 (high priority) to +19 (low priority).
    
    Args:
        proc: Process snapshot with nice value
    
    Returns:
        Priority score in [0,1], higher for higher priority
    """
    # Convert nice to priority: -20 -> 1.0, +19 -> 0.0
    # Formula: (20 - nice) / 40
    priority = (20 - proc.nice) / MAX_PRIORITY
    return min(1.0, max(0.0, priority))


def compute_aging(proc: ProcessSnapshot) -> float:
    """
    Compute aging metric for starvation prevention.
    
    Boost score as wait time approaches hard limit.
    
    Args:
        proc: Process snapshot with rq_wait_ms
    
    Returns:
        Aging boost in [0,1], higher near starvation
    """
    aging = proc.rq_wait_ms / HARD_WAIT_LIMIT
    return min(1.0, max(0.0, aging))


def compute_all_metrics(proc: ProcessSnapshot, max_wait: float) -> dict:
    """
    Compute all AMMWCS metrics for a process.
    
    Args:
        proc: Process snapshot
        max_wait: Maximum wait time across all processes
    
    Returns:
        Dict with keys: fairness, shortness, interactivity, priority, aging
    """
    return {
        'fairness': compute_fairness(proc, max_wait),
        'shortness': compute_shortness(proc),
        'interactivity': compute_interactivity(proc),
        'priority': compute_priority(proc),
        'aging': compute_aging(proc)
    }


def update_burst_estimate(proc: ProcessSnapshot, cpu_delta_ms: float, alpha: float = 0.25) -> float:
    """
    Update EMA of CPU burst estimate.
    
    Args:
        proc: Process snapshot
        cpu_delta_ms: Recent CPU usage in milliseconds
        alpha: EMA smoothing factor
    
    Returns:
        Updated burst estimate
    """
    current_est = getattr(proc, 'burst_est_ms', 10.0)
    
    # Only update if we have meaningful CPU activity
    if cpu_delta_ms > 0.1:
        # EMA: new_est = alpha * sample + (1 - alpha) * old_est
        new_est = alpha * cpu_delta_ms + (1 - alpha) * current_est
        return max(1.0, new_est)  # Minimum 1ms
    
    return current_est
