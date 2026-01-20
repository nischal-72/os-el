# AMMWCS CPU Scheduling Simulator - Technical Report

## Executive Summary
This project implements a **high-fidelity discrete-event CPU scheduling simulator** in C, augmented with **real-time Linux telemetry integration** and a **Python visualization suite**. The core innovation is the **Adaptive Multi-Metric Weighted CPU Scheduler (AMMWCS)**, which dynamically adjusts its scheduling policy based on observed system performance and real OS metrics.

---

## 1. Project Architecture

```mermaid
graph TD
    subgraph "C Simulator Core"
        A[main.c] --> B[simulator.c]
        B --> C[scheduler_*.c]
        B --> D[logger.c]
        B --> E[linux_telemetry.c]
        C --> F[process.c]
        C --> G[metrics.c]
    end
    
    subgraph "Data Flow"
        D --> H[events.csv]
        D --> I[metrics.csv]
        D --> J[telemetry.csv]
    end
    
    subgraph "Python Visualization"
        K[plot_gantt.py] --> H
        L[plot_metrics.py] --> I
        M[plot_weights.py] --> H
        N[plot_telemetry.py] --> J
        O[live_dashboard.py] --> H
        O --> I
        O --> J
    end
```

### Directory Structure
| Directory | Purpose |
|-----------|---------|
| `src/` | C source files (9 modules) |
| `include/` | Header files defining APIs and data structures |
| `viz/` | Python visualization scripts |
| `logs/` | Simulation output CSV files |
| `plots/` | Generated PNG visualizations |
| `bin/` | Compiled simulator binary |

---

## 2. The Discrete-Event Simulation Engine

### 2.1 Core Concept
The simulator (`simulator.c`) uses a **discrete-event paradigm**. Instead of ticking every millisecond, it maintains a priority queue of future events and jumps directly to the next event time.

### 2.2 Event Types
| Event | Description |
|-------|-------------|
| `PROCESS_ARRIVAL` | A new process enters the system |
| `CPU_BURST_COMPLETE` | Current process finishes its CPU burst |
| `IO_COMPLETE` | A blocked process finishes I/O and becomes ready |
| `SCHEDULE_TICK` | Periodic metric logging (every 100ms simulated) |
| `ADAPT_WINDOW` | AMMWCS weight adaptation trigger |

### 2.3 Simulation Loop
```
1. Pop next event from priority queue
2. Advance simulation clock to event time
3. Handle event (state transitions, I/O blocking, etc.)
4. If CPU is idle, invoke scheduler.select_next()
5. Dispatch selected process, schedule CPU_BURST_COMPLETE
```

---

## 3. Scheduling Algorithms

### 3.1 Baseline Schedulers
| Scheduler | Implementation | Selection Logic |
|-----------|---------------|-----------------|
| **FCFS** | `scheduler_baseline.c` | First-in, first-out queue |
| **Round-Robin** | `scheduler_baseline.c` | FIFO + time quantum preemption |
| **SJF** | `scheduler_baseline.c` | Select process with smallest estimated burst |
| **Priority** | `scheduler_baseline.c` | Select process with highest static priority |

### 3.2 AMMWCS: The Adaptive Scheduler

#### 3.2.1 Composite Scoring Function
Every process in the ready queue is assigned a **score**:

```
Score = (w_fair × Fairness) + (w_short × ShortestJob) + (w_prio × Priority) 
      + (w_inter × Interactivity) + (w_age × AgeBoost)
```

| Component | Formula | Purpose |
|-----------|---------|---------|
| **Fairness (F)** | `normalize(wait_time, max_wait)` | Prevent starvation |
| **ShortestJob (S)** | `1 / (burst_estimate + ε)` | Favor short jobs |
| **Priority (P)** | `normalize(static_priority, MAX_PRIORITY)` | Respect user priorities |
| **Interactivity (I)** | `1 / (io_wait_recent + ε)` | Favor interactive processes |
| **AgeBoost** | `clamp(wait_time / HARD_LIMIT, 0, 1)` | Emergency anti-starvation |

#### 3.2.2 Adaptive Weight Controller
Every **100ms (simulated)**, the `ammwcs_adapt()` function analyzes system state and adjusts weights:

| Condition | Action |
|-----------|--------|
| `avg_latency > 50ms` | Increase `w_fair`, `w_inter` |
| `queue_length > 5` | Increase `w_short` |
| `io_fraction > 0.5` | Increase `w_fair`, `w_inter` |

Weights are then **normalized** (sum to 1.0), **smoothed** via EMA, and **clamped** to minimums to prevent collapse.

---

## 4. Linux Telemetry Integration

### 4.1 Data Sources
The simulator reads real-time metrics from the Linux `/proc` filesystem:

