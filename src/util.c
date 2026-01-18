#include <stdlib.h>
#include <stdio.h>
#include "util.h"

EventQueue* eq_create(int capacity) {
    EventQueue* eq = malloc(sizeof(EventQueue));
    eq->events = malloc(sizeof(Event) * capacity);
    eq->size = 0;
    eq->capacity = capacity;
    return eq;
}

void eq_destroy(EventQueue* eq) {
    free(eq->events);
    free(eq);
}

void eq_push(EventQueue* eq, Event ev) {
    if (eq->size == eq->capacity) return;
    int i = eq->size++;
    while (i > 0) {
        int p = (i - 1) / 2;
        if (eq->events[p].time <= ev.time) break;
        eq->events[i] = eq->events[p];
        i = p;
    }
    eq->events[i] = ev;
}

Event eq_pop(EventQueue* eq) {
    Event root = eq->events[0];
    Event last = eq->events[--eq->size];
    int i = 0;
    while (i * 2 + 1 < eq->size) {
        int child = i * 2 + 1;
        if (child + 1 < eq->size && eq->events[child+1].time < eq->events[child].time) {
            child++;
        }
        if (last.time <= eq->events[child].time) break;
        eq->events[i] = eq->events[child];
        i = child;
    }
    eq->events[i] = last;
    return root;
}

bool eq_empty(EventQueue* eq) {
    return eq->size == 0;
}

double clamp(double val, double min, double max) {
    if (val < min) return min;
    if (val > max) return max;
    return val;
}

double normalize(double val, double max_val) {
    if (max_val < 1e-9) return 0.0;
    return clamp(val / max_val, 0.0, 1.0);
}
