/* SPDX-License-Identifier: MIT */
/*
 * kem_bench: one generic liboqs KEM primitive benchmark harness.
 *
 * Everything algorithm-specific comes from liboqs at runtime
 * (OQS_KEM_alg_count / OQS_KEM_alg_identifier / OQS_KEM_new and the
 * OQS_KEM length_* fields).  There are no algorithm-name branches and no
 * copied timing loops: a single generic operation loop (run_operation) times
 * exactly one liboqs call per sample for keygen, encaps or decaps.
 *
 * Measurement contract (docs/DESIGN_SPEC.md sections 4.1 and 5):
 *   - duration_ns = CLOCK_MONOTONIC_RAW around only OQS_KEM_*; cpu_ns =
 *     CLOCK_PROCESS_CPUTIME_ID around the same call.  All caller buffers are
 *     allocated before the clock starts; verification happens after the clock
 *     stops and never contributes to the timed span.
 *   - keygen: verify by encapsulating with the freshly generated public key and
 *     decapsulating, then comparing shared secrets.
 *     encaps: verify by decapsulating the produced ciphertext with the keypair
 *     generated once before the measurement loop and comparing shared secrets.
 *     decaps: compare the produced shared secret with the expected shared
 *     secret produced by an independent encapsulation of that ciphertext.
 *   - decaps inputs are precomputed as (ct, expected_ss) pairs before the
 *     measurement loop, bounded by iterations and a 64 MiB / 65536-sample cap;
 *     if the cap is exceeded, the remaining pairs are generated lazily just
 *     before each timed call (still outside the timed span).
 *   - warmup samples are emitted with phase "warmup", are verified like
 *     measured samples, do not count against the time budget, and are not
 *     included in timing statistics by the aggregator.
 *   - adaptive stop: --iterations is the hard cap; --time-budget is a wall
 *     clock budget for the measured phase of each operation (including
 *     verification and JSONL emission, excluding warmup).  At least one
 *     measured sample is always taken.  budget_exhausted is recorded on the
 *     last measured sample and in the process JSON.
 *   - --memory-probe wraps only the OQS_KEM_* call with
 *     memcount_marker_begin/end (via the shared pqb_memcount_* hooks); caller
 *     buffers are allocated before marker begin, verification is after marker
 *     end.  Probe samples carry timing_instrumented=true and memory fields, are
 *     excluded from timing statistics, and only phase=measure/ok=true samples
 *     are meant to be aggregated.  libmemcount must be LD_PRELOADed; the run
 *     fails with exit 3 and a failed process JSON when the hook is missing.
 *
 * Exit codes: 0 ok; 2 usage; 3 liboqs/algorithm/environment (incl. missing
 * memory hook, allocation or I/O failure); 4 correctness failure.
 */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "bench_common.h"

#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <math.h>
#include <oqs/oqs.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#define KEM_BENCH_VERSION "1.0.0"
#define KEM_BENCH_PROGRAM "kem_bench"
#define MAX_ALGORITHMS 256
#define MAX_NAME_LEN 128
#define MAX_PATH_LEN 4096
#define MAX_ERR_LEN 512

/* Decaps (ct, expected_ss) precomputation bounds (see header comment). */
#define DECAPS_PRECOMPUTE_BYTES (64ULL * 1024ULL * 1024ULL)
#define DECAPS_PRECOMPUTE_MAX (65536ULL)

/* Sanity bound for liboqs-reported sizes (avoids integer overflow in setup). */
#define MAX_KEM_LENGTH (1ULL << 30)

enum {
    OP_KEYGEN = 0,
    OP_ENCAPS = 1,
    OP_DECAPS = 2,
    OP_COUNT = 3
};

static const char *const op_names[OP_COUNT] = {"keygen", "encaps", "decaps"};

#define OP_BIT(op) (1u << (unsigned)(op))

typedef struct {
    int help;
    int version;
    int list;
    int self_test;
    int single_algorithm;
    int memory_probe;
    int no_verify;

    const char *algorithm;
    const char *operations;
    unsigned op_mask;
    uint64_t warmup;
    int warmup_set;
    uint64_t iterations;
    int iterations_set;
    double time_budget;
    int time_budget_set;

    const char *jsonl_path;
    const char *process_json_path;
    const char *output_dir;
    const char *seed_file;

    const char *run_id;
    const char *profile;
    const char *environment_class;
    const char *tool_version;
    const char *group;
    const char *family;
    const char *category;
    const char *classical_component;
    const char *scenario;
} cfg;

typedef struct {
    uint64_t warmup_requested;
    uint64_t warmup_completed;
    uint64_t warmup_total_ns;    /* sum of timed warmup call durations */
    uint64_t warmup_wall_ns;     /* wall time from op start to measured phase */
    uint64_t n;                  /* successful measured samples */
    uint64_t iterations_cap;
    double time_budget_s;
    int budget_applied;
    int budget_exhausted;
    uint64_t elapsed_measure_ns; /* measured-phase wall time */
    uint64_t verified_samples;
    int verification_disabled;
    int ran;
    char error[256];
} op_stats;

typedef struct {
    char *name;
    OQS_KEM *kem;
    size_t pk_len, sk_len, ct_len, ss_len;
    const char *alg_version;
    unsigned claimed_nist_level;
    int ind_cca;

    int executed;
    int validation_run;
    int validation_ok;
    int64_t validation_duration_ns;
    int64_t validation_cpu_ns;
    int v_keypair_ok;
    int v_encaps_ok;
    int v_decaps_ok;
    int v_ss_equal;
    int v_sizes_match;
    char validation_error[256];

    op_stats ops[OP_COUNT];
} algo_info;

typedef struct {
    algo_info *algos;
    int n_algos;
    int executed_algos;
    int any_budget_exhausted;
    char requested_single[MAX_NAME_LEN];
    int have_requested_single;
    char requested_names[MAX_ALGORITHMS][MAX_NAME_LEN];
    int n_requested;
    char jsonl_path[MAX_PATH_LEN];
    char process_path[MAX_PATH_LEN];
} run_state;

typedef struct {
    uint64_t duration_ns;
    uint64_t cpu_ns;
    int rc;                 /* OQS_STATUS from the timed call */
    int mem_hook_error;     /* marker begin/end failed */
    int heap_valid;
    pqb_heap_snapshot heap;
} call_result;

/* ---- small helpers -------------------------------------------------------- */

static void set_err(char *buf, size_t buflen, const char *fmt, ...)
{
    va_list ap;
    if (buf == NULL || buflen == 0)
        return;
    va_start(ap, fmt);
    vsnprintf(buf, buflen, fmt, ap);
    va_end(ap);
}

static uint64_t seconds_to_ns(double s)
{
    if (s <= 0.0)
        return 0;
    if (s >= 1.0e12)
        return UINT64_MAX;
    return (uint64_t)(s * 1.0e9);
}

static const char *base_name(const char *path)
{
    const char *slash;
    if (path == NULL || path[0] == '\0')
        return KEM_BENCH_PROGRAM;
    slash = strrchr(path, '/');
    return (slash != NULL) ? slash + 1 : path;
}

static int trim_copy(char *dst, size_t dstlen, const char *src, size_t srclen)
{
    size_t start = 0, end = srclen;
    while (start < end && (src[start] == ' ' || src[start] == '\t'))
        start++;
    while (end > start && (src[end - 1] == ' ' || src[end - 1] == '\t'))
        end--;
    if (end == start || (end - start) >= dstlen)
        return -1;
    memcpy(dst, src + start, end - start);
    dst[end - start] = '\0';
    return 0;
}

static int mkdir_p(const char *path)
{
    char tmp[MAX_PATH_LEN];
    size_t len;
    char *p;
    if (path == NULL || path[0] == '\0')
        return 0;
    len = strlen(path);
    if (len >= sizeof(tmp))
        return -1;
    memcpy(tmp, path, len + 1);
    while (len > 1 && tmp[len - 1] == '/')
        tmp[--len] = '\0';
    for (p = tmp + 1; *p != '\0'; p++) {
        if (*p == '/') {
            *p = '\0';
            if (mkdir(tmp, 0777) != 0 && errno != EEXIST)
                return -1;
            *p = '/';
        }
    }
    if (mkdir(tmp, 0777) != 0 && errno != EEXIST)
        return -1;
    return 0;
}

/* Create the parent directory of `path` (if any).  Returns 0 on success. */
static int ensure_parent_dir(const char *path)
{
    char dir[MAX_PATH_LEN];
    const char *slash;
    size_t n;
    if (path == NULL || path[0] == '\0' || strcmp(path, "-") == 0)
        return 0;
    slash = strrchr(path, '/');
    if (slash == NULL)
        return 0;
    n = (size_t)(slash - path);
    if (n == 0)
        return 0;
    if (n >= sizeof(dir))
        return -1;
    memcpy(dir, path, n);
    dir[n] = '\0';
    return mkdir_p(dir);
}

/* ---- usage / version / --list --------------------------------------------- */

