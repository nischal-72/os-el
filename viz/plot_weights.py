import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Headless backend for WSL compatibility
import matplotlib.pyplot as plt
import sys
import os

def plot_weights(events_file, output_file):
    if not os.path.exists(events_file):
        print(f"File {events_file} not found")
        return

    df = pd.read_csv(events_file)
    
    # Filter only events where weights are logged (AMMWCS usually)
    # Weights should be normalized, so if all zero, nothing to plot
    weight_cols = ['w_fair', 'w_short', 'w_prio', 'w_inter', 'w_age']
    
    # Take unique points where weights change or periodic samples
    # For simplicity, we plot all rows where w_fair > 0
    df_w = df[df['w_fair'] > 0].copy()
    
    if df_w.empty:
        print("No weight data found in log (maybe non-AMMWCS run?)")
        return

    plt.figure(figsize=(10, 6))
    for col in weight_cols:
        plt.plot(df_w['time'], df_w[col], label=col)

    plt.xlabel('Simulated Time (ms)')
    plt.ylabel('Weight Value')
    plt.title('AMMWCS Weight Evolution')
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.6)
    
    plt.tight_layout()
    plt.savefig(output_file)
    print(f"Weights evolution plot saved to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 viz/plot_weights.py <events.csv> [output.png]")
    else:
        events = sys.argv[1]
        out = sys.argv[2] if len(sys.argv) > 2 else "weights.png"
        plot_weights(events, out)
