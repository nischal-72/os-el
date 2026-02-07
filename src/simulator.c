#define _POSIX_C_SOURCE 199309L
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "simulator.h"
#include "config.h"
#include "logger.h"
#include "linux_telemetry.h"
#include <time.h>
#include <string.h>

// Track runqueue length externally since schedulers manage their own queues
static int g_runq_len = 0;

Simulator* sim_create(Scheduler* sched, double duration, const char* outdir) {
    Simulator* sim = malloc(sizeof(Simulator));
    memset(sim, 0, sizeof(Simulator));
    
    sim->clock = 0.0;
    sim->eq = eq_create(10000);
    sim->sched = sched;
    sim->max_duration = duration;
    sim->metric_interval = METRIC_LOG_INTERVAL_MS;
    strncpy(sim->outdir, outdir, 255);
    
    return sim;
}

void sim_destroy(Simulator* sim) {
    eq_destroy(sim->eq);
    free(sim);
}

static void handle_arrival(Simulator* sim, PCB* proc) {
    proc->state = READY;
    proc->last_state_change = sim->clock;
    sim->sched->enqueue(sim->sched, proc);
    g_runq_len++;
    
    Weights w = {0};
    log_event(sim->clock, proc->pid, "ARRIVAL", 0, 0, w);
}

