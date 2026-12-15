/* SPDX-License-Identifier: MIT */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "bench_common.h"

#include <ctype.h>
#include <dlfcn.h>
#include <errno.h>
#include <sched.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

/* ---- libmemcount ABI (mirrors src/memcount/memcount.h) ------------------ */

typedef struct {
    uint64_t baseline_bytes;
    uint64_t peak_bytes;
    uint64_t peak_delta_bytes;
    uint64_t alloc_bytes_total;
    uint64_t free_bytes_total;
    uint64_t alloc_count;
    uint64_t free_count;
    uint64_t live_bytes_after;
} memcount_snapshot_local;

typedef int (*memcount_available_fn)(void);
typedef void (*memcount_begin_fn)(void);
typedef void (*memcount_end_fn)(memcount_snapshot_local *);

static int g_memcount_state = -1; /* -1 unknown, 0 unavailable, 1 available */
static memcount_begin_fn g_memcount_begin;
static memcount_end_fn g_memcount_end;
static memcount_available_fn g_memcount_available;

static void pqb_memcount_resolve(void)
{
    if (g_memcount_state != -1)
        return;
    g_memcount_available = (memcount_available_fn)dlsym(RTLD_DEFAULT, "memcount_available");
    g_memcount_begin = (memcount_begin_fn)dlsym(RTLD_DEFAULT, "memcount_marker_begin");
    g_memcount_end = (memcount_end_fn)dlsym(RTLD_DEFAULT, "memcount_marker_end");
    if (g_memcount_available != NULL && g_memcount_begin != NULL
        && g_memcount_end != NULL && g_memcount_available() != 0) {
        g_memcount_state = 1;
    } else {
        g_memcount_state = 0;
    }
}

int pqb_memcount_available(void)
{
    pqb_memcount_resolve();
    return g_memcount_state == 1;
}

int pqb_memcount_begin(void)
{
    pqb_memcount_resolve();
    if (g_memcount_state != 1)
        return 0;
    g_memcount_begin();
    return 1;
}

int pqb_memcount_end(pqb_heap_snapshot *out)
{
    memcount_snapshot_local snap;
    if (out != NULL)
        memset(out, 0, sizeof(*out));
    pqb_memcount_resolve();
    if (g_memcount_state != 1)
        return 0;
    memset(&snap, 0, sizeof(snap));
    g_memcount_end(&snap);
    if (out != NULL) {
        out->available = 1;
        out->baseline_bytes = snap.baseline_bytes;
        out->peak_bytes = snap.peak_bytes;
        out->peak_delta_bytes = snap.peak_delta_bytes;
        out->alloc_bytes_total = snap.alloc_bytes_total;
        out->free_bytes_total = snap.free_bytes_total;
        out->alloc_count = snap.alloc_count;
        out->free_count = snap.free_count;
        out->live_bytes_after = snap.live_bytes_after;
    }
    return 1;
}

/* ---- clocks and OS facts ------------------------------------------------ */

uint64_t pqb_monotonic_ns(void)
{
    struct timespec ts;
#ifdef CLOCK_MONOTONIC_RAW
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &ts) != 0)
#endif
    {
        if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0)
            return 0;
    }
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

uint64_t pqb_cpu_ns(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts) != 0)
        return 0;
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

uint64_t pqb_rss_kib(void)
{
    FILE *f = fopen("/proc/self/status", "r");
    char line[512];
    uint64_t val = 0;
    if (f == NULL)
        return 0;
    while (fgets(line, sizeof(line), f) != NULL) {
        if (strncmp(line, "VmRSS:", 6) == 0) {
            unsigned long long kb = 0;
            if (sscanf(line + 6, "%llu", &kb) == 1)
                val = (uint64_t)kb;
            break;
        }
    }
    fclose(f);
    return val;
}

