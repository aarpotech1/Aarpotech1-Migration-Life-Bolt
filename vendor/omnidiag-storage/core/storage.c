// Required Notice: Copyright (c) 2027 arpotech1
// Licensed under the PolyForm Noncommercial License 1.0.0.
#define _GNU_SOURCE
#include "storage.h"

#include <errno.h>
#include <fcntl.h>
#include <linux/nvme_ioctl.h>
#include <scsi/sg.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

static uint16_t read_le16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint64_t read_le64(const uint8_t *p) {
    uint64_t v = 0;
    for (int i = 0; i < 8; i++) {
        v |= ((uint64_t)p[i]) << (8 * i);
    }
    return v;
}

static void trim_copy(char *dst, size_t dst_len, const char *src, size_t src_len) {
    size_t n = src_len < (dst_len - 1) ? src_len : (dst_len - 1);
    memcpy(dst, src, n);
    dst[n] = '\0';
    while (n > 0 && (dst[n - 1] == ' ' || dst[n - 1] == '\n' || dst[n - 1] == '\r')) {
        dst[--n] = '\0';
    }
}

static void read_sysfs_attr(const char *dev_name, const char *attr, char *out, size_t len) {
    char path[160];
    snprintf(path, sizeof(path), "/sys/block/%s/device/%s", dev_name, attr);
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) {
        out[0] = '\0';
        return;
    }
    char raw[128];
    ssize_t r = read(fd, raw, sizeof(raw) - 1);
    close(fd);
    if (r > 0) {
        trim_copy(out, len, raw, (size_t)r);
    } else {
        out[0] = '\0';
    }
}

static int query_nvme_smart(int fd, storage_snapshot_t *out) {
    uint8_t log[512];
    memset(log, 0, sizeof(log));

    struct nvme_admin_cmd cmd;
    memset(&cmd, 0, sizeof(cmd));
    cmd.opcode = 0x02; /* NVMe Admin Get Log Page */
    cmd.nsid = 0xFFFFFFFFu;
    cmd.addr = (uint64_t)(uintptr_t)log;
    cmd.data_len = sizeof(log);
    /* LID = 0x02 (SMART/Health), NUMDL = (512 / 4) - 1 = 127 */
    cmd.cdw10 = 0x02u | (127u << 16);

    if (ioctl(fd, NVME_IOCTL_ADMIN_CMD, &cmd) < 0) {
        return -errno;
    }

    uint8_t critical_warning = log[0];
    uint16_t temp_kelvin = read_le16(&log[1]);
    out->protocol = STORAGE_PROTO_NVME;
    out->healthy = (critical_warning == 0);
    out->temp_celsius = (temp_kelvin >= 273) ? (int32_t)(temp_kelvin - 273) : 0;
    out->wear_pct = log[5];
    out->power_on_hours = read_le64(&log[128]);
    out->media_or_realloc_errors = read_le64(&log[160]);
    return 0;
}

static int query_ata_smart_sg(int fd, storage_snapshot_t *out) {
    uint8_t cdb[16] = {
        0x85,       /* ATA PASS-THROUGH (16) */
        0x08,       /* Protocol: PIO Data-In */
        0x0E,       /* T_DIR=1 (from dev), BYT_BLOK=1, T_LENGTH=2 (sector count) */
        0x00, 0xD0, /* Features: SMART READ DATA */
        0x00, 0x01, /* Sector count: 1 (512 bytes) */
        0x00, 0x00,
        0x00, 0x4F, /* LBA Mid: SMART signature */
        0x00, 0xC2, /* LBA High: SMART signature */
        0x00,
        0xB0,       /* Command: SMART */
        0x00
    };
    uint8_t data[512];
    uint8_t sense[32];
    memset(data, 0, sizeof(data));
    memset(sense, 0, sizeof(sense));

    sg_io_hdr_t io;
    memset(&io, 0, sizeof(io));
    io.interface_id = 'S';
    io.dxfer_direction = SG_DXFER_FROM_DEV;
    io.cmd_len = sizeof(cdb);
    io.cmdp = cdb;
    io.mx_sb_len = sizeof(sense);
    io.sbp = sense;
    io.dxfer_len = sizeof(data);
    io.dxferp = data;
    io.timeout = 5000;

    if (ioctl(fd, SG_IO, &io) < 0) {
        return -errno;
    }

    out->protocol = STORAGE_PROTO_ATA_SAT;
    out->healthy = true;
    /* Parse 30 standard 12-byte vendor SMART attribute entries starting at byte 2 */
    for (int i = 0; i < 30; i++) {
        const uint8_t *entry = &data[2 + i * 12];
        uint8_t id = entry[0];
        uint64_t raw48 = (uint64_t)entry[5] |
                         ((uint64_t)entry[6] << 8) |
                         ((uint64_t)entry[7] << 16) |
                         ((uint64_t)entry[8] << 24) |
                         ((uint64_t)entry[9] << 32) |
                         ((uint64_t)entry[10] << 40);
        if (id == 5 || id == 197 || id == 198) {
            out->media_or_realloc_errors += raw48;
            if (raw48 > 0) {
                out->healthy = false;
            }
        } else if (id == 9) {
            out->power_on_hours = raw48;
        } else if (id == 194 || id == 190) {
            out->temp_celsius = (int32_t)(raw48 & 0xFFu);
        }
    }
    return 0;
}

