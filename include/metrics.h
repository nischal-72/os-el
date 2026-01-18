#ifndef METRICS_H
#define METRICS_H

#include "process.h"

typedef struct GlobalMetrics {
    double avg_wait_window;
    double avg_response_window;
    double total_turnaround;
    int completed_processes;
    double cpu_busy_time;
    double last_clock;
    
    // For Jain's Index
    double sum_wait;
    double sum_wait_sq;
    int n_active;
} GlobalMetrics;

void metrics_update_ema(double* ema, double sample, double alpha);
double metrics_calculate_jain(double sum, double sum_sq, int n);
void metrics_reset_window(GlobalMetrics* m);

#endif // METRICS_H