uint64_t pqb_rss_peak_kib(void)
{
    /*
     * Prefer VmHWM from /proc/self/status over getrusage(RUSAGE_SELF).ru_maxrss:
     * on some kernels (observed on WSL2 kernel 6.18) ru_maxrss is inherited
     * across fork+exec, so a benchmark spawned by a large Python parent would
     * report the parent's peak RSS.  VmHWM is the per-mm high-water mark and is
     * reset on exec, which is the process peak RSS we intend to measure.
     */
    FILE *f = fopen("/proc/self/status", "r");
    char line[512];
    if (f != NULL) {
        while (fgets(line, sizeof(line), f) != NULL) {
            if (strncmp(line, "VmHWM:", 6) == 0) {
                unsigned long long kb = 0;
                int ok = (sscanf(line + 6, "%llu", &kb) == 1);
                fclose(f);
                if (ok)
                    return (uint64_t)kb;
                goto fallback;
            }
        }
        fclose(f);
    }
fallback:
    {
        struct rusage ru;
        if (getrusage(RUSAGE_SELF, &ru) != 0)
            return 0;
        return (uint64_t)ru.ru_maxrss; /* KiB on Linux */
    }
}

int pqb_affinity_cpus(char *buf, size_t buflen)
{
    cpu_set_t set;
    int i;
    size_t pos = 0;
    int start = -1;
    int last = -1;
    if (buf == NULL || buflen == 0)
        return -1;
    buf[0] = '\0';
    CPU_ZERO(&set);
    if (sched_getaffinity(0, sizeof(set), &set) != 0)
        return -1;
    for (i = 0; i <= CPU_SETSIZE; i++) {
        int in = (i < CPU_SETSIZE) ? CPU_ISSET(i, &set) : 0;
        if (in) {
            if (start < 0)
                start = i;
            last = i;
        } else if (start >= 0) {
            int n;
            if (pos > 0 && pos + 1 < buflen) {
                buf[pos++] = ',';
                buf[pos] = '\0';
            }
            if (start == last)
                n = snprintf(buf + pos, buflen - pos, "%d", start);
            else
                n = snprintf(buf + pos, buflen - pos, "%d-%d", start, last);
            if (n < 0 || (size_t)n >= buflen - pos)
                return -1;
            pos += (size_t)n;
            start = -1;
            last = -1;
        }
    }
    if (pos == 0) {
        if (buflen < 2)
            return -1;
        snprintf(buf, buflen, "?");
    }
    return 0;
}

void pqb_iso8601_utc(char *buf, size_t buflen)
{
    time_t now;
    struct tm tm;
    if (buf == NULL || buflen == 0)
        return;
    buf[0] = '\0';
    now = time(NULL);
    if (gmtime_r(&now, &tm) == NULL)
        return;
    if (strftime(buf, buflen, "%Y-%m-%dT%H:%M:%SZ", &tm) == 0)
        buf[0] = '\0';
}

/* ---- JSON helpers -------------------------------------------------------- */

void pqb_json_string(FILE *out, const char *s)
{
    const unsigned char *p;
    if (out == NULL)
        return;
    if (s == NULL) {
        fputs("null", out);
        return;
    }
    fputc('"', out);
    for (p = (const unsigned char *)s; *p != '\0'; p++) {
        switch (*p) {
        case '"': fputs("\\\"", out); break;
        case '\\': fputs("\\\\", out); break;
        case '\b': fputs("\\b", out); break;
        case '\f': fputs("\\f", out); break;
        case '\n': fputs("\\n", out); break;
        case '\r': fputs("\\r", out); break;
        case '\t': fputs("\\t", out); break;
        default:
            if (*p < 0x20)
                fprintf(out, "\\u%04x", (unsigned int)*p);
            else
                fputc((int)*p, out);
        }
    }
    fputc('"', out);
}

