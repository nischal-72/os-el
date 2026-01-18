#!/bin/bash

# Configuration
DURATION=5000
MODES=("RR" "FCFS" "SJF" "PRIO" "AMMWCS")
WORKLOADS=("cpu" "io" "mixed")

# Create directories
mkdir -p plots logs

echo "Starting AMMWCS Experiments..."

for mode in "${MODES[@]}"; do
    for workload in "${WORKLOADS[@]}"; do
        OUTDIR="logs/run_${mode}_${workload}"
        echo "Running simulation: mode=$mode, workload=$workload"
        
        ./bin/simulator --mode "$mode" --workload "$workload" --duration "$DURATION" --outdir "$OUTDIR"
        
        # Generate Plots
        python3 viz/plot_gantt.py "$OUTDIR/events.csv" "plots/gantt_${mode}_${workload}.png"
        python3 viz/plot_metrics.py "$OUTDIR/metrics.csv" "plots/metrics_${mode}_${workload}.png"
        
        if [ "$mode" == "AMMWCS" ]; then
            python3 viz/plot_weights.py "$OUTDIR/events.csv" "plots/weights_${mode}_${workload}.png"
        fi
    done
done

echo "Experiments complete. Plots generated in plots/ folder."