static void print_help(void)
{
    fputs(
        "kem_bench " KEM_BENCH_VERSION " - generic liboqs KEM primitive benchmark\n"
        "\n"
        "Usage: kem_bench [options]\n"
        "\n"
        "Selection:\n"
        "  --list                     Print a JSON array of enabled liboqs KEMs with sizes\n"
        "                             and exit (stdout contains only the JSON array).\n"
        "  --algorithm NAME[,NAME...] One KEM name (comma-separated list also accepted;\n"
        "                             default: every enabled liboqs KEM).\n"
        "  --single-algorithm         Exactly one algorithm in this process; enables\n"
        "                             process RSS attribution (rss.valid=true).\n"
        "  --operations LIST          Comma list of keygen,encaps,decaps (default: all).\n"
        "  --self-test                Run keygen/encaps/decaps consistency once per\n"
        "                             selected algorithm and exit (validation record only).\n"
        "\n"
        "Sampling:\n"
        "  --warmup N                 Warmup samples per operation (default 2; memory\n"
        "                             probe default 1).\n"
        "  --iterations N             Max measured samples per operation (default 20;\n"
        "                             memory probe default 1; minimum 1).\n"
        "  --time-budget SECONDS      Per-operation measured-phase wall-clock budget\n"
        "                             (default 10; 0 means one measured sample).  Warmup is\n"
        "                             excluded; at least one measured sample is always taken.\n"
        "  --no-verify                Skip per-sample shared-secret verification (the\n"
        "                             validation self-test still verifies; not for\n"
        "                             production runs).\n"
        "  --memory-probe             One-shot memory-instrumented run.  Requires\n"
        "                             libmemcount LD_PRELOAD; samples are flagged\n"
        "                             timing_instrumented=true and carry heap_* fields.\n"
        "  --seed-file PATH           Accepted for interface compatibility; unused\n"
        "                             (liboqs' standard OQS_randombytes source is used).\n"
        "\n"
        "Output:\n"
        "  --jsonl PATH               Raw JSONL output (\"-\" = stdout).  Required unless\n"
        "                             --output-dir or --self-test (stdout) is used.\n"
        "  --process-json PATH        Process metadata JSON output.\n"
        "  --output-dir DIR           Convenience directory; defaults: <DIR>/timing.jsonl,\n"
        "                             <DIR>/timing.process.json (memory.jsonl/\n"
        "                             memory.process.json for --memory-probe,\n"
        "                             self_test.jsonl/self_test.process.json for --self-test).\n"
        "  --run-id ID                Metadata: run id (default null).\n"
        "  --profile P                Metadata: toolchain profile (default null).\n"
        "  --environment-class C      Metadata: environment class (default null).\n"
        "  --tool-version T           Metadata: tool version (default " KEM_BENCH_VERSION ").\n"
        "  --group G                  Metadata: TLS group (default null; empty = null).\n"
        "  --family F                 Metadata: lattice|code|unknown (default unknown).\n"
        "  --category C               Metadata: pure_pq|hybrid|baseline (default pure_pq).\n"
        "  --classical-component X    Metadata: classical component (default null).\n"
        "  --scenario S               Metadata: scenario label (default primitive).\n"
        "  --help, --version          Show this help / version and exit.\n"
        "\n"
        "Environment:\n"
        "  --memory-probe requires the allocation hook to be preloaded:\n"
        "    LD_PRELOAD=/path/to/libmemcount.so kem_bench --memory-probe ...\n"
        "  Without the hook the run fails with exit 3 (no samples written, process\n"
        "  JSON status failed, memory_hook.loaded=false).\n"
        "\n"
        "Exit codes:\n"
        "  0 success; 2 usage error; 3 liboqs/algorithm/environment failure\n"
        "  (including missing memory hook, allocation or I/O failure);\n"
        "  4 correctness/validation failure.\n"
        "\n"
        "Timing: CLOCK_MONOTONIC_RAW (duration_ns) and CLOCK_PROCESS_CPUTIME_ID\n"
        "(cpu_ns) around only the OQS_KEM_keypair / OQS_KEM_encaps / OQS_KEM_decaps\n"
        "call.  Verification is outside the timed span.  See docs/DESIGN_SPEC.md 4.1.\n",
        stdout);
}

static void print_version(void)
{
    printf("kem_bench %s\n", KEM_BENCH_VERSION);
    printf("schema_version: %s\n", PQB_SCHEMA_VERSION);
    printf("liboqs_version: %s\n", OQS_VERSION_TEXT);
}

static int print_list(void)
{
    const char *names[MAX_ALGORITHMS];
    OQS_KEM *kems[MAX_ALGORITHMS];
    int count = 0;
    int i;
    int n = OQS_KEM_alg_count();

    for (i = 0; i < n && count < MAX_ALGORITHMS; i++) {
        const char *name = OQS_KEM_alg_identifier((size_t)i);
        OQS_KEM *kem;
        if (name == NULL || !OQS_KEM_alg_is_enabled(name))
            continue;
        kem = OQS_KEM_new(name);
        if (kem == NULL)
            continue;
        names[count] = name;
        kems[count] = kem;
        count++;
    }

    fputs("[\n", stdout);
    for (i = 0; i < count; i++) {
        OQS_KEM *kem = kems[i];
        fputs("  {\"name\":", stdout);
        pqb_json_string(stdout, names[i]);
        fputs(",\"algorithm\":", stdout);
        pqb_json_string(stdout, names[i]);
        fputs(",\"enabled\":true", stdout);
        fprintf(stdout, ",\"public_key_bytes\":%zu", kem->length_public_key);
        fprintf(stdout, ",\"secret_key_bytes\":%zu", kem->length_secret_key);
        fprintf(stdout, ",\"ciphertext_bytes\":%zu", kem->length_ciphertext);
        fprintf(stdout, ",\"shared_secret_bytes\":%zu", kem->length_shared_secret);
        fprintf(stdout, ",\"claimed_nist_level\":%u", (unsigned)kem->claimed_nist_level);
        fputs(",\"ind_cca\":", stdout);
        fputs(kem->ind_cca ? "true" : "false", stdout);
        fputs(",\"alg_version\":", stdout);
        pqb_json_string(stdout, kem->alg_version);
        fprintf(stdout, "}%s\n", (i + 1 < count) ? "," : "");
    }
    fputs("]\n", stdout);

    for (i = 0; i < count; i++)
        OQS_KEM_free(kems[i]);
    if (fflush(stdout) != 0 || ferror(stdout)) {
        fprintf(stderr, "kem_bench: failed to write --list output to stdout\n");
        return PQB_EXIT_ENV;
    }
    return PQB_EXIT_OK;
}

/* ---- argument parsing ------------------------------------------------------ */

static void cfg_init(cfg *c)
{
    memset(c, 0, sizeof(*c));
    c->op_mask = OP_BIT(OP_KEYGEN) | OP_BIT(OP_ENCAPS) | OP_BIT(OP_DECAPS);
    c->warmup = 2;
    c->iterations = 20;
    c->time_budget = 10.0;
    c->family = "unknown";
    c->category = "pure_pq";
    c->scenario = "primitive";
    c->tool_version = KEM_BENCH_VERSION;
}

static int parse_operations(cfg *c, char *err, size_t errsz)
{
    char buf[256];
    char *save = NULL;
    char *tok;
    unsigned mask = 0;
    if (c->operations == NULL || c->operations[0] == '\0') {
        set_err(err, errsz, "--operations requires a non-empty comma list of keygen,encaps,decaps");
        return -1;
    }
    if (strlen(c->operations) >= sizeof(buf)) {
        set_err(err, errsz, "--operations value too long");
        return -1;
    }
    strcpy(buf, c->operations);
    for (tok = strtok_r(buf, ",", &save); tok != NULL; tok = strtok_r(NULL, ",", &save)) {
        char name[32];
        int op = -1;
        if (trim_copy(name, sizeof(name), tok, strlen(tok)) != 0) {
            set_err(err, errsz, "--operations contains an empty item");
            return -1;
        }
        for (int i = 0; i < OP_COUNT; i++) {
            if (strcmp(name, op_names[i]) == 0) {
                op = i;
                break;
            }
        }
        if (op < 0) {
            set_err(err, errsz, "unknown operation '%s' in --operations (allowed: keygen,encaps,decaps)", name);
            return -1;
        }
        mask |= OP_BIT(op);
    }
    if (mask == 0) {
        set_err(err, errsz, "--operations selected no operation");
        return -1;
    }
    c->op_mask = mask;
    return 0;
}

