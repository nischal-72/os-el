#ifndef EVENT_H
#define EVENT_H

#include "process.h"

typedef enum {
    PROCESS_ARRIVAL,
    CPU_BURST_COMPLETE,
    IO_BLOCK,
    IO_COMPLETE,
    SCHEDULE_TICK,
    ADAPT_WINDOW,
    TELEMETRY_UPDATE
} event_type_t;

typedef struct Event {
    double time;
    event_type_t type;
    PCB* process;
} Event;

#endif // EVENT_H
