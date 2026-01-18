#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "simulator.h"
#include "logger.h"

// Forward declaration if not in header
void generate_workload(struct EventQueue* eq, const char* type, int count, double duration);

int main(int argc, char** argv) {
    int seed = time(NULL);
    char mode[32] = "RR";
    char workload[32] = "mixed";
    double duration = 1000.0;
    double quantum = 10.0;
    char outdir[256] = "logs/run_default";

    // Simple arg parsing
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--seed") == 0) seed = atoi(argv[++i]);
        else if (strcmp(argv[i], "--mode") == 0) strncpy(mode, argv[++i], 31);
        else if (strcmp(argv[i], "--workload") == 0) strncpy(workload, argv[++i], 31);
        else if (strcmp(argv[i], "--duration") == 0) duration = atof(argv[++i]);
        else if (strcmp(argv[i], "--quantum") == 0) quantum = atof(argv[++i]);
        else if (strcmp(argv[i], "--outdir") == 0) strncpy(outdir, argv[++i], 255);
    }

    srand(seed);
    printf("Starting Simulator: mode=%s, workload=%s, duration=%.1f\n", mode, workload, duration);

    Scheduler* sched = NULL;
    if (strcmp(mode, "FCFS") == 0) sched = scheduler_create_fcfs();
    else if (strcmp(mode, "RR") == 0) sched = scheduler_create_rr(quantum);
    else if (strcmp(mode, "SJF") == 0) sched = scheduler_create_sjf();
    else if (strcmp(mode, "PRIO") == 0) sched = scheduler_create_priority();
    else if (strcmp(mode, "AMMWCS") == 0) {
        Weights w = {0.2, 0.2, 0.2, 0.2, 0.2};
        sched = scheduler_create_ammwcs(w);
    } else {
        printf("Unknown mode: %s\n", mode);
        return 1;
    }

    Simulator* sim = sim_create(sched, duration, outdir);
    generate_workload(sim->eq, workload, 50, duration);
    
    sim_run(sim);
    
    printf("Simulation complete. Logs saved to %s\n", outdir);
    
    // Clean up would go here (omitted for brevity in first draft)
    return 0;
}
