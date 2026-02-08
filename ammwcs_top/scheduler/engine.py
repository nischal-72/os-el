"""
AMMWCS Engine - Main scheduling logic.

Combines metrics, weights, and explainability to score processes
and select the next process to schedule.
"""
from typing import List, Optional, Tuple
from ..models import ProcessSnapshot, SystemSnapshot
from .metrics import compute_all_metrics, update_burst_estimate
from .weights import WeightManager
from .explainer import explain_score


class AMMWCSEngine:
    """
    AMMWCS Shadow Scheduler Engine.
    
    Scores processes using adaptive multi-metric weighted composite scoring.
    This is a read-only demonstration - it does NOT affect Linux scheduling.
    """
    
    def __init__(self, adaptive: bool = True):
        """
        Initialize AMMWCS engine.
        
        Args:
            adaptive: Enable adaptive weight adjustment
        """
        self.weight_manager = WeightManager(adaptive=adaptive)
        self.last_weight_update = 0.0
    
    def score_processes(
        self,
        processes: List[ProcessSnapshot],
        system: SystemSnapshot
    ) -> List[ProcessSnapshot]:
        """
        Compute AMMWCS scores for all processes.
        
        Only READY (state='R') processes are scored for scheduling.
        
        Args:
            processes: List of all process snapshots
            system: System-wide metrics
        
        Returns:
            List of processes with updated AMMWCS scores
        """
        # Filter READY processes only
        ready_procs = [p for p in processes if p.state == 'R']
        
        if not ready_procs:
            # No READY processes, return all with zero scores
            for proc in processes:
                proc.ammwcs_score = 0.0
                proc.ammwcs_reason = "not ready"
            return processes
        
        # Find max wait for normalization
        max_wait = max(p.rq_wait_ms for p in ready_procs)
        
        # Get current weights
        weights = self.weight_manager.get_weights()
        
        # Score each READY process
        for proc in ready_procs:
            # Update burst estimate (EMA)
            # Approximate CPU delta from cpu_pct
            cpu_delta_ms = proc.cpu_pct * 10.0  # Rough estimate
            proc.burst_est_ms = update_burst_estimate(proc, cpu_delta_ms)
            
            # Compute all metrics
            metrics = compute_all_metrics(proc, max_wait)
            
            # Store individual metrics for debugging
            proc.metric_fairness = metrics['fairness']
            proc.metric_shortness = metrics['shortness']
            proc.metric_interactivity = metrics['interactivity']
            proc.metric_priority = metrics['priority']
            proc.metric_aging = metrics['aging']
            
            # Compute composite score
            score = (
                weights['w_fair'] * metrics['fairness'] +
                weights['w_short'] * metrics['shortness'] +
                weights['w_inter'] * metrics['interactivity'] +
                weights['w_prio'] * metrics['priority'] +
                weights['w_age'] * metrics['aging']
            )
            
            proc.ammwcs_score = score
            proc.ammwcs_reason = explain_score(metrics, weights)
        
        # Mark non-READY processes
        for proc in processes:
            if proc.state != 'R':
                proc.ammwcs_score = 0.0
                proc.ammwcs_reason = f"state={proc.state}"
        
        return processes
    
    def select_next(self, processes: List[ProcessSnapshot]) -> Optional[ProcessSnapshot]:
        """
        Select the next process to schedule (highest score).
        
        Args:
            processes: List of scored processes
        
        Returns:
            Process with highest AMMWCS score, or None if no READY processes
        """
        ready_procs = [p for p in processes if p.state == 'R']
        
        if not ready_procs:
            return None
        
        # Return process with highest score
        return max(ready_procs, key=lambda p: p.ammwcs_score)
    
    def update_weights(self, system: SystemSnapshot, processes: List[ProcessSnapshot]):
        """
        Update weights if adaptation window has elapsed.
        
        Args:
            system: System-wide metrics
            processes: List of all processes
        """
        if self.weight_manager.should_adapt():
            self.weight_manager.adapt(system, processes)
    
    def get_weights(self) -> dict:
        """Get current weight vector."""
        return self.weight_manager.get_weights()
    
    def toggle_adaptive(self):
        """Toggle adaptive mode on/off."""
        if self.weight_manager.adaptive_enabled:
            self.weight_manager.disable_adaptive()
        else:
            self.weight_manager.enable_adaptive()
    
    def is_adaptive(self) -> bool:
        """Check if adaptive mode is enabled."""
        return self.weight_manager.adaptive_enabled
