
import sys
import os
import time
import signal
import subprocess
import pandas as pd
import matplotlib
import matplotlib
try:
    matplotlib.use('Qt5Agg')
except:
    try:
        matplotlib.use('TkAgg')
    except:
        pass
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from collections import deque

# Constants
MAX_POINTS = 50   # Keep last 50 points in memory/plot
UPDATE_INTERVAL = 200 # ms

# Data structures for rolling windows
class RealTimeData:
    def __init__(self, max_len):
        self.max_len = max_len
        self.time = deque(maxlen=max_len)
        
        # Metrics
        self.avg_wait = deque(maxlen=max_len)
        self.avg_response = deque(maxlen=max_len)
        self.cpu_util = deque(maxlen=max_len)
        self.runq_len = deque(maxlen=max_len)
        
        # Weights
        self.w_fair = deque(maxlen=max_len)
        self.w_short = deque(maxlen=max_len)
        self.w_prio = deque(maxlen=max_len)
        self.w_inter = deque(maxlen=max_len)
        self.w_age = deque(maxlen=max_len)
        self.w_time = deque(maxlen=max_len) 

        # Telemetry
        self.t_time = deque(maxlen=max_len)
        self.t_cpu = deque(maxlen=max_len)
        self.t_ctxt = deque(maxlen=max_len)
        self.t_runnable = deque(maxlen=max_len)

data = RealTimeData(MAX_POINTS)

# File pointers
files = {
    'metrics': None,
    'events': None,
    'telemetry': None
}

def follow(file):
    """Yield new lines from a file like tail -f"""
    while True:
        line = file.readline()
        if not line:
            return
        yield line

def parse_metrics(line):
    # time,avg_wait,avg_turnaround,avg_response,throughput,cpu_util,fairness,jain,max_wait,runq_len
    try:
        parts = line.strip().split(',')
        if len(parts) < 10 or parts[0] == 'time': return
        
        t = float(parts[0]) / 1000.0 # Convert to seconds if ms
        wait = float(parts[1])
        resp = float(parts[3])
        cpu = float(parts[5]) * 100.0 # Convert to %
        runq = int(parts[9])
        
        data.time.append(t)
        data.avg_wait.append(wait)
        data.avg_response.append(resp)
        data.cpu_util.append(cpu)
        data.runq_len.append(runq)
    except:
        pass

def parse_events(line):
    # time,pid,event,core,score,w_fair,w_short,w_prio,w_inter,w_age
    try:
        parts = line.strip().split(',')
        if len(parts) < 10 or parts[0] == 'time': return
        
        # Only care about DISPATCH or others that log weights?
        # Actually logic logs weights on DISPATCH.
        if parts[2] == 'DISPATCH':
            t = float(parts[0]) / 1000.0
            data.w_time.append(t)
            data.w_fair.append(float(parts[5]))
            data.w_short.append(float(parts[6]))
            data.w_prio.append(float(parts[7]))
            data.w_inter.append(float(parts[8]))
            data.w_age.append(float(parts[9]))
    except:
        pass

def parse_telemetry(line):
    # time,wall_time,cpu_util,load_1m,load_5m,load_15m,runnable,total_tasks,ctxt_switches,ctxt_rate
    try:
        parts = line.strip().split(',')
        if len(parts) < 10 or parts[0] == 'time': return
        
        # Use wall_time for X-axis as requested
        t = float(parts[1]) 
        # But wait, wall_time is raw epoch sec (e.g. 173...) or relative?
        # In simulator.c we assigned `now.tv_sec + now.tv_nsec...` which is HUGE.
        # Plotting 1730000000 next to 0 is bad.
        # We should normalize t relative to first sample?
        # Handled in update loop.
        
        cpu = float(parts[2]) * 100.0 # %
        runnable = int(parts[6])
        ctxt_rate = float(parts[9])
        
        data.t_time.append(t)
        data.t_cpu.append(cpu)
        data.t_runnable.append(runnable)
        data.t_ctxt.append(ctxt_rate)
    except:
        pass

start_wall_time = 0

