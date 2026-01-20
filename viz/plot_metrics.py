import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Headless backend for WSL compatibility
import matplotlib.pyplot as plt
import sys
import os

def plot_metrics(metrics_file, output_file):
    if not os.path.exists(metrics_file):
        print(f"File {metrics_file} not found")
        return

    df = pd.read_csv(metrics_file)
    
    fig, axes = plt.subplots(3, 1, figsize=(10, 12), sharex=True)
    
    # Latency Metrics
    axes[0].plot(df['time'], df['avg_wait'], label='Avg Wait')
    axes[0].plot(df['time'], df['avg_response'], label='Avg Response')
    axes[0].set_ylabel('Time (ms)')
    axes[0].set_title('Latency Metrics')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)
    
    # CPU Util
    df['cpu_util_pct'] = df['cpu_util'] * 100.0
    axes[1].plot(df['time'], df['cpu_util_pct'], color='green')
    axes[1].set_ylabel('CPU Utilization (%)')
    axes[1].set_title('CPU Utilization')
    axes[1].set_ylim(0, 105)
    axes[1].grid(True, alpha=0.3)
    
    # Runqueue Length
    axes[2].plot(df['time'], df['runq_len'], color='red')
    axes[2].set_ylabel('Count')
    axes[2].set_xlabel('Simulated Time (ms)')
    axes[2].set_title('Runqueue Length')
    axes[2].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_file)
    print(f"Metrics plot saved to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 viz/plot_metrics.py <metrics.csv> [output.png]")
    else:
        metrics = sys.argv[1]
        out = sys.argv[2] if len(sys.argv) > 2 else "metrics.png"
        plot_metrics(metrics, out)
