#ifndef SIMULATOR_H
#define SIMULATOR_H

#include "event.h"
#include "scheduler.h"
#include "util.h"
#include "metrics.h"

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
} Simulator;

Simulator* sim_create(Scheduler* sched, double duration, const char* outdir);
void sim_run(Simulator* sim);
void sim_destroy(Simulator* sim);

#endif // SIMULATOR_H
