#ifndef SIMULATOR_H
#define SIMULATOR_H

#include "event.h"
#include "scheduler.h"
#include "util.h"
#include "metrics.h"
#include <time.h>

typedef struct Simulator {
    double clock;
    EventQueue* eq;
    Scheduler* sched;
    PCB* current_proc;
    
    GlobalMetrics metrics;
    char outdir[256];
    
    // Config
    double max_duration;
    double metric_interval;
    
    // Telemetry Config
    int use_telemetry; // 0=None, 1=Linux
    int telemetry_auto_count;
    int telemetry_pids[32];
    int telemetry_pids_count;
    struct timespec last_telemetry_time;
} Simulator;

Simulator* sim_create(Scheduler* sched, double duration, const char* outdir);
void sim_run(Simulator* sim);
void sim_destroy(Simulator* sim);

#endif // SIMULATOR_H