void sim_run(Simulator* sim) {
    logger_init(sim->outdir);
    g_runq_len = 0;
    
    if (sim->use_telemetry) {
        telemetry_init();
        if (sim->telemetry_auto_count > 0) {
            telemetry_auto_track(sim->telemetry_auto_count);
        } else if (sim->telemetry_pids_count > 0) {
            telemetry_set_tracked_pids(sim->telemetry_pids, sim->telemetry_pids_count);
        }
        
        #ifndef _WIN32
        clock_gettime(CLOCK_MONOTONIC, &sim->last_telemetry_time);
        #endif
    }
    
    // Schedule first metric log and adaptation
    Event e_metric = {sim->clock + sim->metric_interval, SCHEDULE_TICK, NULL};
    eq_push(sim->eq, e_metric);
    
    Event e_adapt = {sim->clock + ADAPT_WINDOW_MS, ADAPT_WINDOW, NULL};
    eq_push(sim->eq, e_adapt);

    // Accumulators for windowed metrics
    double window_wait_sum = 0;
    double window_response_sum = 0;
    int window_dispatches = 0;
    int window_completions = 0;
    double max_wait_in_window = 0;

    while (!eq_empty(sim->eq) && sim->clock < sim->max_duration) {
        // Wall-clock Telemetry Check
        if (sim->use_telemetry) {
            #ifndef _WIN32
            struct timespec now;
            clock_gettime(CLOCK_MONOTONIC, &now);
            
            double elapsed = (now.tv_sec - sim->last_telemetry_time.tv_sec) + 
                             (now.tv_nsec - sim->last_telemetry_time.tv_nsec) / 1e9;
                             
            if (elapsed >= (METRIC_LOG_INTERVAL_MS / 1000.0)) {
                telemetry_update(elapsed);
                
                double wall_ts = now.tv_sec + now.tv_nsec / 1e9;
                
                log_telemetry(sim->clock, wall_ts, &g_sys_telemetry);
                
                sim->last_telemetry_time = now;
            }
            #endif
        }

        Event ev = eq_pop(sim->eq);
        double delta = ev.time - sim->clock;
        if (sim->current_proc) {
            sim->metrics.cpu_busy_time += delta;
        }
        sim->clock = ev.time;
        
        switch (ev.type) {
            case PROCESS_ARRIVAL:
                handle_arrival(sim, ev.process);
                break;
                
            case CPU_BURST_COMPLETE:
                if (sim->current_proc) {
                    // Update EMA of burst length
                    double burst_len = sim->current_proc->cpu_bursts[sim->current_proc->burst_index];
                    metrics_update_ema(&sim->current_proc->last_burst_est, burst_len, EMA_ALPHA);
                    
                    sim->current_proc->burst_index++;
                    if (sim->current_proc->burst_index >= sim->current_proc->n_bursts) {
                        // Process completed
                        sim->current_proc->state = DONE;
                        sim->current_proc->completion_time = sim->clock;
                        sim->current_proc->turnaround_time = sim->clock - sim->current_proc->arrival_time;
                        
                        // Update global metrics
                        sim->metrics.completed_processes++;
                        sim->metrics.total_turnaround += sim->current_proc->turnaround_time;
                        window_completions++;
                        
                        log_event(sim->clock, sim->current_proc->pid, "EXIT", 0, 0, (Weights){0});
                        sim->current_proc = NULL;
                    } else {
                        // Block for IO
                        sim->current_proc->state = BLOCKED;
                        double io_time = sim->current_proc->io_bursts[sim->current_proc->burst_index-1];
                        
                        // Update IO wait EMA
                        metrics_update_ema(&sim->current_proc->io_wait_recent, io_time, EMA_ALPHA);
                        
                        log_event(sim->clock, sim->current_proc->pid, "BLOCK_IO", 0, 0, (Weights){0});
                        
                        Event io_done = {sim->clock + io_time, IO_COMPLETE, sim->current_proc};
                        eq_push(sim->eq, io_done);
                        sim->current_proc = NULL;
                    }
                }
                break;
                
            case IO_COMPLETE:
                ev.process->state = READY;
                ev.process->last_state_change = sim->clock;
                sim->sched->enqueue(sim->sched, ev.process);
                g_runq_len++;
                log_event(sim->clock, ev.process->pid, "UNBLOCK", 0, 0, (Weights){0});
                break;
                
            case IO_BLOCK:
                break;

            case SCHEDULE_TICK:
                {
                    double interval = sim->metric_interval;
                    double cpu_util = sim->metrics.cpu_busy_time / interval;
                    if (cpu_util > 1.0) cpu_util = 1.0;
                    
                    double avg_wait = (window_dispatches > 0) ? window_wait_sum / window_dispatches : 0;
                    double avg_response = (window_dispatches > 0) ? window_response_sum / window_dispatches : 0;
                    double avg_turnaround = (sim->metrics.completed_processes > 0) 
                        ? sim->metrics.total_turnaround / sim->metrics.completed_processes : 0;
                    double throughput = (sim->clock > 0) 
                        ? (double)sim->metrics.completed_processes / (sim->clock / 1000.0) : 0;
                    
                    // Update EMAs
                    metrics_update_ema(&sim->metrics.avg_wait_window, avg_wait, EMA_ALPHA);
                    metrics_update_ema(&sim->metrics.avg_response_window, avg_response, EMA_ALPHA);
                    
                    log_metrics(sim->clock, sim->metrics.avg_wait_window, 
                               avg_turnaround,
                               sim->metrics.avg_response_window, 
                               throughput,
                               cpu_util, 
                               0, 0, // fairness, jain (stubs)
                               max_wait_in_window, 
                               g_runq_len);
                    
                    // Reset window accumulators
                    sim->metrics.cpu_busy_time = 0;
                    window_wait_sum = 0;
                    window_response_sum = 0;
                    window_dispatches = 0;
                    window_completions = 0;
                    max_wait_in_window = 0;
                    
                    Event next_tick = {sim->clock + sim->metric_interval, SCHEDULE_TICK, NULL};
                    eq_push(sim->eq, next_tick);
                }
                break;
                
            case ADAPT_WINDOW:
                if (sim->sched->adapt) {
                    sim->sched->adapt(sim->sched, sim->clock);
                }
                Event next_adapt = {sim->clock + ADAPT_WINDOW_MS, ADAPT_WINDOW, NULL};
                eq_push(sim->eq, next_adapt);
                break;

            case TELEMETRY_UPDATE:
                break; // Handled in main loop polling, but safety stub here
        }
        
        // If CPU is idle, pick next process
        if (sim->current_proc == NULL) {
            PCB* next = sim->sched->select_next(sim->sched, sim->clock);
            if (next) {
                g_runq_len--;
                sim->current_proc = next;
                next->state = RUNNING;
                
                // Calculate wait time for this dispatch
                double wait = sim->clock - next->last_state_change;
                next->wait_time += wait;
                window_wait_sum += wait;
                if (wait > max_wait_in_window) max_wait_in_window = wait;
                
                // Track response time (first dispatch only)
                if (!next->has_started) {
                    next->has_started = true;
                    next->response_time = sim->clock - next->arrival_time;
                    window_response_sum += next->response_time;
                }
                window_dispatches++;
                
                // Update CPU usage EMA
                double burst = next->cpu_bursts[next->burst_index];
                metrics_update_ema(&next->cpu_recent, burst, EMA_ALPHA);
                
                // Get weights for logging (only meaningful for AMMWCS)
                Weights w = {0};
                if (strcmp(sim->sched->name, "AMMWCS") == 0) {
                    w = ammwcs_get_weights(sim->sched);
                }
                
                log_event(sim->clock, next->pid, "DISPATCH", 0, next->score, w);
                
                Event comp = {sim->clock + burst, CPU_BURST_COMPLETE, next};
                eq_push(sim->eq, comp);
            }
        }
    }
    
    printf("Simulation complete: %d processes finished, avg turnaround=%.2fms\n",
           sim->metrics.completed_processes,
           sim->metrics.completed_processes > 0 
               ? sim->metrics.total_turnaround / sim->metrics.completed_processes : 0);
    
    logger_close();
}
