#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include "logger.h"

static FILE *fp_events = NULL;
static FILE *fp_metrics = NULL;

void logger_init(const char* outdir) {
    char path[512];
    
    // Create directory (WSL/Linux style)
    mkdir(outdir, 0777);

    snprintf(path, sizeof(path), "%s/events.csv", outdir);
    fp_events = fopen(path, "w");
    if (fp_events) {
        fprintf(fp_events, "time,pid,event,core,score,w_fair,w_short,w_prio,w_inter,w_age\n");
    }

    snprintf(path, sizeof(path), "%s/metrics.csv", outdir);
    fp_metrics = fopen(path, "w");
    if (fp_metrics) {
        fprintf(fp_metrics, "time,avg_wait,avg_turnaround,avg_response,throughput,cpu_util,fairness,jain_index,max_wait,runq_len\n");
    }
}

void logger_close() {
    if (fp_events) fclose(fp_events);
    if (fp_metrics) fclose(fp_metrics);
}

void log_event(double time, int pid, const char* event, int core, double score, Weights w) {
    if (!fp_events) return;
    fprintf(fp_events, "%.3f,%d,%s,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f\n",
            time, pid, event, core, score, w.w_fair, w.w_short, w.w_prio, w.w_inter, w.w_age);
}

void log_metrics(double time, double avg_wait, double avg_turnaround, double avg_response, 
                 double throughput, double cpu_util, double fairness, double jain, double max_wait, int runq_len) {
    if (!fp_metrics) return;
    fprintf(fp_metrics, "%.3f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%d\n",
            time, avg_wait, avg_turnaround, avg_response, throughput, cpu_util, fairness, jain, max_wait, runq_len);
}
