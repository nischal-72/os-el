# AMMWCS Project Report: Adaptive CPU Scheduling

## 1. Abstract
This project implements a discrete-event CPU scheduling simulator to evaluate the Adaptive Multi-Metric Weighted Scheduler (AMMWCS).

## 2. Problem Statement
Static scheduling algorithms often fail to adapt to dynamic workloads (fluctuating between CPU-bound and I/O-bound tasks). AMMWCS aims to provide a balanced approach by weighting multiple metrics.

## 3. Design & Algorithms
### 3.1 Composite Scoring
The scheduling decision is based on a weighted sum of normalized metrics:
- Fairness (Wait time)
- Shortest Burst Est
- Static Priority
- Interactivity (IO behavior)
- Starvation Mitigation (Aging)

### 3.2 Weight Adjuster
A feedback-driven controller adjusts weights periodically based on windowed performance metrics.

## 4. Parameters & Rationale
| Parameter | Default Value | Description |
|-----------|---------------|-------------|
| ADAPT_WINDOW | 100ms | Interval for weight adjustment |
| WEIGHT_STEP | 0.05 | Magnitude of weight changes |
| EMA_ALPHA | 0.25 | Smoothing factor for metrics |

## 5. Experimental Results
*Add analysis of generated plots from `plots/` here.*

## 6. Conclusion
*Summary of findings.*
