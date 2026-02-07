#include <stdlib.h>
#include <string.h>
#include "process.h"
#include "config.h"
#include "util.h"

PCB* process_create(int pid, double arrival, int priority, double* cpu_bursts, double* io_bursts, int n_bursts) {
    PCB* proc = malloc(sizeof(PCB));
    memset(proc, 0, sizeof(PCB));

    proc->pid = pid;
    proc->arrival_time = arrival;
    proc->static_priority = priority;
    proc->state = NEW;
    
    proc->n_bursts = n_bursts;
    proc->cpu_bursts = malloc(sizeof(double) * n_bursts);
    proc->io_bursts = malloc(sizeof(double) * n_bursts);
    memcpy(proc->cpu_bursts, cpu_bursts, sizeof(double) * n_bursts);
    memcpy(proc->io_bursts, io_bursts, sizeof(double) * n_bursts);

    proc->burst_index = 0;
    proc->last_burst_est = 10.0; // Initial guess
    proc->has_started = false;
    proc->dirty = 1;

    return proc;
}

void process_destroy(PCB* proc) {
    free(proc->cpu_bursts);
    free(proc->io_bursts);
    free(proc);
}

// Workload generation
void generate_workload(struct EventQueue* eq, const char* type, int count, double duration) {
    if (strcmp(type, "fluctuating") == 0) {
        // Dynamic workload: changes phases to trigger AMMWCS adaptation
        // Phase 1 (0-33%): CPU heavy (Queue Pressure -> Should favor Short)
        // Phase 2 (33-66%): IO heavy (Interactive -> Should favor I/O)
        // Phase 3 (66-100%): Mixed
        for (int i = 0; i < count; i++) {
            double arrival_pct = (double)rand() / RAND_MAX;
            double arrival = arrival_pct * duration * 0.9;
            
            // Determine phase based on arrival time
            int phase = 0; // Mixed
            if (arrival_pct < 0.33) phase = 1; // CPU
            else if (arrival_pct < 0.66) phase = 2; // IO
            
            int n_bursts = 5 + rand() % 10;
            double* cpu = malloc(sizeof(double) * n_bursts);
            double* io = malloc(sizeof(double) * n_bursts);
            
            int priority = rand() % 11;

            if (phase == 1) { // CPU Heavy
                for (int j = 0; j < n_bursts; j++) {
                    cpu[j] = 20.0 + (double)rand() / RAND_MAX * 80.0;
                    io[j] = 1.0 + (double)rand() / RAND_MAX * 2.0;
                }
            } else if (phase == 2) { // IO Heavy
                for (int j = 0; j < n_bursts; j++) {
                    cpu[j] = 2.0 + (double)rand() / RAND_MAX * 5.0;
                    io[j] = 20.0 + (double)rand() / RAND_MAX * 50.0;
                }
            } else { // Mixed
                for (int j = 0; j < n_bursts; j++) {
                    cpu[j] = 10.0 + (double)rand() / RAND_MAX * 40.0;
                    io[j] = 10.0 + (double)rand() / RAND_MAX * 40.0;
                }
            }
             
            PCB* p = process_create(i + 1, arrival, priority, cpu, io, n_bursts);
            Event ev = {arrival, PROCESS_ARRIVAL, p};
            eq_push(eq, ev);
            
            free(cpu);
            free(io);
        }
    } else {
        // Standard Workloads (cpu, io, mixed)
        for (int i = 0; i < count; i++) {
            double arrival = (double)rand() / RAND_MAX * duration * 0.8;
            int priority = rand() % 11;
            int n_bursts = 5 + rand() % 10;
            
            double* cpu = malloc(sizeof(double) * n_bursts);
            double* io = malloc(sizeof(double) * n_bursts);
            
            if (strcmp(type, "cpu") == 0) {
                for (int j = 0; j < n_bursts; j++) {
                    cpu[j] = 50.0 + (double)rand() / RAND_MAX * 100.0;
                    io[j] = 1.0 + (double)rand() / RAND_MAX * 5.0;
                }
            } else if (strcmp(type, "io") == 0) {
                for (int j = 0; j < n_bursts; j++) {
                    cpu[j] = 1.0 + (double)rand() / RAND_MAX * 10.0;
                    io[j] = 50.0 + (double)rand() / RAND_MAX * 150.0;
                }
            } else { // mixed
                for (int j = 0; j < n_bursts; j++) {
                    cpu[j] = (double)rand() / RAND_MAX * 100.0;
                    io[j] = (double)rand() / RAND_MAX * 100.0;
                }
            }
            
            PCB* p = process_create(i + 1, arrival, priority, cpu, io, n_bursts);
            Event ev = {arrival, PROCESS_ARRIVAL, p};
            eq_push(eq, ev);
            
            free(cpu);
            free(io);
        }
    }
}
