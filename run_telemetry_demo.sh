#!/bin/bash

# Ensure directories exist
mkdir -p logs/telemetry_demo plots

echo "Starting Telemetry Demo on WSL..."

# 1. Start background CPU load (stress)
echo "Starting background CPU stressor (2 procs)..."
yes > /dev/null &
PID1=$!
yes > /dev/null &
PID2=$!

echo "Stressors running as PIDs $PID1 $PID2"
sleep 2 # Let load average rise slightly

# 2. Run Simulator with Telemetry 
# Track top 5 PIDs, blend simulated world with real world
echo "Running AMMWCS with real-time Linux telemetry..."
./bin/simulator --mode AMMWCS --workload mixed --duration 10000 --outdir logs/telemetry_demo --telemetry linux --telemetry-auto 5

# 3. Clean up
echo "Stopping stressors..."
kill $PID1 $PID2

# 4. Generate Telemetry Plots
# 4. Generate Telemetry Plots
echo "Generating plots..."
source venv/bin/activate
python3 viz/plot_telemetry.py logs/telemetry_demo/telemetry.csv logs/telemetry_demo/events.csv plots/telemetry_demo.png
python3 viz/plot_gantt.py logs/telemetry_demo/events.csv plots/gantt_telemetry.png
python3 viz/plot_metrics.py logs/telemetry_demo/metrics.csv plots/metrics_telemetry.png
deactivate

echo "Demo complete! Check plots/telemetry_demo.png"
