#ifndef PROCESS_H
#define PROCESS_H

#include <stdbool.h>

typedef enum { NEW, READY, RUNNING, BLOCKED, DONE } proc_state_t;

typedef struct PCB {
    int pid;
    int static_priority;       // 0 (low) .. 10 (high)

    double arrival_time;       
    double last_burst_est;     // EMA of CPU burst length
    double cpu_recent;         // EMA of CPU usage
    double io_wait_recent;     // EMA of blocked time
    double wait_time;          // accumulated ready queue waiting time
    double response_time;      
    bool has_started;          
    double score;              // composite score for AMMWCS
    double last_dispatch_time; 
    double last_state_change;  // to track time since last state change
    proc_state_t state;

    int dirty;                 // flag: score needs recompute
    
    // Bursts
    int burst_index;
    double *cpu_bursts; 
    double *io_bursts;  
    int n_bursts;

    // Stats for final report
    double completion_time;
    double turnaround_time;
    double total_cpu_time;
    double total_io_time;
} PCB;

PCB* process_create(int pid, double arrival, int priority, double* cpu_bursts, double* io_bursts, int n_bursts);
void process_destroy(PCB* proc);

struct EventQueue;
void generate_workload(struct EventQueue* eq, const char* type, int count, double duration);

#endif // PROCESS_H
