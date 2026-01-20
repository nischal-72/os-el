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
    int use_telemetry = 0;
    int telemetry_auto = 0;
    char telemetry_pids_str[256] = "";
    int telemetry_verify = 0;

    // Simple arg parsing
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--seed") == 0) seed = atoi(argv[++i]);
        else if (strcmp(argv[i], "--mode") == 0) strncpy(mode, argv[++i], 31);
        else if (strcmp(argv[i], "--workload") == 0) strncpy(workload, argv[++i], 31);
        else if (strcmp(argv[i], "--duration") == 0) duration = atof(argv[++i]);
        else if (strcmp(argv[i], "--quantum") == 0) quantum = atof(argv[++i]);
        else if (strcmp(argv[i], "--outdir") == 0) strncpy(outdir, argv[++i], 255);
        else if (strcmp(argv[i], "--telemetry") == 0) {
            char* val = argv[++i];
            if (strcmp(val, "linux") == 0) use_telemetry = 1;
        }
        else if (strcmp(argv[i], "--telemetry-auto") == 0) telemetry_auto = atoi(argv[++i]);
        else if (strcmp(argv[i], "--telemetry-pids") == 0) strncpy(telemetry_pids_str, argv[++i], 255);
        else if (strcmp(argv[i], "--telemetry-verify") == 0) telemetry_verify = 1;
    }

    srand(seed);
    if (telemetry_verify) {
        printf("Running Telemetry Verification (Raw Deltas)...\n");
    }
    printf("Starting Simulator: mode=%s, workload=%s, duration=%.1f\n", mode, workload, duration);

    Scheduler* sched = NULL;
    if (strcmp(mode, "FCFS") == 0) sched = scheduler_create_fcfs();
    else if (strcmp(mode, "RR") == 0) sched = scheduler_create_rr(quantum);
    else if (strcmp(mode, "SJF") == 0) sched = scheduler_create_sjf();
    else if (strcmp(mode, "PRIO") == 0) sched = scheduler_create_priority();
    else if (strcmp(mode, "AMMWCS") == 0) {
        Weights w = {0.2, 0.2, 0.2, 0.2, 0.2};
        sched = scheduler_create_ammwcs(w, use_telemetry);
    } else {
        printf("Unknown mode: %s\n", mode);
        return 1;
    }

    Simulator* sim = sim_create(sched, duration, outdir);
    
    // Telemetry Config
    sim->use_telemetry = use_telemetry;
    sim->telemetry_auto_count = telemetry_auto;
    if (strlen(telemetry_pids_str) > 0) {
        // Parse comma separated pids
        char* token = strtok(telemetry_pids_str, ",");
        while (token && sim->telemetry_pids_count < 32) {
            sim->telemetry_pids[sim->telemetry_pids_count++] = atoi(token);
            token = strtok(NULL, ",");
        }
    }
    generate_workload(sim->eq, workload, 50, duration);
    
    sim_run(sim);
    
    printf("Simulation complete. Logs saved to %s\n", outdir);
    
    // Clean up would go here (omitted for brevity in first draft)
    return 0;
}
