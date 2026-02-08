"""
Adaptive weight management for AMMWCS.

Adjusts global weights based on system-level signals:
- Average latency (runqueue wait)
- Queue pressure (number of READY processes)
- CPU utilization
- I/O intensity fraction
"""
import time
from typing import List, Dict
from ..models import SystemSnapshot, ProcessSnapshot

# Constants (match C simulator)
WEIGHT_ALPHA = 0.25  # EMA smoothing for weight updates
WEIGHT_STEP = 0.05   # Step size for weight adjustments
W_FAIR_MIN = 0.15    # Minimum fairness weight
W_AGE_MIN = 0.1      # Minimum aging weight
EPSILON = 1e-6
ADAPT_WINDOW_SEC = 0.5  # Adapt every 500ms (TUI refresh rate)


class WeightManager:
    """Manages AMMWCS global weights with adaptive adjustment."""
    
    def __init__(self, adaptive: bool = True):
        """
        Initialize weight manager.
        
        Args:
            adaptive: Enable adaptive weight adjustment
        """
        # Initial weights (equal distribution)
        self.weights = {
            'w_fair': 0.2,
            'w_short': 0.2,
            'w_inter': 0.2,
            'w_prio': 0.2,
            'w_age': 0.2
        }
        
        self.adaptive_enabled = adaptive
        self.last_adapt_time = time.time()
    
    def get_weights(self) -> Dict[str, float]:
        """Get current weight vector."""
        return self.weights.copy()
    
    def set_fixed_weights(self, weights: Dict[str, float]):
        """
        Set fixed weights and disable adaptation.
        
        Args:
            weights: Dict with w_fair, w_short, w_inter, w_prio, w_age
        """
        self.weights = weights.copy()
        self.adaptive_enabled = False
    
    def enable_adaptive(self):
        """Enable adaptive weight adjustment."""
        self.adaptive_enabled = True
    
    def disable_adaptive(self):
        """Disable adaptive weight adjustment."""
        self.adaptive_enabled = False
    
    def should_adapt(self) -> bool:
        """Check if it's time to adapt weights."""
        if not self.adaptive_enabled:
            return False
        
        elapsed = time.time() - self.last_adapt_time
        return elapsed >= ADAPT_WINDOW_SEC
    
    def adapt(self, system: SystemSnapshot, processes: List[ProcessSnapshot]):
        """
        Adapt weights based on system signals.
        
        Args:
            system: System-wide metrics
            processes: List of all process snapshots
        """
        if not self.adaptive_enabled:
            return
        
        # Compute system signals
        signals = self._compute_signals(system, processes)
        
        # Apply adaptation rules
        next_weights = self.weights.copy()
        
        # Rule 1: High latency → favor fairness & interactivity
        if signals['avg_latency'] > 20.0:  # ms
            next_weights['w_fair'] += WEIGHT_STEP
            next_weights['w_inter'] += WEIGHT_STEP
        else:
            # Low latency → favor throughput (shortest job)
            next_weights['w_short'] += WEIGHT_STEP
        
        # Rule 2: High queue pressure → favor shortest job
        if signals['queue_pressure'] > 3:
            next_weights['w_short'] += WEIGHT_STEP * 2
            next_weights['w_fair'] -= WEIGHT_STEP
        
        # Rule 3: High I/O fraction → favor interactivity
        if signals['io_fraction'] > 0.5:
            next_weights['w_inter'] += WEIGHT_STEP * 2
            next_weights['w_fair'] += WEIGHT_STEP
            next_weights['w_short'] -= WEIGHT_STEP
        
        # Normalize to sum=1
        total = sum(next_weights.values())
        if total > EPSILON:
            for key in next_weights:
                next_weights[key] /= total
        
        # Apply EMA smoothing
        for key in self.weights:
            self.weights[key] = (
                WEIGHT_ALPHA * next_weights[key] + 
                (1 - WEIGHT_ALPHA) * self.weights[key]
            )
        
        # Enforce minimum constraints
        self.weights['w_fair'] = max(W_FAIR_MIN, self.weights['w_fair'])
        self.weights['w_age'] = max(W_AGE_MIN, self.weights['w_age'])
        
        # Final re-normalization
        total = sum(self.weights.values())
        if total > EPSILON:
            for key in self.weights:
                self.weights[key] /= total
        
        self.last_adapt_time = time.time()
    
    def _compute_signals(self, system: SystemSnapshot, processes: List[ProcessSnapshot]) -> Dict[str, float]:
        """
        Compute system-level signals for adaptation.
        
        Returns:
            Dict with: avg_latency, queue_pressure, cpu_util, io_fraction
        """
        # Filter READY processes only
        ready_procs = [p for p in processes if p.state == 'R']
        
        # Average latency (runqueue wait)
        avg_latency = 0.0
        if ready_procs:
            avg_latency = sum(p.rq_wait_ms for p in ready_procs) / len(ready_procs)
        
        # Queue pressure (count of READY processes)
        queue_pressure = len(ready_procs)
        
        # CPU utilization (from system snapshot)
        cpu_util = system.cpu_util_pct
        
        # I/O fraction (% of processes with high I/O)
        io_threshold = 100 * 1024  # 100 KB/s
        io_heavy_count = sum(
            1 for p in ready_procs 
            if (p.io_read_rate_bps + p.io_write_rate_bps) > io_threshold
        )
        io_fraction = io_heavy_count / len(ready_procs) if ready_procs else 0.0
        
        return {
            'avg_latency': avg_latency,
            'queue_pressure': queue_pressure,
            'cpu_util': cpu_util,
            'io_fraction': io_fraction
        }
