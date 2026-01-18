#ifndef LOGGER_H
#define LOGGER_H

#include "process.h"

typedef struct Weights {
    double w_fair;
    double w_short;
    double w_prio;
    double w_inter;
    double w_age;
} Weights;

void logger_init(const char* outdir);
void logger_close();

void log_event(double time, int pid, const char* event, int core, double score, Weights w);
void log_metrics(double time, double avg_wait, double avg_turnaround, double avg_response, 
                 double throughput, double cpu_util, double fairness, double jain, double max_wait, int runq_len);

#endif // LOGGER_H