/* Returns 0 on success, -1 on error (err filled).  Unknown flags are errors. */
static int parse_args(int argc, char **argv, cfg *c, char *err, size_t errsz)
{
    int i;
    cfg_init(c);

    for (i = 1; i < argc; i++) {
        const char *arg = argv[i];
        const char *val = NULL;
        char opt[64];
        const char *eq;
        size_t optlen;

        if (arg[0] != '-') {
            set_err(err, errsz, "unexpected positional argument '%s'", arg);
            return -1;
        }
        eq = strchr(arg, '=');
        if (eq != NULL) {
            optlen = (size_t)(eq - arg);
            if (optlen == 0 || optlen >= sizeof(opt)) {
                set_err(err, errsz, "malformed option '%s'", arg);
                return -1;
            }
            memcpy(opt, arg, optlen);
            opt[optlen] = '\0';
            val = eq + 1;
        } else {
            optlen = strlen(arg);
            if (optlen >= sizeof(opt)) {
                set_err(err, errsz, "option too long: '%s'", arg);
                return -1;
            }
            memcpy(opt, arg, optlen + 1);
        }

        /* Boolean flags. */
        if (strcmp(opt, "--help") == 0 || strcmp(opt, "-h") == 0) {
            if (val != NULL) { set_err(err, errsz, "%s does not take a value", opt); return -1; }
            c->help = 1;
            continue;
        }
        if (strcmp(opt, "--version") == 0 || strcmp(opt, "-V") == 0) {
            if (val != NULL) { set_err(err, errsz, "%s does not take a value", opt); return -1; }
            c->version = 1;
            continue;
        }
        if (strcmp(opt, "--list") == 0) {
            if (val != NULL) { set_err(err, errsz, "%s does not take a value", opt); return -1; }
            c->list = 1;
            continue;
        }
        if (strcmp(opt, "--single-algorithm") == 0) {
            if (val != NULL) { set_err(err, errsz, "%s does not take a value", opt); return -1; }
            c->single_algorithm = 1;
            continue;
        }
        if (strcmp(opt, "--memory-probe") == 0) {
            if (val != NULL) { set_err(err, errsz, "%s does not take a value", opt); return -1; }
            c->memory_probe = 1;
            continue;
        }
        if (strcmp(opt, "--self-test") == 0) {
            if (val != NULL) { set_err(err, errsz, "%s does not take a value", opt); return -1; }
            c->self_test = 1;
            continue;
        }
        if (strcmp(opt, "--no-verify") == 0) {
            if (val != NULL) { set_err(err, errsz, "%s does not take a value", opt); return -1; }
            c->no_verify = 1;
            continue;
        }

        /* Value options. */
        {
            int known = 0;
            if (strcmp(opt, "--algorithm") == 0 || strcmp(opt, "--operations") == 0
                || strcmp(opt, "--warmup") == 0 || strcmp(opt, "--iterations") == 0
                || strcmp(opt, "--time-budget") == 0 || strcmp(opt, "--jsonl") == 0
                || strcmp(opt, "--process-json") == 0 || strcmp(opt, "--output-dir") == 0
                || strcmp(opt, "--seed-file") == 0 || strcmp(opt, "--run-id") == 0
                || strcmp(opt, "--profile") == 0 || strcmp(opt, "--environment-class") == 0
                || strcmp(opt, "--tool-version") == 0 || strcmp(opt, "--group") == 0
                || strcmp(opt, "--family") == 0 || strcmp(opt, "--category") == 0
                || strcmp(opt, "--classical-component") == 0 || strcmp(opt, "--scenario") == 0) {
                known = 1;
            }
            if (!known) {
                set_err(err, errsz, "unknown option '%s'", opt);
                return -1;
            }
            if (val == NULL) {
                if (i + 1 >= argc || strncmp(argv[i + 1], "--", 2) == 0) {
                    set_err(err, errsz, "option %s requires a value", opt);
                    return -1;
                }
                val = argv[++i];
            }
        }

        if (strcmp(opt, "--algorithm") == 0) {
            c->algorithm = val;
        } else if (strcmp(opt, "--operations") == 0) {
            c->operations = val;
        } else if (strcmp(opt, "--warmup") == 0) {
            if (pqb_parse_u64(val, &c->warmup) != 0) {
                set_err(err, errsz, "--warmup requires a non-negative integer, got '%s'", val);
                return -1;
            }
            c->warmup_set = 1;
        } else if (strcmp(opt, "--iterations") == 0) {
            if (pqb_parse_u64(val, &c->iterations) != 0) {
                set_err(err, errsz, "--iterations requires a non-negative integer, got '%s'", val);
                return -1;
            }
            if (c->iterations == 0) {
                set_err(err, errsz, "--iterations must be >= 1 (at least one measured sample is required)");
                return -1;
            }
            c->iterations_set = 1;
        } else if (strcmp(opt, "--time-budget") == 0) {
            if (pqb_parse_double(val, &c->time_budget) != 0 || !isfinite(c->time_budget)) {
                set_err(err, errsz, "--time-budget requires a non-negative finite number of seconds, got '%s'", val);
                return -1;
            }
            c->time_budget_set = 1;
        } else if (strcmp(opt, "--jsonl") == 0) {
            c->jsonl_path = val;
        } else if (strcmp(opt, "--process-json") == 0) {
            c->process_json_path = val;
        } else if (strcmp(opt, "--output-dir") == 0) {
            c->output_dir = val;
        } else if (strcmp(opt, "--seed-file") == 0) {
            c->seed_file = val;
        } else if (strcmp(opt, "--run-id") == 0) {
            c->run_id = val;
        } else if (strcmp(opt, "--profile") == 0) {
            c->profile = val;
        } else if (strcmp(opt, "--environment-class") == 0) {
            c->environment_class = val;
        } else if (strcmp(opt, "--tool-version") == 0) {
            c->tool_version = val;
        } else if (strcmp(opt, "--group") == 0) {
            c->group = val;
        } else if (strcmp(opt, "--family") == 0) {
            c->family = val;
        } else if (strcmp(opt, "--category") == 0) {
            c->category = val;
        } else if (strcmp(opt, "--classical-component") == 0) {
            c->classical_component = val;
        } else if (strcmp(opt, "--scenario") == 0) {
            c->scenario = val;
        }
    }

    /* Empty metadata strings are treated as "not provided". */
    if (c->algorithm != NULL && c->algorithm[0] == '\0') {
        set_err(err, errsz, "--algorithm requires a non-empty algorithm name");
        return -1;
    }
    if (c->jsonl_path != NULL && c->jsonl_path[0] == '\0')
        c->jsonl_path = NULL;
    if (c->process_json_path != NULL && c->process_json_path[0] == '\0')
        c->process_json_path = NULL;
    if (c->output_dir != NULL && c->output_dir[0] == '\0')
        c->output_dir = NULL;
    if (c->seed_file != NULL && c->seed_file[0] == '\0')
        c->seed_file = NULL;
    if (c->run_id != NULL && c->run_id[0] == '\0')
        c->run_id = NULL;
    if (c->profile != NULL && c->profile[0] == '\0')
        c->profile = NULL;
    if (c->environment_class != NULL && c->environment_class[0] == '\0')
        c->environment_class = NULL;
    if (c->group != NULL && c->group[0] == '\0')
        c->group = NULL;
    if (c->classical_component != NULL && c->classical_component[0] == '\0')
        c->classical_component = NULL;
    if (c->tool_version == NULL || c->tool_version[0] == '\0')
        c->tool_version = KEM_BENCH_VERSION;
    if (c->family == NULL || c->family[0] == '\0')
        c->family = "unknown";
    if (c->category == NULL || c->category[0] == '\0')
        c->category = "pure_pq";
    if (c->scenario == NULL || c->scenario[0] == '\0')
        c->scenario = "primitive";

    /* Mode defaults and combination checks. */
    if (c->memory_probe) {
        if (!c->warmup_set)
            c->warmup = 1;
        if (!c->iterations_set)
            c->iterations = 1;
    }
    if (c->self_test && c->memory_probe) {
        set_err(err, errsz, "--self-test and --memory-probe cannot be combined");
        return -1;
    }
    if (c->warmup > UINT64_MAX - c->iterations) {
        set_err(err, errsz, "--warmup + --iterations overflow");
        return -1;
    }

    if (c->operations != NULL && parse_operations(c, err, errsz) != 0)
        return -1;

    if (c->process_json_path != NULL && strcmp(c->process_json_path, "-") == 0) {
        set_err(err, errsz, "--process-json cannot be '-' (stdout is reserved for --jsonl)");
        return -1;
    }
    return 0;
}

/* ---- algorithm selection --------------------------------------------------- */

static int split_algorithm_names(run_state *rs, const char *arg, char *err, size_t errsz)
{
    char buf[2048];
    char *save = NULL;
    char *tok;
    int n = 0;

    if (strlen(arg) >= sizeof(buf)) {
        set_err(err, errsz, "--algorithm value too long");
        return -1;
    }
    strcpy(buf, arg);
    for (tok = strtok_r(buf, ",", &save); tok != NULL; tok = strtok_r(NULL, ",", &save)) {
        char name[MAX_NAME_LEN];
        if (trim_copy(name, sizeof(name), tok, strlen(tok)) != 0) {
            set_err(err, errsz, "--algorithm contains an empty or overly long name");
            return -1;
        }
        /* Deduplicate while preserving order. */
        {
            int dup = 0;
            for (int i = 0; i < n; i++) {
                if (strcmp(rs->requested_names[i], name) == 0) {
                    dup = 1;
                    break;
                }
            }
            if (dup)
                continue;
        }
        if (n >= MAX_ALGORITHMS) {
            set_err(err, errsz, "too many algorithms requested (max %d)", MAX_ALGORITHMS);
            return -1;
        }
        strcpy(rs->requested_names[n], name);
        n++;
    }
    if (n == 0) {
        set_err(err, errsz, "--algorithm list selected no algorithm");
        return -1;
    }
    rs->n_requested = n;
    return 0;
}

static int add_algorithm(run_state *rs, const char *name, char *err, size_t errsz)
{
    algo_info *a;
    OQS_KEM *kem;
    int i;

    for (i = 0; i < rs->n_algos; i++) {
        if (strcmp(rs->algos[i].name, name) == 0)
            return 0; /* dedupe */
    }
    if (rs->n_algos >= MAX_ALGORITHMS) {
        set_err(err, errsz, "too many algorithms selected (max %d)", MAX_ALGORITHMS);
        return -1;
    }
    if (!OQS_KEM_alg_is_enabled(name)) {
        set_err(err, errsz,
                "algorithm '%s' is not an enabled liboqs %s KEM (try --list)",
                name, OQS_VERSION_TEXT);
        return -1;
    }
    kem = OQS_KEM_new(name);
    if (kem == NULL) {
        set_err(err, errsz, "OQS_KEM_new('%s') failed (algorithm unavailable)", name);
        return -1;
    }
    if (kem->length_public_key == 0 || kem->length_secret_key == 0
        || kem->length_ciphertext == 0 || kem->length_shared_secret == 0
        || kem->length_public_key > MAX_KEM_LENGTH || kem->length_secret_key > MAX_KEM_LENGTH
        || kem->length_ciphertext > MAX_KEM_LENGTH || kem->length_shared_secret > MAX_KEM_LENGTH) {
        set_err(err, errsz,
                "algorithm '%s' reports invalid lengths (pk=%zu sk=%zu ct=%zu ss=%zu)",
                name, kem->length_public_key, kem->length_secret_key,
                kem->length_ciphertext, kem->length_shared_secret);
        OQS_KEM_free(kem);
        return -1;
    }
    a = &rs->algos[rs->n_algos];
    memset(a, 0, sizeof(*a));
    a->name = strdup(name);
    if (a->name == NULL) {
        set_err(err, errsz, "out of memory while storing algorithm name");
        OQS_KEM_free(kem);
        return -1;
    }
    a->kem = kem;
    a->pk_len = kem->length_public_key;
    a->sk_len = kem->length_secret_key;
    a->ct_len = kem->length_ciphertext;
    a->ss_len = kem->length_shared_secret;
    a->alg_version = kem->alg_version;
    a->claimed_nist_level = (unsigned)kem->claimed_nist_level;
    a->ind_cca = kem->ind_cca ? 1 : 0;
    rs->n_algos++;
    return 0;
}

static int build_algorithm_list(cfg *c, run_state *rs, char *err, size_t errsz)
{
    int i;
    if (rs->n_requested > 0) {
        for (i = 0; i < rs->n_requested; i++) {
            if (add_algorithm(rs, rs->requested_names[i], err, errsz) != 0)
                return -1;
        }
    } else {
        int n = OQS_KEM_alg_count();
        for (i = 0; i < n; i++) {
            const char *name = OQS_KEM_alg_identifier((size_t)i);
            if (name == NULL || !OQS_KEM_alg_is_enabled(name))
                continue;
            if (add_algorithm(rs, name, err, errsz) != 0)
                return -1;
        }
        if (rs->n_algos == 0) {
            set_err(err, errsz, "liboqs reports no enabled KEM algorithms");
            return -1;
        }
    }
    if (c->single_algorithm && rs->n_algos != 1) {
        /* Defensive: the count was validated before paths were opened. */
        set_err(err, errsz, "--single-algorithm requires exactly one algorithm");
        return -1;
    }
    return 0;
}

/* ---- output path resolution ------------------------------------------------ */

static int copy_path(char *dst, size_t dstsz, const char *src)
{
    size_t n = strlen(src);
    if (n == 0 || n >= dstsz)
        return -1;
    memcpy(dst, src, n + 1);
    return 0;
}

