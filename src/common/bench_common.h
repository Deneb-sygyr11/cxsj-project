/* SPDX-License-Identifier: MIT */
/*
 * Shared helpers for kem_bench and tls_bench: monotonic/CPU clocks, RSS,
 * affinity, UTC timestamps, JSON escaping, libmemcount discovery, and the
 * common process-metadata JSON writer (schema 1.0).
 *
 * Harness-specific timing logic stays in each harness; this file contains no
 * algorithm- or group-specific code.
 */
#ifndef PQB_BENCH_COMMON_H
#define PQB_BENCH_COMMON_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#ifdef __cplusplus
extern "C" {
#endif

#define PQB_SCHEMA_VERSION "1.0"

/* Process exit codes shared by both harnesses. */
#define PQB_EXIT_OK 0
#define PQB_EXIT_USAGE 2
#define PQB_EXIT_ENV 3
#define PQB_EXIT_CORRECTNESS 4
#define PQB_EXIT_TARGET_FAILED 5
#define PQB_EXIT_RTT 6

/* ---- clocks and OS facts ------------------------------------------------- */

/* CLOCK_MONOTONIC_RAW (falls back to CLOCK_MONOTONIC only if unavailable). */
uint64_t pqb_monotonic_ns(void);
/* CLOCK_PROCESS_CPUTIME_ID (user+system CPU time of this process). */
uint64_t pqb_cpu_ns(void);
/* VmRSS from /proc/self/status in KiB; 0 if unreadable. */
uint64_t pqb_rss_kib(void);
/* ru_maxrss in KiB (Linux); 0 if unavailable. */
uint64_t pqb_rss_peak_kib(void);
/* Copy CPU affinity list (e.g. "2" or "0-3") into buf; returns 0 on success. */
int pqb_affinity_cpus(char *buf, size_t buflen);
/* Current UTC time as ISO-8601 "YYYY-MM-DDTHH:MM:SSZ". */
void pqb_iso8601_utc(char *buf, size_t buflen);

/* ---- JSON helpers -------------------------------------------------------- */

/* Write a JSON string (quoted + escaped), or `null` when s == NULL. */
void pqb_json_string(FILE *out, const char *s);
/* Like pqb_json_string but returns a malloc'ed buffer; caller frees. */
char *pqb_json_quote(const char *s);

/* ---- libmemcount discovery ---------------------------------------------- */

typedef struct pqb_heap_snapshot_st {
    int available;                /* 1 if the LD_PRELOAD hook was found */
    uint64_t baseline_bytes;
    uint64_t peak_bytes;
    uint64_t peak_delta_bytes;
    uint64_t alloc_bytes_total;
    uint64_t free_bytes_total;
    uint64_t alloc_count;
    uint64_t free_count;
    uint64_t live_bytes_after;
} pqb_heap_snapshot;

/* Returns 1 when libmemcount symbols are available, 0 otherwise. */
int pqb_memcount_available(void);
/* Start/end a heap measurement window. Return 1 on success, 0 if no hook. */
int pqb_memcount_begin(void);
int pqb_memcount_end(pqb_heap_snapshot *out);

/* ---- process metadata (schema 1.0) -------------------------------------- */

typedef struct pqb_process_ctx_st {
    /* Identity, filled from constructor arguments. */
    const char *benchmark;        /* "kem" or "tls" */
    const char *role;             /* "single", "client", "server" */
    const char *run_id;
    const char *profile;
    const char *environment_class;
    const char *tool_version;
    const char *program;          /* basename, e.g. "kem_bench" */
    const char *process_json;     /* output path, may be NULL */

    /* Captured at pqb_process_begin(). */
    int pid;
    int argc;
    char **argv;
    char started_utc[32];
    char affinity[128];
    uint64_t rss_baseline_kib;
    uint64_t cpu_user_ns_start;
    uint64_t cpu_sys_ns_start;
    uint64_t cpu_total_ns_start;
    int rss_valid;

    /* Filled by pqb_process_end(). */
    char finished_utc[32];
    uint64_t rss_peak_kib;
    uint64_t rss_end_kib;
    uint64_t cpu_user_ns_end;
    uint64_t cpu_sys_ns_end;
    uint64_t cpu_total_ns_end;
    int mem_hook_loaded;
} pqb_process_ctx;

/*
 * Capture baseline process state. Call this *after* allocating long-lived
 * resources (liboqs init, provider/SSL_CTX loading) and immediately before the
 * benchmarked operations, so that RSS baseline excludes setup allocations.
 * rss_valid controls whether the process RSS is considered attributable to the
 * benchmark (true only for single-algorithm / single-group processes).
 * Returns 0 on success, -1 on error.
 */
int pqb_process_begin(pqb_process_ctx *ctx, int argc, char **argv,
                      const char *benchmark, const char *role,
                      const char *run_id, const char *profile,
                      const char *environment_class,
                      const char *tool_version,
                      const char *program, const char *process_json,
                      int rss_valid);

/*
 * Write the process JSON file (if ctx->process_json != NULL), merging a
 * benchmark-specific JSON object string `details_json` (must be a JSON object
 * e.g. {"algorithm":"Kyber768"} or NULL). `status` is "ok" or "failed";
 * `exit_code` is the process exit code; `error` may be NULL. Never writes
 * secrets. Returns 0 on success, -1 on I/O error.
 */
int pqb_process_end(pqb_process_ctx *ctx, const char *status, int exit_code,
                    const char *error, const char *details_json);

/* Simple helpers for parsing --option value / --option=value arguments. */
const char *pqb_arg_value(int argc, char **argv, const char *opt, int *found);
int pqb_arg_flag(int argc, char **argv, const char *flag);
int pqb_parse_u64(const char *s, uint64_t *out);
int pqb_parse_double(const char *s, double *out);

#ifdef __cplusplus
}
#endif

#endif /* PQB_BENCH_COMMON_H */
