#ifndef LINUX_TELEMETRY_H
#define LINUX_TELEMETRY_H

#include <sys/types.h>

#define MAX_TRACKED_PIDS 32

typedef struct {
    double cpu_util_percent;
    double load_1min;
    double load_5min;
    double load_15min;
    long start_ctxt_switches;
    long current_ctxt_switches;
    double ctxt_switch_rate; // switches per second
    
    // Process count from /proc/loadavg
    long runnable_tasks;
    long total_tasks;
    
    // Process tracking
    int tracked_pids[MAX_TRACKED_PIDS];
    int num_tracked_pids;
} SystemTelemetry;

typedef struct {
    pid_t pid;
    char comm[256];
    char state;
    unsigned long utime;
    unsigned long stime;
    long cutime;
    long cstime;
    long num_threads;
    unsigned long start_time;
    unsigned long vsize;
    long rss;
    
    // I/O (if available)
    unsigned long long read_bytes;
    unsigned long long write_bytes;
    
    // Context switches (if available)
    unsigned long long voluntary_ctxt_switches;
    unsigned long long nonvoluntary_ctxt_switches;
    
    // Deltas
    double cpu_usage_percent; // Estimated over interval
    double io_rate_bps;       // Estimated bytes per second
} ProcessTelemetry;

// Globals to be accessible by simulator
extern SystemTelemetry g_sys_telemetry;
extern ProcessTelemetry g_proc_telemetry[MAX_TRACKED_PIDS];

// API
void telemetry_init(void);
void telemetry_set_tracked_pids(const int* pids, int count);
void telemetry_auto_track(int count); // Automatically find top CPU consumers
void telemetry_update(double delta_time_sec);

#endif // LINUX_TELEMETRY_H
