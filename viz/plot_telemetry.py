import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Headless backend for WSL compatibility
import matplotlib.pyplot as plt
import sys
import os

def plot_telemetry(telemetry_file, events_file, output_file):
    if not os.path.exists(telemetry_file):
        print(f"File {telemetry_file} not found")
        return

    df_tel = pd.read_csv(telemetry_file)
    df_evt = None
    if os.path.exists(events_file):
        df_evt = pd.read_csv(events_file)
    
    fig, axes = plt.subplots(3, 1, figsize=(14, 12), sharex=True)
    
    # 1. System Load & CPU
    ax1 = axes[0]
    ax1.plot(df_tel['time'], df_tel['cpu_util'], label='CPU Util %', color='blue', alpha=0.7)
    
    # Runqueue/Runnable on twin axis
    ax1_r = ax1.twinx()
    ax1_r.plot(df_tel['time'], df_tel['runnable'], label='Runnable Tasks', color='orange', linestyle='--')
    ax1_r.set_ylabel('Runnable Tasks', color='orange')
    
    ax1.set_ylabel('CPU Utilization (%)')
    ax1.set_title('System Telemetry: CPU & Runnable Tasks')
    
    # Legend handling for twin axis
    lines, labels = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1_r.get_legend_handles_labels()
    ax1.legend(lines + lines2, labels + labels2, loc='upper left')
    
    ax1.grid(True, alpha=0.3)
    
    # 2. Context Switches
    ax2 = axes[1]
    ax2.plot(df_tel['time'], df_tel['ctxt_rate'], label='Ctx Switches/sec', color='green')
    ax2.set_ylabel('Rate (switches/sec)')
    ax2.set_title('System Context Switch Rate')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    # 3. AMMWCS Weights (Overlay)
    ax3 = axes[2]
    if df_evt is not None:
        # Filter for DISPATCH events to get weights
        df_weights = df_evt[df_evt['event'] == 'DISPATCH']
        if not df_weights.empty:
            ax3.plot(df_weights['time'], df_weights['w_fair'], label='w_fair', alpha=0.8)
            ax3.plot(df_weights['time'], df_weights['w_short'], label='w_short', alpha=0.8)
            ax3.plot(df_weights['time'], df_weights['w_prio'], label='w_prio', alpha=0.8)
            ax3.plot(df_weights['time'], df_weights['w_inter'], label='w_inter', alpha=0.8)
            ax3.plot(df_weights['time'], df_weights['w_age'], label='w_age', alpha=0.8)
    
    ax3.set_ylabel('Weight Value')
    ax3.set_xlabel('Time (ms)')
    ax3.set_title('AMMWCS Adaptive Weights Response')
    ax3.legend(loc='center right', bbox_to_anchor=(1.12, 0.5))
    ax3.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_file)
    print(f"Telemetry plot saved to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 viz/plot_telemetry.py <telemetry.csv> [events.csv] [output.png]")
    else:
        tel = sys.argv[1]
        evt = sys.argv[2] if len(sys.argv) > 2 else "events.csv"
        out = sys.argv[3] if len(sys.argv) > 3 else "telemetry.png"
        plot_telemetry(tel, evt, out)
