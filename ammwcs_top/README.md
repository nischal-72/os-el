# AMMWCS Top - Live TUI Scheduler Monitor

A real-time terminal-based process and scheduling metrics monitor for Linux, built with Python + Textual.

## Features

- **Live updates** with configurable refresh rate (100ms – 2000ms)
- **System metrics**: CPU utilization, load average, runnable tasks, context switch rate
- **PSI (Pressure Stall Information)**: CPU/IO/Memory pressure gauges (when available)
- **Per-process metrics**:
  - CPU% (calculated like `top`)
  - Runqueue wait time (from `/proc/<pid>/schedstat`)
  - Context switches (voluntary/involuntary)
  - I/O read/write rates
- **Sortable process table**: sort by CPU%, runqueue wait, context switches, or I/O
- **Keyboard controls**: pause, refresh, adjust interval, cycle sort, filter
- **Export logs**: stream snapshots to JSON Lines for analysis

---

## Installation

### Prerequisites

- Python 3.8+
- Linux or WSL2 (uses `/proc` filesystem)

### Steps

```bash
cd ammwcs_top
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## Usage

### Basic Run

```bash
python3 -m ammwcs_top.app
```

### CLI Options

```bash
python3 -m ammwcs_top.app [OPTIONS]

Options:
  --interval FLOAT      Refresh interval in seconds (default: 0.5)
  --top N               Show top N processes (default: 30)
  --sort KEY            Initial sort key: cpu|rqwait|ctx|io (default: cpu)
  --pids LIST           Monitor only these PIDs (comma-separated)
  --no-psi              Disable PSI even if available
  --log FILE            Log snapshots to file (JSON Lines format)
  --sanity-check        Print one snapshot JSON and exit
```

### Examples

```bash
# Faster refresh (200ms)
python3 -m ammwcs_top.app --interval 0.2

# Show top 50 processes sorted by runqueue wait time
python3 -m ammwcs_top.app --top 50 --sort rqwait

# Monitor specific PIDs only
python3 -m ammwcs_top.app --pids 1234,5678

# Log to file for analysis
python3 -m ammwcs_top.app --log /tmp/ammwcs.jsonl

# Sanity check mode (test parsing)
python3 -m ammwcs_top.app --sanity-check
```

---

## Keyboard Controls

| Key   | Action                        |
|-------|-------------------------------|
| `q`   | Quit                          |
| `r`   | Refresh now                   |
| `+`   | Increase refresh rate (faster)|
| `-`   | Decrease refresh rate (slower)|
| `s`   | Cycle sort key (CPU→RQ→CTX→IO)|
| `p`   | Pause/resume updates          |

---

## UI Layout

```
┌─────────────────────────────────────────────────────────┐
│ AMMWCS Live Scheduler Monitor │ 500ms │ 09:56:42       │
├──────────────────┬──────────────────────────────────────┤
│ CPU: 45.2% ████  │ Runqueue: 3 tasks                    │
│ Load: 1.2/0.8/0.5│ CPU Pressure: ████░░░░ 40%           │
│ Runnable: 3/156  │ IO Pressure:  ██░░░░░░ 20%           │
│ Ctx: 1240/s      │ Max RQ Wait: 15.2ms (PID 1234)       │
├──────────────────┴──────────────────────────────────────┤
│ PID │ COMM      │ S │ CPU% │ RQ_WAIT │ CTX │ I/O     │  │
│ 1234│ stress-ng │ R │ 89.1 │ 12.3ms  │ 450 │ 0/0     │  │
│ 5678│ python    │ S │ 5.2  │ 0.1ms   │ 12  │ 4M/2M   │  │
└─────────────────────────────────────────────────────────┘
```

---

## Metrics Explained

### CPU Utilization (%)
Computed from `/proc/stat` delta:
```
total_delta = Δ(user + nice + system + idle + iowait + irq + softirq + steal)
idle_delta = Δ(idle + iowait)
cpu_util = 100 * (1 - idle_delta / total_delta)
```

### Per-Process CPU%
Like `top`, calculated as:
```
proc_delta = Δ(utime + stime)
total_delta = Δ(total_cpu_jiffies)
cpu% = (proc_delta / total_delta) * 100 * num_cores
```

### Runqueue Wait Time
From `/proc/<pid>/schedstat` field 2 (nanoseconds):
```
rq_wait_ms = Δ(rq_wait_ns) / 1_000_000
```
This shows how long the process waited in the ready queue before being scheduled.

### Context Switch Rate
From `/proc/stat` `ctxt` field:
```
ctx_switch_rate = Δ(ctxt) / Δ(time_seconds)
```

### PSI (Pressure Stall Information)
Available on Linux 4.20+ (`/proc/pressure/*`). Shows percentage of time processes are stalled waiting for CPU/IO/Memory.

---

## Validation

### Compare CPU% to `top`

Run both tools side-by-side:
```bash
# Terminal 1
python3 -m ammwcs_top.app

# Terminal 2
top
```
CPU percentages should match within a few percent.

### Verify schedstat exists

Check if runqueue wait times are available:
```bash
cat /proc/self/schedstat
# Should show: <time_on_cpu> <wait_time> <timeslices>
```

### Stress Test

Generate CPU load:
```bash
yes > /dev/null &
yes > /dev/null &
```
You should see these processes at the top with high CPU%.

Generate I/O load:
```bash
dd if=/dev/zero of=/tmp/testfile bs=1M count=1024 oflag=direct &
```
You should see high I/O rates for the `dd` process.

---

## Troubleshooting

### "No data" or parsing errors
- Ensure running on Linux or WSL2
- Check permissions to read `/proc`
- Try `--sanity-check` to see raw data

### PSI shows "N/A"
- PSI requires Linux 4.20+ and kernel config `CONFIG_PSI=y`
- WSL2 may not have PSI enabled
- Use `--no-psi` to disable

### High CPU usage
- Increase refresh interval: `--interval 1.0`
- Reduce process count: `--top 20`

---

## Architecture

```
ammwcs_top/
├── app.py                  # Main Textual application
├── collectors/
│   ├── cpu.py             # /proc/stat, /proc/loadavg
│   ├── processes.py       # Per-PID parsing
│   └── psi.py             # PSI pressure metrics
├── models/
│   └── snapshot.py        # Data classes
├── ui/
│   └── widgets.py         # Textual widgets
└── utils/
    └── parsing.py         # Robust /proc parsing
```

---

## Data Sources

| Source | Metrics |
|--------|---------|
| `/proc/stat` | CPU times, context switches |
| `/proc/loadavg` | Load averages, runnable/total tasks |
| `/proc/<pid>/stat` | Process state, utime, stime, priority |
| `/proc/<pid>/status` | Context switches (voluntary/involuntary) |
| `/proc/<pid>/schedstat` | **Runqueue wait time**, timeslices |
| `/proc/<pid>/io` | Read/write bytes (if accessible) |
| `/proc/pressure/*` | PSI CPU/IO/Memory pressure (optional) |

---

## License

MIT

---

## Credits

Built as part of the AMMWCS (Adaptive Multi-Metric Weighted CPU Scheduler) project.