static int resolve_paths(cfg *c, run_state *rs, char *err, size_t errsz)
{
    const char *mode = c->memory_probe ? "memory" : (c->self_test ? "self_test" : "timing");
    int n;

    rs->jsonl_path[0] = '\0';
    rs->process_path[0] = '\0';

    if (c->output_dir != NULL) {
        if (mkdir_p(c->output_dir) != 0) {
            set_err(err, errsz, "cannot create --output-dir '%s': %s", c->output_dir, strerror(errno));
            return -1;
        }
    }

    if (c->jsonl_path != NULL && strcmp(c->jsonl_path, "-") == 0) {
        if (copy_path(rs->jsonl_path, sizeof(rs->jsonl_path), "-") != 0) {
            set_err(err, errsz, "invalid --jsonl path");
            return -1;
        }
    } else if (c->jsonl_path != NULL) {
        if (copy_path(rs->jsonl_path, sizeof(rs->jsonl_path), c->jsonl_path) != 0) {
            set_err(err, errsz, "--jsonl path too long (max %d)", MAX_PATH_LEN - 1);
            return -1;
        }
    } else if (c->output_dir != NULL) {
        n = snprintf(rs->jsonl_path, sizeof(rs->jsonl_path), "%s/%s.jsonl", c->output_dir, mode);
        if (n < 0 || (size_t)n >= sizeof(rs->jsonl_path)) {
            set_err(err, errsz, "resolved --jsonl path too long");
            return -1;
        }
    } else if (c->self_test) {
        if (copy_path(rs->jsonl_path, sizeof(rs->jsonl_path), "-") != 0)
            return -1;
    } else {
        set_err(err, errsz, "--jsonl PATH or --output-dir DIR is required for a benchmark run");
        return -1;
    }

    if (c->process_json_path != NULL) {
        if (copy_path(rs->process_path, sizeof(rs->process_path), c->process_json_path) != 0) {
            set_err(err, errsz, "--process-json path too long (max %d)", MAX_PATH_LEN - 1);
            return -1;
        }
    } else if (strcmp(rs->jsonl_path, "-") != 0) {
        /* --process-json omitted: derive it from the explicit JSONL path when
         * one was given, so `--jsonl /tmp/x/timing.jsonl` produces
         * /tmp/x/timing.process.json next to it.  Otherwise fall back to the
         * --output-dir default name. */
        char tmp[MAX_PATH_LEN];
        size_t len;
        if (copy_path(tmp, sizeof(tmp), rs->jsonl_path) != 0) {
            set_err(err, errsz, "resolved JSONL path too long");
            return -1;
        }
        len = strlen(tmp);
        if (len > 6 && strcmp(tmp + len - 6, ".jsonl") == 0)
            tmp[len - 6] = '\0';
        n = snprintf(rs->process_path, sizeof(rs->process_path), "%s.process.json", tmp);
        if (n < 0 || (size_t)n >= sizeof(rs->process_path)) {
            set_err(err, errsz, "derived --process-json path too long");
            return -1;
        }
    } else if (c->output_dir != NULL) {
        n = snprintf(rs->process_path, sizeof(rs->process_path), "%s/%s.process.json", c->output_dir, mode);
        if (n < 0 || (size_t)n >= sizeof(rs->process_path)) {
            set_err(err, errsz, "resolved --process-json path too long");
            return -1;
        }
    }

    if (rs->jsonl_path[0] != '\0' && strcmp(rs->jsonl_path, "-") != 0) {
        if (ensure_parent_dir(rs->jsonl_path) != 0) {
            set_err(err, errsz, "cannot create parent directory for --jsonl '%s': %s",
                    rs->jsonl_path, strerror(errno));
            return -1;
        }
    }
    if (rs->process_path[0] != '\0') {
        if (ensure_parent_dir(rs->process_path) != 0) {
            set_err(err, errsz, "cannot create parent directory for --process-json '%s': %s",
                    rs->process_path, strerror(errno));
            return -1;
        }
    }
    return 0;
}

/* ---- JSONL emission -------------------------------------------------------- */

static int emit_sample(FILE *out, const cfg *c, const algo_info *a, int op,
                       const char *phase, uint64_t sample_index,
                       int64_t duration_ns, int64_t cpu_ns,
                       int ok, const char *error,
                       int verified, int ss_equal,
                       int budget_exhausted,
                       const pqb_heap_snapshot *heap, int timing_instrumented,
                       uint64_t rss_kib)
{
    if (out == NULL)
        return -1;

    fputs("{\"schema_version\":\"1.0\",\"record_type\":\"sample\",\"benchmark\":\"kem\",", out);
    fputs("\"run_id\":", out);
    pqb_json_string(out, c->run_id);
    fputs(",\"profile\":", out);
    pqb_json_string(out, c->profile);
    fputs(",\"environment_class\":", out);
    pqb_json_string(out, c->environment_class);
    fputs(",\"tool_version\":", out);
    pqb_json_string(out, c->tool_version);
    fputs(",\"algorithm\":", out);
    pqb_json_string(out, a->name);
    fputs(",\"group\":", out);
    pqb_json_string(out, c->group);
    fputs(",\"family\":", out);
    pqb_json_string(out, c->family);
    fputs(",\"category\":", out);
    pqb_json_string(out, c->category);
    fputs(",\"classical_component\":", out);
    pqb_json_string(out, c->classical_component);
    fputs(",\"operation\":", out);
    pqb_json_string(out, op_names[op]);
    fputs(",\"scenario\":", out);
    pqb_json_string(out, c->scenario);
    fputs(",\"role\":\"single\",\"phase\":", out);
    pqb_json_string(out, phase);
    fprintf(out, ",\"sample_index\":%" PRIu64, sample_index);
    fputs(",\"connection_index\":null,\"duration_ns\":", out);
    if (duration_ns < 0)
        fputs("null", out);
    else
        fprintf(out, "%" PRId64, duration_ns);
    fputs(",\"cpu_ns\":", out);
    if (cpu_ns < 0)
        fputs("null", out);
    else
        fprintf(out, "%" PRId64, cpu_ns);
    fputs(",\"status\":", out);
    pqb_json_string(out, ok ? "ok" : "failed");
    fputs(",\"ok\":", out);
    fputs(ok ? "true" : "false", out);
    fputs(",\"error\":", out);
    pqb_json_string(out, error);
    fputs(",\"checks\":{", out);
    if (verified && ss_equal >= 0) {
        fputs("\"ss_equal\":", out);
        fputs(ss_equal ? "true" : "false", out);
    }
    fputs("},\"budget_exhausted\":", out);
    fputs(budget_exhausted ? "true" : "false", out);
    fprintf(out,
            ",\"public_key_bytes\":%zu,\"secret_key_bytes\":%zu,"
            "\"ciphertext_bytes\":%zu,\"shared_secret_bytes\":%zu",
            a->pk_len, a->sk_len, a->ct_len, a->ss_len);
    fputs(",\"timing_instrumented\":", out);
    fputs(timing_instrumented ? "true" : "false", out);
    if (heap != NULL) {
        fprintf(out,
                ",\"heap_baseline_bytes\":%" PRIu64 ",\"heap_peak_bytes\":%" PRIu64
                ",\"heap_peak_delta_bytes\":%" PRIu64 ",\"heap_alloc_bytes_total\":%" PRIu64
                ",\"heap_alloc_count\":%" PRIu64 ",\"heap_free_bytes_total\":%" PRIu64
                ",\"heap_live_bytes_after\":%" PRIu64,
                heap->baseline_bytes, heap->peak_bytes, heap->peak_delta_bytes,
                heap->alloc_bytes_total, heap->alloc_count, heap->free_bytes_total,
                heap->live_bytes_after);
    }
    if (timing_instrumented)
        fprintf(out, ",\"rss_kib\":%" PRIu64, rss_kib);
    fputs("}\n", out);

    if (fflush(out) != 0 || ferror(out))
        return -1;
    return 0;
}

static int emit_validation(FILE *out, const cfg *c, const algo_info *a,
                           int64_t duration_ns, int64_t cpu_ns,
                           int ok, const char *error,
                           int keypair_ok, int encaps_ok, int decaps_ok,
                           int ss_equal, int sizes_match,
                           int memory_probe)
{
    if (out == NULL)
        return -1;

    fputs("{\"schema_version\":\"1.0\",\"record_type\":\"validation\",\"benchmark\":\"kem\",", out);
    fputs("\"run_id\":", out);
    pqb_json_string(out, c->run_id);
    fputs(",\"profile\":", out);
    pqb_json_string(out, c->profile);
    fputs(",\"environment_class\":", out);
    pqb_json_string(out, c->environment_class);
    fputs(",\"tool_version\":", out);
    pqb_json_string(out, c->tool_version);
    fputs(",\"algorithm\":", out);
    pqb_json_string(out, a->name);
    fputs(",\"group\":", out);
    pqb_json_string(out, c->group);
    fputs(",\"family\":", out);
    pqb_json_string(out, c->family);
    fputs(",\"category\":", out);
    pqb_json_string(out, c->category);
    fputs(",\"classical_component\":", out);
    pqb_json_string(out, c->classical_component);
    fputs(",\"operation\":\"self_test\",\"scenario\":", out);
    pqb_json_string(out, c->scenario);
    fputs(",\"role\":\"single\",\"phase\":\"validation\",\"sample_index\":0", out);
    fputs(",\"connection_index\":null,\"duration_ns\":", out);
    if (duration_ns < 0)
        fputs("null", out);
    else
        fprintf(out, "%" PRId64, duration_ns);
    fputs(",\"cpu_ns\":", out);
    if (cpu_ns < 0)
        fputs("null", out);
    else
        fprintf(out, "%" PRId64, cpu_ns);
    fputs(",\"status\":", out);
    pqb_json_string(out, ok ? "ok" : "failed");
    fputs(",\"ok\":", out);
    fputs(ok ? "true" : "false", out);
    fputs(",\"error\":", out);
    pqb_json_string(out, error);
    fputs(",\"checks\":{", out);
    fprintf(out,
            "\"keypair_ok\":%s,\"encaps_ok\":%s,\"decaps_ok\":%s,"
            "\"ss_equal\":%s,\"sizes_match\":%s",
            keypair_ok ? "true" : "false", encaps_ok ? "true" : "false",
            decaps_ok ? "true" : "false", ss_equal ? "true" : "false",
            sizes_match ? "true" : "false");
    fputs("},\"budget_exhausted\":false", out);
    fprintf(out,
            ",\"public_key_bytes\":%zu,\"secret_key_bytes\":%zu,"
            "\"ciphertext_bytes\":%zu,\"shared_secret_bytes\":%zu",
            a->pk_len, a->sk_len, a->ct_len, a->ss_len);
    /* Validation runs are correctness evidence only and are never timing or
     * memory-probe samples, even inside a --memory-probe process. */
    fputs(",\"timing_instrumented\":false", out);
    fputs("}\n", out);
    (void)memory_probe;

    if (fflush(out) != 0 || ferror(out))
        return -1;
    return 0;
}

