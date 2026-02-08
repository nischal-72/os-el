#ifndef LOGGER_H
#define LOGGER_H

// Weights structure for AMMWCS scheduler
typedef struct Weights {
    double w_fair;
    double w_short;
    double w_prio;
    double w_inter;
    double w_age;
} Weights;

#endif // LOGGER_H
