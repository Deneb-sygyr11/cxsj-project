/* SPDX-License-Identifier: MIT */
/*
 * libmemcount: LD_PRELOAD heap-allocation counting hook for the PQ KEM TLS
 * benchmark harnesses.
 *
 * Build: shared library libmemcount.so. Load with:
 *   LD_PRELOAD=/abs/path/libmemcount.so ./kem_bench --memory-probe ...
 * or
 *   LD_PRELOAD=/abs/path/libmemcount.so ./tls_bench ... --memory-probe
 *
 * Scope and limitations (also documented in docs/METHODOLOGY.md):
 *  - Interposes glibc heap calls (malloc, calloc, realloc, free, posix_memalign,
 *    aligned_alloc, memalign, valloc, pvalloc, reallocarray).  glibc 2.39 has
 *    no _FORTIFY_SOURCE allocation wrappers; there are no *_chk allocator
 *    symbols to interpose.  realloc is accounted as "release old usable size,
 *    allocate new usable size" (so alloc_count and free_count both advance by
 *    one for a successful non-NULL realloc; reallocarray follows realloc).
 *  - Accounts usable heap bytes reported by glibc malloc_usable_size(); it does
 *    not count stack, static storage, thread stacks, or direct mmap/munmap
 *    allocations made outside the allocator (e.g. OpenSSL secure heap).
 *  - Allocations made inside libc through hidden aliases (e.g. strdup, asprintf,
 *    stdio buffers) bypass LD_PRELOAD interposition and are not counted.  A
 *    free() of such an untracked pointer is clamped at zero, so the live
 *    counter can never underflow; in the KEM/TLS operation windows the traced
 *    call paths allocate through the public malloc family (liboqs and OpenSSL
 *    CRYPTO_malloc), so observed allocation totals are complete in practice.
 *  - Designed for the single-threaded benchmark processes. It uses mutex-free
 *    counters and is not a general-purpose multithreaded profiler.
 *  - Counter start/end is controlled by markers so that harness setup,
 *    certificate loading, logging and file I/O are excluded from a single
 *    operation's accounting.
 *  - Interposition changes allocation timing; memory-probe runs must not be
 *    used for latency statistics (the harness marks timing_instrumented=true).
 *
 * The harness resolves these symbols with dlsym(RTLD_DEFAULT, ...) so it also
 * runs unchanged when the hook is not preloaded (memcount_available() == 0).
 */
#ifndef PQB_MEMCOUNT_H
#define PQB_MEMCOUNT_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct pqb_memcount_snapshot_st {
    uint64_t baseline_bytes;      /* live heap bytes at marker_begin */
    uint64_t peak_bytes;          /* maximum live heap bytes during window */
    uint64_t peak_delta_bytes;    /* peak_bytes - baseline_bytes */
    uint64_t alloc_bytes_total;   /* sum of usable bytes allocated in window */
    uint64_t free_bytes_total;    /* sum of usable bytes freed in window */
    uint64_t alloc_count;         /* allocation calls in window */
    uint64_t free_count;          /* free calls in window */
    uint64_t live_bytes_after;    /* live heap bytes at marker_end */
} pqb_memcount_snapshot;

/* Non-zero when the hook is loaded. */
int memcount_available(void);

/* Start a measurement window: reset counters and record baseline live bytes. */
void memcount_marker_begin(void);

/* End the window, stop counting, and fill *out (must be non-NULL). */
void memcount_marker_end(pqb_memcount_snapshot *out);

/* Current total live heap bytes (for diagnostics; not window scoped). */
uint64_t memcount_live_bytes(void);

#ifdef __cplusplus
}
#endif

#endif /* PQB_MEMCOUNT_H */
