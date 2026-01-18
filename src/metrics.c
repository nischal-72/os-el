#include <math.h>
#include "metrics.h"

void metrics_update_ema(double* ema, double sample, double alpha) {
    if (*ema == 0 && sample != 0) {
        *ema = sample; // Initial sample
    } else {
        *ema = alpha * sample + (1.0 - alpha) * (*ema);
    }
}

double metrics_calculate_jain(double sum, double sum_sq, int n) {
    if (n <= 0 || sum_sq < 1e-9) return 1.0;
    return (sum * sum) / (n * sum_sq);
}

void metrics_reset_window(GlobalMetrics* m) {
    m->cpu_busy_time = 0;
    m->sum_wait = 0;
    m->sum_wait_sq = 0;
    m->n_active = 0;
}