/* ---- timed call (the single narrow timing region) --------------------------- */

static int timed_call(OQS_KEM *kem, int op, uint8_t *arg_a, uint8_t *arg_b, uint8_t *arg_c,
                      int memory_probe, call_result *res)
{
    uint64_t t0, t1, c0, c1;
    int rc;

    memset(res, 0, sizeof(*res));
    t0 = pqb_monotonic_ns();
    c0 = pqb_cpu_ns();

    if (memory_probe) {
        if (!pqb_memcount_begin()) {
            res->mem_hook_error = 1;
            return -1;
        }
    }

    /* Only the liboqs KEM call is inside the timed region. */
    switch (op) {
    case OP_KEYGEN:
        rc = (int)OQS_KEM_keypair(kem, arg_a, arg_b);
        break;
    case OP_ENCAPS:
        rc = (int)OQS_KEM_encaps(kem, arg_a, arg_b, arg_c);
        break;
    case OP_DECAPS:
        rc = (int)OQS_KEM_decaps(kem, arg_a, arg_b, arg_c);
        break;
    default:
        rc = (int)OQS_ERROR;
        break;
    }

    if (memory_probe) {
        if (!pqb_memcount_end(&res->heap)) {
            res->mem_hook_error = 1;
        } else {
            res->heap_valid = 1;
        }
    }

    c1 = pqb_cpu_ns();
    t1 = pqb_monotonic_ns();

    res->rc = rc;
    res->duration_ns = (t1 >= t0) ? (t1 - t0) : 0;
    res->cpu_ns = (c1 >= c0) ? (c1 - c0) : 0;
    return 0;
}

/* ---- validation self-test --------------------------------------------------- */

/* Returns 0 on success, -1 on failure (*exit_code set: 4 correctness, 3 env). */
static int run_self_test(const cfg *c, algo_info *a, FILE *out,
                         int *exit_code, char *err, size_t errsz)
{
    uint8_t *pk = NULL, *sk = NULL, *ct = NULL, *ss1 = NULL, *ss2 = NULL;
    uint64_t t0 = 0, c0 = 0, t1 = 0, c1 = 0;
    int64_t dur = -1, cpu = -1;
    int timed = 0;
    int ok_kp = 0, ok_enc = 0, ok_dec = 0, ss_equal = 0, sizes_match = 0;
    int ok = 0;
    char local_err[256] = "";
    int rc;

    a->executed = 1;
    a->validation_run = 1;
    a->validation_ok = 0;
    a->v_keypair_ok = 0;
    a->v_encaps_ok = 0;
    a->v_decaps_ok = 0;
    a->v_ss_equal = 0;
    a->v_sizes_match = 0;
    local_err[0] = '\0';

    sizes_match = (a->pk_len > 0 && a->sk_len > 0 && a->ct_len > 0 && a->ss_len > 0
                   && a->pk_len == a->kem->length_public_key
                   && a->sk_len == a->kem->length_secret_key
                   && a->ct_len == a->kem->length_ciphertext
                   && a->ss_len == a->kem->length_shared_secret);
    a->v_sizes_match = sizes_match;

    pk = (uint8_t *)malloc(a->pk_len);
    sk = (uint8_t *)malloc(a->sk_len);
    ct = (uint8_t *)malloc(a->ct_len);
    ss1 = (uint8_t *)malloc(a->ss_len);
    ss2 = (uint8_t *)malloc(a->ss_len);
    if (pk == NULL || sk == NULL || ct == NULL || ss1 == NULL || ss2 == NULL) {
        set_err(local_err, sizeof(local_err), "self-test buffer allocation failed");
        *exit_code = PQB_EXIT_ENV;
        goto finish;
    }

    t0 = pqb_monotonic_ns();
    c0 = pqb_cpu_ns();
    timed = 1;

    rc = (int)OQS_KEM_keypair(a->kem, pk, sk);
    if (rc != OQS_SUCCESS) {
        set_err(local_err, sizeof(local_err), "self-test keypair failed (OQS_STATUS=%d)", rc);
        *exit_code = PQB_EXIT_CORRECTNESS;
        goto finish;
    }
    ok_kp = 1;

    rc = (int)OQS_KEM_encaps(a->kem, ct, ss1, pk);
    if (rc != OQS_SUCCESS) {
        set_err(local_err, sizeof(local_err), "self-test encaps failed (OQS_STATUS=%d)", rc);
        *exit_code = PQB_EXIT_CORRECTNESS;
        goto finish;
    }
    ok_enc = 1;

    rc = (int)OQS_KEM_decaps(a->kem, ss2, ct, sk);
    if (rc != OQS_SUCCESS) {
        set_err(local_err, sizeof(local_err), "self-test decaps failed (OQS_STATUS=%d)", rc);
        *exit_code = PQB_EXIT_CORRECTNESS;
        goto finish;
    }
    ok_dec = 1;

    ss_equal = (memcmp(ss1, ss2, a->ss_len) == 0);
    if (!ss_equal) {
        set_err(local_err, sizeof(local_err), "self-test shared-secret mismatch (encaps ss != decaps ss)");
        *exit_code = PQB_EXIT_CORRECTNESS;
        goto finish;
    }
    if (!sizes_match) {
        set_err(local_err, sizeof(local_err), "self-test size validation failed");
        *exit_code = PQB_EXIT_CORRECTNESS;
        goto finish;
    }

finish:
    if (timed) {
        t1 = pqb_monotonic_ns();
        c1 = pqb_cpu_ns();
        dur = (t1 >= t0) ? (int64_t)(t1 - t0) : 0;
        cpu = (c1 >= c0) ? (int64_t)(c1 - c0) : 0;
    }
    ok = ok_kp && ok_enc && ok_dec && ss_equal && sizes_match && local_err[0] == '\0';
    a->v_keypair_ok = ok_kp;
    a->v_encaps_ok = ok_enc;
    a->v_decaps_ok = ok_dec;
    a->v_ss_equal = ss_equal;
    a->validation_ok = ok;
    a->validation_duration_ns = dur;
    a->validation_cpu_ns = cpu;
    set_err(a->validation_error, sizeof(a->validation_error), "%s", local_err);

    if (emit_validation(out, c, a, dur, cpu, ok, ok ? NULL : local_err,
                        ok_kp, ok_enc, ok_dec, ss_equal, sizes_match,
                        c->memory_probe) != 0) {
        set_err(local_err, sizeof(local_err), "JSONL write failed while emitting validation record");
        *exit_code = PQB_EXIT_ENV;
        ok = 0;
    }

    free(pk);
    free(sk);
    free(ct);
    free(ss1);
    free(ss2);

    if (ok)
        return 0;
    if (*exit_code == 0)
        *exit_code = PQB_EXIT_CORRECTNESS;
    set_err(err, errsz, "%s", local_err[0] != '\0' ? local_err : "validation self-test failed");
    return -1;
}

/* ---- generic operation runner ---------------------------------------------- */

/*
 * Runs warmup + measured samples for one operation of one algorithm.  Returns 0
 * on success; on failure returns -1 after emitting a failed sample (when
 * possible), setting *exit_code and `err`.
 */