char *pqb_json_quote(const char *s)
{
    size_t i, n, cap;
    char *buf;
    size_t pos = 0;
    if (s == NULL) {
        buf = (char *)malloc(5);
        if (buf != NULL)
            memcpy(buf, "null", 5);
        return buf;
    }
    n = strlen(s);
    cap = n * 6 + 3;
    buf = (char *)malloc(cap);
    if (buf == NULL)
        return NULL;
    buf[pos++] = '"';
    for (i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (pos + 8 >= cap) {
            char *nb;
            cap *= 2;
            nb = (char *)realloc(buf, cap);
            if (nb == NULL) {
                free(buf);
                return NULL;
            }
            buf = nb;
        }
        switch (c) {
        case '"': buf[pos++] = '\\'; buf[pos++] = '"'; break;
        case '\\': buf[pos++] = '\\'; buf[pos++] = '\\'; break;
        case '\b': buf[pos++] = '\\'; buf[pos++] = 'b'; break;
        case '\f': buf[pos++] = '\\'; buf[pos++] = 'f'; break;
        case '\n': buf[pos++] = '\\'; buf[pos++] = 'n'; break;
        case '\r': buf[pos++] = '\\'; buf[pos++] = 'r'; break;
        case '\t': buf[pos++] = '\\'; buf[pos++] = 't'; break;
        default:
            if (c < 0x20) {
                pos += (size_t)snprintf(buf + pos, cap - pos, "\\u%04x", (unsigned int)c);
            } else {
                buf[pos++] = (char)c;
            }
        }
    }
    buf[pos++] = '"';
    buf[pos] = '\0';
    return buf;
}

/* ---- process metadata ---------------------------------------------------- */

static uint64_t rusage_user_ns(void)
{
    struct rusage ru;
    if (getrusage(RUSAGE_SELF, &ru) != 0)
        return 0;
    return (uint64_t)ru.ru_utime.tv_sec * 1000000000ULL
           + (uint64_t)ru.ru_utime.tv_usec * 1000ULL;
}

static uint64_t rusage_sys_ns(void)
{
    struct rusage ru;
    if (getrusage(RUSAGE_SELF, &ru) != 0)
        return 0;
    return (uint64_t)ru.ru_stime.tv_sec * 1000000000ULL
           + (uint64_t)ru.ru_stime.tv_usec * 1000ULL;
}

int pqb_process_begin(pqb_process_ctx *ctx, int argc, char **argv,
                      const char *benchmark, const char *role,
                      const char *run_id, const char *profile,
                      const char *environment_class,
                      const char *tool_version,
                      const char *program, const char *process_json,
                      int rss_valid)
{
    if (ctx == NULL)
        return -1;
    memset(ctx, 0, sizeof(*ctx));
    ctx->benchmark = benchmark;
    ctx->role = role;
    ctx->run_id = run_id;
    ctx->profile = profile;
    ctx->environment_class = environment_class;
    ctx->tool_version = tool_version;
    ctx->program = program;
    ctx->process_json = process_json;
    ctx->argc = argc;
    ctx->argv = argv;
    ctx->pid = (int)getpid();
    ctx->rss_valid = rss_valid;
    pqb_iso8601_utc(ctx->started_utc, sizeof(ctx->started_utc));
    if (pqb_affinity_cpus(ctx->affinity, sizeof(ctx->affinity)) != 0)
        snprintf(ctx->affinity, sizeof(ctx->affinity), "?");
    ctx->rss_baseline_kib = pqb_rss_kib();
    ctx->cpu_total_ns_start = pqb_cpu_ns();
    ctx->cpu_user_ns_start = rusage_user_ns();
    ctx->cpu_sys_ns_start = rusage_sys_ns();
    ctx->mem_hook_loaded = pqb_memcount_available();
    return 0;
}

