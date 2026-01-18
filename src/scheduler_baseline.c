#include <stdlib.h>
#include <string.h>
#include "scheduler.h"
#include "config.h"

// Generic Queue for baseline schedulers
typedef struct QueueNode {
    PCB* proc;
    struct QueueNode* next;
} QueueNode;

typedef struct {
    QueueNode* head;
    QueueNode* tail;
    int size;
    double quantum; // For RR
} BaselineData;

static void list_enqueue(BaselineData* data, PCB* proc) {
    QueueNode* node = malloc(sizeof(QueueNode));
    node->proc = proc;
    node->next = NULL;
    if (data->tail) {
        data->tail->next = node;
        data->tail = node;
    } else {
        data->head = data->tail = node;
    }
    data->size++;
}

static PCB* list_dequeue(BaselineData* data) {
    if (!data->head) return NULL;
    QueueNode* node = data->head;
    PCB* proc = node->proc;
    data->head = node->next;
    if (!data->head) data->tail = NULL;
    free(node);
    data->size--;
    return proc;
}

// FCFS
static void fcfs_enqueue(Scheduler* self, PCB* proc) {
    list_enqueue((BaselineData*)self->data, proc);
}

static PCB* fcfs_select(Scheduler* self, double current_time) {
    (void)current_time;
    return list_dequeue((BaselineData*)self->data);
}

Scheduler* scheduler_create_fcfs() {
    Scheduler* s = malloc(sizeof(Scheduler));
    s->name = "FCFS";
    s->enqueue = fcfs_enqueue;
    s->select_next = fcfs_select;
    s->tick = NULL;
    s->adapt = NULL;
    BaselineData* d = malloc(sizeof(BaselineData));
    memset(d, 0, sizeof(BaselineData));
    s->data = d;
    return s;
}

// RR
static void rr_enqueue(Scheduler* self, PCB* proc) {
    list_enqueue((BaselineData*)self->data, proc);
}

static PCB* rr_select(Scheduler* self, double current_time) {
    (void)current_time;
    return list_dequeue((BaselineData*)self->data);
}

Scheduler* scheduler_create_rr(double quantum) {
    Scheduler* s = malloc(sizeof(Scheduler));
    s->name = "RR";
    s->enqueue = rr_enqueue;
    s->select_next = rr_select;
    s->tick = NULL; // Preemption handled by simulator using bursts
    s->adapt = NULL;
    BaselineData* d = malloc(sizeof(BaselineData));
    memset(d, 0, sizeof(BaselineData));
    d->quantum = quantum;
    s->data = d;
    return s;
}

// SJF (Non-preemptive)
static void sjf_enqueue(Scheduler* self, PCB* proc) {
    BaselineData* data = (BaselineData*)self->data;
    QueueNode* node = malloc(sizeof(QueueNode));
    node->proc = proc;
    node->next = NULL;
    
    if (!data->head || proc->last_burst_est < data->head->proc->last_burst_est) {
        node->next = data->head;
        data->head = node;
        if (!data->tail) data->tail = node;
    } else {
        QueueNode* curr = data->head;
        while (curr->next && curr->next->proc->last_burst_est <= proc->last_burst_est) {
            curr = curr->next;
        }
        node->next = curr->next;
        curr->next = node;
        if (!node->next) data->tail = node;
    }
    data->size++;
}

Scheduler* scheduler_create_sjf() {
    Scheduler* s = malloc(sizeof(Scheduler));
    s->name = "SJF";
    s->enqueue = sjf_enqueue;
    s->select_next = fcfs_select; // Same as FCFS (dequeue head)
    s->tick = NULL;
    s->adapt = NULL;
    s->data = calloc(1, sizeof(BaselineData));
    return s;
}

// Priority
static void prio_enqueue(Scheduler* self, PCB* proc) {
    BaselineData* data = (BaselineData*)self->data;
    QueueNode* node = malloc(sizeof(QueueNode));
    node->proc = proc;
    node->next = NULL;
    
    if (!data->head || proc->static_priority > data->head->proc->static_priority) {
        node->next = data->head;
        data->head = node;
        if (!data->tail) data->tail = node;
    } else {
        QueueNode* curr = data->head;
        while (curr->next && curr->next->proc->static_priority >= proc->static_priority) {
            curr = curr->next;
        }
        node->next = curr->next;
        curr->next = node;
        if (!node->next) data->tail = node;
    }
    data->size++;
}

Scheduler* scheduler_create_priority() {
    Scheduler* s = malloc(sizeof(Scheduler));
    s->name = "Priority";
    s->enqueue = prio_enqueue;
    s->select_next = fcfs_select;
    s->tick = NULL;
    s->adapt = NULL;
    s->data = calloc(1, sizeof(BaselineData));
    return s;
}

void scheduler_destroy(Scheduler* sched) {
    if (!sched) return;
    BaselineData* d = (BaselineData*)sched->data;
    QueueNode* curr = d->head;
    while (curr) {
        QueueNode* next = curr->next;
        free(curr);
        curr = next;
    }
    free(d);
    free(sched);
}
