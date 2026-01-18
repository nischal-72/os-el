# AMMWCS CPU Scheduling Simulator

A discrete-event CPU scheduling simulator implemented in C with a Python-based visualization suite. Supports FCFS, Round-Robin, SJF, Priority, and the **Adaptive Multi-Metric Weighted Scheduler (AMMWCS)**.

## Project Structure
- `src/`: C source files
- `include/`: Header files
- `viz/`: Python visualization scripts
- `logs/`: Simulation output CSVs
- `plots/`: Generated visualization images
- `bin/`: Compiled simulator binary

## Prerequisites
- **GCC** (with C11 support)
- **Make**
- **Python 3.x**
- **Python libraries**: `pandas`, `matplotlib`

## Build Instructions (Linux/WSL)
```bash
make
```

## Running the Simulator
```bash
./bin/simulator --mode AMMWCS --workload mixed --duration 5000 --outdir logs/my_run
```

### CLI Arguments
- `--mode`: Scheduler mode (`FCFS`, `RR`, `SJF`, `PRIO`, `AMMWCS`)
- `--workload`: Workload type (`cpu`, `io`, `mixed`)
- `--duration`: Total simulation time in ms
- `--quantum`: Time quantum for RR mode
- `--seed`: RNG seed for reproducibility
- `--outdir`: Directory for output logs

## Visualization
Install dependencies:
```bash
pip3 install -r viz/requirements.txt
```

Generate plots:
```bash
python3 viz/plot_gantt.py logs/my_run/events.csv plots/gantt.png
python3 viz/plot_metrics.py logs/my_run/metrics.csv plots/metrics.png
python3 viz/plot_weights.py logs/my_run/events.csv plots/weights.png
```

## Running Experiments
Use the provided script to run all baseline and AMMWCS combinations:
```bash
./run_experiments.sh
```

## AMMWCS Algorithm
The Adaptive Multi-Metric Weighted Scheduler uses a composite score to select processes:
`score = w_fair*F + w_short*S + w_prio*P + w_inter*I + w_age*AgeBoost`

Weights are dynamically adjusted every 100ms based on:
- **Latency**: Increases fairness and interactive weights.
- **Queue Pressure**: Increases shortest-job-first weights.
- **I/O Fraction**: Increases interactive weights.
