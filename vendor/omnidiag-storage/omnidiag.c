// omnidiag — command-line front end for the OmniDiag Storage library.
//
// Written for the AARPOTECH hard-drive applications (Linux Disc Doctor
// and Aarpotech1 Migration Life Bolt) so their Python organs can read a
// drive's health through the library. The library itself (core/) is its
// maker's code, spliced in whole and untouched under CODE SPLICING(TM);
// this front end is the integration piece.
//
// Usage:
//   omnidiag probe <device>                      JSON health snapshot
//   omnidiag selftest <device> <short|extended>  start a drive self-test
#include <stdio.h>
#include <string.h>

#include "core/storage.h"

int main(int argc, char **argv) {
    if (argc == 3 && strcmp(argv[1], "probe") == 0) {
        storage_snapshot_t snap;
        char buf[1024];
        int rc = storage_probe_device(argv[2], &snap);
        if (rc != 0) {
            fprintf(stderr, "omnidiag: probe of %s failed (rc=%d)\n", argv[2], rc);
            return 1;
        }
        if (storage_format_json(&snap, NULL, buf, sizeof buf) < 0) {
            fprintf(stderr, "omnidiag: could not format the snapshot\n");
            return 1;
        }
        puts(buf);
        return 0;
    }
    if (argc == 4 && strcmp(argv[1], "selftest") == 0) {
        storage_snapshot_t snap;
        int rc = storage_probe_device(argv[2], &snap);
        if (rc != 0) {
            fprintf(stderr, "omnidiag: probe of %s failed (rc=%d)\n", argv[2], rc);
            return 1;
        }
        storage_test_mode_t mode = (strcmp(argv[3], "extended") == 0)
                                       ? STORAGE_TEST_EXTENDED
                                       : STORAGE_TEST_SHORT;
        rc = storage_start_selftest(argv[2], snap.protocol, mode, true);
        if (rc != 0) {
            fprintf(stderr, "omnidiag: self-test on %s failed (rc=%d)\n", argv[2], rc);
            return 1;
        }
        printf("self-test started on %s (%s)\n", argv[2], argv[3]);
        return 0;
    }
    fprintf(stderr,
            "Usage: omnidiag probe <device> | omnidiag selftest <device> "
            "<short|extended>\n");
    return 2;
}
