#!/bin/bash

# Ensure directories exist
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOGDIR="logs/run_live_$TIMESTAMP"
mkdir -p "$LOGDIR" plots

echo "Starting Live Telemetry Demo..."
echo "Output directory: $LOGDIR"

# 1. Start background CPU stressors (to create interesting telemetry)
echo "Starting background CPU stressors..."
yes > /dev/null &
PID1=$!
yes > /dev/null &
PID2=$!
echo "Stressors running as PIDs $PID1 $PID2"

# 2. Run Simulator in background (with telemetry enabled)
echo "Launching Simulator..."
./bin/simulator --mode AMMWCS --workload mixed --duration 20000 --outdir "$LOGDIR" --telemetry linux --telemetry-auto 5 &
SIM_PID=$!

# 3. Launch Live Dashboard
echo "Launching Live Dashboard..."
# Check if venv exists and source it if so
if [ -d "venv" ]; then
    source venv/bin/activate
fi

python3 viz/live_dashboard.py "$LOGDIR"

# 4. Cleanup when dashboard is closed
echo "Dashboard closed. Stopping simulator and stressors..."
kill $SIM_PID 2>/dev/null
kill $PID1 $PID2 2>/dev/null
wait $SIM_PID 2>/dev/null

# 5. Generate final static plots
echo "Generating final static plots..."
python3 viz/plot_telemetry.py "$LOGDIR/telemetry.csv" "$LOGDIR/events.csv" "plots/live_telemetry_$TIMESTAMP.png"
python3 viz/plot_metrics.py "$LOGDIR/metrics.csv" "plots/live_metrics_$TIMESTAMP.png"

echo "Done! Static plots saved to plots/live_*_$TIMESTAMP.png"
