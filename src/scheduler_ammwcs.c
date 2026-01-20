#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdio.h>
#include "scheduler.h"
#include "config.h"
#include "util.h"
#include "config.h"
#include "util.h"
#include "metrics.h"
#include "linux_telemetry.h"

typedef struct {
    Weights w;
    PCB** runqueue;
    int size;
    int capacity;
    
    // For adaptation inputs
    double avg_latency;
    double io_frac;
    int queue_pressure;
    
    int use_telemetry;
} AMMWCSData;

static void ammwcs_enqueue(Scheduler* self, PCB* proc) {
    AMMWCSData* data = (AMMWCSData*)self->data;
    if (data->size == data->capacity) {
        data->capacity *= 2;
        data->runqueue = realloc(data->runqueue, sizeof(PCB*) * data->capacity);
    }
    data->runqueue[data->size++] = proc;
    proc->dirty = 1; // Mark dirty for score recompute
}

static double calculate_score(PCB* proc, AMMWCSData* data, double max_wait) {
    double f = normalize(proc->wait_time, max_wait);
    double s = 1.0 / (proc->last_burst_est + EPSILON); // Larger for shorter bursts
    double p = normalize(proc->static_priority, MAX_PRIORITY);
    double i = 1.0 / (proc->io_wait_recent + EPSILON); // Favor interactive? Actually spec says favor interactive
    // Wait, the spec says "I = 1 / (io_wait_recent + eps) normalized (higher means interactive)".
    // Usually interactive means MORE IO wait, so 1/io_wait_recent would be SMALL.
    // Let me re-read: "I = 1 / (io_wait_recent + eps) normalized (higher means interactive)".
    // If io_wait_recent is small, I is large. So it favors CPU bound? 
    // Usually interactive processes have high IO wait. 
    // I'll follow the exact formula in the prompt: I = 1 / (io_wait_recent + eps).
    
    double age_boost = clamp(proc->wait_time / HARD_WAIT_LIMIT, 0.0, 1.0);
    
    return data->w.w_fair * f + 
           data->w.w_short * s + 
           data->w.w_prio * p + 
           data->w.w_inter * i + 
           data->w.w_age * age_boost;
}

static PCB* ammwcs_select(Scheduler* self, double current_time) {
    AMMWCSData* data = (AMMWCSData*)self->data;
    if (data->size == 0) return NULL;

    double max_wait = 0;
    for (int i = 0; i < data->size; i++) {
        // Update wait time since last state change
        data->runqueue[i]->wait_time += (current_time - data->runqueue[i]->last_state_change);
        data->runqueue[i]->last_state_change = current_time;
        if (data->runqueue[i]->wait_time > max_wait) max_wait = data->runqueue[i]->wait_time;
    }

    int best_idx = -1;
    double best_score = -1.0;

    for (int i = 0; i < data->size; i++) {
        PCB* p = data->runqueue[i];
        p->score = calculate_score(p, data, max_wait);
        if (p->score > best_score) {
            best_score = p->score;
            best_idx = i;
        }
    }

    PCB* selected = data->runqueue[best_idx];
    // Remove from runqueue
    data->runqueue[best_idx] = data->runqueue[--data->size];
    
    // Starvation emergency: reset wait if it was too high
    if (selected->wait_time > HARD_WAIT_LIMIT) {
        // selected->wait_time = 0; // Don't reset completely, just let it run
    }
    
    return selected;
}