def update(frame):
    # Read all new lines from files
    if files['metrics']:
        while True:
            pos = files['metrics'].tell()
            line = files['metrics'].readline()
            if not line:
                files['metrics'].seek(pos)
                break
            parse_metrics(line)
            
    if files['events']:
         while True:
            pos = files['events'].tell()
            line = files['events'].readline()
            if not line:
                files['events'].seek(pos)
                break
            parse_events(line)
            
    if files['telemetry']:
         while True:
            pos = files['telemetry'].tell()
            line = files['telemetry'].readline()
            if not line:
                files['telemetry'].seek(pos)
                break
            parse_telemetry(line)

    # Normalize telemtry time if needed
    global start_wall_time
    if len(data.t_time) > 0 and start_wall_time == 0:
        start_wall_time = data.t_time[0]
    
    # Update plots
    # Panel 1: Latency
    ax1.clear()
    ax1.plot(data.time, data.avg_wait, label='Avg Wait (ms)')
    ax1.plot(data.time, data.avg_response, label='Avg Response (ms)')
    ax1.set_ylabel('Latency (ms)')
    ax1.legend(loc='upper left')
    ax1.grid(True)
    
    # Panel 2: CPU / Telemetry
    ax2.clear()
    # Plot Simulated CPU if available
    if len(data.cpu_util) > 0:
        ax2.plot(data.time, data.cpu_util, label='Sim CPU %', linestyle='--', alpha=0.6)
    
    # Plot Real Telemetry if available (use separate X axis?)
    # For now, simplistic overlay.
    norm_t_time = [t - start_wall_time for t in data.t_time]
    
    if len(data.t_cpu) > 0:
        ax2.plot(norm_t_time, data.t_cpu, label='Real CPU %', linewidth=2)
        
    ax2.set_ylabel('Util (%)')
    ax2.set_ylim(0, 105)
    ax2.legend(loc='upper right')
    ax2.grid(True)
    
    # Twin axis for context switches
    ax2_r = ax2.twinx()
    if len(data.t_ctxt) > 0:
        ax2_r.plot(norm_t_time, data.t_ctxt, 'r:', label='Ctxt/s')
        ax2_r.set_ylabel('Switches/sec', color='r')
    
    # Panel 3: Weights
    ax3.clear()
    ax3.plot(data.w_time, data.w_fair, label='Fair')
    ax3.plot(data.w_time, data.w_short, label='Short')
    ax3.plot(data.w_time, data.w_prio, label='Prio')
    ax3.plot(data.w_time, data.w_inter, label='Inter')
    ax3.plot(data.w_time, data.w_age, label='Age')
    ax3.set_ylabel('Weight')
    ax3.set_xlabel('Time (s)')
    ax3.legend(loc='upper right', ncol=5, fontsize='small')
    ax3.grid(True)

# Setup Plot
fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(10, 8), sharex=False)
plt.subplots_adjust(hspace=0.3)

def main():
    if len(sys.argv) < 2:
        print("Usage: python live_dashboard.py <log_dir>")
        sys.exit(1)
        
    log_dir = sys.argv[1]
    print(f"Watching {log_dir}...")
    
    # Wait for files to exist
    while True:
        if os.path.exists(f"{log_dir}/metrics.csv"):
            break
        time.sleep(0.5)
        
    files['metrics'] = open(f"{log_dir}/metrics.csv", 'r')
    # Skip header
    files['metrics'].readline()
    
    if os.path.exists(f"{log_dir}/events.csv"):
        files['events'] = open(f"{log_dir}/events.csv", 'r')
        files['events'].readline()
        
    if os.path.exists(f"{log_dir}/telemetry.csv"):
        files['telemetry'] = open(f"{log_dir}/telemetry.csv", 'r')
        files['telemetry'].readline()

    ani = animation.FuncAnimation(fig, update, interval=UPDATE_INTERVAL)
    plt.show()

    # Cleanup
    if files['metrics']: files['metrics'].close()
    if files['events']: files['events'].close()
    if files['telemetry']: files['telemetry'].close()

if __name__ == "__main__":
    main()
