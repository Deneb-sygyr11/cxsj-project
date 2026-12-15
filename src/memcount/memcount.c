/* SPDX-License-Identifier: MIT */
/*
 * libmemcount: LD_PRELOAD heap-allocation counting hook.
 *
 * Interposes the glibc allocation entry points and maintains:
 *   - a cumulative counter of live usable heap bytes (malloc_usable_size) for
 *     the whole process after this library is loaded, and
 *   - window-scoped counters reset by memcount_marker_begin() and returned by
 *     memcount_marker_end(): baseline, peak, peak delta, allocated/freed usable
 *     bytes and call counts, live bytes after.
 *
 * Design notes
 * ------------
 *  - All real entry points are resolved with dlsym(RTLD_NEXT, ...).  Until the
 *    constructor has resolved them, and if a symbol cannot be resolved, the
 *    wrappers call glibc's non-interposable __libc_* entry points directly
 *    (declared below).  That makes the library safe if dlsym() itself allocates
 *    via calloc/malloc during load: there is no recursion through a NULL
 *    pointer.
 *  - glibc 2.39 has no _FORTIFY_SOURCE allocation wrappers (fortify covers
 *    string/memory/stdio functions, not malloc), so there are no *_chk
 *    allocation symbols to interpose.  Internal libc allocations made through
 *    hidden aliases (e.g. strdup/asprintf/fopen buffers) are not traced; frees
 *    of such untracked pointers are clamped so the live counter never
 *    underflows.  In the KEM/TLS operation windows virtually all heap traffic
 *    goes through the public malloc family (liboqs calls malloc directly;
 *    OpenSSL CRYPTO_malloc calls malloc), so accounting is complete in
 *    practice.  This is documented as a limitation in memcount.h.
 *  - realloc(ptr, n) is accounted as "release old usable size, allocate new
 *    usable size" (realloc(NULL, n) is just an allocation); realloc(ptr, 0)
 *    is accounted as a free because glibc releases ptr and returns NULL.
 *  - Single-threaded, mutex-free counters as documented in memcount.h.  The
 *    benchmark harnesses are single-threaded processes; the TLS handshake
 *    path does not create threads.
 *  - No allocation is performed by the hook itself (markers and counters use
 *    only static storage), so markers can wrap a timed call without perturbing
 *    the heap.
 */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "memcount.h"

#include <dlfcn.h>
#include <errno.h>
#include <malloc.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

/* ---- glibc fallback entry points (used only before/without dlsym) -------- */

extern void *__libc_malloc(size_t size);
extern void *__libc_calloc(size_t nmemb, size_t size);
extern void *__libc_realloc(void *ptr, size_t size);
extern void __libc_free(void *ptr);
extern void *__libc_memalign(size_t alignment, size_t size);
extern void *__libc_valloc(size_t size);
extern void *__libc_pvalloc(size_t size);

/* ---- fallback wrappers for symbols without a direct __libc_* alias ------- */

static int fallback_posix_memalign(void **memptr, size_t alignment, size_t size);
static void *fallback_aligned_alloc(size_t alignment, size_t size);

/* ---- real allocator pointers, pre-initialized to non-interposing fallbacks */

static void *(*real_malloc)(size_t) = __libc_malloc;
static void *(*real_calloc)(size_t, size_t) = __libc_calloc;
static void *(*real_realloc)(void *, size_t) = __libc_realloc;
static void (*real_free)(void *) = __libc_free;
static int (*real_posix_memalign)(void **, size_t, size_t) = fallback_posix_memalign;
static void *(*real_aligned_alloc)(size_t, size_t) = fallback_aligned_alloc;
static void *(*real_memalign)(size_t, size_t) = __libc_memalign;
static void *(*real_valloc)(size_t) = __libc_valloc;
static void *(*real_pvalloc)(size_t) = __libc_pvalloc;

static int fallback_posix_memalign(void **memptr, size_t alignment, size_t size)
{
    void *p;
    if (memptr == NULL)
        return EINVAL;
    if (alignment < sizeof(void *) || (alignment & (alignment - 1)) != 0)
        return EINVAL;
    p = __libc_memalign(alignment, size);
    if (p == NULL)
        return ENOMEM;
    *memptr = p;
    return 0;
}

static void *fallback_aligned_alloc(size_t alignment, size_t size)
{
    if (alignment == 0 || (alignment & (alignment - 1)) != 0) {
        errno = EINVAL;
        return NULL;
    }
    /* aligned_alloc() requires size to be a multiple of alignment in C11;
     * glibc tolerates any size, so forward to memalign for identical
     * behavior. */
    return __libc_memalign(alignment, size);
}

/* ---- counters ------------------------------------------------------------ */

/* Cumulative live usable bytes since the hook was loaded (used for baseline). */
static uint64_t g_live;
/* Window-scoped state. */
static int g_window_active;
static int g_window_started;
static uint64_t g_win_baseline;
static uint64_t g_win_peak;
static uint64_t g_win_alloc_total;
static uint64_t g_win_free_total;
static uint64_t g_win_alloc_count;
static uint64_t g_win_free_count;

static void account_alloc(void *ptr)
{
    size_t sz;
    if (ptr == NULL)
        return;
    sz = malloc_usable_size(ptr);
    g_live += (uint64_t)sz;
    if (g_window_active) {
        g_win_alloc_total += (uint64_t)sz;
        g_win_alloc_count++;
        if (g_live > g_win_peak)
            g_win_peak = g_live;
    }
}

static void account_free(size_t sz)
{
    uint64_t s = (uint64_t)sz;
    g_live = (g_live >= s) ? (g_live - s) : 0;
    if (g_window_active) {
        g_win_free_total += s;
        g_win_free_count++;
    }
}