static void ammwcs_adapt(Scheduler* self, double current_time) {
    (void)current_time;
    AMMWCSData* data = (AMMWCSData*)self->data;
    
    // calculate indicators (using stubs for now, will integrate with metrics)
    double io_frac = data->io_frac;
    double queue_pressure = data->size; // simplied
    double latency = data->avg_latency;
    
    // Telemetry Blending
    if (data->use_telemetry) {
        // Blend Queue Pressure with Load Average (normalized roughly 0-5)
        // load_1min > 1.0 means overload for 1 cpu.
        double real_load = g_sys_telemetry.load_1min * 2.0; // scale up slightly
        queue_pressure = (1.0 - TELEMETRY_BLEND_LOAD) * queue_pressure + 
                         TELEMETRY_BLEND_LOAD * real_load;
                         
        // Blend IO Frac with Context Switch Rate (heuristic)
        // High CS rate -> Interactive/IO
        // Normalize CS rate: say 1000/sec is high?
        double real_io = 0;
        if (g_sys_telemetry.ctxt_switch_rate > 100.0) real_io = 0.5;
        if (g_sys_telemetry.ctxt_switch_rate > 1000.0) real_io = 1.0;
        
        io_frac = (1.0 - TELEMETRY_BLEND_IO) * io_frac +
                  TELEMETRY_BLEND_IO * real_io;
    }

    Weights next_w = data->w;

    if (latency > 50.0) { // LATENCY_TARGET
        next_w.w_fair += WEIGHT_STEP;
        next_w.w_inter += WEIGHT_STEP;
    }
    if (queue_pressure > 5) { // QUEUE_PRESSURE_THRESH
        next_w.w_short += WEIGHT_STEP;
    }
    if (io_frac > 0.5) {
        next_w.w_inter += WEIGHT_STEP;
        next_w.w_fair += WEIGHT_STEP;
    }

    // Decay/Normalize
    double sum = next_w.w_fair + next_w.w_short + next_w.w_prio + next_w.w_inter + next_w.w_age;
    next_w.w_fair /= sum;
    next_w.w_short /= sum;
    next_w.w_prio /= sum;
    next_w.w_inter /= sum;
    next_w.w_age /= sum;

    // Smoothing
    data->w.w_fair = WEIGHT_ALPHA * next_w.w_fair + (1 - WEIGHT_ALPHA) * data->w.w_fair;
    data->w.w_short = WEIGHT_ALPHA * next_w.w_short + (1 - WEIGHT_ALPHA) * data->w.w_short;
    data->w.w_prio = WEIGHT_ALPHA * next_w.w_prio + (1 - WEIGHT_ALPHA) * data->w.w_prio;
    data->w.w_inter = WEIGHT_ALPHA * next_w.w_inter + (1 - WEIGHT_ALPHA) * data->w.w_inter;
    data->w.w_age = WEIGHT_ALPHA * next_w.w_age + (1 - WEIGHT_ALPHA) * data->w.w_age;
    
    // Clamping
    if (data->w.w_fair < W_FAIR_MIN) data->w.w_fair = W_FAIR_MIN;
    if (data->w.w_age < W_AGE_MIN) data->w.w_age = W_AGE_MIN;
    
    // Re-normalize after clamp
    sum = data->w.w_fair + data->w.w_short + data->w.w_prio + data->w.w_inter + data->w.w_age;
    data->w.w_fair /= sum;
    data->w.w_short /= sum;
    data->w.w_prio /= sum;
    data->w.w_inter /= sum;
    data->w.w_age /= sum;
}

Scheduler* scheduler_create_ammwcs(Weights initial_weights, int use_telemetry) {
    Scheduler* s = malloc(sizeof(Scheduler));
    s->name = "AMMWCS";
    s->enqueue = ammwcs_enqueue;
    s->select_next = ammwcs_select;
    s->tick = NULL;
    s->adapt = ammwcs_adapt;
    
    AMMWCSData* d = malloc(sizeof(AMMWCSData));
    d->w = initial_weights;
    d->capacity = 100;
    d->size = 0;
    d->runqueue = malloc(sizeof(PCB*) * d->capacity);
    d->avg_latency = 0;
    d->avg_latency = 0;
    d->io_frac = 0;
    d->use_telemetry = use_telemetry;
    
    s->data = d;
    return s;
}

Weights ammwcs_get_weights(Scheduler* sched) {
    if (sched && sched->data) {
        AMMWCSData* data = (AMMWCSData*)sched->data;
        return data->w;
    }
    return (Weights){0.2, 0.2, 0.2, 0.2, 0.2};
}