int pqb_process_end(pqb_process_ctx *ctx, const char *status, int exit_code,
                    const char *error, const char *details_json)
{
    FILE *f;
    int i;
    uint64_t cpu_total_end, cpu_user_end, cpu_sys_end;
    if (ctx == NULL)
        return -1;
    pqb_iso8601_utc(ctx->finished_utc, sizeof(ctx->finished_utc));
    ctx->rss_end_kib = pqb_rss_kib();
    ctx->rss_peak_kib = pqb_rss_peak_kib();
    cpu_total_end = pqb_cpu_ns();
    cpu_user_end = rusage_user_ns();
    cpu_sys_end = rusage_sys_ns();
    ctx->cpu_total_ns_end = cpu_total_end;
    ctx->cpu_user_ns_end = cpu_user_end;
    ctx->cpu_sys_ns_end = cpu_sys_end;
    if (ctx->process_json == NULL || ctx->process_json[0] == '\0')
        return 0;
    f = fopen(ctx->process_json, "w");
    if (f == NULL) {
        fprintf(stderr, "pqb_process_end: cannot open %s: %s\n",
                ctx->process_json, strerror(errno));
        return -1;
    }
    fputs("{\n", f);
    fputs("  \"schema_version\": \"1.0\",\n", f);
    fputs("  \"record_type\": \"process\",\n", f);
    fputs("  \"benchmark\": ", f);
    pqb_json_string(f, ctx->benchmark);
    fputs(",\n  \"role\": ", f);
    pqb_json_string(f, ctx->role);
    fputs(",\n  \"run_id\": ", f);
    pqb_json_string(f, ctx->run_id);
    fputs(",\n  \"profile\": ", f);
    pqb_json_string(f, ctx->profile);
    fputs(",\n  \"environment_class\": ", f);
    pqb_json_string(f, ctx->environment_class);
    fputs(",\n  \"tool_version\": ", f);
    pqb_json_string(f, ctx->tool_version);
    fputs(",\n  \"program\": ", f);
    pqb_json_string(f, ctx->program);
    fputs(",\n  \"pid\": ", f);
    fprintf(f, "%d", ctx->pid);
    fputs(",\n  \"argv\": [", f);
    for (i = 0; i < ctx->argc; i++) {
        if (i > 0)
            fputs(", ", f);
        pqb_json_string(f, ctx->argv[i]);
    }
    fputs("],\n", f);
    fputs("  \"started_utc\": ", f);
    pqb_json_string(f, ctx->started_utc);
    fputs(",\n  \"finished_utc\": ", f);
    pqb_json_string(f, ctx->finished_utc);
    fputs(",\n", f);

    fputs("  \"rss\": {\n", f);
    fputs("    \"baseline_kib\": ", f);
    fprintf(f, "%llu", (unsigned long long)ctx->rss_baseline_kib);
    fputs(",\n    \"peak_kib\": ", f);
    fprintf(f, "%llu", (unsigned long long)ctx->rss_peak_kib);
    fputs(",\n    \"end_kib\": ", f);
    fprintf(f, "%llu", (unsigned long long)ctx->rss_end_kib);
    fputs(",\n    \"delta_peak_kib\": ", f);
    if (ctx->rss_peak_kib >= ctx->rss_baseline_kib)
        fprintf(f, "%llu", (unsigned long long)(ctx->rss_peak_kib - ctx->rss_baseline_kib));
    else
        fputs("null", f);
    fputs(",\n    \"delta_end_kib\": ", f);
    if (ctx->rss_end_kib >= ctx->rss_baseline_kib)
        fprintf(f, "%llu", (unsigned long long)(ctx->rss_end_kib - ctx->rss_baseline_kib));
    else
        fputs("null", f);
    fputs(",\n    \"source\": \"procfs_vmrss+procfs_vmhwm\",\n", f);
    fputs("    \"valid\": ", f);
    fputs(ctx->rss_valid ? "true" : "false", f);
    fputs("\n  },\n", f);

    fputs("  \"cpu\": {\n", f);
    fputs("    \"user_ns\": ", f);
    fprintf(f, "%llu", (unsigned long long)(cpu_user_end - ctx->cpu_user_ns_start));
    fputs(",\n    \"sys_ns\": ", f);
    fprintf(f, "%llu", (unsigned long long)(cpu_sys_end - ctx->cpu_sys_ns_start));
    fputs(",\n    \"total_ns\": ", f);
    fprintf(f, "%llu", (unsigned long long)(cpu_total_end - ctx->cpu_total_ns_start));
    fputs("\n  },\n", f);

    fputs("  \"affinity\": {\"cpus\": ", f);
    pqb_json_string(f, ctx->affinity);
    fputs(", \"count\": ", f);
    {
        int count = 0;
        const char *p = ctx->affinity;
        while (*p != '\0') {
            char *end = NULL;
            long a, b;
            if (!isdigit((unsigned char)*p)) {
                p++;
                continue;
            }
            a = strtol(p, &end, 10);
            if (end == p) {
                p++;
                continue;
            }
            p = end;
            b = a;
            if (*p == '-') {
                p++;
                b = strtol(p, &end, 10);
                if (end == p) {
                    b = a;
                } else {
                    p = end;
                }
            }
            if (b >= a && b - a < 100000)
                count += (int)(b - a + 1);
            else
                count += 1;
        }
        fprintf(f, "%d", count);
    }
    fputs("},\n", f);

    fputs("  \"memory_hook\": {\"loaded\": ", f);
    fputs(ctx->mem_hook_loaded ? "true" : "false", f);
    fputs(", \"semantics\": \"LD_PRELOAD libmemcount; glibc usable heap bytes; single-threaded; see docs/METHODOLOGY.md\"},\n", f);

    fputs("  \"status\": ", f);
    pqb_json_string(f, status != NULL ? status : "ok");
    fputs(",\n  \"exit_code\": ", f);
    fprintf(f, "%d", exit_code);
    fputs(",\n  \"error\": ", f);
    pqb_json_string(f, error);
    fputs(",\n  \"details\": ", f);
    if (details_json != NULL && details_json[0] != '\0') {
        size_t dlen = strlen(details_json);
        size_t last = dlen;
        while (last > 0 && isspace((unsigned char)details_json[last - 1]))
            last--;
        fputs(details_json, f);
        /* Be forgiving if a caller passed an object body without its final
         * closing brace: without this, the whole process JSON would be
         * invalid. Callers are still expected to pass a complete object. */
        if (last == 0 || details_json[last - 1] != '}')
            fputc('}', f);
    } else {
        fputs("{}", f);
    }
    fputs("\n}\n", f);
    if (fclose(f) != 0) {
        fprintf(stderr, "pqb_process_end: write failed for %s: %s\n",
                ctx->process_json, strerror(errno));
        return -1;
    }
    return 0;
}

