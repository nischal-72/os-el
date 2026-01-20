"""
PSI (Pressure Stall Information) metrics collector.
"""
from typing import Optional
from ..models import PSIMetrics
from ..utils.parsing import safe_read_lines, parse_psi_line


def collect_psi_metric(metric_type: str) -> Optional[PSIMetrics]:
    """
    Collect PSI metrics for a given type (cpu, io, or memory).
    
    Args:
        metric_type: one of 'cpu', 'io', 'memory'
    
    Returns:
        PSIMetrics or None if PSI not available or parse error
    """
    path = f'/proc/pressure/{metric_type}'
    lines = safe_read_lines(path)
    
    if not lines:
        return None
    
    # Parse "some" line
    for line in lines:
        if line.startswith('some '):
            parsed = parse_psi_line(line)
            if parsed:
                return PSIMetrics(
                    avg10=parsed['avg10'],
                    avg60=parsed['avg60'],
                    avg300=parsed['avg300'],
                    total=parsed['total']
                )
    
    return None


def collect_all_psi() -> dict:
    """
    Collect all PSI metrics (CPU, IO, Memory).
    
    Returns:
        Dict with keys 'cpu', 'io', 'memory' -> PSIMetrics or None
    """
    return {
        'cpu': collect_psi_metric('cpu'),
        'io': collect_psi_metric('io'),
        'memory': collect_psi_metric('memory')
    }