static int run_operation(const cfg *c, algo_info *a, int op, FILE *out,
                         int *exit_code, char *err, size_t errsz)
{
    op_stats *st = &a->ops[op];
    const uint64_t total = c->warmup + c->iterations;
    uint64_t budget_ns = 0;
    uint8_t *pk = NULL, *sk = NULL, *ct = NULL, *ss = NULL, *ss2 = NULL;
    uint8_t *ct_batch = NULL, *exp_batch = NULL, *ct_lazy = NULL, *exp_lazy = NULL;
    uint64_t batch_n = 0;
    uint64_t warmup_done = 0, warmup_total_ns = 0, warmup_wall_ns = 0;
    uint64_t n_measured = 0, n_verified = 0;
    uint64_t measure_start = 0, elapsed = 0;
    uint64_t op_loop_start;
    int budget_exhausted = 0;
    int rc_ret = 0;
    int failed = 0;
    char fail_msg[256] = "";
    uint64_t idx;

    memset(st, 0, sizeof(*st));
    st->ran = 1;
    st->warmup_requested = c->warmup;
    st->iterations_cap = c->iterations;
    st->verification_disabled = c->no_verify;
    st->budget_applied = !c->memory_probe;
    st->time_budget_s = c->memory_probe ? 0.0 : c->time_budget;
    if (!c->memory_probe)
        budget_ns = seconds_to_ns(c->time_budget);

    /* All buffers are allocated before any clock starts and, in memory-probe
     * mode, before marker_begin(): only the liboqs call is accounted. */
    pk = (uint8_t *)malloc(a->pk_len);
    sk = (uint8_t *)malloc(a->sk_len);
    ct = (uint8_t *)malloc(a->ct_len);
    ss = (uint8_t *)malloc(a->ss_len);
    ss2 = (uint8_t *)malloc(a->ss_len);
    if (pk == NULL || sk == NULL || ct == NULL || ss == NULL || ss2 == NULL) {
        set_err(fail_msg, sizeof(fail_msg), "%s setup buffer allocation failed", op_names[op]);
        *exit_code = PQB_EXIT_ENV;
        goto setup_fail;
    }

    /* Per-operation setup outside timing. */
    if (op == OP_ENCAPS || op == OP_DECAPS) {
        int rc = (int)OQS_KEM_keypair(a->kem, pk, sk);
        if (rc != OQS_SUCCESS) {
            set_err(fail_msg, sizeof(fail_msg), "%s setup keypair failed (OQS_STATUS=%d)", op_names[op], rc);
            *exit_code = PQB_EXIT_CORRECTNESS;
            goto setup_fail;
        }
    }
    if (op == OP_DECAPS) {
        uint64_t denom = (uint64_t)a->ct_len + (uint64_t)a->ss_len;
        uint64_t cap = (denom > 0) ? (DECAPS_PRECOMPUTE_BYTES / denom) : 0;
        if (cap < 1)
            cap = 1;
        if (cap > DECAPS_PRECOMPUTE_MAX)
            cap = DECAPS_PRECOMPUTE_MAX;
        batch_n = (total < cap) ? total : cap;

        if (batch_n > 0 && (uint64_t)a->ct_len > SIZE_MAX / batch_n) {
            set_err(fail_msg, sizeof(fail_msg), "decaps precompute size overflow");
            *exit_code = PQB_EXIT_ENV;
            goto setup_fail;
        }
        ct_batch = (uint8_t *)malloc((size_t)batch_n * a->ct_len);
        exp_batch = (uint8_t *)malloc((size_t)batch_n * a->ss_len);
        if (total > batch_n) {
            ct_lazy = (uint8_t *)malloc(a->ct_len);
            exp_lazy = (uint8_t *)malloc(a->ss_len);
        }
        if (ct_batch == NULL || exp_batch == NULL
            || (total > batch_n && (ct_lazy == NULL || exp_lazy == NULL))) {
            set_err(fail_msg, sizeof(fail_msg), "%s setup precompute allocation failed", op_names[op]);
            *exit_code = PQB_EXIT_ENV;
            goto setup_fail;
        }
        for (idx = 0; idx < batch_n; idx++) {
            int rc = (int)OQS_KEM_encaps(a->kem,
                                         ct_batch + (size_t)idx * a->ct_len,
                                         exp_batch + (size_t)idx * a->ss_len, pk);
            if (rc != OQS_SUCCESS) {
                set_err(fail_msg, sizeof(fail_msg),
                        "%s setup encaps failed for sample %" PRIu64 " (OQS_STATUS=%d)",
                        op_names[op], idx, rc);
                *exit_code = PQB_EXIT_CORRECTNESS;
                goto setup_fail;
            }
        }
    }

    op_loop_start = pqb_monotonic_ns();
    for (idx = 0; idx < total; idx++) {
        int is_warmup = (idx < c->warmup);
        uint64_t sample_index = is_warmup ? idx : (idx - c->warmup);
        const char *phase = is_warmup ? "warmup" : "measure";
        call_result cr;
        const uint8_t *ct_ptr = NULL;
        const uint8_t *exp_ptr = NULL;
        uint8_t *arg_a = NULL, *arg_b = NULL, *arg_c = NULL;
        int64_t duration = -1, cpu = -1;
        int ok = 0, verified = 0, ss_equal = -1;
        int stop_after = 0, stop_budget = 0;
        int sample_failed = 0;
        char sample_err[256] = "";
        uint64_t rss = 0;
        int rc_call;

        if (!is_warmup && idx == c->warmup) {
            /* Warmup is excluded from the measured-phase budget. */
            measure_start = pqb_monotonic_ns();
            warmup_wall_ns = (measure_start >= op_loop_start) ? (measure_start - op_loop_start) : 0;
        }

        /* Per-sample decaps input preparation (outside timing): first
         * `batch_n` pairs were precomputed before the loop; later ones are
         * generated lazily here when the memory cap was exceeded. */
        if (op == OP_DECAPS) {
            if (idx < batch_n) {
                ct_ptr = ct_batch + (size_t)idx * a->ct_len;
                exp_ptr = exp_batch + (size_t)idx * a->ss_len;
            } else {
                int rc = (int)OQS_KEM_encaps(a->kem, ct_lazy, exp_lazy, pk);
                if (rc != OQS_SUCCESS) {
                    set_err(sample_err, sizeof(sample_err),
                            "%s setup encaps failed for sample %" PRIu64 " (OQS_STATUS=%d)",
                            op_names[op], idx, rc);
                    *exit_code = PQB_EXIT_CORRECTNESS;
                    if (emit_sample(out, c, a, op, phase, sample_index, -1, -1, 0,
                                    sample_err, 0, -1, 0, NULL,
                                    c->memory_probe, c->memory_probe ? pqb_rss_kib() : 0) != 0) {
                        *exit_code = PQB_EXIT_ENV;
                    }
                    set_err(fail_msg, sizeof(fail_msg), "%s", sample_err);
                    failed = 1;
                    rc_ret = -1;
                    goto loop_done;
                }
                ct_ptr = ct_lazy;
                exp_ptr = exp_lazy;
            }
        }

        if (op == OP_KEYGEN) {
            arg_a = pk;
            arg_b = sk;
        } else if (op == OP_ENCAPS) {
            arg_a = ct;
            arg_b = ss;
            arg_c = pk;
        } else {
            arg_a = ss;
            arg_b = (uint8_t *)ct_ptr;
            arg_c = sk;
        }

        rc_call = timed_call(a->kem, op, arg_a, arg_b, arg_c, c->memory_probe, &cr);
        if (rc_call != 0) {
            set_err(sample_err, sizeof(sample_err), "libmemcount marker begin failed");
            *exit_code = PQB_EXIT_ENV;
            if (emit_sample(out, c, a, op, phase, sample_index, -1, -1, 0,
                            sample_err, 0, -1, 0, NULL, c->memory_probe,
                            c->memory_probe ? pqb_rss_kib() : 0) != 0) {
                /* stream error already fatal */
            }
            set_err(fail_msg, sizeof(fail_msg), "%s", sample_err);
            failed = 1;
            rc_ret = -1;
            goto loop_done;
        }

        duration = (int64_t)cr.duration_ns;
        cpu = (int64_t)cr.cpu_ns;

        if (cr.mem_hook_error) {
            /* The KEM call ran, but heap accounting failed; mark the run failed
             * and emit a failed record (timing fields are null on failure, as
             * documented in docs/SCHEMA.md). */
            set_err(sample_err, sizeof(sample_err), "libmemcount marker_end failed");
            *exit_code = PQB_EXIT_ENV;
            if (emit_sample(out, c, a, op, phase, sample_index, -1, -1, 0,
                            sample_err, 0, -1, 0, NULL, c->memory_probe,
                            c->memory_probe ? pqb_rss_kib() : 0) != 0) {
                *exit_code = PQB_EXIT_ENV;
            }
            set_err(fail_msg, sizeof(fail_msg), "%s", sample_err);
            failed = 1;
            rc_ret = -1;
            goto loop_done;
        }

        /* rss_kib: process VmRSS sampled immediately after the marker window
         * (buffers still allocated, before verification). */
        if (c->memory_probe)
            rss = pqb_rss_kib();

        if (cr.rc != OQS_SUCCESS) {
            set_err(sample_err, sizeof(sample_err), "%s call failed (OQS_STATUS=%d)",
                    op_names[op], cr.rc);
            ok = 0;
            sample_failed = 1;
        } else {
            ok = 1;
            if (!c->no_verify) {
                verified = 1;
                ss_equal = 0;
                if (op == OP_KEYGEN) {
                    int rc1 = (int)OQS_KEM_encaps(a->kem, ct, ss, pk);
                    if (rc1 != OQS_SUCCESS) {
                        set_err(sample_err, sizeof(sample_err),
                                "keygen verification encaps failed (OQS_STATUS=%d)", rc1);
                        ok = 0;
                        sample_failed = 1;
                    } else {
                        int rc2 = (int)OQS_KEM_decaps(a->kem, ss2, ct, sk);
                        if (rc2 != OQS_SUCCESS) {
                            set_err(sample_err, sizeof(sample_err),
                                    "keygen verification decaps failed (OQS_STATUS=%d)", rc2);
                            ok = 0;
                            sample_failed = 1;
                        } else {
                            ss_equal = (memcmp(ss, ss2, a->ss_len) == 0);
                            if (!ss_equal) {
                                set_err(sample_err, sizeof(sample_err),
                                        "keygen verification shared-secret mismatch");
                                ok = 0;
                                sample_failed = 1;
                            }
                        }
                    }
                } else if (op == OP_ENCAPS) {
                    int rc2 = (int)OQS_KEM_decaps(a->kem, ss2, ct, sk);
                    if (rc2 != OQS_SUCCESS) {
                        set_err(sample_err, sizeof(sample_err),
                                "encaps verification decaps failed (OQS_STATUS=%d)", rc2);
                        ok = 0;
                        sample_failed = 1;
                    } else {
                        ss_equal = (memcmp(ss, ss2, a->ss_len) == 0);
                        if (!ss_equal) {
                            set_err(sample_err, sizeof(sample_err),
                                    "encaps verification shared-secret mismatch");
                            ok = 0;
                            sample_failed = 1;
                        }
                    }
                } else {
                    ss_equal = (memcmp(ss, exp_ptr, a->ss_len) == 0);
                    if (!ss_equal) {
                        set_err(sample_err, sizeof(sample_err),
                                "decaps shared-secret mismatch against expected shared secret");
                        ok = 0;
                        sample_failed = 1;
                    }
                }
                if (verified && ss_equal)
                    n_verified++;
            }
        }

        /* Adaptive stop decision for the measured phase: the iterations cap
         * wins over the time budget (budget_exhausted only when the budget
         * stopped sampling before the cap). */
        if (!is_warmup && ok) {
            n_measured++;
            elapsed = pqb_monotonic_ns() - measure_start;
            if (n_measured >= c->iterations) {
                stop_after = 1;
                stop_budget = 0;
            } else if (!c->memory_probe && elapsed >= budget_ns) {
                stop_after = 1;
                stop_budget = 1;
                budget_exhausted = 1;
            }
        }

        /* Warmup accounting: every warmup sample that ran counts, including a
         * failed one (the run stops immediately afterwards). */
        if (is_warmup) {
            warmup_done++;
            warmup_total_ns += cr.duration_ns;
        }

        /* Failed samples carry null timing fields (docs/SCHEMA.md); the
         * measured call duration is only reported for ok samples. */
        if (emit_sample(out, c, a, op, phase, sample_index,
                        ok ? duration : -1, ok ? cpu : -1,
                        ok, ok ? NULL : sample_err, verified, ss_equal,
                        stop_budget,
                        (c->memory_probe && cr.heap_valid) ? &cr.heap : NULL,
                        c->memory_probe, rss) != 0) {
            set_err(sample_err, sizeof(sample_err), "JSONL write failed");
            set_err(fail_msg, sizeof(fail_msg), "%s", sample_err);
            *exit_code = PQB_EXIT_ENV;
            failed = 1;
            rc_ret = -1;
            goto loop_done;
        }

        if (sample_failed) {
            set_err(fail_msg, sizeof(fail_msg), "%s", sample_err);
            *exit_code = PQB_EXIT_CORRECTNESS;
            failed = 1;
            rc_ret = -1;
            goto loop_done;
        }
        if (stop_after)
            break;
    }

loop_done:
    if (warmup_wall_ns == 0 && warmup_done > 0) {
        uint64_t now = pqb_monotonic_ns();
        warmup_wall_ns = (now >= op_loop_start) ? (now - op_loop_start) : 0;
    }
    st->warmup_completed = warmup_done;
    st->warmup_total_ns = warmup_total_ns;
    st->warmup_wall_ns = warmup_wall_ns;
    st->n = n_measured;
    st->verified_samples = n_verified;
    st->budget_exhausted = budget_exhausted;
    if (measure_start != 0)
        st->elapsed_measure_ns = pqb_monotonic_ns() - measure_start;
    else
        st->elapsed_measure_ns = 0;
    if (failed)
        set_err(st->error, sizeof(st->error), "%s", fail_msg);
    goto cleanup;

setup_fail:
    /* Setup failed before any sample could run: emit a failed record so the
     * failure is visible in raw JSONL, then abort the run. */
    if (emit_sample(out, c, a, op, (c->warmup > 0) ? "warmup" : "measure", 0,
                    -1, -1, 0, fail_msg, 0, -1, 0, NULL, c->memory_probe,
                    c->memory_probe ? pqb_rss_kib() : 0) != 0) {
        if (*exit_code == 0)
            *exit_code = PQB_EXIT_ENV;
    }
    st->warmup_completed = 0;
    st->warmup_total_ns = 0;
    st->n = 0;
    st->verified_samples = 0;
    st->budget_exhausted = 0;
    st->elapsed_measure_ns = 0;
    set_err(st->error, sizeof(st->error), "%s", fail_msg);
    failed = 1;
    rc_ret = -1;

cleanup:
    free(pk);
    free(sk);
    free(ct);
    free(ss);
    free(ss2);
    free(ct_batch);
    free(exp_batch);
    free(ct_lazy);
    free(exp_lazy);

    if (rc_ret != 0) {
        if (*exit_code == 0)
            *exit_code = PQB_EXIT_CORRECTNESS;
        set_err(err, errsz, "%s", fail_msg[0] != '\0' ? fail_msg : "operation failed");
    }
    return rc_ret;
}

