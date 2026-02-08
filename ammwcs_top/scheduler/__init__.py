"""
AMMWCS Scheduler - Shadow scheduler implementation.

This package implements the AMMWCS (Adaptive Multi-Metric Weighted Composite Scheduler)
scoring engine for live process scheduling demonstration.
"""
from .engine import AMMWCSEngine
from .weights import WeightManager

__all__ = ['AMMWCSEngine', 'WeightManager']
