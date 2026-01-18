#ifndef UTIL_H
#define UTIL_H

#include "event.h"

typedef struct EventQueue {
    Event* events;
    int size;
    int capacity;
} EventQueue;

EventQueue* eq_create(int capacity);
void eq_destroy(EventQueue* eq);
void eq_push(EventQueue* eq, Event ev);
Event eq_pop(EventQueue* eq);
bool eq_empty(EventQueue* eq);

// Math helpers
double clamp(double val, double min, double max);
double normalize(double val, double max_val);

#endif // UTIL_H
