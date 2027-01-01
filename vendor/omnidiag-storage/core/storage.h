// Required Notice: Copyright (c) 2027 arpotech1
// Licensed under the PolyForm Noncommercial License 1.0.0.
#ifndef OMNIDIAG_STORAGE_H
#define OMNIDIAG_STORAGE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    STORAGE_PROTO_UNKNOWN = 0,
    STORAGE_PROTO_NVME,
    STORAGE_PROTO_ATA_SAT
} storage_proto_t;

typedef enum {
    STORAGE_TEST_SHORT = 1,
    STORAGE_TEST_EXTENDED = 2
} storage_test_mode_t;

typedef struct {
    char device_path[64];
    char model[64];
    char serial[64];
    storage_proto_t protocol;
    bool healthy;
    int32_t temp_celsius;
    uint64_t power_on_hours;
    uint64_t media_or_realloc_errors;
    uint8_t wear_pct;
    uint64_t timestamp_unix;
} storage_snapshot_t;

typedef struct {
    int32_t temp_delta_c;
    int64_t poh_delta;
    int64_t error_delta;
    int16_t wear_delta_pct;
    bool degraded;
} storage_delta_t;

int storage_probe_device(const char *dev_path, storage_snapshot_t *out);
int storage_compute_delta(const storage_snapshot_t *baseline,
                          const storage_snapshot_t *current,
                          storage_delta_t *out);
int storage_start_selftest(const char *dev_path,
                           storage_proto_t proto,
                           storage_test_mode_t mode,
                           bool approve_test);
int storage_format_json(const storage_snapshot_t *snap,
                        const storage_delta_t *delta,
                        char *buf,
                        size_t buf_len);

#ifdef __cplusplus
}
#endif

#endif
