#include <stdio.h>
#include <stdlib.h>
#include <math.h>

#include "rebound.h"
#include "types.h"
#include "simulation.h"
#include "dynamic_fgets.h"
#include "json_in.h"
#include "creator.h"

static const char *stability_type_name(StabilityEventType type) {
    switch (type) {
        case STABLE:
            return "STABLE";
        case CLOSE_ENCOUNTER_INNER:
            return "CLOSE_ENCOUNTER_INNER";
        case CLOSE_ENCOUNTER_OUTER:
            return "CLOSE_ENCOUNTER_OUTER";
        case HIGH_ECCENTRICITY:
            return "HIGH_ECCENTRICITY";
        case EJECTION:
            return "EJECTION";
        default:
            return "UNKNOWN";
    }
}

static void print_json_number(double value) {
    if (isfinite(value)) {
        printf("%.17g", value);
    } else {
        printf("null");
    }
}

int main(void) {
    char *line = dynamic_fgets(stdin);

    if (line == NULL) {
        fprintf(stderr, "Failed to read job input.\n");
        return 1;
    }

    Job *job = parse_job(line);
    free(line);

    if (job == NULL) {
        fprintf(stderr, "Failed to parse job input.\n");
        return 1;
    }

    struct reb_simulation *sim = create_simulation(job);

    if (sim == NULL) {
        fprintf(stderr, "Failed to create simulation.\n");
        free_job(job);
        return 1;
    }

    const StabilityDetection result = simulation(sim, job);

    printf("{");
    printf("\"job_id\":%llu,", (unsigned long long)job->metadata.job_id);
    printf("\"system_id\":%llu,", (unsigned long long)job->metadata.system_id);
    printf("\"condition\":\"%s\",",
        job->metadata.condition == CONDITION_CONTROL ? "control" : "perturbed");
    printf("\"type\":\"%s\",", stability_type_name(result.type));

    printf("\"time\":");
    print_json_number(result.time);

    printf(",\"body_index\":%d", result.body_index);

    printf(",\"value\":");
    print_json_number(result.value);

    printf(",\"threshold\":");
    print_json_number(result.threshold);

    printf(",\"was_stable\":%s",
        result.type == STABLE ? "true" : "false");

    printf(",\"instability_location\":");

    if (result.type == STABLE || result.body_index < 0) {
        printf("null");
    } else {
        printf("%d", result.body_index);
    }

    printf("}\n");
    fflush(stdout);

    reb_simulation_free(sim);
    free_job(job);

    return 0;
}