static int execute_algo(const cfg *c, algo_info *a, run_state *rs, FILE *out,
                        int *exit_code, char *err, size_t errsz)
{
    int op;
    int rc;

    a->executed = 1;
    rs->executed_algos++;

    /* Diagnostics go to stderr; stdout is reserved for --list / JSONL ("-"). */
    fprintf(stderr,
            "kem_bench: algorithm=%s pk=%zu sk=%zu ct=%zu ss=%zu mode=%s\n",
            a->name, a->pk_len, a->sk_len, a->ct_len, a->ss_len,
            c->memory_probe ? "memory_probe" : (c->self_test ? "self_test" : "timing"));

    rc = run_self_test(c, a, out, exit_code, err, errsz);
    if (rc != 0)
        return -1;
    if (c->self_test)
        return 0;

    for (op = 0; op < OP_COUNT; op++) {
        if ((c->op_mask & OP_BIT(op)) == 0)
            continue;
        rc = run_operation(c, a, op, out, exit_code, err, errsz);
        if (rc != 0)
            return -1;
        if (a->ops[op].budget_exhausted)
            rs->any_budget_exhausted = 1;
    }
    return 0;
}

/* ---- process metadata details ---------------------------------------------- */

static const char *mode_name(const cfg *c)
{
    if (c->memory_probe)
        return "memory_probe";
    if (c->self_test)
        return "self_test";
    return "timing";
}

static void write_sizes_json(FILE *m, const algo_info *a)
{
    fprintf(m,
            "{\"public_key_bytes\":%zu,\"secret_key_bytes\":%zu,"
            "\"ciphertext_bytes\":%zu,\"shared_secret_bytes\":%zu}",
            a->pk_len, a->sk_len, a->ct_len, a->ss_len);
}

static void write_operations_json(FILE *m, const algo_info *a)
{
    int op, first = 1;
    fputs("[", m);
    for (op = 0; op < OP_COUNT; op++) {
        const op_stats *st = &a->ops[op];
        if (!st->ran)
            continue;
        if (!first)
            fputs(",", m);
        first = 0;
        fputs("{\"operation\":", m);
        pqb_json_string(m, op_names[op]);
        fprintf(m,
                ",\"warmup_requested\":%" PRIu64 ",\"warmup_completed\":%" PRIu64
                ",\"warmup_total_ns\":%" PRIu64 ",\"warmup_wall_ns\":%" PRIu64
                ",\"n\":%" PRIu64 ",\"iterations_cap\":%" PRIu64,
                st->warmup_requested, st->warmup_completed, st->warmup_total_ns,
                st->warmup_wall_ns,
                st->n, st->iterations_cap);
        fputs(",\"time_budget_s\":", m);
        if (st->budget_applied)
            fprintf(m, "%.9g", st->time_budget_s);
        else
            fputs("null", m);
        fputs(",\"budget_exhausted\":", m);
        fputs(st->budget_exhausted ? "true" : "false", m);
        fprintf(m, ",\"elapsed_measure_ns\":%" PRIu64, st->elapsed_measure_ns);
        fputs(",\"verification\":", m);
        pqb_json_string(m, st->verification_disabled ? "disabled" : "per_sample");
        fprintf(m, ",\"verified_samples\":%" PRIu64, st->verified_samples);
        fputs(",\"error\":", m);
        pqb_json_string(m, st->error[0] != '\0' ? st->error : NULL);
        fputs("}", m);
    }
    fputs("]", m);
}

static char *build_details_json(const cfg *c, const run_state *rs)
{
    char *buf = NULL;
    size_t len = 0;
    FILE *m = open_memstream(&buf, &len);
    const char *top_alg = NULL;
    const algo_info *single = NULL;
    int i;
    int single_requested = (c->single_algorithm != 0);
    int mem_avail = pqb_memcount_available();

    if (m == NULL)
        return NULL;

    if (rs->n_algos == 1)
        single = &rs->algos[0];
    if (single != NULL)
        top_alg = single->name;
    else if (single_requested && rs->have_requested_single)
        top_alg = rs->requested_single;

    fputs("{\"harness_version\":", m);
    pqb_json_string(m, KEM_BENCH_VERSION);
    fputs(",\"liboqs_version\":", m);
    pqb_json_string(m, OQS_VERSION_TEXT);
    fputs(",\"mode\":", m);
    pqb_json_string(m, mode_name(c));
    fputs(",\"algorithm\":", m);
    pqb_json_string(m, top_alg);
    fputs(",\"algorithms\":[", m);
    if (rs->n_algos > 0) {
        for (i = 0; i < rs->n_algos; i++) {
            if (i > 0)
                fputs(",", m);
            pqb_json_string(m, rs->algos[i].name);
        }
    } else if (single_requested && rs->have_requested_single) {
        pqb_json_string(m, rs->requested_single);
    }
    fputs("],\"single_algorithm\":", m);
    fputs(single_requested ? "true" : "false", m);
    fputs(",\"group\":", m);
    pqb_json_string(m, c->group);
    fputs(",\"family\":", m);
    pqb_json_string(m, c->family);
    fputs(",\"category\":", m);
    pqb_json_string(m, c->category);
    fputs(",\"classical_component\":", m);
    pqb_json_string(m, c->classical_component);
    fputs(",\"scenario\":", m);
    pqb_json_string(m, c->scenario);
    fputs(",\"rss_valid\":", m);
    fputs((single_requested && rs->n_algos == 1) ? "true" : "false", m);
    fputs(",\"executed_algorithms\":", m);
    fprintf(m, "%d", rs->executed_algos);
    fputs(",\"budget_exhausted\":", m);
    fputs(rs->any_budget_exhausted ? "true" : "false", m);

    fputs(",\"sizes\":", m);
    if (single != NULL)
        write_sizes_json(m, single);
    else
        fputs("null", m);

    fputs(",\"operations_requested\":[", m);
    {
        int first = 1;
        int op;
        for (op = 0; op < OP_COUNT; op++) {
            /* --self-test always exercises keygen, encaps and decaps. */
            if (!c->self_test && (c->op_mask & OP_BIT(op)) == 0)
                continue;
            if (!first)
                fputs(",", m);
            first = 0;
            pqb_json_string(m, op_names[op]);
        }
    }
    fputs("]", m);

    fputs(",\"operations\":", m);
    if (single != NULL && single->executed && !c->self_test)
        write_operations_json(m, single);
    else
        fputs("null", m);

    fputs(",\"per_algorithm\":[", m);
    for (i = 0; i < rs->n_algos; i++) {
        const algo_info *a = &rs->algos[i];
        if (i > 0)
            fputs(",", m);
        fputs("{\"algorithm\":", m);
        pqb_json_string(m, a->name);
        fputs(",\"executed\":", m);
        fputs(a->executed ? "true" : "false", m);
        fputs(",\"alg_version\":", m);
        pqb_json_string(m, a->alg_version);
        fprintf(m, ",\"claimed_nist_level\":%u", a->claimed_nist_level);
        fputs(",\"ind_cca\":", m);
        fputs(a->ind_cca ? "true" : "false", m);
        fputs(",\"sizes\":", m);
        write_sizes_json(m, a);
        fputs(",\"validation\":", m);
        if (a->validation_run) {
            fputs("{\"ok\":", m);
            fputs(a->validation_ok ? "true" : "false", m);
            fputs(",\"duration_ns\":", m);
            if (a->validation_duration_ns < 0)
                fputs("null", m);
            else
                fprintf(m, "%" PRId64, a->validation_duration_ns);
            fputs(",\"cpu_ns\":", m);
            if (a->validation_cpu_ns < 0)
                fputs("null", m);
            else
                fprintf(m, "%" PRId64, a->validation_cpu_ns);
            fputs(",\"checks\":{", m);
            fprintf(m,
                    "\"keypair_ok\":%s,\"encaps_ok\":%s,\"decaps_ok\":%s,"
                    "\"ss_equal\":%s,\"sizes_match\":%s}",
                    a->v_keypair_ok ? "true" : "false",
                    a->v_encaps_ok ? "true" : "false",
                    a->v_decaps_ok ? "true" : "false",
                    a->v_ss_equal ? "true" : "false",
                    a->v_sizes_match ? "true" : "false");
            fputs(",\"error\":", m);
            pqb_json_string(m, a->validation_error[0] != '\0' ? a->validation_error : NULL);
            fputs("}", m);
        } else {
            fputs("null", m);
        }
        fputs(",\"operations\":", m);
        write_operations_json(m, a);
        fputs("}", m);
    }
    fputs("]", m);

    fputs(",\"verification\":", m);
    pqb_json_string(m, c->no_verify ? "disabled" : "per_sample");
    fputs(",\"validation_always_verified\":true", m);
    fputs(",\"seed_file\":", m);
    pqb_json_string(m, c->seed_file);
    fputs(",\"seed_file_ignored\":", m);
    fputs(c->seed_file != NULL ? "true" : "false", m);

    fputs(",\"memory_hook\":{\"required\":", m);
    fputs(c->memory_probe ? "true" : "false", m);
    fputs(",\"available\":", m);
    fputs(mem_avail ? "true" : "false", m);
    fputs(",\"semantics\":", m);
    pqb_json_string(m, "LD_PRELOAD libmemcount; glibc malloc_usable_size usable heap bytes; single-threaded; markers wrap only the OQS_KEM_* call; buffers allocated before marker begin; see src/memcount/memcount.h and docs/METHODOLOGY.md");
    fputs("}", m);

    if (c->memory_probe) {
        fputs(",\"memory_probe\":{\"window\":\"memcount_marker_begin/end around only the OQS_KEM_* call\","
              "\"buffers\":\"allocated before marker begin\","
              "\"verification\":\"after marker end\","
              "\"rss_kib\":\"VmRSS sampled immediately after marker_end\","
              "\"aggregation\":\"phase=measure, ok=true, timing_instrumented=true\"}", m);
    }

    fputs(",\"timing\":{\"wall_clock\":\"CLOCK_MONOTONIC_RAW\","
          "\"cpu_clock\":\"CLOCK_PROCESS_CPUTIME_ID\","
          "\"boundary\":\"only the OQS_KEM_* call; caller buffers allocated before the clock starts; verification outside timing\","
          "\"budget_scope\":\"wall clock of the measured phase per operation including verification and JSONL emission; warmup excluded; at least one measured sample\"}", m);
    fputs(",\"randomness\":{\"source\":\"liboqs default OQS_randombytes; no reseeding or replacement\","
          "\"in_timing\":\"keygen and encaps randomness is included in the timed call\"}", m);
    fputs(",\"decaps_precompute\":{\"memory_cap_bytes\":", m);
    fprintf(m, "%" PRIu64, (uint64_t)DECAPS_PRECOMPUTE_BYTES);
    fputs(",\"max_samples\":", m);
    fprintf(m, "%" PRIu64, (uint64_t)DECAPS_PRECOMPUTE_MAX);
    fputs(",\"note\":\"(ct, expected_ss) pairs precomputed before the measurement loop up to the cap; remaining pairs generated lazily just before each timed call, outside timing\"}", m);
    fputs("}", m);

    if (fclose(m) != 0)
        return buf;
    return buf;
}