/* ---- small argument helpers --------------------------------------------- */

const char *pqb_arg_value(int argc, char **argv, const char *opt, int *found)
{
    int i;
    size_t optlen;
    if (found != NULL)
        *found = 0;
    if (argv == NULL || opt == NULL)
        return NULL;
    optlen = strlen(opt);
    for (i = 1; i < argc; i++) {
        if (strcmp(argv[i], opt) == 0) {
            if (i + 1 < argc) {
                if (found != NULL)
                    *found = 1;
                return argv[i + 1];
            }
            if (found != NULL)
                *found = 1;
            return NULL;
        }
        if (strncmp(argv[i], opt, optlen) == 0 && argv[i][optlen] == '=') {
            if (found != NULL)
                *found = 1;
            return argv[i] + optlen + 1;
        }
    }
    return NULL;
}

int pqb_arg_flag(int argc, char **argv, const char *flag)
{
    int i;
    if (argv == NULL || flag == NULL)
        return 0;
    for (i = 1; i < argc; i++) {
        if (strcmp(argv[i], flag) == 0)
            return 1;
    }
    return 0;
}

int pqb_parse_u64(const char *s, uint64_t *out)
{
    char *end = NULL;
    unsigned long long v;
    if (s == NULL || out == NULL || s[0] == '\0' || s[0] == '-')
        return -1;
    errno = 0;
    v = strtoull(s, &end, 10);
    if (errno != 0 || end == s || *end != '\0')
        return -1;
    *out = (uint64_t)v;
    return 0;
}

int pqb_parse_double(const char *s, double *out)
{
    char *end = NULL;
    double v;
    if (s == NULL || out == NULL || s[0] == '\0')
        return -1;
    errno = 0;
    v = strtod(s, &end);
    if (errno != 0 || end == s || *end != '\0' || v < 0.0)
        return -1;
    *out = v;
    return 0;
}
