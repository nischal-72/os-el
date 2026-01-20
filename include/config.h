#ifndef CONFIG_H
#define CONFIG_H

// EMA Scaling
#define EMA_ALPHA 0.25
#define WEIGHT_ALPHA 0.25

// AMMWCS Adaptive parameters
#define ADAPT_WINDOW_MS 100.0
#define WEIGHT_STEP 0.05
#define HYSTERESIS 0.03
#define W_FAIR_MIN 0.15
#define W_AGE_MIN 0.1
#define HARD_WAIT_LIMIT 200.0
#define EPSILON 1e-6

// Defaults
#define DEFAULT_QUANTUM 10.0
#define METRIC_LOG_INTERVAL_MS 10.0
#define MAX_PRIORITY 10.0

// Constraints
#define MAX_PROCESSES 1000
#define MAX_BURSTS 100

// Telemetry Blending (0.0 = Pure Sim, 1.0 = Pure Real)
#define TELEMETRY_BLEND_LOAD 0.4
#define TELEMETRY_BLEND_IO   0.5

#endif // CONFIG_H