/* ---- main ------------------------------------------------------------------- */

int main(int argc, char **argv)
{
    cfg c;
    run_state rs;
    pqb_process_ctx pctx;
    int pctx_begun = 0;
    FILE *out = NULL;
    int out_is_stdout = 0;
    int exit_code = PQB_EXIT_OK;
    char error_buf[MAX_ERR_LEN] = "";
    char err[MAX_ERR_LEN] = "";
    const char *prog = base_name((argc > 0) ? argv[0] : NULL);
    int i;

    memset(&rs, 0, sizeof(rs));

    if (parse_args(argc, argv, &c, err, sizeof(err)) != 0) {
        fprintf(stderr, "kem_bench: %s\n", err);
        fprintf(stderr, "Try 'kem_bench --help' for usage.\n");
        return PQB_EXIT_USAGE;
    }
    if (c.help) {
        print_help();
        return PQB_EXIT_OK;
    }
    if (c.version) {
        print_version();
        return PQB_EXIT_OK;
    }
    if (c.list)
        return print_list();

    if (c.algorithm != NULL) {
        if (split_algorithm_names(&rs, c.algorithm, err, sizeof(err)) != 0) {
            fprintf(stderr, "kem_bench: %s\n", err);
            return PQB_EXIT_USAGE;
        }
    }
    if (c.single_algorithm) {
        if (rs.n_requested != 1) {
            fprintf(stderr,
                    "kem_bench: --single-algorithm requires exactly one --algorithm NAME "
                    "(got %d)\n", rs.n_requested);
            return PQB_EXIT_USAGE;
        }
        if (copy_path(rs.requested_single, sizeof(rs.requested_single), rs.requested_names[0]) == 0)
            rs.have_requested_single = 1;
    }

    rs.algos = (algo_info *)calloc(MAX_ALGORITHMS, sizeof(algo_info));
    if (rs.algos == NULL) {
        fprintf(stderr, "kem_bench: out of memory allocating algorithm table\n");
        return PQB_EXIT_ENV;
    }

    if (resolve_paths(&c, &rs, err, sizeof(err)) != 0) {
        set_err(error_buf, sizeof(error_buf), "%s", err);
        exit_code = PQB_EXIT_USAGE;
        goto finish;
    }

    if (strcmp(rs.jsonl_path, "-") == 0) {
        out = stdout;
        out_is_stdout = 1;
    } else {
        out = fopen(rs.jsonl_path, "w");
        if (out == NULL) {
            set_err(error_buf, sizeof(error_buf), "cannot open --jsonl '%s': %s",
                    rs.jsonl_path, strerror(errno));
            exit_code = PQB_EXIT_USAGE;
            goto finish;
        }
    }

    /* Resolve/validate selected algorithms and create OQS_KEM objects.  This is
     * liboqs initialization; the process RSS baseline is captured afterwards. */
    if (build_algorithm_list(&c, &rs, err, sizeof(err)) != 0) {
        set_err(error_buf, sizeof(error_buf), "%s", err);
        exit_code = PQB_EXIT_ENV;
        goto finish;
    }

    if (pqb_process_begin(&pctx, argc, argv, "kem", "single",
                          c.run_id, c.profile, c.environment_class,
                          c.tool_version, prog,
                          rs.process_path[0] != '\0' ? rs.process_path : NULL,
                          (c.single_algorithm && rs.n_algos == 1) ? 1 : 0) != 0) {
        set_err(error_buf, sizeof(error_buf), "failed to capture process baseline metadata");
        exit_code = PQB_EXIT_ENV;
        goto finish;
    }
    pctx_begun = 1;

    if (c.memory_probe && !pqb_memcount_available()) {
        set_err(error_buf, sizeof(error_buf),
                "--memory-probe requires the libmemcount LD_PRELOAD hook, but its symbols "
                "were not found; rerun with LD_PRELOAD=<build>/bin/libmemcount.so");
        exit_code = PQB_EXIT_ENV;
        goto finish;
    }

    for (i = 0; i < rs.n_algos; i++) {
        char aerr[MAX_ERR_LEN] = "";
        int aexit = 0;
        if (execute_algo(&c, &rs.algos[i], &rs, out, &aexit, aerr, sizeof(aerr)) != 0) {
            exit_code = (aexit != 0) ? aexit : PQB_EXIT_CORRECTNESS;
            set_err(error_buf, sizeof(error_buf), "%s", aerr[0] != '\0' ? aerr : "algorithm failed");
            break;
        }
    }

finish:
    /* Close the JSONL output first and make sure it was flushed. */
    if (out != NULL) {
        if (fflush(out) != 0 || ferror(out)) {
            if (exit_code == PQB_EXIT_OK)
                exit_code = PQB_EXIT_ENV;
            if (error_buf[0] == '\0')
                set_err(error_buf, sizeof(error_buf), "failed to flush JSONL output");
        }
        if (!out_is_stdout) {
            if (fclose(out) != 0) {
                if (exit_code == PQB_EXIT_OK)
                    exit_code = PQB_EXIT_ENV;
                if (error_buf[0] == '\0')
                    set_err(error_buf, sizeof(error_buf), "failed to close JSONL output");
            }
        }
        out = NULL;
    }

    {
        char *details = build_details_json(&c, &rs);
        int prc = -1;
        if (!pctx_begun && rs.process_path[0] != '\0') {
            pqb_process_ctx ectx;
            if (pqb_process_begin(&ectx, argc, argv, "kem", "single",
                                  c.run_id, c.profile, c.environment_class,
                                  c.tool_version, prog, rs.process_path,
                                  (c.single_algorithm && rs.n_algos == 1) ? 1 : 0) == 0) {
                prc = pqb_process_end(&ectx, exit_code == PQB_EXIT_OK ? "ok" : "failed",
                                      exit_code, error_buf[0] != '\0' ? error_buf : NULL,
                                      details);
                pctx_begun = 1;
            }
        } else if (pctx_begun) {
            prc = pqb_process_end(&pctx, exit_code == PQB_EXIT_OK ? "ok" : "failed",
                                  exit_code, error_buf[0] != '\0' ? error_buf : NULL,
                                  details);
        }
        free(details);
        if (prc != 0 && rs.process_path[0] != '\0') {
            fprintf(stderr, "kem_bench: failed to write process JSON '%s'\n", rs.process_path);
            if (exit_code == PQB_EXIT_OK)
                exit_code = PQB_EXIT_ENV;
        }
    }

    if (exit_code != PQB_EXIT_OK && error_buf[0] != '\0')
        fprintf(stderr, "kem_bench: error: %s\n", error_buf);

    for (i = 0; i < rs.n_algos; i++) {
        free(rs.algos[i].name);
        if (rs.algos[i].kem != NULL)
            OQS_KEM_free(rs.algos[i].kem);
    }
    free(rs.algos);
    return exit_code;
}
