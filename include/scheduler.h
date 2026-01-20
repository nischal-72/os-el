#ifndef SCHEDULER_H
#define SCHEDULER_H

#include "process.h"
#include "logger.h"

typedef struct Scheduler {
    const char* name;
    void (*enqueue)(struct Scheduler* self, PCB* proc);
    PCB* (*select_next)(struct Scheduler* self, double current_time);
    void (*tick)(struct Scheduler* self, double current_time); // for preemption
    void (*adapt)(struct Scheduler* self, double current_time); // for AMMWCS
    
    void* data; // Internal scheduler state (Ready queue, weights, etc.)
} Scheduler;

// Factory functions
Scheduler* scheduler_create_fcfs();
Scheduler* scheduler_create_rr(double quantum);
Scheduler* scheduler_create_sjf();
Scheduler* scheduler_create_priority();
Scheduler* scheduler_create_ammwcs(Weights initial_weights, int use_telemetry);
Weights ammwcs_get_weights(Scheduler* sched);

void scheduler_destroy(Scheduler* sched);

#endif // SCHEDULER_H