| Source | Metrics Extracted |
|--------|-------------------|
| `/proc/stat` | CPU utilization (jiffies), context switch count |
| `/proc/loadavg` | 1/5/15m load averages, runnable/total tasks |
| `/proc/[pid]/stat` | Per-process CPU time, state |
| `/proc/[pid]/io` | Per-process read/write bytes |

### 4.2 Sampling Mechanism
- **Wall-clock sampling**: Every 100ms of **real time** (not simulated time), using `clock_gettime(CLOCK_MONOTONIC)`.
- This decouples telemetry from simulation speed.

### 4.3 Telemetry Blending
Real metrics are **blended** into the AMMWCS adaptation logic:
```c
queue_pressure = (1 - α) * simulated_queue + α * real_load_avg;
io_fraction = (1 - β) * simulated_io + β * context_switch_heuristic;
```

---

## 5. Logging & Output

### 5.1 CSV Schemas

#### `events.csv`
```
time,pid,event,core,score,w_fair,w_short,w_prio,w_inter,w_age
```
Captures every scheduling decision and state transition.

#### `metrics.csv`
```
time,avg_wait,avg_turnaround,avg_response,throughput,cpu_util,fairness,jain,max_wait,runq_len
```
Periodic performance snapshots.

#### `telemetry.csv`
```
time,wall_time,cpu_util,load_1m,load_5m,load_15m,runnable,total_tasks,ctxt_switches,ctxt_rate
```
Real-time OS metrics.

### 5.2 Real-Time Flushing
All log files are flushed (`fflush()`) after every write, enabling live tailing by external scripts.

---

## 6. Visualization Suite

### 6.1 Static Plots (Post-Run Analysis)

| Script | Input | Output |
|--------|-------|--------|
| `plot_gantt.py` | `events.csv` | Gantt chart of process execution |
| `plot_metrics.py` | `metrics.csv` | Latency, CPU utilization, queue length |
| `plot_weights.py` | `events.csv` | AMMWCS weight evolution over time |
| `plot_telemetry.py` | `telemetry.csv` | Real CPU %, context switch rate, runnable tasks |

### 6.2 Live Dashboard
`viz/live_dashboard.py` provides real-time visualization during simulation:
- **Latency Panel**: Avg wait/response time (ms)
- **System Panel**: CPU utilization (%), context switch rate (switches/sec)
- **Weights Panel**: 5 AMMWCS weights evolving in real-time

Uses `matplotlib.animation` with tail-style log reading.

---

## 7. Metric Definitions & Units

| Metric | Unit | Definition |
|--------|------|------------|
| **CPU Utilization** | 0-100% | (busy_jiffies / total_jiffies) × 100 |
| **Context Switch Rate** | switches/sec | Δctxt_switches / Δtime |
| **Runnable Tasks** | count | 4th field of `/proc/loadavg` |
| **Avg Wait Time** | milliseconds | Mean time in READY state before dispatch |
| **Throughput** | processes/sec | Completed processes / elapsed time |

---

## 8. Automation Scripts

| Script | Purpose |
|--------|---------|
| `run_experiments.sh` | Run all scheduler × workload combinations |
| `run_telemetry_demo.sh` | Demo with background CPU stressors |
| `run_live_demo.sh` | Launch simulator + live dashboard together |

---

## 9. Build & Run

### Build
```bash
make          # Compile simulator
make clean    # Remove build artifacts
```

### Run Simulation
```bash
./bin/simulator --mode AMMWCS --workload mixed --duration 5000 \
    --telemetry linux --telemetry-auto 5 --outdir logs/my_run
```

### Generate Plots
```bash
python3 viz/plot_metrics.py logs/my_run/metrics.csv plots/metrics.png
```

---

## 10. Key Design Decisions

1. **Discrete-Event vs Tick-Based**: Chosen for efficiency; simulates 1000+ processes in milliseconds.
2. **EMA Smoothing**: Prevents weight oscillation in AMMWCS adaptation.
3. **Wall-Clock Telemetry**: Ensures consistent sampling regardless of simulation speed.
4. **Modular Scheduler Interface**: `Scheduler` struct with function pointers enables easy algorithm swapping.
5. **CSV Logging**: Universal format for interoperability with Python, Excel, etc.

---

## 11. Future Extensions

- [ ] Multi-core scheduling simulation
- [ ] Network I/O modeling
- [ ] Machine learning-based weight prediction
- [ ] Web-based dashboard (Flask/React)

---

## Appendix: File Reference

| File | Lines | Purpose |
|------|-------|---------|
| `simulator.c` | 248 | Core event loop |
| `scheduler_ammwcs.c` | 193 | AMMWCS implementation |
| `scheduler_baseline.c` | ~150 | FCFS, RR, SJF, Priority |
| `linux_telemetry.c` | 231 | /proc parsing |
| `logger.c` | ~80 | CSV logging |
| `process.c` | ~100 | PCB and workload generation |
| `live_dashboard.py` | 250 | Real-time matplotlib |
