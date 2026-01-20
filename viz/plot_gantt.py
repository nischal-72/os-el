import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Headless backend for WSL compatibility
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import sys
import os

def plot_gantt(events_file, output_file):
    if not os.path.exists(events_file):
        print(f"File {events_file} not found")
        return

    df = pd.read_csv(events_file)
    
    # Build execution intervals from DISPATCH to next event for same PID
    tasks = []
    active_dispatches = {}
    
    for _, row in df.iterrows():
        pid = row['pid']
        time = row['time']
        event = row['event']
        
        if event == 'DISPATCH':
            active_dispatches[pid] = time
        elif pid in active_dispatches:
            start = active_dispatches.pop(pid)
            tasks.append({
                'pid': pid,
                'start': start,
                'end': time,
                'duration': time - start
            })

    if not tasks:
        print("No execution tasks found in log")
        return

    tdf = pd.DataFrame(tasks)
    
    # Get unique PIDs and assign colors
    unique_pids = sorted(tdf['pid'].unique())
    colors = plt.cm.tab20(range(len(unique_pids)))
    pid_to_color = {pid: colors[i] for i, pid in enumerate(unique_pids)}
    
    # Create textbook-style Gantt chart (single row, horizontal timeline)
    fig, ax = plt.subplots(figsize=(14, 3))
    
    bar_height = 0.6
    y_pos = 0.5
    
    for _, task in tdf.iterrows():
        pid = task['pid']
        start = task['start']
        duration = task['duration']
        color = pid_to_color[pid]
        
        # Draw the bar
        rect = mpatches.FancyBboxPatch(
            (start, y_pos - bar_height/2), duration, bar_height,
            boxstyle="round,pad=0.01,rounding_size=0.02",
            facecolor=color, edgecolor='black', linewidth=0.5
        )
        ax.add_patch(rect)
        
        # Add PID label inside the bar (only if wide enough)
        if duration > (tdf['end'].max() - tdf['start'].min()) * 0.02:
            ax.text(start + duration/2, y_pos, f'P{pid}', 
                   ha='center', va='center', fontsize=8, fontweight='bold', color='white')
    
    # Configure axes
    ax.set_xlim(0, tdf['end'].max() * 1.02)
    ax.set_ylim(0, 1)
    ax.set_xlabel('Time (ms)', fontsize=11)
    ax.set_title('CPU Scheduling Gantt Chart', fontsize=12, fontweight='bold')
    
    # Remove Y-axis
    ax.set_yticks([])
    ax.set_ylabel('')
    ax.spines['left'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['top'].set_visible(False)
    
    # Add time markers on X-axis
    ax.xaxis.set_major_locator(plt.MaxNLocator(20))
    ax.tick_params(axis='x', labelsize=9)
    
    # Add legend
    legend_patches = [mpatches.Patch(color=pid_to_color[pid], label=f'P{pid}') 
                      for pid in unique_pids[:10]]  # Limit legend to first 10
    if len(unique_pids) > 10:
        legend_patches.append(mpatches.Patch(color='gray', label=f'... +{len(unique_pids)-10} more'))
    ax.legend(handles=legend_patches, loc='upper right', fontsize=8, ncol=2)
    
    plt.tight_layout()
    plt.savefig(output_file, dpi=150)
    print(f"Gantt chart saved to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 viz/plot_gantt.py <events.csv> [output.png]")
    else:
        events = sys.argv[1]
        out = sys.argv[2] if len(sys.argv) > 2 else "gantt.png"
        plot_gantt(events, out)