/* ---- interposed allocation entry points ---------------------------------- */

void *malloc(size_t size)
{
    void *p = real_malloc(size);
    if (p != NULL)
        account_alloc(p);
    return p;
}

void *calloc(size_t nmemb, size_t size)
{
    void *p = real_calloc(nmemb, size);
    if (p != NULL)
        account_alloc(p);
    return p;
}

void free(void *ptr)
{
    size_t sz;
    if (ptr == NULL) {
        real_free(NULL);
        return;
    }
    /* Read usable size and update counters before releasing the block. */
    sz = malloc_usable_size(ptr);
    account_free(sz);
    real_free(ptr);
}

void *realloc(void *ptr, size_t size)
{
    size_t old = 0;
    void *p;
    if (ptr == NULL) {
        p = real_realloc(NULL, size);
        if (p != NULL)
            account_alloc(p);
        return p;
    }
    old = malloc_usable_size(ptr);
    p = real_realloc(ptr, size);
    if (p != NULL) {
        account_free(old);
        account_alloc(p);
    } else if (size == 0) {
        /* glibc frees ptr and returns NULL for realloc(ptr, 0). */
        account_free(old);
    }
    return p;
}

void *reallocarray(void *ptr, size_t nmemb, size_t size)
{
    /* Implemented in terms of our own realloc() rather than forwarding to
     * glibc's reallocarray: glibc's __libc_reallocarray tail-jumps through
     * realloc@plt, which would re-enter this library's realloc() and account
     * the same block twice.  Our realloc() already implements the required
     * realloc(ptr, 0) release and realloc(NULL, n) allocation semantics, and
     * the overflow check matches glibc's. */
    if (nmemb != 0 && size > SIZE_MAX / nmemb) {
        errno = ENOMEM;
        return NULL;
    }
    return realloc(ptr, nmemb * size);
}

int posix_memalign(void **memptr, size_t alignment, size_t size)
{
    int rc = real_posix_memalign(memptr, alignment, size);
    if (rc == 0)
        account_alloc(*memptr);
    return rc;
}

void *aligned_alloc(size_t alignment, size_t size)
{
    void *p = real_aligned_alloc(alignment, size);
    if (p != NULL)
        account_alloc(p);
    return p;
}

void *memalign(size_t alignment, size_t size)
{
    void *p = real_memalign(alignment, size);
    if (p != NULL)
        account_alloc(p);
    return p;
}

void *valloc(size_t size)
{
    void *p = real_valloc(size);
    if (p != NULL)
        account_alloc(p);
    return p;
}

void *pvalloc(size_t size)
{
    void *p = real_pvalloc(size);
    if (p != NULL)
        account_alloc(p);
    return p;
}

/* ---- symbol resolution ---------------------------------------------------- */

static void resolve_fn(void *next, const char *name, void *slot, size_t slot_size)
{
    void *sym;
    dlerror(); /* clear any previous error */
    sym = dlsym(next, name);
    if (sym != NULL && slot_size == sizeof(sym))
        memcpy(slot, &sym, sizeof(sym));
    /* On failure keep the pre-initialized fallback; never leave a NULL
     * function pointer because dlsym() may run before the constructor. */
}

#define RESOLVE(name, fn) resolve_fn(RTLD_NEXT, name, &(fn), sizeof(fn))

static void __attribute__((constructor)) memcount_init(void)
{
    RESOLVE("malloc", real_malloc);
    RESOLVE("calloc", real_calloc);
    RESOLVE("realloc", real_realloc);
    RESOLVE("free", real_free);
    RESOLVE("posix_memalign", real_posix_memalign);
    RESOLVE("aligned_alloc", real_aligned_alloc);
    RESOLVE("memalign", real_memalign);
    RESOLVE("valloc", real_valloc);
    RESOLVE("pvalloc", real_pvalloc);

    /* Counters start at zero.  Allocations that happened before this
     * constructor ran (dynamic loader / libc startup) are not in g_live; the
     * saturating free arithmetic keeps the counter well-defined if one of
     * those pointers is later freed while a window is open. */
}

/* ---- public API ----------------------------------------------------------- */

int memcount_available(void)
{
    return 1;
}

void memcount_marker_begin(void)
{
    g_win_baseline = g_live;
    g_win_peak = g_live;
    g_win_alloc_total = 0;
    g_win_free_total = 0;
    g_win_alloc_count = 0;
    g_win_free_count = 0;
    g_window_started = 1;
    g_window_active = 1;
}

void memcount_marker_end(pqb_memcount_snapshot *out)
{
    uint64_t end_live;
    uint64_t peak;
    uint64_t baseline;

    g_window_active = 0;
    end_live = g_live;

    if (out == NULL)
        return;

    if (!g_window_started) {
        /* marker_end without a preceding marker_begin: report the current
         * live bytes as the peak rather than stale window state. */
        memset(out, 0, sizeof(*out));
        out->baseline_bytes = 0;
        out->peak_bytes = end_live;
        out->peak_delta_bytes = end_live;
        out->live_bytes_after = end_live;
        return;
    }

    baseline = g_win_baseline;
    peak = (g_win_peak >= end_live) ? g_win_peak : end_live;
    if (peak < baseline)
        peak = baseline;

    out->baseline_bytes = baseline;
    out->peak_bytes = peak;
    out->peak_delta_bytes = peak - baseline;
    out->alloc_bytes_total = g_win_alloc_total;
    out->free_bytes_total = g_win_free_total;
    out->alloc_count = g_win_alloc_count;
    out->free_count = g_win_free_count;
    out->live_bytes_after = end_live;
    g_window_started = 0;
}

uint64_t memcount_live_bytes(void)
{
    return g_live;
}