int storage_probe_device(const char *dev_path, storage_snapshot_t *out) {
    if (!dev_path || !out) {
        return -EINVAL;
    }
    memset(out, 0, sizeof(*out));
    trim_copy(out->device_path, sizeof(out->device_path), dev_path, strlen(dev_path));
    out->timestamp_unix = (uint64_t)time(NULL);

    const char *base = strrchr(dev_path, '/');
    base = base ? (base + 1) : dev_path;
    read_sysfs_attr(base, "model", out->model, sizeof(out->model));
    read_sysfs_attr(base, "serial", out->serial, sizeof(out->serial));

    int fd = open(dev_path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) {
        return -errno;
    }

    int rc = (strncmp(base, "nvme", 4) == 0)
                 ? query_nvme_smart(fd, out)
                 : query_ata_smart_sg(fd, out);
    close(fd);
    return rc;
}

int storage_compute_delta(const storage_snapshot_t *baseline,
                          const storage_snapshot_t *current,
                          storage_delta_t *out) {
    if (!baseline || !current || !out) {
        return -EINVAL;
    }
    out->temp_delta_c = current->temp_celsius - baseline->temp_celsius;
    out->poh_delta = (int64_t)current->power_on_hours - (int64_t)baseline->power_on_hours;
    out->error_delta =
        (int64_t)current->media_or_realloc_errors - (int64_t)baseline->media_or_realloc_errors;
    out->wear_delta_pct = (int16_t)current->wear_pct - (int16_t)baseline->wear_pct;
    out->degraded = (out->error_delta > 0) || (out->wear_delta_pct >= 5) || (!current->healthy);
    return 0;
}

int storage_start_selftest(const char *dev_path,
                           storage_proto_t proto,
                           storage_test_mode_t mode,
                           bool approve_test) {
    if (!dev_path || !approve_test) {
        return -EPERM;
    }
    int fd = open(dev_path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) {
        return -errno;
    }

    int rc = -ENOTSUP;
    if (proto == STORAGE_PROTO_NVME) {
        struct nvme_admin_cmd cmd;
        memset(&cmd, 0, sizeof(cmd));
        cmd.opcode = 0x14; /* NVMe Device Self-test */
        cmd.nsid = 0xFFFFFFFFu;
        cmd.cdw10 = (mode == STORAGE_TEST_EXTENDED) ? 2u : 1u;
        rc = (ioctl(fd, NVME_IOCTL_ADMIN_CMD, &cmd) < 0) ? -errno : 0;
    } else if (proto == STORAGE_PROTO_ATA_SAT) {
        uint8_t sub = (mode == STORAGE_TEST_EXTENDED) ? 0x02 : 0x01;
        uint8_t cdb[16] = {
            0x85, 0x06, 0x20, 0x00, 0xD4, 0x00, 0x00, 0x00,
            sub,  0x00, 0x4F, 0x00, 0xC2, 0x00, 0xB0, 0x00
        };
        uint8_t sense[32] = {0};
        sg_io_hdr_t io;
        memset(&io, 0, sizeof(io));
        io.interface_id = 'S';
        io.dxfer_direction = SG_DXFER_NONE;
        io.cmd_len = sizeof(cdb);
        io.cmdp = cdb;
        io.mx_sb_len = sizeof(sense);
        io.sbp = sense;
        io.timeout = 5000;
        rc = (ioctl(fd, SG_IO, &io) < 0) ? -errno : 0;
    }

    close(fd);
    return rc;
}

int storage_format_json(const storage_snapshot_t *snap,
                        const storage_delta_t *delta,
                        char *buf,
                        size_t buf_len) {
    if (!snap || !buf || buf_len == 0) {
        return -EINVAL;
    }
    const char *proto_str = (snap->protocol == STORAGE_PROTO_NVME) ? "nvme"
                            : (snap->protocol == STORAGE_PROTO_ATA_SAT) ? "ata_sat"
                                                                      : "unknown";
    int n = snprintf(
        buf, buf_len,
        "{\"device\":\"%s\",\"model\":\"%s\",\"serial\":\"%s\","
        "\"protocol\":\"%s\",\"healthy\":%s,\"temp_c\":%d,"
        "\"power_on_hours\":%llu,\"errors\":%llu,\"wear_pct\":%u,"
        "\"degraded\":%s,\"error_delta\":%lld}",
        snap->device_path, snap->model, snap->serial, proto_str,
        snap->healthy ? "true" : "false", snap->temp_celsius,
        (unsigned long long)snap->power_on_hours,
        (unsigned long long)snap->media_or_realloc_errors,
        snap->wear_pct,
        (delta && delta->degraded) ? "true" : "false",
        (long long)(delta ? delta->error_delta : 0));
    return (n < 0 || (size_t)n >= buf_len) ? -ENOSPC : n;
}
