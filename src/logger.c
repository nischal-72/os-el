#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <direct.h>
#endif
#include "logger.h"

static FILE *fp_events = NULL;
static FILE *fp_metrics = NULL;
static FILE *fp_telemetry = NULL;
static FILE *fp_telemetry_pids = NULL;

void logger_init(const char* outdir) {
    char path[512];
    
    // Create directory (WSL/Linux style)
    // Create directory (Cross-platform)
    #ifdef _WIN32
        _mkdir(outdir);
    #else
        mkdir(outdir, 0777);
    #endif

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
    
    snprintf(path, sizeof(path), "%s/telemetry.csv", outdir);
    fp_telemetry = fopen(path, "w");
    if (fp_telemetry) {
    if (fp_telemetry) {
        fprintf(fp_telemetry, "time,wall_time,cpu_util,load_1m,load_5m,load_15m,runnable,total_tasks,ctxt_switches,ctxt_rate\n");
    }
    }
    
    snprintf(path, sizeof(path), "%s/telemetry_pids.csv", outdir);
    fp_telemetry_pids = fopen(path, "w");
    if (fp_telemetry_pids) {
        fprintf(fp_telemetry_pids, "time,pid,comm,state,utime,stime,read_bytes,write_bytes\n");
    }
}

void logger_close() {
    if (fp_events) fclose(fp_events);
    if (fp_metrics) fclose(fp_metrics);
    if (fp_telemetry) fclose(fp_telemetry);
    if (fp_telemetry_pids) fclose(fp_telemetry_pids);
}

void log_event(double time, int pid, const char* event, int core, double score, Weights w) {
    if (!fp_events) return;
    fprintf(fp_events, "%.3f,%d,%s,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f\n",
            time, pid, event, core, score, w.w_fair, w.w_short, w.w_prio, w.w_inter, w.w_age);
    fflush(fp_events);
}

void log_metrics(double time, double avg_wait, double avg_turnaround, double avg_response, 
                 double throughput, double cpu_util, double fairness, double jain, double max_wait, int runq_len) {
    if (!fp_metrics) return;
    fprintf(fp_metrics, "%.3f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%d\n",
            time, avg_wait, avg_turnaround, avg_response, throughput, cpu_util, fairness, jain, max_wait, runq_len);
    fflush(fp_metrics);
}

void log_telemetry(double time, double wall_time, SystemTelemetry* st) {
    if (fp_telemetry) {
        fprintf(fp_telemetry, "%.3f,%.4f,%.4f,%.2f,%.2f,%.2f,%ld,%ld,%ld,%.2f\n",
                time, wall_time, st->cpu_util_percent, st->load_1min, st->load_5min, st->load_15min,
                st->runnable_tasks, st->total_tasks,
                st->current_ctxt_switches, st->ctxt_switch_rate);
        fflush(fp_telemetry);
    }
    
    if (fp_telemetry_pids && st->num_tracked_pids > 0) {
        for (int i = 0; i < st->num_tracked_pids; i++) {
            ProcessTelemetry* pt = &g_proc_telemetry[i];
            fprintf(fp_telemetry_pids, "%.3f,%d,%s,%c,%lu,%lu,%llu,%llu\n",
                    time, pt->pid, pt->comm, pt->state, pt->utime, pt->stime,
                    pt->read_bytes, pt->write_bytes);
            fflush(fp_telemetry_pids);
        }
    }
}
