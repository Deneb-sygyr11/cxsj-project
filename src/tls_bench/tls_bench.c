/* SPDX-License-Identifier: MIT */
/*
 * tls_bench — generic TLS 1.3 handshake benchmark driver (PQ KEM TLS bench).
 *
 * One generic program for both endpoints:
 *   tls_bench server --group G --cert F --key F --port PORT ...
 *   tls_bench client --group G --cert F --host HOST --port PORT ...
 *   tls_bench --list-groups [--provider-path DIR] [--baseline x25519,P-256]
 *   tls_bench --version
 *
 * All group/algorithm differences are parameters (--group); there are no
 * per-group branches and no copied timing loops.  Every connection performs a
 * full, fresh TLS 1.3 handshake over a fresh TCP connection and fresh SSL
 * object, reusing only the configured SSL_CTX.
 *
 * Fixed TLS configuration: TLS 1.3 only, TLS_AES_128_GCM_SHA256 only,
 * ecdsa_secp256r1_sha256 only, self-signed ECDSA P-256 server certificate
 * (--cert/--key), no client auth, single target group via
 * SSL_CTX_set1_groups_list + SSL_set1_groups_list, no tickets / session cache /
 * early data / resumption / HRR.
 *
 * Accounting:
 *  - client: tcp_connect_ns around nonblocking connect()+poll; duration_ns and
 *    cpu_ns around SSL_connect(); total_wall_ns from before connect to after
 *    SSL_connect().
 *  - server: duration_ns from immediately after accept() to after SSL_accept();
 *    cpu_ns around SSL_accept().
 *  - handshake wire bytes via a pass-through counting BIO filter around the
 *    socket for both directions (in = received, out = sent).  If the counting
 *    BIO cannot be used (or --bytes-scope messages), bytes_scope is
 *    "handshake_messages" and only message-callback sizes are reported.
 *  - message callback records ClientHello size/count, handshake message count
 *    and bytes, ServerHello/HRR detection, ClientHello supported_groups and
 *    key_share entries, ServerHello key_share selected group.
 *
 * Each side emits one JSONL sample per connection_index (warmup + measure) and
 * one process JSON; client and server records join on connection_index.  The
 * schema is the unified raw schema v1.0 (PQB_SCHEMA_VERSION).
 *
 * Exit codes: 0 all attempts ok; 2 usage/security; 3 provider/cert/setup or
 * memory hook missing; 5 at least one handshake/invariant failure (records are
 * still written for connection-level failures).  There is no per-group code.
 */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif

#include "bench_common.h"

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <netdb.h>
#include <netinet/in.h>
/* linux/tcp.h provides the full struct tcp_info (tcpi_segs_in/out, tcpi_rtt);
 * glibc's netinet/tcp.h only exposes the legacy subset on this system. */
#include <linux/tcp.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

#include <openssl/bio.h>
#include <openssl/core_names.h>
#include <openssl/err.h>
#include <openssl/evp.h>
#include <openssl/objects.h>
#include <openssl/opensslv.h>
#include <openssl/params.h>
#include <openssl/pem.h>
#include <openssl/provider.h>
#include <openssl/ssl.h>
#include <openssl/x509.h>

#define TLS_BENCH_VERSION "1.0.0"
#define TLS_PROGRAM_NAME "tls_bench"

#define TLS_CIPHER_SUITE "TLS_AES_128_GCM_SHA256"
#define TLS_SIGALG "ecdsa_secp256r1_sha256"
#define TLS_BASELINE_DEFAULT "x25519,P-256"
#define TLS_MAX_CONNECTIONS 100000
#define TLS_MAX_TIMEOUT_MS 3600000
#define TLS_MAX_STATUSES 32
#define TLS_MAX_ALLOW_SUBNETS 64
#define TLS_MAX_BASELINES 64

#ifndef TLSEXT_nid_unknown
#define TLSEXT_nid_unknown 0x1000000
#endif

static void err_queue_string(char *buf, size_t buflen);

/* RFC 8446 HelloRetryRequest magic random (ServerHello random field). */
static const unsigned char TLS_HRR_RANDOM[32] = {
    0xcf, 0x21, 0xad, 0x74, 0xe5, 0x9a, 0x61, 0x11, 0xbe, 0x1d, 0x8c, 0x02,
    0x1e, 0x65, 0xb8, 0x91, 0xc2, 0xa2, 0x11, 0x16, 0x7a, 0xbb, 0x8c, 0x5e,
    0x07, 0x9e, 0x09, 0xe2, 0xc8, 0xa8, 0x33, 0x9c
};

/* ------------------------------------------------------------------------- */
/* Options                                                                    */
/* ------------------------------------------------------------------------- */

typedef struct tls_opts_st {
    const char *command; /* "server" or "client" */
    const char *group;
    const char *cert;
    const char *key;       /* server only */
    const char *host;      /* client only */
    const char *bind_host; /* server only, default 127.0.0.1 */
    int port;
    int port_set;

    const char *ready_file;    /* server only */
    const char *jsonl;         /* NULL => stdout */
    const char *process_json;  /* NULL => no process file */
    const char *provider_path; /* sets OPENSSL_MODULES when non-empty */
    const char *run_id;
    const char *profile;
    const char *environment_class;
    const char *tool_version;
    const char *scenario;
    const char *algorithm;
    const char *family;
    const char *category;
    const char *classical_component;
    const char *bytes_scope; /* "auto" | "wire" | "messages" */

    int handshakes;      /* measured */
    int warmup;          /* warmup */
    int total;           /* warmup + handshakes */
    int timeout_ms;      /* TLS handshake socket timeout */
    int connect_timeout_ms; /* client poll() timeout, defaults to timeout_ms */
    int tcp_nodelay;     /* controlled on both endpoints, off by default */
    int idle_timeout_ms; /* server accept timeout */
    int memory_probe;
    int rss_trace;

    const char *allow_subnets[TLS_MAX_ALLOW_SUBNETS];
    int allow_subnet_count;

    int is_server;
} tls_opts;

static int opt_is(const char *arg, const char *name)
{
    size_t n = strlen(name);
    return strcmp(arg, name) == 0 || (strncmp(arg, name, n) == 0 && arg[n] == '=');
}

static const char *opt_value(int argc, char **argv, int *i)
{
    const char *a = argv[*i];
    const char *eq = strchr(a, '=');
    if (eq != NULL)
        return eq + 1;
    if (*i + 1 >= argc)
        return NULL;
    (*i)++;
    return argv[*i];
}

static int parse_uint_opt(const char *v, int *out, int minv, int maxv)
{
    uint64_t u = 0;
    if (v == NULL || pqb_parse_u64(v, &u) != 0)
        return -1;
    if (u < (uint64_t)minv || u > (uint64_t)maxv)
        return -1;
    *out = (int)u;
    return 0;
}

/* ------------------------------------------------------------------------- */
/* Small JSON buffer + status counter                                         */
/* ------------------------------------------------------------------------- */

typedef struct {
    char *p;
    size_t len;
    size_t cap;
    int failed;
} jbuf;

static void jb_init(jbuf *b)
{
    memset(b, 0, sizeof(*b));
    b->cap = 256;
    b->p = (char *)malloc(b->cap);
    if (b->p == NULL) {
        b->failed = 1;
        b->cap = 0;
    } else {
        b->p[0] = '\0';
    }
}

static void jb_free(jbuf *b)
{
    free(b->p);
    b->p = NULL;
    b->len = b->cap = 0;
}

static void jb_reserve(jbuf *b, size_t extra)
{
    size_t need;
    char *np;
    if (b->failed)
        return;
    need = b->len + extra + 1;
    if (need <= b->cap)
        return;
    while (b->cap < need)
        b->cap *= 2;
    np = (char *)realloc(b->p, b->cap);
    if (np == NULL) {
        b->failed = 1;
        return;
    }
    b->p = np;
}

static void jb_put(jbuf *b, const char *s)
{
    size_t n;
    if (s == NULL)
        s = "";
    n = strlen(s);
    jb_reserve(b, n);
    if (b->failed)
        return;
    memcpy(b->p + b->len, s, n);
    b->len += n;
    b->p[b->len] = '\0';
}

static void jb_putf(jbuf *b, const char *fmt, ...)
{
    va_list ap, ap2;
    int n;
    if (b->failed)
        return;
    va_start(ap, fmt);
    va_copy(ap2, ap);
    n = vsnprintf(NULL, 0, fmt, ap);
    va_end(ap);
    if (n < 0) {
        va_end(ap2);
        b->failed = 1;
        return;
    }
    jb_reserve(b, (size_t)n);
    if (!b->failed)
        vsnprintf(b->p + b->len, b->cap - b->len, fmt, ap2);
    va_end(ap2);
    if (!b->failed)
        b->len += (size_t)n;
}

static void jb_kv(jbuf *b, const char *key, int *first)
{
    if (!*first)
        jb_put(b, ",");
    *first = 0;
    jb_put(b, "\"");
    jb_put(b, key);
    jb_put(b, "\":");
}

static void jb_str(jbuf *b, const char *key, const char *val, int *first)
{
    char *q = pqb_json_quote(val);
    jb_kv(b, key, first);
    jb_put(b, q != NULL ? q : "null");
    free(q);
}

static void jb_null(jbuf *b, const char *key, int *first)
{
    jb_kv(b, key, first);
    jb_put(b, "null");
}

static void jb_u64(jbuf *b, const char *key, uint64_t v, int *first)
{
    jb_kv(b, key, first);
    jb_putf(b, "%llu", (unsigned long long)v);
}

static void jb_i64(jbuf *b, const char *key, long long v, int *first)
{
    jb_kv(b, key, first);
    jb_putf(b, "%lld", v);
}

static void jb_bool(jbuf *b, const char *key, int v, int *first)
{
    jb_kv(b, key, first);
    jb_put(b, v ? "true" : "false");
}

typedef struct {
    char names[TLS_MAX_STATUSES][48];
    int counts[TLS_MAX_STATUSES];
    int n;
} status_counter;

static void sc_add_n(status_counter *sc, const char *name, int add)
{
    int i;
    if (name == NULL || add <= 0)
        return;
    for (i = 0; i < sc->n; i++) {
        if (strcmp(sc->names[i], name) == 0) {
            sc->counts[i] += add;
            return;
        }
    }
    if (sc->n < TLS_MAX_STATUSES) {
        snprintf(sc->names[sc->n], sizeof(sc->names[sc->n]), "%s", name);
        sc->counts[sc->n] = add;
        sc->n++;
    }
}

static void sc_add(status_counter *sc, const char *name)
{
    sc_add_n(sc, name, 1);
}

/* ------------------------------------------------------------------------- */
/* Group capability registry (provider TLS-GROUP capabilities)               */
/* ------------------------------------------------------------------------- */

typedef struct {
    char *name;
    char *internal_name;
    char *algorithm;
    char *provider;
    int has_id;
    unsigned int id;
    int has_security;
    unsigned int security_bits;
    int min_tls;
    int max_tls;
    int is_kem;
    int has_is_kem;
} group_cap;

typedef struct {
    group_cap *caps;
    size_t count;
    size_t cap;
    int failed;
} group_registry;

typedef struct {
    group_registry *reg;
    const char *provider;
} cap_collect;

static char *dup_or_null(const char *s)
{
    if (s == NULL || s[0] == '\0')
        return NULL;
    return strdup(s);
}

static void param_utf8(const OSSL_PARAM params[], const char *key, char *dst, size_t dstlen)
{
    const OSSL_PARAM *p = OSSL_PARAM_locate_const(params, key);
    const char *s = NULL;
    if (p != NULL && OSSL_PARAM_get_utf8_string_ptr(p, &s) == 1 && s != NULL)
        snprintf(dst, dstlen, "%s", s);
}

static int cap_cb(const OSSL_PARAM params[], void *arg)
{
    cap_collect *cc = (cap_collect *)arg;
    group_registry *reg = cc->reg;
    char name[160] = "", internal[160] = "", alg[160] = "";
    const OSSL_PARAM *p;
    group_cap *c;
    unsigned int u = 0;
    int iv = 0;

    param_utf8(params, OSSL_CAPABILITY_TLS_GROUP_NAME, name, sizeof(name));
    if (name[0] == '\0')
        return 1; /* not a usable capability entry */
    param_utf8(params, OSSL_CAPABILITY_TLS_GROUP_NAME_INTERNAL, internal, sizeof(internal));
    param_utf8(params, OSSL_CAPABILITY_TLS_GROUP_ALG, alg, sizeof(alg));
    if (reg->count == reg->cap) {
        size_t ncap = reg->cap == 0 ? 64 : reg->cap * 2;
        group_cap *nc = (group_cap *)realloc(reg->caps, ncap * sizeof(*nc));
        if (nc == NULL) {
            reg->failed = 1;
            return 0;
        }
        reg->caps = nc;
        reg->cap = ncap;
    }
    c = &reg->caps[reg->count];
    memset(c, 0, sizeof(*c));
    c->name = dup_or_null(name);
    c->internal_name = dup_or_null(internal[0] ? internal : name);
    c->algorithm = dup_or_null(alg);
    c->provider = dup_or_null(cc->provider);
    if (c->name == NULL || c->internal_name == NULL || c->provider == NULL) {
        free(c->name);
        free(c->internal_name);
        free(c->algorithm);
        free(c->provider);
        reg->failed = 1;
        return 0;
    }
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_ID);
    if (p != NULL && OSSL_PARAM_get_uint(p, &u) == 1) {
        c->has_id = 1;
        c->id = u;
    }
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_SECURITY_BITS);
    if (p != NULL && OSSL_PARAM_get_uint(p, &u) == 1) {
        c->has_security = 1;
        c->security_bits = u;
    }
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MIN_TLS);
    if (p != NULL && OSSL_PARAM_get_int(p, &iv) == 1)
        c->min_tls = iv;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MAX_TLS);
    if (p != NULL && OSSL_PARAM_get_int(p, &iv) == 1)
        c->max_tls = iv;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_IS_KEM);
    if (p != NULL && OSSL_PARAM_get_uint(p, &u) == 1) {
        c->has_is_kem = 1;
        c->is_kem = (int)u;
    }
    reg->count++;
    return 1;
}

static void registry_free(group_registry *reg)
{
    size_t i;
    for (i = 0; i < reg->count; i++) {
        free(reg->caps[i].name);
        free(reg->caps[i].internal_name);
        free(reg->caps[i].algorithm);
        free(reg->caps[i].provider);
    }
    free(reg->caps);
    memset(reg, 0, sizeof(*reg));
}

static int load_providers(const char *provider_path, OSSL_PROVIDER **def_out,
                          OSSL_PROVIDER **oqs_out, char *err, size_t errlen)
{
    char q[384];
    const char *mods;
    *def_out = NULL;
    *oqs_out = NULL;
    if (provider_path != NULL && provider_path[0] != '\0') {
        if (setenv("OPENSSL_MODULES", provider_path, 1) != 0) {
            snprintf(err, errlen, "setenv(OPENSSL_MODULES=%s) failed: %s",
                     provider_path, strerror(errno));
            return -1;
        }
    }
    ERR_clear_error();
    *def_out = OSSL_PROVIDER_load(NULL, "default");
    if (*def_out == NULL) {
        err_queue_string(q, sizeof(q));
        snprintf(err, errlen, "cannot load OpenSSL provider 'default': %s",
                 q[0] ? q : "(no error detail)");
        return -1;
    }
    ERR_clear_error();
    *oqs_out = OSSL_PROVIDER_load(NULL, "oqsprovider");
    if (*oqs_out == NULL) {
        err_queue_string(q, sizeof(q));
        mods = getenv("OPENSSL_MODULES");
        snprintf(err, errlen,
                 "cannot load OpenSSL provider 'oqsprovider' (OPENSSL_MODULES=%s): %s; "
                 "pass --provider-path DIR or set OPENSSL_MODULES",
                 mods != NULL && mods[0] ? mods : "(unset)",
                 q[0] ? q : "(no error detail)");
        OSSL_PROVIDER_unload(*def_out);
        *def_out = NULL;
        return -1;
    }
    ERR_clear_error();
    return 0;
}

static int registry_build(OSSL_PROVIDER *def, OSSL_PROVIDER *oqs,
                          group_registry *reg, char *err, size_t errlen)
{
    cap_collect c1, c2;
    size_t oqs_start;
    char q[384];
    memset(reg, 0, sizeof(*reg));
    ERR_clear_error();
    c1.reg = reg;
    c1.provider = "default";
    (void)OSSL_PROVIDER_get_capabilities(def, "TLS-GROUP", cap_cb, &c1);
    if (reg->failed) {
        snprintf(err, errlen, "out of memory while enumerating default provider TLS groups");
        return -1;
    }
    ERR_clear_error();
    oqs_start = reg->count;
    c2.reg = reg;
    c2.provider = "oqsprovider";
    if (OSSL_PROVIDER_get_capabilities(oqs, "TLS-GROUP", cap_cb, &c2) != 1 || reg->count == oqs_start) {
        err_queue_string(q, sizeof(q));
        snprintf(err, errlen, "cannot enumerate oqsprovider TLS-GROUP capabilities: %s",
                 q[0] ? q : "(no groups returned)");
        return -1;
    }
    if (reg->failed) {
        snprintf(err, errlen, "out of memory while enumerating oqsprovider TLS groups");
        return -1;
    }
    return 0;
}

static const group_cap *reg_find_exact(const group_registry *reg, const char *name,
                                       const char *provider)
{
    size_t i;
    for (i = 0; i < reg->count; i++) {
        const group_cap *c = &reg->caps[i];
        if (provider != NULL && (c->provider == NULL || strcmp(c->provider, provider) != 0))
            continue;
        if (c->name != NULL && strcmp(c->name, name) == 0)
            return c;
    }
    return NULL;
}

static const group_cap *reg_find_target(const group_registry *reg, const char *name)
{
    size_t i;
    const group_cap *c;
    if ((c = reg_find_exact(reg, name, "oqsprovider")) != NULL)
        return c;
    if ((c = reg_find_exact(reg, name, "default")) != NULL)
        return c;
    if ((c = reg_find_exact(reg, name, NULL)) != NULL)
        return c;
    for (i = 0; i < reg->count; i++) {
        c = &reg->caps[i];
        if (c->name != NULL && strcasecmp(c->name, name) == 0)
            return c;
    }
    for (i = 0; i < reg->count; i++) {
        c = &reg->caps[i];
        if (c->internal_name != NULL && strcasecmp(c->internal_name, name) == 0)
            return c;
    }
    return NULL;
}

static const group_cap *reg_find_by_id(const group_registry *reg, unsigned int id)
{
    size_t i;
    for (i = 0; i < reg->count; i++) {
        if (reg->caps[i].has_id && reg->caps[i].id == id)
            return &reg->caps[i];
    }
    return NULL;
}

/* Expected target group facts, resolved from provider capabilities. */
typedef struct {
    int known;
    int provider_is_default;
    unsigned int wire_id;
    int has_wire_id;
    int expected_nid; /* OpenSSL internal id reported by SSL_get_negotiated_group */
    char cap_name[160]; /* registry / provider capability name (e.g. "P-256") */
    char tlsname[160];  /* canonical SSL_get0_group_name value when known */
} expected_group;

static void expected_group_init(expected_group *eg, const group_registry *reg, const char *target)
{
    const group_cap *c;
    int nid = 0;
    memset(eg, 0, sizeof(*eg));
    eg->expected_nid = -1;
    snprintf(eg->cap_name, sizeof(eg->cap_name), "%s", target);
    c = reg_find_target(reg, target);
    if (c == NULL)
        return;
    eg->known = 1;
    if (c->has_id) {
        eg->has_wire_id = 1;
        eg->wire_id = c->id;
    }
    eg->provider_is_default = (c->provider != NULL && strcmp(c->provider, "default") == 0);
    snprintf(eg->cap_name, sizeof(eg->cap_name), "%s", c->name);
    if (c->internal_name != NULL && c->internal_name[0] != '\0')
        nid = OBJ_txt2nid(c->internal_name);
    if (nid == 0 && c->name != NULL)
        nid = OBJ_txt2nid(c->name);
    if (nid != 0)
        eg->expected_nid = nid;
    else if (c->has_id)
        eg->expected_nid = (int)((unsigned int)TLSEXT_nid_unknown | (c->id & 0xFFFFu));
    if (!eg->provider_is_default)
        snprintf(eg->tlsname, sizeof(eg->tlsname), "%s", c->name);
    /* default-provider groups: tlsname is resolved at runtime via
     * OBJ_txt2nid(cap.internal_name) + SSL_group_to_name(ssl, nid), e.g.
     * P-256 (cap name) -> prime256v1 (internal) -> secp256r1 (tlsname). */
}

/* ------------------------------------------------------------------------- */
/* Error helpers                                                              */
/* ------------------------------------------------------------------------- */

static void err_queue_string(char *buf, size_t buflen)
{
    unsigned long e;
    size_t pos = 0;
    int n = 0;
    if (buf == NULL || buflen == 0)
        return;
    buf[0] = '\0';
    const char *func = NULL;
    int line = 0;
    /* A generic "internal error" alone cannot identify the failing TLS step.
     * Include only the library function and line, not paths or error data. */
    while (n < 4 && (e = ERR_get_error_all(NULL, &line, &func, NULL, NULL)) != 0) {
        char b[256];
        size_t bl;
        ERR_error_string_n(e, b, sizeof(b));
        if (func != NULL && func[0] != '\0') {
            bl = strlen(b);
            snprintf(b + bl, sizeof(b) - bl, " (%s:%d)", func, line);
        }
        bl = strlen(b);
        if (pos + bl + 3 >= buflen)
            break;
        if (pos > 0) {
            memcpy(buf + pos, "; ", 2);
            pos += 2;
        }
        memcpy(buf + pos, b, bl);
        pos += bl;
        buf[pos] = '\0';
        n++;
    }
}

static void set_err(char *buf, size_t buflen, const char *fmt, ...)
{
    va_list ap;
    if (buf == NULL || buflen == 0)
        return;
    va_start(ap, fmt);
    vsnprintf(buf, buflen, fmt, ap);
    va_end(ap);
}

/* ------------------------------------------------------------------------- */
/* Security guard: loopback or explicitly allowed IPv4 subnets                */
/* ------------------------------------------------------------------------- */

typedef struct {
    uint32_t net;  /* network byte order */
    uint32_t mask; /* network byte order */
} cidr4;

typedef struct {
    cidr4 items[TLS_MAX_ALLOW_SUBNETS];
    int count;
} allow_list;

static int allow_add_cidr(allow_list *al, const char *token, char *err, size_t errlen)
{
    char spec[128];
    char *slash;
    struct in_addr in;
    int prefix = 32;
    uint32_t mask;
    size_t n;
    while (*token == ' ' || *token == '\t')
        token++;
    n = strlen(token);
    while (n > 0 && (token[n - 1] == ' ' || token[n - 1] == '\t' || token[n - 1] == '\r' || token[n - 1] == '\n'))
        n--;
    if (n == 0)
        return 0;
    if (n >= sizeof(spec)) {
        set_err(err, errlen, "subnet spec too long");
        return -1;
    }
    memcpy(spec, token, n);
    spec[n] = '\0';
    slash = strchr(spec, '/');
    if (slash != NULL) {
        char *end = NULL;
        long p;
        *slash = '\0';
        errno = 0;
        p = strtol(slash + 1, &end, 10);
        if (errno != 0 || end == slash + 1 || *end != '\0' || p < 0 || p > 32) {
            set_err(err, errlen, "invalid prefix length in subnet '%s'", spec);
            return -1;
        }
        prefix = (int)p;
    }
    if (inet_pton(AF_INET, spec, &in) != 1) {
        set_err(err, errlen, "invalid IPv4 subnet '%s' (CIDR like 10.200.0.0/24; IPv4 only)", spec);
        return -1;
    }
    mask = (prefix == 0) ? 0u : htonl(0xFFFFFFFFu << (32 - prefix));
    if (al->count >= TLS_MAX_ALLOW_SUBNETS) {
        set_err(err, errlen, "too many allowed subnets");
        return -1;
    }
    al->items[al->count].net = in.s_addr & mask;
    al->items[al->count].mask = mask;
    al->count++;
    return 0;
}

static int allow_add_spec(allow_list *al, const char *spec, char *err, size_t errlen)
{
    char buf[1024];
    char *p, *save = NULL;
    if (spec == NULL)
        return 0;
    snprintf(buf, sizeof(buf), "%s", spec);
    for (p = strtok_r(buf, ",; \t\r\n", &save); p != NULL; p = strtok_r(NULL, ",; \t\r\n", &save)) {
        if (allow_add_cidr(al, p, err, errlen) != 0)
            return -1;
    }
    return 0;
}

static int sockaddr_allowed(const struct sockaddr *sa, const allow_list *al)
{
    int i;
    if (sa->sa_family == AF_INET) {
        const struct sockaddr_in *s4 = (const struct sockaddr_in *)sa;
        uint32_t ip = s4->sin_addr.s_addr;
        if ((ntohl(ip) >> 24) == 127)
            return 1;
        for (i = 0; i < al->count; i++) {
            if ((ip & al->items[i].mask) == al->items[i].net)
                return 1;
        }
        return 0;
    }
    if (sa->sa_family == AF_INET6) {
        const struct sockaddr_in6 *s6 = (const struct sockaddr_in6 *)sa;
        return IN6_IS_ADDR_LOOPBACK(&s6->sin6_addr) ? 1 : 0;
    }
    return 0;
}

static int format_sockaddr(const struct sockaddr *sa, socklen_t salen, char *out, size_t outlen)
{
    /* Numeric host/port only; 64/16 bytes are ample for INET6_ADDRSTRLEN + port. */
    char host[64], serv[16];
    if (getnameinfo(sa, salen, host, sizeof(host), serv, sizeof(serv),
                    NI_NUMERICHOST | NI_NUMERICSERV) != 0) {
        snprintf(out, outlen, "?");
        return -1;
    }
    snprintf(out, outlen, "%.63s:%.15s", host, serv);
    return 0;
}

/*
 * Resolve host/port for bind (passive=1) or connect (passive=0), applying the
 * loopback/allow-subnet guard.  Prefers IPv4 when both families are available.
 * Returns 0 with the selected address, or -1 with err set (security refusals are
 * reported with security=1 so the caller can exit 2).
 */
static int resolve_guarded(const char *host, int port, int passive, const allow_list *al,
                           struct sockaddr_storage *out, socklen_t *outlen,
                           char *addr_text, size_t addr_text_len,
                           int *security_refusal, char *err, size_t errlen)
{
    struct addrinfo hints, *res = NULL, *ai, *pick = NULL;
    char service[16];
    int rc;
    int gai;
    *security_refusal = 0;
    out->ss_family = AF_UNSPEC;
    snprintf(service, sizeof(service), "%d", port);
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_flags = passive ? AI_PASSIVE : 0;
    gai = getaddrinfo(host, service, &hints, &res);
    if (gai != 0) {
        set_err(err, errlen, "cannot resolve '%s': %s", host, gai_strerror(gai));
        return -1;
    }
    /* Prefer an allowed IPv4 address; then any allowed address. */
    for (ai = res; ai != NULL; ai = ai->ai_next) {
        if (ai->ai_family == AF_INET && sockaddr_allowed(ai->ai_addr, al)) {
            pick = ai;
            break;
        }
    }
    if (pick == NULL) {
        for (ai = res; ai != NULL; ai = ai->ai_next) {
            if (sockaddr_allowed(ai->ai_addr, al)) {
                pick = ai;
                break;
            }
        }
    }
    if (pick == NULL) {
        *security_refusal = 1;
        set_err(err, errlen,
                "refusing %s '%s': address is not loopback and not inside an allowed "
                "benchmark subnet (pass --allow-subnet CIDR or set PQ_BENCH_ALLOWED_SUBNETS; "
                "IPv4 subnets only)",
                passive ? "to bind" : "to connect to", host);
        freeaddrinfo(res);
        return -1;
    }
    if (pick->ai_addrlen > sizeof(*out)) {
        set_err(err, errlen, "resolved address too large");
        freeaddrinfo(res);
        return -1;
    }
    memcpy(out, pick->ai_addr, pick->ai_addrlen);
    *outlen = (socklen_t)pick->ai_addrlen;
    if (addr_text != NULL && addr_text_len > 0)
        format_sockaddr((const struct sockaddr *)out, *outlen, addr_text, addr_text_len);
    freeaddrinfo(res);
    (void)rc;
    return 0;
}

/* ------------------------------------------------------------------------- */
/* Message callback statistics + handshake message parsing                    */
/* ------------------------------------------------------------------------- */

typedef struct {
    unsigned long clienthello_count;
    unsigned long serverhello_count;
    unsigned long new_session_tickets;
    unsigned long handshake_messages;
    unsigned long long clienthello_bytes;
    unsigned long long handshake_message_bytes;
    int hrr;
    int hrr_random_seen;
    int ch_parsed;
    int client_key_shares;       /* -1: key_share extension absent/not parsed */
    int client_supported_groups; /* -1: supported_groups extension absent */
    int client_kex_group_valid;
    unsigned int client_kex_group_id;
    int sh_parsed;
    int server_key_shares; /* -1: key_share extension absent/not parsed */
    int server_selected_valid;
    unsigned int server_selected_group_id;
} msg_stats;

/* Parse ClientHello extensions: supported_groups count and key_share entries. */
static void parse_client_hello(const unsigned char *p, size_t len, msg_stats *st)
{
    size_t pos = 4, ext_end, end;
    if (len < 4 + 2 + 32 + 1)
        return;
    pos += 2 + 32; /* legacy_version, random */
    if (pos + 1 > len)
        return;
    pos += 1 + (size_t)p[pos]; /* legacy_session_id */
    if (pos + 2 > len)
        return;
    pos += 2 + (((size_t)p[pos] << 8) | p[pos + 1]); /* cipher_suites */
    if (pos + 1 > len)
        return;
    pos += 1 + (size_t)p[pos]; /* compression_methods */
    if (pos + 2 > len)
        return;
    ext_end = pos + 2 + (((size_t)p[pos] << 8) | p[pos + 1]);
    pos += 2;
    end = ext_end > len ? len : ext_end;
    st->ch_parsed = 1;
    while (pos + 4 <= end) {
        unsigned etype = ((unsigned)p[pos] << 8) | p[pos + 1];
        size_t elen = ((size_t)p[pos + 2] << 8) | p[pos + 3];
        const unsigned char *ed = p + pos + 4;
        pos += 4;
        if (pos + elen > end)
            break;
        if (etype == 10 && elen >= 2) { /* supported_groups */
            size_t glen = ((size_t)ed[0] << 8) | ed[1];
            if (2 + glen > elen)
                glen = elen - 2;
            st->client_supported_groups = (int)(glen / 2);
        } else if (etype == 51 && elen >= 2) { /* key_share */
            size_t klen = ((size_t)ed[0] << 8) | ed[1];
            size_t kp = 2, kend = 2 + klen;
            int cnt = 0;
            unsigned int gid = 0;
            if (kend > elen)
                kend = elen;
            while (kp + 4 <= kend) {
                unsigned int g = ((unsigned int)ed[kp] << 8) | ed[kp + 1];
                size_t kl = ((size_t)ed[kp + 2] << 8) | ed[kp + 3];
                if (kp + 4 + kl > kend)
                    break;
                if (cnt == 0)
                    gid = g;
                cnt++;
                kp += 4 + kl;
            }
            st->client_key_shares = cnt;
            if (cnt > 0) {
                st->client_kex_group_valid = 1;
                st->client_kex_group_id = gid;
            }
        }
        pos += elen;
    }
}

/* Parse ServerHello (or HelloRetryRequest) key_share selected group. */
static void parse_server_hello(const unsigned char *p, size_t len, msg_stats *st)
{
    size_t pos = 4, end;
    if (len < 4 + 2 + 32 + 1)
        return;
    pos += 2 + 32;
    if (pos + 1 > len)
        return;
    pos += 1 + (size_t)p[pos]; /* legacy_session_id_echo */
    if (pos + 3 > len)
        return;
    pos += 3; /* cipher_suite + legacy_compression_method */
    if (pos + 2 > len)
        return;
    end = pos + 2 + (((size_t)p[pos] << 8) | p[pos + 1]);
    pos += 2;
    if (end > len)
        end = len;
    st->sh_parsed = 1;
    while (pos + 4 <= end) {
        unsigned etype = ((unsigned)p[pos] << 8) | p[pos + 1];
        size_t elen = ((size_t)p[pos + 2] << 8) | p[pos + 3];
        const unsigned char *ed = p + pos + 4;
        pos += 4;
        if (pos + elen > end)
            break;
        if (etype == 51 && elen >= 2) {
            st->server_key_shares = 1;
            st->server_selected_group_id = ((unsigned int)ed[0] << 8) | ed[1];
            st->server_selected_valid = 1;
        }
        pos += elen;
    }
}

/*
 * OpenSSL message callback.  `len` includes the 4-byte handshake header
 * (verified on alpha2 for all TLS 1.3 handshake messages, both directions).
 * This callback stays allocation-free so memory-probe runs only account for
 * OpenSSL's own SSL_connect/SSL_accept allocations.
 */
static void tls_msg_callback(int write_p, int version, int content_type,
                             const void *buf, size_t len, SSL *ssl, void *arg)
{
    msg_stats *st = (msg_stats *)arg;
    const unsigned char *p = (const unsigned char *)buf;
    unsigned type;
    unsigned long body;
    size_t total;
    (void)write_p;
    (void)version;
    (void)ssl;
    if (st == NULL || content_type != SSL3_RT_HANDSHAKE || len < 4)
        return;
    type = p[0];
    body = ((unsigned long)p[1] << 16) | ((unsigned long)p[2] << 8) | p[3];
    total = 4 + (size_t)body;
    if (total > len)
        total = len;
    st->handshake_messages++;
    st->handshake_message_bytes += (unsigned long long)len;
    if (type == 1) { /* ClientHello */
        st->clienthello_count++;
        if (st->clienthello_count == 1) {
            st->clienthello_bytes = (unsigned long long)len;
            parse_client_hello(p, total, st);
        }
    } else if (type == 2) { /* ServerHello or HelloRetryRequest */
        st->serverhello_count++;
        if (total >= 6 + 32 && memcmp(p + 6, TLS_HRR_RANDOM, 32) == 0) {
            st->hrr = 1;
            st->hrr_random_seen = 1;
        }
        parse_server_hello(p, total, st);
    } else if (type == 4) { /* NewSessionTicket */
        st->new_session_tickets++;
    }
    if (st->clienthello_count > 1)
        st->hrr = 1;
}

/* ------------------------------------------------------------------------- */
/* Pass-through counting BIO                                                  */
/* ------------------------------------------------------------------------- */

typedef struct {
    uint64_t in_bytes;
    uint64_t out_bytes;
} counting_ctx;

static int cbio_write(BIO *b, const char *buf, int len)
{
    counting_ctx *c = (counting_ctx *)BIO_get_data(b);
    int ret;
    BIO_clear_retry_flags(b);
    ret = BIO_write(BIO_next(b), buf, len);
    if (ret > 0 && c != NULL)
        c->out_bytes += (uint64_t)ret;
    if (ret <= 0)
        BIO_copy_next_retry(b);
    return ret;
}

static int cbio_read(BIO *b, char *buf, int len)
{
    counting_ctx *c = (counting_ctx *)BIO_get_data(b);
    int ret;
    BIO_clear_retry_flags(b);
    ret = BIO_read(BIO_next(b), buf, len);
    if (ret > 0 && c != NULL)
        c->in_bytes += (uint64_t)ret;
    if (ret <= 0)
        BIO_copy_next_retry(b);
    return ret;
}

static long cbio_ctrl(BIO *b, int cmd, long num, void *ptr)
{
    (void)ptr;
    switch (cmd) {
    case BIO_CTRL_FLUSH:
        return 1;
    case BIO_CTRL_EOF:
        return BIO_eof(BIO_next(b));
    case BIO_CTRL_PENDING:
        return BIO_pending(BIO_next(b));
    case BIO_CTRL_WPENDING:
        return BIO_wpending(BIO_next(b));
    case BIO_CTRL_SET_CLOSE:
        return BIO_set_close(BIO_next(b), (int)num);
    case BIO_CTRL_GET_CLOSE:
        return BIO_get_close(BIO_next(b));
    case BIO_CTRL_DUP:
        return 1;
    default:
        return 0;
    }
}

static int cbio_create(BIO *b)
{
    BIO_set_init(b, 1);
    BIO_set_data(b, NULL);
    BIO_set_flags(b, 0);
    return 1;
}

static int cbio_destroy(BIO *b)
{
    (void)b;
    return 1;
}

static BIO_METHOD *g_cbio_method;

static int counting_bio_init(void)
{
    g_cbio_method = BIO_meth_new(BIO_TYPE_FILTER, "pqb counting filter");
    if (g_cbio_method == NULL)
        return -1;
    if (BIO_meth_set_write(g_cbio_method, cbio_write) != 1
        || BIO_meth_set_read(g_cbio_method, cbio_read) != 1
        || BIO_meth_set_ctrl(g_cbio_method, cbio_ctrl) != 1
        || BIO_meth_set_create(g_cbio_method, cbio_create) != 1
        || BIO_meth_set_destroy(g_cbio_method, cbio_destroy) != 1) {
        BIO_meth_free(g_cbio_method);
        g_cbio_method = NULL;
        return -1;
    }
    return 0;
}

static void counting_bio_cleanup(void)
{
    if (g_cbio_method != NULL) {
        BIO_meth_free(g_cbio_method);
        g_cbio_method = NULL;
    }
}

/* ------------------------------------------------------------------------- */
/* Sample record                                                              */
/* ------------------------------------------------------------------------- */

enum {
    SCOPE_NONE = 0,
    SCOPE_WIRE = 1,
    SCOPE_MESSAGES = 2
};

typedef struct {
    int connection_index;
    int sample_index;
    int is_warmup;

    const char *status;
    int ok;
    char error[640];

    /* timing */
    int has_duration;
    uint64_t duration_ns;
    int has_cpu;
    uint64_t cpu_ns;
    int has_tcp_connect;
    uint64_t tcp_connect_ns;
    uint64_t tcp_connect_cpu_ns;
    int has_total_wall;
    uint64_t total_wall_ns;

    /* TLS */
    int tls_attempted;
    int handshake_ok;
    char tls_version[32];
    char cipher_suite[80];
    char negotiated_group[160];
    char negotiated_group_native[160];
    char server_selected_group[160];
    int has_session_reused;
    int session_reused;
    int has_early_data;
    int early_data;
    int hrr;
    int extra_rtts;

    unsigned long clienthello_count;
    unsigned long serverhello_count;
    unsigned long new_session_tickets;
    unsigned long handshake_messages;
    unsigned long long clienthello_bytes;
    unsigned long long handshake_message_bytes;

    long client_key_shares;
    int has_client_key_shares;
    long client_supported_groups;
    int has_client_supported_groups;
    int has_client_kex_group;
    unsigned int client_kex_group_id;
    long server_key_shares;
    int has_server_key_shares;
    int has_server_selected_group;
    unsigned int server_selected_group_id;

    int scope; /* SCOPE_* */
    int has_wire_bytes;
    uint64_t wire_in;
    uint64_t wire_out;

    int has_tcpinfo;
    uint32_t tcp_segs_in;
    uint32_t tcp_segs_out;
    uint32_t tcp_rtt_us;

    int has_cert_verify;
    int cert_verify_ok;
    int has_cert_fingerprint;
    int cert_fingerprint_ok;

    /* checks (only emitted when handshake_ok) */
    int chk_handshake_ok;
    int chk_tls_version_ok;
    int chk_cipher_ok;
    int chk_group_ok;
    int chk_single_group;
    int chk_single_key_share;
    int chk_server_key_share_ok;
    int chk_session_not_reused;
    int chk_no_tickets;
    int chk_no_hrr;
    int chk_no_early_data;
    int chk_cert_verify_ok;
    int chk_cert_fingerprint_ok;

    /* rss + memory probe */
    uint64_t rss_kib;
    int heap_valid;
    pqb_heap_snapshot heap;
} tls_sample;

static void sample_init(tls_sample *s, const tls_opts *o, int idx)
{
    memset(s, 0, sizeof(*s));
    s->connection_index = idx;
    s->is_warmup = idx < o->warmup;
    s->sample_index = s->is_warmup ? idx : idx - o->warmup;
    s->status = "handshake_failed";
    s->extra_rtts = 0;
    s->client_key_shares = -1;
    s->client_supported_groups = -1;
    s->server_key_shares = -1;
    s->scope = SCOPE_NONE;
}

static void oj_u64(FILE *f, int has, uint64_t v)
{
    if (has)
        fprintf(f, "%llu", (unsigned long long)v);
    else
        fputs("null", f);
}

static void oj_i64(FILE *f, int has, long long v)
{
    if (has)
        fprintf(f, "%lld", v);
    else
        fputs("null", f);
}

static void oj_bool(FILE *f, int has, int v)
{
    if (!has)
        fputs("null", f);
    else
        fputs(v ? "true" : "false", f);
}

static void oj_str(FILE *f, const char *s)
{
    pqb_json_string(f, s);
}

static void sample_emit(FILE *out, const tls_opts *o, const char *role, tls_sample *s)
{
    int is_client = (strcmp(role, "client") == 0);
    s->rss_kib = pqb_rss_kib();
    fprintf(out, "{\"schema_version\":");
    oj_str(out, PQB_SCHEMA_VERSION);
    fputs(",\"record_type\":\"sample\",\"benchmark\":\"tls\",\"run_id\":", out);
    oj_str(out, o->run_id);
    fputs(",\"profile\":", out);
    oj_str(out, o->profile);
    fputs(",\"environment_class\":", out);
    oj_str(out, o->environment_class);
    fputs(",\"tool_version\":", out);
    oj_str(out, o->tool_version);
    fputs(",\"algorithm\":", out);
    oj_str(out, o->algorithm);
    fputs(",\"group\":", out);
    oj_str(out, o->group);
    fputs(",\"family\":", out);
    oj_str(out, o->family);
    fputs(",\"category\":", out);
    oj_str(out, o->category);
    fputs(",\"classical_component\":", out);
    oj_str(out, o->classical_component);
    fputs(",\"operation\":\"tls_handshake\",\"scenario\":", out);
    oj_str(out, o->scenario);
    fputs(",\"role\":", out);
    oj_str(out, role);
    fputs(",\"phase\":", out);
    oj_str(out, s->is_warmup ? "warmup" : "measure");
    fprintf(out, ",\"sample_index\":%d,\"connection_index\":%d", s->sample_index,
            s->connection_index);
    fputs(",\"duration_ns\":", out);
    oj_u64(out, s->has_duration, s->duration_ns);
    fputs(",\"cpu_ns\":", out);
    oj_u64(out, s->has_cpu, s->cpu_ns);
    fputs(",\"status\":", out);
    oj_str(out, s->status);
    fprintf(out, ",\"ok\":%s,\"error\":", s->ok ? "true" : "false");
    oj_str(out, s->error[0] != '\0' ? s->error : NULL);

    /* TLS timing */
    fprintf(out, ",\"tcp_nodelay\":%s", o->tcp_nodelay ? "true" : "false");
    fputs(",\"tcp_connect_ns\":", out);
    oj_u64(out, is_client && s->has_tcp_connect, s->tcp_connect_ns);
    fputs(",\"tcp_connect_cpu_ns\":", out);
    oj_u64(out, is_client && s->has_tcp_connect, s->tcp_connect_cpu_ns);
    fputs(",\"total_wall_ns\":", out);
    oj_u64(out, is_client && s->has_total_wall, s->total_wall_ns);

    fputs(",\"tls_version\":", out);
    oj_str(out, s->tls_version[0] ? s->tls_version : NULL);
    fputs(",\"cipher_suite\":", out);
    oj_str(out, s->cipher_suite[0] ? s->cipher_suite : NULL);
    fputs(",\"negotiated_group\":", out);
    oj_str(out, s->negotiated_group[0] ? s->negotiated_group : NULL);
    fputs(",\"negotiated_group_native\":", out);
    oj_str(out, s->negotiated_group_native[0] ? s->negotiated_group_native : NULL);
    fputs(",\"expected_group\":", out);
    oj_str(out, o->group);
    fputs(",\"server_selected_group\":", out);
    oj_str(out, s->server_selected_group[0] ? s->server_selected_group : NULL);
    fputs(",\"session_reused\":", out);
    oj_bool(out, s->has_session_reused, s->session_reused);
    fputs(",\"early_data\":", out);
    oj_bool(out, s->has_early_data, s->early_data);
    fprintf(out, ",\"hrr\":%s", s->hrr ? "true" : "false");
    fprintf(out, ",\"clienthello_count\":%lu", s->clienthello_count);
    fprintf(out, ",\"serverhello_count\":%lu", s->serverhello_count);
    fputs(",\"client_key_shares\":", out);
    oj_i64(out, s->has_client_key_shares, s->client_key_shares);
    fputs(",\"client_supported_groups\":", out);
    oj_i64(out, s->has_client_supported_groups, s->client_supported_groups);
    fputs(",\"client_key_share_group_id\":", out);
    oj_u64(out, s->has_client_kex_group, s->client_kex_group_id);
    fputs(",\"server_key_shares\":", out);
    oj_i64(out, s->has_server_key_shares, s->server_key_shares);
    fputs(",\"server_selected_group_id\":", out);
    oj_u64(out, s->has_server_selected_group, s->server_selected_group_id);
    fprintf(out, ",\"new_session_tickets\":%lu", s->new_session_tickets);
    fprintf(out, ",\"handshake_messages\":%lu", s->handshake_messages);
    fputs(",\"clienthello_bytes\":", out);
    oj_u64(out, s->clienthello_bytes > 0, s->clienthello_bytes);
    fprintf(out, ",\"handshake_message_bytes\":%llu",
            (unsigned long long)s->handshake_message_bytes);
    fputs(",\"handshake_wire_bytes_in\":", out);
    oj_u64(out, s->has_wire_bytes, s->wire_in);
    fputs(",\"handshake_wire_bytes_out\":", out);
    oj_u64(out, s->has_wire_bytes, s->wire_out);
    fputs(",\"handshake_wire_bytes\":", out);
    oj_u64(out, s->has_wire_bytes, s->wire_in + s->wire_out);
    fputs(",\"bytes_scope\":", out);
    oj_str(out, s->scope == SCOPE_WIRE ? "wire"
                : (s->scope == SCOPE_MESSAGES ? "handshake_messages" : NULL));
    fputs(",\"tcp_segs_in\":", out);
    oj_u64(out, is_client && s->has_tcpinfo, s->tcp_segs_in);
    fputs(",\"tcp_segs_out\":", out);
    oj_u64(out, is_client && s->has_tcpinfo, s->tcp_segs_out);
    fputs(",\"tcp_rtt_us\":", out);
    oj_u64(out, is_client && s->has_tcpinfo, s->tcp_rtt_us);
    fprintf(out, ",\"extra_rtts\":%d", s->extra_rtts);
    fputs(",\"cert_verify_ok\":", out);
    oj_bool(out, is_client && s->has_cert_verify, s->cert_verify_ok);

    /* checks */
    fputs(",\"checks\":{\"handshake_ok\":", out);
    fputs(s->chk_handshake_ok ? "true" : "false", out);
    if (s->chk_handshake_ok) {
        fprintf(out,
                ",\"tls_version_ok\":%s,\"cipher_ok\":%s,\"group_ok\":%s,"
                "\"single_group\":%s,\"single_key_share\":%s,"
                "\"server_key_share_ok\":%s,\"session_not_reused\":%s,"
                "\"no_tickets\":%s,\"no_hrr\":%s,\"no_early_data\":%s",
                s->chk_tls_version_ok ? "true" : "false",
                s->chk_cipher_ok ? "true" : "false",
                s->chk_group_ok ? "true" : "false",
                s->chk_single_group ? "true" : "false",
                s->chk_single_key_share ? "true" : "false",
                s->chk_server_key_share_ok ? "true" : "false",
                s->chk_session_not_reused ? "true" : "false",
                s->chk_no_tickets ? "true" : "false",
                s->chk_no_hrr ? "true" : "false",
                s->chk_no_early_data ? "true" : "false");
        if (is_client) {
            fprintf(out, ",\"cert_verify_ok\":%s,\"cert_fingerprint_ok\":%s",
                    s->chk_cert_verify_ok ? "true" : "false",
                    s->chk_cert_fingerprint_ok ? "true" : "false");
        }
    }
    fputs("},\"rss_kib\":", out);
    fprintf(out, "%llu", (unsigned long long)s->rss_kib);

    if (o->memory_probe) {
        fputs(",\"heap_baseline_bytes\":", out);
        oj_u64(out, s->heap_valid, s->heap.baseline_bytes);
        fputs(",\"heap_peak_bytes\":", out);
        oj_u64(out, s->heap_valid, s->heap.peak_bytes);
        fputs(",\"heap_peak_delta_bytes\":", out);
        oj_u64(out, s->heap_valid, s->heap.peak_delta_bytes);
        fputs(",\"heap_alloc_bytes_total\":", out);
        oj_u64(out, s->heap_valid, s->heap.alloc_bytes_total);
        fputs(",\"heap_alloc_count\":", out);
        oj_u64(out, s->heap_valid, s->heap.alloc_count);
        fputs(",\"heap_free_bytes_total\":", out);
        oj_u64(out, s->heap_valid, s->heap.free_bytes_total);
        fputs(",\"heap_live_bytes_after\":", out);
        oj_u64(out, s->heap_valid, s->heap.live_bytes_after);
    }
    fprintf(out, ",\"timing_instrumented\":%s}\n", o->memory_probe ? "true" : "false");
    fflush(out);
}

/* ------------------------------------------------------------------------- */
/* Runtime context and run summary                                            */
/* ------------------------------------------------------------------------- */

typedef struct {
    OSSL_PROVIDER *def_prov;
    OSSL_PROVIDER *oqs_prov;
    group_registry reg;
    expected_group eg;
    SSL_CTX *ctx;
    unsigned char cert_sha256[32];
    char cert_sha256_hex[65];
    allow_list allow;
    struct sockaddr_storage addr;
    socklen_t addrlen;
    char addr_text[160];
    char listen_addr[160];
    int listen_fd;
    int listen_port;
    int mem_hook_loaded;
} runtime;

typedef struct {
    const char *role;
    int completed;
    int ok;
    int failed;
    status_counter sc;
    char first_error[640];
    int first_failure_conn;
    const char *bytes_scope;
    const char *cert_sha256_hex;
    const char *provider_path;
    const char *listen_addr;
    int has_listen_port;
    int listen_port;
    const char *target_addr;
    int mem_hook_loaded;
    int exit_code;
    const char *final_status;
    const char *final_error;
} run_summary;

static void summary_init(run_summary *sum, const char *role)
{
    memset(sum, 0, sizeof(*sum));
    sum->role = role;
    sum->first_failure_conn = -1;
}

static void summary_note(run_summary *sum, const tls_sample *s)
{
    sum->completed++;
    sc_add(&sum->sc, s->status);
    if (s->ok) {
        sum->ok++;
    } else {
        sum->failed++;
        if (sum->first_error[0] == '\0') {
            snprintf(sum->first_error, sizeof(sum->first_error), "%.120s: %.480s",
                     s->status, s->error[0] ? s->error : "(no detail)");
            sum->first_failure_conn = s->connection_index;
        }
    }
}

static char *build_details_json(const tls_opts *o, const run_summary *sum,
                                const expected_group *eg)
{
    jbuf b;
    int first = 1;
    int i;
    char *out;
    const char *bytes_scope = sum->bytes_scope;
    jb_init(&b);
    if (b.failed)
        return NULL;
    jb_put(&b, "{");
    jb_str(&b, "role", sum->role, &first);
    jb_str(&b, "group", o->group, &first);
    jb_str(&b, "expected_group", o->group, &first);
    jb_str(&b, "scenario", o->scenario, &first);
    jb_str(&b, "algorithm", o->algorithm, &first);
    jb_str(&b, "family", o->family, &first);
    jb_str(&b, "category", o->category, &first);
    jb_str(&b, "classical_component", o->classical_component, &first);
    jb_u64(&b, "handshakes", (uint64_t)o->handshakes, &first);
    jb_u64(&b, "warmup", (uint64_t)o->warmup, &first);
    jb_u64(&b, "total_connections", (uint64_t)o->total, &first);
    jb_u64(&b, "completed_connections", (uint64_t)sum->completed, &first);
    jb_u64(&b, "ok_connections", (uint64_t)sum->ok, &first);
    jb_u64(&b, "failed_connections", (uint64_t)sum->failed, &first);
    jb_u64(&b, "timeout_ms", (uint64_t)o->timeout_ms, &first);
    if (!o->is_server)
        jb_u64(&b, "connect_timeout_ms", (uint64_t)o->connect_timeout_ms, &first);
    jb_bool(&b, "tcp_nodelay", o->tcp_nodelay, &first);
    if (o->is_server)
        jb_u64(&b, "idle_timeout_ms", (uint64_t)o->idle_timeout_ms, &first);
    else
        jb_null(&b, "idle_timeout_ms", &first);
    jb_kv(&b, "status_counts", &first);
    jb_put(&b, "{");
    {
        int first_sc = 1;
        for (i = 0; i < sum->sc.n; i++) {
            if (sum->sc.counts[i] <= 0)
                continue;
            jb_kv(&b, sum->sc.names[i], &first_sc);
            jb_putf(&b, "%d", sum->sc.counts[i]);
        }
    }
    jb_put(&b, "}");
    jb_str(&b, "first_error", sum->first_error[0] ? sum->first_error : NULL, &first);
    if (sum->first_failure_conn >= 0)
        jb_i64(&b, "first_failure_connection", (long long)sum->first_failure_conn, &first);
    else
        jb_null(&b, "first_failure_connection", &first);

    if (o->is_server) {
        jb_str(&b, "bind_host", o->bind_host, &first);
        jb_u64(&b, "requested_port", (uint64_t)o->port, &first);
        if (sum->has_listen_port)
            jb_u64(&b, "listen_port", (uint64_t)sum->listen_port, &first);
        else
            jb_null(&b, "listen_port", &first);
        jb_str(&b, "listen_addr", sum->listen_addr != NULL ? sum->listen_addr : NULL, &first);
    } else {
        jb_str(&b, "host", o->host, &first);
        jb_u64(&b, "port", (uint64_t)o->port, &first);
        jb_str(&b, "target_addr", sum->target_addr != NULL ? sum->target_addr : NULL, &first);
    }

    jb_str(&b, "provider_path", o->provider_path, &first);
    jb_kv(&b, "providers", &first);
    jb_put(&b, "[\"default\",\"oqsprovider\"]");
    jb_str(&b, "openssl_version", OpenSSL_version(OPENSSL_VERSION), &first);
    jb_str(&b, "cert_path", o->cert, &first);
    jb_str(&b, "cert_sha256", sum->cert_sha256_hex != NULL ? sum->cert_sha256_hex : NULL, &first);
    jb_str(&b, "key_path", o->is_server ? o->key : NULL, &first);
    jb_str(&b, "cipher_suite", TLS_CIPHER_SUITE, &first);
    jb_str(&b, "sigalg", TLS_SIGALG, &first);
    jb_str(&b, "min_tls_version", "TLSv1.3", &first);
    jb_str(&b, "max_tls_version", "TLSv1.3", &first);
    jb_str(&b, "bytes_scope", bytes_scope, &first);
    jb_bool(&b, "memory_probe", o->memory_probe, &first);
    jb_bool(&b, "memory_hook_loaded", sum->mem_hook_loaded, &first);
    jb_bool(&b, "rss_trace", o->rss_trace, &first);
    jb_bool(&b, "timing_instrumented", o->memory_probe, &first);
    jb_bool(&b, "expected_group_known", eg != NULL ? eg->known : 0, &first);
    if (eg != NULL && eg->known && eg->has_wire_id)
        jb_u64(&b, "expected_group_wire_id", (uint64_t)eg->wire_id, &first);
    else
        jb_null(&b, "expected_group_wire_id", &first);
    if (eg != NULL && eg->expected_nid >= 0)
        jb_i64(&b, "expected_group_nid", (long long)eg->expected_nid, &first);
    else
        jb_null(&b, "expected_group_nid", &first);
    jb_u64(&b, "exit_code", (uint64_t)(sum->exit_code >= 0 ? sum->exit_code : 0), &first);
    jb_bool(&b, "rss_valid", 1, &first);
    jb_put(&b, "}");
    if (b.failed) {
        jb_free(&b);
        return NULL;
    }
    out = b.p;
    b.p = NULL;
    jb_free(&b);
    return out;
}

/* ------------------------------------------------------------------------- */
/* TLS context / certificate helpers                                          */
/* ------------------------------------------------------------------------- */

static int cert_sha256_from_file(const char *path, unsigned char out[32],
                                 char hex[65], char *err, size_t errlen)
{
    FILE *f;
    X509 *x;
    unsigned char md[EVP_MAX_MD_SIZE];
    unsigned int mdlen = 0;
    int i;
    if (path == NULL || path[0] == '\0') {
        set_err(err, errlen, "certificate path is empty");
        return -1;
    }
    f = fopen(path, "r");
    if (f == NULL) {
        set_err(err, errlen, "cannot open certificate '%s': %s", path, strerror(errno));
        return -1;
    }
    x = PEM_read_X509(f, NULL, NULL, NULL);
    fclose(f);
    if (x == NULL) {
        char q[256];
        err_queue_string(q, sizeof(q));
        set_err(err, errlen, "cannot parse PEM certificate '%s': %s", path,
                q[0] ? q : "(no detail)");
        return -1;
    }
    if (X509_digest(x, EVP_sha256(), md, &mdlen) != 1 || mdlen != 32) {
        set_err(err, errlen, "cannot compute SHA-256 fingerprint of '%s'", path);
        X509_free(x);
        return -1;
    }
    X509_free(x);
    memcpy(out, md, 32);
    for (i = 0; i < 32; i++)
        snprintf(hex + i * 2, 3, "%02x", md[i]);
    hex[64] = '\0';
    return 0;
}

static int configure_tls_ctx(SSL_CTX *ctx, int is_server, const tls_opts *o,
                             const unsigned char cert_sha[32], char *err, size_t errlen)
{
    char q[384];
    if (SSL_CTX_set_min_proto_version(ctx, TLS1_3_VERSION) != 1
        || SSL_CTX_set_max_proto_version(ctx, TLS1_3_VERSION) != 1) {
        err_queue_string(q, sizeof(q));
        set_err(err, errlen, "cannot restrict TLS version to 1.3: %s", q);
        return -1;
    }
    if (SSL_CTX_set_ciphersuites(ctx, TLS_CIPHER_SUITE) != 1) {
        err_queue_string(q, sizeof(q));
        set_err(err, errlen, "cannot set cipher suite %s: %s", TLS_CIPHER_SUITE, q);
        return -1;
    }
    if (SSL_CTX_set1_sigalgs_list(ctx, TLS_SIGALG) != 1) {
        err_queue_string(q, sizeof(q));
        set_err(err, errlen, "cannot set signature algorithms %s: %s", TLS_SIGALG, q);
        return -1;
    }
    SSL_CTX_set_session_cache_mode(ctx, SSL_SESS_CACHE_OFF);
    SSL_CTX_set_options(ctx, SSL_OP_NO_TICKET);
    SSL_CTX_set_num_tickets(ctx, 0);
    SSL_CTX_set_max_early_data(ctx, 0);

    if (is_server) {
        SSL_CTX_set_verify(ctx, SSL_VERIFY_NONE, NULL);
        if (SSL_CTX_use_certificate_chain_file(ctx, o->cert) != 1) {
            err_queue_string(q, sizeof(q));
            set_err(err, errlen, "cannot load server certificate '%s': %s", o->cert, q);
            return -1;
        }
        if (SSL_CTX_use_PrivateKey_file(ctx, o->key, SSL_FILETYPE_PEM) != 1) {
            err_queue_string(q, sizeof(q));
            set_err(err, errlen, "cannot load server private key '%s': %s", o->key, q);
            return -1;
        }
        if (SSL_CTX_check_private_key(ctx) != 1) {
            err_queue_string(q, sizeof(q));
            set_err(err, errlen, "server certificate and private key do not match: %s", q);
            return -1;
        }
    } else {
        SSL_CTX_set_verify(ctx, SSL_VERIFY_PEER, NULL);
        if (SSL_CTX_load_verify_locations(ctx, o->cert, NULL) != 1) {
            err_queue_string(q, sizeof(q));
            set_err(err, errlen, "cannot load trust anchor '%s': %s", o->cert, q);
            return -1;
        }
        (void)cert_sha;
    }
    return 0;
}

/* ------------------------------------------------------------------------- */
/* Network helpers                                                            */
/* ------------------------------------------------------------------------- */

static int configure_peer_socket(int fd, const tls_opts *o, char *err, size_t errlen)
{
    struct timeval tv;
    tv.tv_sec = o->timeout_ms / 1000;
    tv.tv_usec = (o->timeout_ms % 1000) * 1000;
    if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv)) < 0
        || setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv)) < 0
        || setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &o->tcp_nodelay, sizeof(o->tcp_nodelay)) < 0) {
        set_err(err, errlen, "setting TLS socket options: %s", strerror(errno));
        return -1;
    }
    return 0;
}

static int create_listener(const struct sockaddr *sa, socklen_t salen, int *fd_out,
                           int *port_out, char *err, size_t errlen)
{
    int fd, one = 1;
    struct sockaddr_storage ss;
    socklen_t sl = sizeof(ss);
    fd = socket(sa->sa_family, SOCK_STREAM, 0);
    if (fd < 0) {
        set_err(err, errlen, "socket: %s", strerror(errno));
        return -1;
    }
    (void)setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    if (bind(fd, sa, salen) != 0) {
        set_err(err, errlen, "bind: %s", strerror(errno));
        close(fd);
        return -1;
    }
    if (listen(fd, 128) != 0) {
        set_err(err, errlen, "listen: %s", strerror(errno));
        close(fd);
        return -1;
    }
    *port_out = 0;
    if (getsockname(fd, (struct sockaddr *)&ss, &sl) == 0) {
        if (ss.ss_family == AF_INET)
            *port_out = ntohs(((struct sockaddr_in *)&ss)->sin_port);
        else if (ss.ss_family == AF_INET6)
            *port_out = ntohs(((struct sockaddr_in6 *)&ss)->sin6_port);
    }
    *fd_out = fd;
    return 0;
}

static int write_ready_file(const char *path, int port, char *err, size_t errlen)
{
    char tmp[PATH_MAX];
    FILE *f;
    int n;
    if (path == NULL || path[0] == '\0')
        return 0;
    n = snprintf(tmp, sizeof(tmp), "%s.tmp.%ld", path, (long)getpid());
    if (n < 0 || (size_t)n >= sizeof(tmp)) {
        set_err(err, errlen, "ready-file path too long");
        return -1;
    }
    f = fopen(tmp, "w");
    if (f == NULL) {
        set_err(err, errlen, "cannot create ready-file '%s': %s", tmp, strerror(errno));
        return -1;
    }
    if (fprintf(f, "%d\n", port) < 0 || fflush(f) != 0) {
        set_err(err, errlen, "cannot write ready-file '%s': %s", tmp, strerror(errno));
        fclose(f);
        unlink(tmp);
        return -1;
    }
    if (fclose(f) != 0) {
        set_err(err, errlen, "cannot close ready-file '%s': %s", tmp, strerror(errno));
        unlink(tmp);
        return -1;
    }
    if (rename(tmp, path) != 0) {
        set_err(err, errlen, "cannot publish ready-file '%s': %s", path, strerror(errno));
        unlink(tmp);
        return -1;
    }
    return 0;
}

/*
 * Nonblocking TCP connect with poll() timeout; measures tcp_connect_ns and
 * tcp_connect_cpu_ns around connect establishment only, then restores blocking
 * mode and applies SO_RCVTIMEO/SO_SNDTIMEO for the handshake.
 */
static int tcp_connect(const struct sockaddr *sa, socklen_t salen, const tls_opts *o,
                       int *fd_out, int *timed_out, uint64_t *connect_ns,
                       uint64_t *connect_cpu_ns, char *err, size_t errlen)
{
    int timeout_ms = o->connect_timeout_ms;
    int fd, flags, r, saved, pr, soerr = 0;
    socklen_t sl;
    struct pollfd pfd;
    uint64_t t0, t1, c0, c1;
    *fd_out = -1;
    *timed_out = 0;
    *connect_ns = 0;
    *connect_cpu_ns = 0;
    fd = socket(sa->sa_family, SOCK_STREAM, 0);
    if (fd < 0) {
        set_err(err, errlen, "socket: %s", strerror(errno));
        return -1;
    }
    flags = fcntl(fd, F_GETFL, 0);
    if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0) {
        set_err(err, errlen, "fcntl(O_NONBLOCK): %s", strerror(errno));
        close(fd);
        return -1;
    }
    t0 = pqb_monotonic_ns();
    c0 = pqb_cpu_ns();
    r = connect(fd, sa, salen);
    saved = errno;
    if (r != 0 && saved != EINPROGRESS) {
        t1 = pqb_monotonic_ns();
        c1 = pqb_cpu_ns();
        *connect_ns = t1 - t0;
        *connect_cpu_ns = c1 - c0;
        set_err(err, errlen, "connect: %s", strerror(saved));
        close(fd);
        return -1;
    }
    if (r != 0) {
        pfd.fd = fd;
        pfd.events = POLLOUT;
        pfd.revents = 0;
        do {
            pr = poll(&pfd, 1, timeout_ms);
        } while (pr < 0 && errno == EINTR);
        if (pr == 0) {
            t1 = pqb_monotonic_ns();
            c1 = pqb_cpu_ns();
            *connect_ns = t1 - t0;
            *connect_cpu_ns = c1 - c0;
            *timed_out = 1;
            set_err(err, errlen, "connect timed out after %d ms", timeout_ms);
            close(fd);
            return -1;
        }
        if (pr < 0) {
            t1 = pqb_monotonic_ns();
            c1 = pqb_cpu_ns();
            *connect_ns = t1 - t0;
            *connect_cpu_ns = c1 - c0;
            set_err(err, errlen, "poll(connect): %s", strerror(errno));
            close(fd);
            return -1;
        }
        sl = sizeof(soerr);
        if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &soerr, &sl) != 0)
            soerr = errno;
        if (soerr != 0) {
            t1 = pqb_monotonic_ns();
            c1 = pqb_cpu_ns();
            *connect_ns = t1 - t0;
            *connect_cpu_ns = c1 - c0;
            set_err(err, errlen, "connect: %s", strerror(soerr));
            close(fd);
            return -1;
        }
    }
    t1 = pqb_monotonic_ns();
    c1 = pqb_cpu_ns();
    *connect_ns = t1 - t0;
    *connect_cpu_ns = c1 - c0;
    if (fcntl(fd, F_SETFL, flags & ~O_NONBLOCK) < 0) {
        set_err(err, errlen, "fcntl(blocking): %s", strerror(errno));
        close(fd);
        return -1;
    }
    if (configure_peer_socket(fd, o, err, errlen) != 0) {
        close(fd);
        return -1;
    }
    *fd_out = fd;
    return 0;
}

/*
 * Wait for and accept one connection; idle_timeout_ms bounds the accept wait
 * and timeout_ms is applied as SO_RCVTIMEO/SO_SNDTIMEO on the
 * accepted socket so a stalled client cannot hang the server.
 */
static int server_accept(int listen_fd, const tls_opts *o, int *timed_out, char *err, size_t errlen)
{
    int idle_timeout_ms = o->idle_timeout_ms;
    struct pollfd pfd;
    int pr, fd;
    *timed_out = 0;
    pfd.fd = listen_fd;
    pfd.events = POLLIN;
    pfd.revents = 0;
    do {
        pr = poll(&pfd, 1, idle_timeout_ms);
    } while (pr < 0 && errno == EINTR);
    if (pr == 0) {
        *timed_out = 1;
        set_err(err, errlen, "accept timed out after %d ms waiting for next connection",
                idle_timeout_ms);
        return -1;
    }
    if (pr < 0) {
        set_err(err, errlen, "poll(accept): %s", strerror(errno));
        return -1;
    }
    do {
        fd = accept(listen_fd, NULL, NULL);
    } while (fd < 0 && errno == EINTR);
    if (fd < 0) {
        set_err(err, errlen, "accept: %s", strerror(errno));
        return -1;
    }
    if (configure_peer_socket(fd, o, err, errlen) != 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static void get_tcpinfo(int fd, tls_sample *s)
{
#ifdef TCP_INFO
    struct tcp_info ti;
    socklen_t len = sizeof(ti);
    memset(&ti, 0, sizeof(ti));
    if (getsockopt(fd, IPPROTO_TCP, TCP_INFO, &ti, &len) == 0) {
        s->has_tcpinfo = 1;
        s->tcp_segs_in = ti.tcpi_segs_in;
        s->tcp_segs_out = ti.tcpi_segs_out;
        s->tcp_rtt_us = ti.tcpi_rtt;
    }
#else
    (void)fd;
    (void)s;
#endif
}

/* ------------------------------------------------------------------------- */
/* Handshake evaluation                                                       */
/* ------------------------------------------------------------------------- */

static void fill_from_msg(tls_sample *s, const msg_stats *ms)
{
    s->clienthello_count = ms->clienthello_count;
    s->serverhello_count = ms->serverhello_count;
    s->new_session_tickets = ms->new_session_tickets;
    s->handshake_messages = ms->handshake_messages;
    s->clienthello_bytes = ms->clienthello_bytes;
    s->handshake_message_bytes = ms->handshake_message_bytes;
    s->client_key_shares = (long)ms->client_key_shares;
    s->has_client_key_shares = (ms->client_key_shares >= 0);
    s->client_supported_groups = (long)ms->client_supported_groups;
    s->has_client_supported_groups = (ms->client_supported_groups >= 0);
    s->has_client_kex_group = ms->client_kex_group_valid;
    s->client_kex_group_id = ms->client_kex_group_id;
    s->server_key_shares = (long)ms->server_key_shares;
    s->has_server_key_shares = (ms->server_key_shares >= 0);
    s->has_server_selected_group = ms->server_selected_valid;
    s->server_selected_group_id = ms->server_selected_group_id;
    s->hrr = ms->hrr;
    s->extra_rtts = ms->hrr ? 1 : 0;
}

static const char *classify_failure(int is_client, int timed_out, int cert_failed,
                                    unsigned long ch_count, unsigned long sh_count,
                                    int hrr)
{
    (void)is_client;
    if (cert_failed)
        return "cert_verify_failed";
    if (timed_out)
        return "timeout";
    if (hrr || ch_count > 1 || sh_count > 1)
        return "hrr";
    return "handshake_failed";
}

/*
 * Fill a sample after a failed SSL_connect/SSL_accept.  `detail` is the
 * collected OpenSSL/syscall error text; `timed_out` is set by the caller from
 * errno or elapsed time.
 */
static void evaluate_failure(tls_sample *s, SSL *ssl, const msg_stats *ms, int is_client,
                             int timed_out, const char *detail)
{
    long vr = X509_V_OK;
    int cert_failed = 0;
    int peer_present = 0;
    fill_from_msg(s, ms);
    s->tls_attempted = 1;
    s->handshake_ok = 0;
    s->chk_handshake_ok = 0;
    s->ok = 0;
    if (is_client) {
        X509 *peer = SSL_get1_peer_certificate(ssl);
        vr = SSL_get_verify_result(ssl);
        peer_present = (peer != NULL);
        if (vr != X509_V_OK)
            cert_failed = 1;
        if (cert_failed) {
            s->has_cert_verify = 1;
            s->cert_verify_ok = 0;
        } else if (peer_present) {
            s->has_cert_verify = 1;
            s->cert_verify_ok = 1;
        }
        if (peer != NULL)
            X509_free(peer);
    }
    s->status = classify_failure(is_client, timed_out, cert_failed, ms->clienthello_count,
                                 ms->serverhello_count, ms->hrr);
    if (cert_failed) {
        set_err(s->error, sizeof(s->error), "certificate verification failed: %s%s%s",
                X509_verify_cert_error_string(vr), (detail && detail[0]) ? "; " : "",
                detail ? detail : "");
    } else if (strcmp(s->status, "timeout") == 0) {
        set_err(s->error, sizeof(s->error), "TLS handshake timed out (%s): %s",
                is_client ? "SSL_connect" : "SSL_accept", detail ? detail : "");
    } else if (strcmp(s->status, "hrr") == 0) {
        set_err(s->error, sizeof(s->error),
                "HelloRetryRequest / repeated ClientHello observed during failed handshake "
                "(clienthello_count=%lu serverhello_count=%lu): %s",
                ms->clienthello_count, ms->serverhello_count, detail ? detail : "");
    } else {
        set_err(s->error, sizeof(s->error), "%s failed: %s",
                is_client ? "SSL_connect" : "SSL_accept", detail ? detail : "");
    }
}

/*
 * Fill a sample after a successful TLS 1.3 handshake, run every invariant check
 * and classify status.  See the header comment for the check set.
 */
static void evaluate_success(tls_sample *s, SSL *ssl, const msg_stats *ms,
                             const expected_group *eg, const group_registry *reg,
                             const unsigned char expected_cert_sha[32], int is_client,
                             long verify_result, X509 *peer)
{
    const char *native;
    const char *ver;
    const SSL_CIPHER *ciph;
    const char *cname;
    char tlsname[160];
    char selected_name[160];
    int tls_version_ok, cipher_ok, group_ok;
    int single_group, single_key_share, server_key_share_ok;
    int session_reused, has_ticket = 0, no_tickets, no_early_data, early_data;
    int cert_verify_ok = 0, cert_fp_ok = 0;
    int ed_status;
    const char *status;
    SSL_SESSION *sess;

    fill_from_msg(s, ms);
    s->tls_attempted = 1;
    s->handshake_ok = 1;

    native = SSL_get0_group_name(ssl);
    ver = SSL_get_version(ssl);
    ciph = SSL_get_current_cipher(ssl);
    cname = (ciph != NULL) ? SSL_CIPHER_get_name(ciph) : NULL;

    tls_version_ok = (SSL_version(ssl) == TLS1_3_VERSION) && (ver != NULL)
                     && (strcmp(ver, "TLSv1.3") == 0);
    cipher_ok = (cname != NULL) && (strcmp(cname, TLS_CIPHER_SUITE) == 0);

    /* Resolve expected canonical tlsname for default-provider groups. */
    snprintf(tlsname, sizeof(tlsname), "%s", eg->tlsname);
    if (tlsname[0] == '\0' && eg->known && eg->expected_nid >= 0) {
        const char *tn = SSL_group_to_name(ssl, eg->expected_nid);
        if (tn != NULL)
            snprintf(tlsname, sizeof(tlsname), "%s", tn);
    }

    /* Normalize negotiated group to the registry/provider name. */
    snprintf(selected_name, sizeof(selected_name), "%s", "");
    if (eg->known && ms->server_selected_valid && eg->has_wire_id
        && ms->server_selected_group_id == eg->wire_id) {
        snprintf(selected_name, sizeof(selected_name), "%s", eg->cap_name);
        snprintf(s->negotiated_group, sizeof(s->negotiated_group), "%s", eg->cap_name);
    } else if (ms->server_selected_valid) {
        const group_cap *sc = reg_find_by_id(reg, ms->server_selected_group_id);
        if (sc != NULL) {
            snprintf(selected_name, sizeof(selected_name), "%s", sc->name);
            snprintf(s->negotiated_group, sizeof(s->negotiated_group), "%s", sc->name);
        }
    }
    if (s->negotiated_group[0] == '\0' && native != NULL)
        snprintf(s->negotiated_group, sizeof(s->negotiated_group), "%s", native);
    if (native != NULL)
        snprintf(s->negotiated_group_native, sizeof(s->negotiated_group_native), "%s", native);
    if (selected_name[0] != '\0')
        snprintf(s->server_selected_group, sizeof(s->server_selected_group), "%s", selected_name);

    /* group_ok: wire group id + OpenSSL internal NID + canonical name all agree. */
    group_ok = 1;
    if (eg->known) {
        if (eg->has_wire_id) {
            if (!ms->server_selected_valid || ms->server_selected_group_id != eg->wire_id)
                group_ok = 0;
            if (!ms->client_kex_group_valid || ms->client_kex_group_id != eg->wire_id)
                group_ok = 0;
        }
        if (eg->expected_nid >= 0 && (int)SSL_get_negotiated_group(ssl) != eg->expected_nid)
            group_ok = 0;
        if (tlsname[0] != '\0') {
            if (native == NULL || strcmp(native, tlsname) != 0)
                group_ok = 0;
        }
    } else {
        /* Target accepted by OpenSSL but not present in provider capabilities
         * (e.g. an alias): fall back to case-insensitive name comparison. */
        if (native == NULL || strcasecmp(native, eg->cap_name) != 0)
            group_ok = 0;
    }

    single_group = (ms->client_supported_groups == 1);
    single_key_share = (ms->client_key_shares == 1);
    server_key_share_ok = (ms->server_key_shares == 1);

    session_reused = SSL_session_reused(ssl) != 0;
    sess = SSL_get_session(ssl);
    if (sess != NULL && SSL_SESSION_has_ticket(sess) != 0)
        has_ticket = 1;
    no_tickets = (ms->new_session_tickets == 0) && (!is_client || !has_ticket);

    ed_status = (int)SSL_get_early_data_status(ssl);
    early_data = (ed_status != SSL_EARLY_DATA_NOT_SENT);
    no_early_data = !early_data;

    if (is_client) {
        unsigned int mdlen = 0;
        unsigned char md[EVP_MAX_MD_SIZE];
        cert_verify_ok = (verify_result == X509_V_OK && peer != NULL);
        if (cert_verify_ok && expected_cert_sha != NULL
            && X509_digest(peer, EVP_sha256(), md, &mdlen) == 1 && mdlen == 32
            && memcmp(md, expected_cert_sha, 32) == 0)
            cert_fp_ok = 1;
        s->has_cert_verify = 1;
        s->cert_verify_ok = cert_verify_ok;
        s->has_cert_fingerprint = 1;
        s->cert_fingerprint_ok = cert_fp_ok;
    }

    /* Populate TLS fields. */
    if (ver != NULL)
        snprintf(s->tls_version, sizeof(s->tls_version), "%s", ver);
    if (cname != NULL)
        snprintf(s->cipher_suite, sizeof(s->cipher_suite), "%s", cname);
    s->has_session_reused = 1;
    s->session_reused = session_reused;
    s->has_early_data = 1;
    s->early_data = early_data;

    s->chk_handshake_ok = 1;
    s->chk_tls_version_ok = tls_version_ok;
    s->chk_cipher_ok = cipher_ok;
    s->chk_group_ok = group_ok;
    s->chk_single_group = single_group;
    s->chk_single_key_share = single_key_share;
    s->chk_server_key_share_ok = server_key_share_ok;
    s->chk_session_not_reused = !session_reused;
    s->chk_no_tickets = no_tickets;
    s->chk_no_hrr = !ms->hrr;
    s->chk_no_early_data = no_early_data;
    s->chk_cert_verify_ok = cert_verify_ok;
    s->chk_cert_fingerprint_ok = cert_fp_ok;

    /* Classify: first failing invariant wins. */
    if (ms->hrr) {
        status = "hrr";
    } else if (ms->client_key_shares > 1) {
        status = "extra_key_share";
    } else if (ms->client_key_shares != 1) {
        status = "missing_key_share";
    } else if (ms->client_supported_groups > 1) {
        status = "extra_group";
    } else if (ms->client_supported_groups != 1) {
        status = "missing_group";
    } else if (ms->server_key_shares != 1) {
        status = "server_key_share_invalid";
    } else if (!tls_version_ok) {
        status = "wrong_version";
    } else if (!cipher_ok) {
        status = "wrong_cipher";
    } else if (!group_ok) {
        status = "wrong_group";
    } else if (session_reused) {
        status = "resumed";
    } else if (!no_tickets) {
        status = "ticket_issued";
    } else if (!no_early_data) {
        status = "early_data";
    } else if (is_client && !cert_verify_ok) {
        status = "cert_verify_failed";
    } else if (is_client && !cert_fp_ok) {
        status = "cert_fingerprint_mismatch";
    } else {
        status = "ok";
    }
    s->status = status;
    s->ok = (strcmp(status, "ok") == 0);
    if (!s->ok) {
        if (strcmp(status, "hrr") == 0) {
            set_err(s->error, sizeof(s->error),
                    "HelloRetryRequest detected: clienthello_count=%lu serverhello_count=%lu "
                    "hrr_random=%d",
                    ms->clienthello_count, ms->serverhello_count, ms->hrr_random_seen);
        } else if (strcmp(status, "extra_key_share") == 0) {
            set_err(s->error, sizeof(s->error),
                    "ClientHello offered %d key shares (expected exactly 1)",
                    ms->client_key_shares);
        } else if (strcmp(status, "missing_key_share") == 0) {
            set_err(s->error, sizeof(s->error),
                    "ClientHello key_share extension missing or empty (entries=%d)",
                    ms->client_key_shares);
        } else if (strcmp(status, "extra_group") == 0) {
            set_err(s->error, sizeof(s->error),
                    "ClientHello offered %d supported groups (expected exactly 1)",
                    ms->client_supported_groups);
        } else if (strcmp(status, "missing_group") == 0) {
            set_err(s->error, sizeof(s->error),
                    "ClientHello supported_groups extension missing or empty (entries=%d)",
                    ms->client_supported_groups);
        } else if (strcmp(status, "server_key_share_invalid") == 0) {
            set_err(s->error, sizeof(s->error),
                    "ServerHello key_share count=%d (expected exactly 1)",
                    ms->server_key_shares);
        } else if (strcmp(status, "wrong_version") == 0) {
            set_err(s->error, sizeof(s->error), "negotiated TLS version '%s' is not TLSv1.3",
                    ver != NULL ? ver : "(null)");
        } else if (strcmp(status, "wrong_cipher") == 0) {
            set_err(s->error, sizeof(s->error), "negotiated cipher '%s' is not %s",
                    cname != NULL ? cname : "(null)", TLS_CIPHER_SUITE);
        } else if (strcmp(status, "wrong_group") == 0) {
            set_err(s->error, sizeof(s->error),
                    "negotiated group '%s' (native '%s', wire id 0x%x) does not match expected "
                    "'%s' (wire id 0x%x, nid %d)",
                    s->negotiated_group[0] ? s->negotiated_group : "(null)",
                    native != NULL ? native : "(null)",
                    ms->server_selected_valid ? ms->server_selected_group_id : 0,
                    eg->cap_name, eg->has_wire_id ? eg->wire_id : 0, eg->expected_nid);
        } else if (strcmp(status, "resumed") == 0) {
            set_err(s->error, sizeof(s->error), "SSL_session_reused()=%d (resumption not allowed)",
                    SSL_session_reused(ssl));
        } else if (strcmp(status, "ticket_issued") == 0) {
            set_err(s->error, sizeof(s->error),
                    "session ticket observed (callback count=%lu client_has_ticket=%d)",
                    ms->new_session_tickets, has_ticket);
        } else if (strcmp(status, "early_data") == 0) {
            set_err(s->error, sizeof(s->error),
                    "early data status=%d (early data not allowed)", ed_status);
        } else if (strcmp(status, "cert_verify_failed") == 0) {
            set_err(s->error, sizeof(s->error), "certificate verification failed: %s (peer_cert=%s)",
                    X509_verify_cert_error_string(verify_result), peer != NULL ? "yes" : "no");
        } else if (strcmp(status, "cert_fingerprint_mismatch") == 0) {
            set_err(s->error, sizeof(s->error),
                    "peer certificate SHA-256 does not match configured trust anchor");
        }
    }
}

/* Collect a human-readable error for a failed SSL_connect/SSL_accept call. */
static void collect_ssl_failure(SSL *ssl, int ret, int saved_errno, char *out, size_t outlen)
{
    int err = SSL_get_error(ssl, ret);
    char q[384];
    err_queue_string(q, sizeof(q));
    switch (err) {
    case SSL_ERROR_SSL:
        set_err(out, outlen, "SSL error: %s", q[0] ? q : "(no error queue detail)");
        break;
    case SSL_ERROR_SYSCALL:
        if (saved_errno != 0)
            set_err(out, outlen, "syscall error: %s%s%s", strerror(saved_errno),
                    q[0] ? "; " : "", q);
        else
            set_err(out, outlen, "unexpected EOF / peer closed%s%s", q[0] ? "; " : "", q);
        break;
    case SSL_ERROR_ZERO_RETURN:
        set_err(out, outlen, "peer closed TLS connection%s%s", q[0] ? "; " : "", q);
        break;
    case SSL_ERROR_WANT_READ:
        set_err(out, outlen, "SSL_ERROR_WANT_READ (blocking socket; %s)", q[0] ? q : "no detail");
        break;
    case SSL_ERROR_WANT_WRITE:
        set_err(out, outlen, "SSL_ERROR_WANT_WRITE (blocking socket; %s)", q[0] ? q : "no detail");
        break;
    default:
        set_err(out, outlen, "SSL error %d: %s", err, q[0] ? q : "(no detail)");
        break;
    }
}

static int looks_like_timeout(int ssl_ret, int saved_errno, uint64_t elapsed_ns, int timeout_ms)
{
    (void)ssl_ret;
    if (saved_errno == EAGAIN || saved_errno == EWOULDBLOCK || saved_errno == ETIMEDOUT)
        return 1;
    if (elapsed_ns >= (uint64_t)timeout_ms * 1000000ULL * 95ULL / 100ULL)
        return 1;
    return 0;
}

/* ------------------------------------------------------------------------- */
/* Per-connection execution                                                   */
/* ------------------------------------------------------------------------- */

static int setup_ssl_bio(SSL *ssl, int fd, counting_ctx *cctx, int force_messages,
                         int *wire_used, char *err, size_t errlen)
{
    BIO *sbio;
    BIO *cbio = NULL;
    *wire_used = 0;
    sbio = BIO_new_socket(fd, BIO_NOCLOSE);
    if (sbio == NULL) {
        char q[256];
        err_queue_string(q, sizeof(q));
        set_err(err, errlen, "BIO_new_socket failed: %s", q[0] ? q : "(no detail)");
        return -1;
    }
    if (!force_messages && g_cbio_method != NULL) {
        cbio = BIO_new(g_cbio_method);
        if (cbio != NULL) {
            BIO_set_data(cbio, cctx);
            BIO_push(cbio, sbio);
            SSL_set_bio(ssl, cbio, cbio);
            *wire_used = 1;
            return 0;
        }
        /* fallback to plain socket BIO (bytes_scope=handshake_messages) */
    }
    SSL_set_bio(ssl, sbio, sbio);
    return 0;
}

static void client_attempt(const tls_opts *o, runtime *rt, tls_sample *s)
{
    uint64_t t_total0 = pqb_monotonic_ns();
    uint64_t tcp_ns = 0, tcp_cpu_ns = 0;
    int fd = -1, timed_out = 0;
    char err[640] = "";
    SSL *ssl = NULL;
    int ret = 0, saved_errno = 0;
    uint64_t t_hs0 = 0, t_hs1 = 0, c0 = 0, c1 = 0;
    int wire_used = 0;
    int force_messages;
    counting_ctx cctx;
    msg_stats ms;
    pqb_heap_snapshot heap;
    int heap_valid = 0;

    memset(&cctx, 0, sizeof(cctx));
    memset(&heap, 0, sizeof(heap));
    memset(&ms, 0, sizeof(ms));
    ms.client_key_shares = -1;
    ms.client_supported_groups = -1;
    ms.server_key_shares = -1;

    if (tcp_connect((const struct sockaddr *)&rt->addr, rt->addrlen, o, &fd,
                    &timed_out, &tcp_ns, &tcp_cpu_ns, err, sizeof(err)) != 0) {
        s->has_tcp_connect = 1;
        s->tcp_connect_ns = tcp_ns;
        s->tcp_connect_cpu_ns = tcp_cpu_ns;
        s->has_total_wall = 1;
        s->total_wall_ns = pqb_monotonic_ns() - t_total0;
        s->tls_attempted = 0;
        s->chk_handshake_ok = 0;
        s->status = timed_out ? "timeout" : "connect_failed";
        set_err(s->error, sizeof(s->error), "TCP connect failed: %s", err);
        s->ok = 0;
        return;
    }
    s->has_tcp_connect = 1;
    s->tcp_connect_ns = tcp_ns;
    s->tcp_connect_cpu_ns = tcp_cpu_ns;

    ssl = SSL_new(rt->ctx);
    if (ssl == NULL) {
        char q[256];
        err_queue_string(q, sizeof(q));
        s->status = "handshake_failed";
        set_err(s->error, sizeof(s->error), "SSL_new failed: %s", q[0] ? q : "(no detail)");
        s->tls_attempted = 0;
        s->chk_handshake_ok = 0;
        s->has_total_wall = 1;
        s->total_wall_ns = pqb_monotonic_ns() - t_total0;
        s->ok = 0;
        close(fd);
        return;
    }
    if (SSL_set1_groups_list(ssl, o->group) != 1) {
        char q[256];
        err_queue_string(q, sizeof(q));
        s->status = "group_unavailable";
        set_err(s->error, sizeof(s->error), "SSL_set1_groups_list('%s') failed: %s",
                o->group, q[0] ? q : "(no detail)");
        s->tls_attempted = 0;
        s->chk_handshake_ok = 0;
        s->has_total_wall = 1;
        s->total_wall_ns = pqb_monotonic_ns() - t_total0;
        s->ok = 0;
        SSL_free(ssl);
        close(fd);
        return;
    }

    force_messages = (o->bytes_scope != NULL && strcmp(o->bytes_scope, "messages") == 0);
    if (setup_ssl_bio(ssl, fd, &cctx, force_messages, &wire_used, err, sizeof(err)) != 0) {
        /* BIO setup failure: record handshake_failed, no TLS attempt. */
        s->status = "handshake_failed";
        set_err(s->error, sizeof(s->error), "cannot attach socket BIO to SSL: %s",
                err[0] ? err : "unknown error");
        s->tls_attempted = 0;
        s->chk_handshake_ok = 0;
        s->has_total_wall = 1;
        s->total_wall_ns = pqb_monotonic_ns() - t_total0;
        s->ok = 0;
        SSL_free(ssl);
        close(fd);
        return;
    }

    SSL_set_msg_callback(ssl, tls_msg_callback);
    SSL_set_msg_callback_arg(ssl, &ms);

    ERR_clear_error();
    errno = 0;
    t_hs0 = pqb_monotonic_ns();
    c0 = pqb_cpu_ns();
    if (o->memory_probe)
        (void)pqb_memcount_begin();
    ret = SSL_connect(ssl);
    saved_errno = errno;
    t_hs1 = pqb_monotonic_ns();
    c1 = pqb_cpu_ns();
    if (o->memory_probe)
        heap_valid = pqb_memcount_end(&heap);

    s->has_duration = 1;
    s->duration_ns = t_hs1 - t_hs0;
    s->has_cpu = 1;
    s->cpu_ns = c1 - c0;
    s->has_total_wall = 1;
    s->total_wall_ns = t_hs1 - t_total0;
    s->tls_attempted = 1;
    s->scope = wire_used ? SCOPE_WIRE : SCOPE_MESSAGES;
    if (wire_used) {
        s->has_wire_bytes = 1;
        s->wire_in = cctx.in_bytes;
        s->wire_out = cctx.out_bytes;
    }
    if (o->memory_probe) {
        if (heap_valid) {
            s->heap_valid = 1;
            s->heap = heap;
        }
    }

    if (ret == 1) {
        X509 *peer;
        long vr;
        get_tcpinfo(fd, s);
        peer = SSL_get1_peer_certificate(ssl);
        vr = SSL_get_verify_result(ssl);
        evaluate_success(s, ssl, &ms, &rt->eg, &rt->reg, rt->cert_sha256, 1, vr, peer);
        if (peer != NULL)
            X509_free(peer);
    } else {
        char detail[640] = "";
        int timed_out_hs;
        collect_ssl_failure(ssl, ret, saved_errno, detail, sizeof(detail));
        timed_out_hs = looks_like_timeout(ret, saved_errno, s->duration_ns, o->timeout_ms);
        evaluate_failure(s, ssl, &ms, 1, timed_out_hs, detail);
    }
    SSL_free(ssl);
    close(fd);
}

static void server_attempt(const tls_opts *o, runtime *rt, int fd, uint64_t t_accept,
                           tls_sample *s)
{
    SSL *ssl = NULL;
    int ret = 0, saved_errno = 0;
    uint64_t t_hs0 = 0, t_hs1 = 0, c0 = 0, c1 = 0;
    int wire_used = 0;
    int force_messages;
    counting_ctx cctx;
    msg_stats ms;
    pqb_heap_snapshot heap;
    int heap_valid = 0;
    char err[640] = "";

    memset(&cctx, 0, sizeof(cctx));
    memset(&heap, 0, sizeof(heap));
    memset(&ms, 0, sizeof(ms));
    ms.client_key_shares = -1;
    ms.client_supported_groups = -1;
    ms.server_key_shares = -1;

    ssl = SSL_new(rt->ctx);
    if (ssl == NULL) {
        char q[256];
        err_queue_string(q, sizeof(q));
        s->status = "handshake_failed";
        set_err(s->error, sizeof(s->error), "SSL_new failed: %s", q[0] ? q : "(no detail)");
        s->tls_attempted = 0;
        s->chk_handshake_ok = 0;
        s->has_duration = 1;
        s->duration_ns = pqb_monotonic_ns() - t_accept;
        s->ok = 0;
        close(fd);
        return;
    }
    if (SSL_set1_groups_list(ssl, o->group) != 1) {
        char q[256];
        err_queue_string(q, sizeof(q));
        s->status = "group_unavailable";
        set_err(s->error, sizeof(s->error), "SSL_set1_groups_list('%s') failed: %s",
                o->group, q[0] ? q : "(no detail)");
        s->tls_attempted = 0;
        s->chk_handshake_ok = 0;
        s->has_duration = 1;
        s->duration_ns = pqb_monotonic_ns() - t_accept;
        s->ok = 0;
        SSL_free(ssl);
        close(fd);
        return;
    }
    force_messages = (o->bytes_scope != NULL && strcmp(o->bytes_scope, "messages") == 0);
    if (setup_ssl_bio(ssl, fd, &cctx, force_messages, &wire_used, err, sizeof(err)) != 0) {
        s->status = "handshake_failed";
        set_err(s->error, sizeof(s->error), "cannot attach socket BIO to SSL: %s",
                err[0] ? err : "unknown error");
        s->tls_attempted = 0;
        s->chk_handshake_ok = 0;
        s->has_duration = 1;
        s->duration_ns = pqb_monotonic_ns() - t_accept;
        s->ok = 0;
        SSL_free(ssl);
        close(fd);
        return;
    }
    SSL_set_msg_callback(ssl, tls_msg_callback);
    SSL_set_msg_callback_arg(ssl, &ms);

    ERR_clear_error();
    errno = 0;
    t_hs0 = pqb_monotonic_ns();
    c0 = pqb_cpu_ns();
    if (o->memory_probe)
        (void)pqb_memcount_begin();
    ret = SSL_accept(ssl);
    saved_errno = errno;
    t_hs1 = pqb_monotonic_ns();
    c1 = pqb_cpu_ns();
    if (o->memory_probe)
        heap_valid = pqb_memcount_end(&heap);

    s->has_duration = 1;
    s->duration_ns = t_hs1 - t_accept; /* from just after accept() to after SSL_accept() */
    s->has_cpu = 1;
    s->cpu_ns = c1 - c0; /* CPU over SSL_accept() span */
    s->tls_attempted = 1;
    s->scope = wire_used ? SCOPE_WIRE : SCOPE_MESSAGES;
    if (wire_used) {
        s->has_wire_bytes = 1;
        s->wire_in = cctx.in_bytes;
        s->wire_out = cctx.out_bytes;
    }
    if (o->memory_probe && heap_valid) {
        s->heap_valid = 1;
        s->heap = heap;
    }

    if (ret == 1) {
        evaluate_success(s, ssl, &ms, &rt->eg, &rt->reg, rt->cert_sha256, 0, X509_V_OK, NULL);
    } else {
        char detail[640] = "";
        int timed_out_hs;
        collect_ssl_failure(ssl, ret, saved_errno, detail, sizeof(detail));
        timed_out_hs = looks_like_timeout(ret, saved_errno, s->duration_ns, o->timeout_ms);
        evaluate_failure(s, ssl, &ms, 0, timed_out_hs, detail);
    }
    (void)t_hs0;
    SSL_free(ssl);
    close(fd);
}

/* ------------------------------------------------------------------------- */
/* Process/JSONL plumbing                                                     */
/* ------------------------------------------------------------------------- */

static FILE *open_jsonl(const tls_opts *o, char *err, size_t errlen)
{
    FILE *f;
    if (o->jsonl == NULL)
        return stdout;
    f = fopen(o->jsonl, "w");
    if (f == NULL)
        set_err(err, errlen, "cannot open JSONL '%s': %s", o->jsonl, strerror(errno));
    return f;
}

static void close_jsonl(FILE *f)
{
    if (f != NULL && f != stdout)
        fclose(f);
    else if (f == stdout)
        fflush(stdout);
}

static void fill_summary_from_runtime(run_summary *sum, const tls_opts *o, runtime *rt)
{
    sum->cert_sha256_hex = rt->cert_sha256_hex[0] ? rt->cert_sha256_hex : NULL;
    sum->provider_path = o->provider_path;
    sum->mem_hook_loaded = rt->mem_hook_loaded;
    if (o->is_server) {
        sum->listen_addr = rt->listen_addr[0] ? rt->listen_addr : NULL;
        sum->has_listen_port = rt->listen_port > 0;
        sum->listen_port = rt->listen_port;
    } else {
        sum->target_addr = rt->addr_text[0] ? rt->addr_text : NULL;
    }
}

static void write_process_json(pqb_process_ctx *pctx, const tls_opts *o, run_summary *sum,
                               const expected_group *eg, const char *status, int exit_code,
                               const char *error)
{
    char *details;
    sum->exit_code = exit_code;
    sum->final_status = status;
    sum->final_error = error;
    details = build_details_json(o, sum, eg);
    if (pqb_process_end(pctx, status, exit_code, error, details != NULL ? details : "{}") != 0)
        fprintf(stderr, "tls_bench: warning: failed to write process JSON '%s'\n",
                o->process_json != NULL ? o->process_json : "(none)");
    free(details);
}

/*
 * Emit one sample per expected connection for an early failure that prevents
 * any network/TLS attempt (group_unavailable, memory_hook_missing, setup_failed),
 * then write process JSON and return exit_code.
 */
static int emit_early_failure(const tls_opts *o, const char *role, int argc, char **argv,
                              const char *status, const char *error, int exit_code,
                              run_summary *sum, const expected_group *eg)
{
    pqb_process_ctx pctx;
    FILE *jsonl;
    char jerr[320] = "";
    int i;
    int failed = 0;

    sum->completed = 0;
    sum->ok = 0;
    sum->failed = o->total;
    sum->first_failure_conn = 0;
    snprintf(sum->first_error, sizeof(sum->first_error), "%s: %s", status, error);
    sc_add_n(&sum->sc, status, o->total);
    if (o->is_server) {
        sum->listen_addr = NULL;
        sum->has_listen_port = 0;
    }

    if (pqb_process_begin(&pctx, argc, argv, "tls", role, o->run_id, o->profile,
                          o->environment_class, o->tool_version, TLS_PROGRAM_NAME,
                          o->process_json, 1) != 0) {
        fprintf(stderr, "tls_bench: pqb_process_begin failed\n");
        return PQB_EXIT_ENV;
    }
    jsonl = open_jsonl(o, jerr, sizeof(jerr));
    if (jsonl == NULL) {
        fprintf(stderr, "tls_bench: %s\n", jerr);
        write_process_json(&pctx, o, sum, eg, "failed", PQB_EXIT_ENV, jerr);
        return PQB_EXIT_ENV;
    }
    for (i = 0; i < o->total; i++) {
        tls_sample s;
        sample_init(&s, o, i);
        s.status = status;
        s.error[0] = '\0';
        set_err(s.error, sizeof(s.error), "%s", error);
        s.ok = 0;
        s.chk_handshake_ok = 0;
        s.tls_attempted = 0;
        s.hrr = 0;
        s.extra_rtts = 0;
        sample_emit(jsonl, o, role, &s);
        failed++;
    }
    close_jsonl(jsonl);
    write_process_json(&pctx, o, sum, eg, "failed", exit_code, error);
    return exit_code;
}

/* Process-only setup failure (provider/cert/listen/socket): no JSONL records. */
static int emit_process_only_failure(const tls_opts *o, const char *role, int argc, char **argv,
                                     const char *error, int exit_code, run_summary *sum,
                                     const expected_group *eg)
{
    pqb_process_ctx pctx;
    sum->completed = 0;
    sum->ok = 0;
    sum->failed = o->total;
    sum->first_failure_conn = 0;
    snprintf(sum->first_error, sizeof(sum->first_error), "%s", error);
    if (pqb_process_begin(&pctx, argc, argv, "tls", role, o->run_id, o->profile,
                          o->environment_class, o->tool_version, TLS_PROGRAM_NAME,
                          o->process_json, 1) != 0) {
        fprintf(stderr, "tls_bench: pqb_process_begin failed\n");
        return PQB_EXIT_ENV;
    }
    write_process_json(&pctx, o, sum, eg, "failed", exit_code, error);
    return exit_code;
}

/* ------------------------------------------------------------------------- */
/* Peer runner (server and client share setup, with one loop each)            */
/* ------------------------------------------------------------------------- */

static int run_peer(const tls_opts *o, int argc, char **argv)
{
    const char *role = o->is_server ? "server" : "client";
    runtime rt;
    run_summary sum;
    expected_group eg;
    pqb_process_ctx pctx;
    FILE *jsonl = NULL;
    char err[640] = "";
    char sec_err[640] = "";
    int sec_refusal = 0;
    int rc = 0;
    int i;
    int saw_wire = 0, saw_msg = 0;

    memset(&rt, 0, sizeof(rt));
    rt.listen_fd = -1;
    memset(&eg, 0, sizeof(eg));
    eg.expected_nid = -1;
    summary_init(&sum, role);

    /* ---- security guard / address resolution (usage error exit 2) ---- */
    memset(&rt.allow, 0, sizeof(rt.allow));
    {
        const char *env_subnets = getenv("PQ_BENCH_ALLOWED_SUBNETS");
        if (env_subnets != NULL && env_subnets[0] != '\0') {
            if (allow_add_spec(&rt.allow, env_subnets, err, sizeof(err)) != 0) {
                fprintf(stderr, "tls_bench: invalid PQ_BENCH_ALLOWED_SUBNETS: %s\n", err);
                return PQB_EXIT_USAGE;
            }
        }
        for (i = 0; i < o->allow_subnet_count; i++) {
            if (allow_add_spec(&rt.allow, o->allow_subnets[i], err, sizeof(err)) != 0) {
                fprintf(stderr, "tls_bench: invalid --allow-subnet: %s\n", err);
                return PQB_EXIT_USAGE;
            }
        }
    }
    if (o->is_server) {
        if (resolve_guarded(o->bind_host, o->port, 1, &rt.allow, &rt.addr, &rt.addrlen,
                            rt.addr_text, sizeof(rt.addr_text), &sec_refusal, sec_err,
                            sizeof(sec_err)) != 0) {
            fprintf(stderr, "tls_bench: %s\n", sec_err);
            return PQB_EXIT_USAGE;
        }
    } else {
        if (resolve_guarded(o->host, o->port, 0, &rt.allow, &rt.addr, &rt.addrlen,
                            rt.addr_text, sizeof(rt.addr_text), &sec_refusal, sec_err,
                            sizeof(sec_err)) != 0) {
            fprintf(stderr, "tls_bench: %s\n", sec_err);
            return PQB_EXIT_USAGE;
        }
    }
    summary_init(&sum, role);
    fill_summary_from_runtime(&sum, o, &rt);

    /* ---- providers + group capability registry (exit 3 on failure) ---- */
    if (load_providers(o->provider_path, &rt.def_prov, &rt.oqs_prov, err, sizeof(err)) != 0) {
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_process_only_failure(o, role, argc, argv, err, PQB_EXIT_ENV, &sum, &eg);
        return rc;
    }
    if (registry_build(rt.def_prov, rt.oqs_prov, &rt.reg, err, sizeof(err)) != 0) {
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_process_only_failure(o, role, argc, argv, err, PQB_EXIT_ENV, &sum, &eg);
        OSSL_PROVIDER_unload(rt.oqs_prov);
        OSSL_PROVIDER_unload(rt.def_prov);
        registry_free(&rt.reg);
        return rc;
    }
    expected_group_init(&eg, &rt.reg, o->group);
    rt.eg = eg;

    /* ---- SSL_CTX + fixed TLS config (TLS 1.3, cipher, sigalg, no tickets) ---- */
    ERR_clear_error();
    rt.ctx = o->is_server ? SSL_CTX_new(TLS_server_method()) : SSL_CTX_new(TLS_client_method());
    if (rt.ctx == NULL) {
        char q[256];
        err_queue_string(q, sizeof(q));
        set_err(err, sizeof(err), "SSL_CTX_new failed: %s", q[0] ? q : "(no detail)");
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_process_only_failure(o, role, argc, argv, err, PQB_EXIT_ENV, &sum, &eg);
        goto cleanup;
    }
    /* Group validation first, so an unsupported target group is reported as a
     * target failure (exit 5, records) rather than a setup error. */
    ERR_clear_error();
    if (SSL_CTX_set1_groups_list(rt.ctx, o->group) != 1) {
        char q[384];
        err_queue_string(q, sizeof(q));
        set_err(err, sizeof(err),
                "unsupported TLS group '%s' (not provided by loaded providers): %s",
                o->group, q[0] ? q : "SSL_CTX_set1_groups_list failed");
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_early_failure(o, role, argc, argv, "group_unavailable", err,
                                PQB_EXIT_TARGET_FAILED, &sum, &eg);
        goto cleanup;
    }
    if (o->memory_probe && !pqb_memcount_available()) {
        set_err(err, sizeof(err),
                "libmemcount hook not loaded: --memory-probe requires "
                "LD_PRELOAD=/abs/path/libmemcount.so on both server and client");
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_early_failure(o, role, argc, argv, "memory_hook_missing", err,
                                PQB_EXIT_ENV, &sum, &eg);
        goto cleanup;
    }
    rt.mem_hook_loaded = pqb_memcount_available();
    sum.mem_hook_loaded = rt.mem_hook_loaded;
    if (cert_sha256_from_file(o->cert, rt.cert_sha256, rt.cert_sha256_hex, err,
                              sizeof(err)) != 0) {
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_process_only_failure(o, role, argc, argv, err, PQB_EXIT_ENV, &sum, &eg);
        goto cleanup;
    }
    sum.cert_sha256_hex = rt.cert_sha256_hex;
    if (configure_tls_ctx(rt.ctx, o->is_server, o, rt.cert_sha256, err, sizeof(err)) != 0) {
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_process_only_failure(o, role, argc, argv, err, PQB_EXIT_ENV, &sum, &eg);
        goto cleanup;
    }

    /* ---- server listener (ephemeral port, ready file) ---- */
    if (o->is_server) {
        if (create_listener((const struct sockaddr *)&rt.addr, rt.addrlen, &rt.listen_fd,
                            &rt.listen_port, err, sizeof(err)) != 0) {
            fprintf(stderr, "tls_bench: %s\n", err);
            rc = emit_process_only_failure(o, role, argc, argv, err, PQB_EXIT_ENV, &sum, &eg);
            goto cleanup;
        }
        {
            struct sockaddr_storage ss;
            socklen_t sl = sizeof(ss);
            if (getsockname(rt.listen_fd, (struct sockaddr *)&ss, &sl) == 0)
                format_sockaddr((const struct sockaddr *)&ss, sl, rt.listen_addr,
                                sizeof(rt.listen_addr));
        }
        sum.listen_addr = rt.listen_addr;
        sum.has_listen_port = rt.listen_port > 0;
        sum.listen_port = rt.listen_port;
    }

    /* ---- open JSONL before process baseline; then process_begin ---- */
    jsonl = open_jsonl(o, err, sizeof(err));
    if (jsonl == NULL) {
        fprintf(stderr, "tls_bench: %s\n", err);
        rc = emit_process_only_failure(o, role, argc, argv, err, PQB_EXIT_ENV, &sum, &eg);
        goto cleanup;
    }
    if (pqb_process_begin(&pctx, argc, argv, "tls", role, o->run_id, o->profile,
                          o->environment_class, o->tool_version, TLS_PROGRAM_NAME,
                          o->process_json, 1) != 0) {
        fprintf(stderr, "tls_bench: pqb_process_begin failed\n");
        rc = PQB_EXIT_ENV;
        goto cleanup;
    }

    if (o->is_server && o->ready_file != NULL && o->ready_file[0] != '\0') {
        if (write_ready_file(o->ready_file, rt.listen_port, err, sizeof(err)) != 0) {
            fprintf(stderr, "tls_bench: %s\n", err);
            /* ready-file failure: records say setup_failed; exit 3 (environment) */
            sum.completed = 0;
            sum.ok = 0;
            sum.failed = o->total;
            sum.first_failure_conn = 0;
            snprintf(sum.first_error, sizeof(sum.first_error), "setup_failed: %s", err);
            sc_add_n(&sum.sc, "setup_failed", o->total);
            for (i = 0; i < o->total; i++) {
                tls_sample s;
                sample_init(&s, o, i);
                s.status = "setup_failed";
                set_err(s.error, sizeof(s.error), "%s", err);
                s.ok = 0;
                s.chk_handshake_ok = 0;
                s.tls_attempted = 0;
                s.extra_rtts = 0;
                sample_emit(jsonl, o, role, &s);
            }
            close_jsonl(jsonl);
            jsonl = NULL;
            write_process_json(&pctx, o, &sum, &eg, "failed", PQB_EXIT_ENV, err);
            rc = PQB_EXIT_ENV;
            goto cleanup;
        }
    }

    fprintf(stderr,
            "tls_bench %s: group=%s %s=%s port=%d handshakes=%d warmup=%d timeout_ms=%d "
            "memory_probe=%d bytes_scope=%s openssl=%s\n",
            role, o->group, o->is_server ? "bind" : "host",
            o->is_server ? o->bind_host : o->host,
            o->is_server ? rt.listen_port : o->port, o->handshakes, o->warmup,
            o->timeout_ms, o->memory_probe,
            (o->bytes_scope != NULL && strcmp(o->bytes_scope, "messages") == 0)
                ? "handshake_messages"
                : "wire",
            OpenSSL_version(OPENSSL_VERSION));

    if (o->is_server) {
        for (i = 0; i < o->total; i++) {
            tls_sample s;
            int timed_out = 0;
            char aerr[640] = "";
            int fd;
            uint64_t t_accept;
            sample_init(&s, o, i);
            fd = server_accept(rt.listen_fd, o, &timed_out, aerr, sizeof(aerr));
            if (fd < 0) {
                int j;
                s.status = timed_out ? "timeout" : "accept_failed";
                set_err(s.error, sizeof(s.error), "%s", aerr);
                s.ok = 0;
                s.chk_handshake_ok = 0;
                s.tls_attempted = 0;
                s.extra_rtts = 0;
                summary_note(&sum, &s);
                sample_emit(jsonl, o, role, &s);
                fprintf(stderr, "tls_bench server: conn=%d status=%s (%s)\n", i, s.status,
                        s.error);
                /* Server is exiting: emit timeout/failure records for remaining
                 * expected connection_index values so every attempt is visible. */
                for (j = i + 1; j < o->total; j++) {
                    tls_sample r;
                    sample_init(&r, o, j);
                    r.status = s.status;
                    set_err(r.error, sizeof(r.error), "%s", aerr);
                    r.ok = 0;
                    r.chk_handshake_ok = 0;
                    r.tls_attempted = 0;
                    r.extra_rtts = 0;
                    summary_note(&sum, &r);
                    sample_emit(jsonl, o, role, &r);
                }
                break;
            }
            t_accept = pqb_monotonic_ns();
            server_attempt(o, &rt, fd, t_accept, &s);
            if (s.scope == SCOPE_WIRE)
                saw_wire = 1;
            else if (s.scope == SCOPE_MESSAGES)
                saw_msg = 1;
            summary_note(&sum, &s);
            sample_emit(jsonl, o, role, &s);
            if (s.ok) {
                fprintf(stderr,
                        "tls_bench server: conn=%d ok dur=%.3fms cpu=%.3fms wire_in=%llu "
                        "wire_out=%llu ch=%llu/msg=%llu key_shares=%ld/%ld group=%s\n",
                        i, (double)s.duration_ns / 1e6, (double)s.cpu_ns / 1e6,
                        (unsigned long long)s.wire_in, (unsigned long long)s.wire_out,
                        (unsigned long long)s.clienthello_bytes,
                        (unsigned long long)s.handshake_message_bytes,
                        s.has_client_key_shares ? s.client_key_shares : -1L,
                        s.has_server_key_shares ? s.server_key_shares : -1L,
                        s.negotiated_group[0] ? s.negotiated_group : "?");
            } else {
                fprintf(stderr, "tls_bench server: conn=%d status=%s (%s)\n", i, s.status,
                        s.error);
            }
        }
    } else {
        for (i = 0; i < o->total; i++) {
            tls_sample s;
            sample_init(&s, o, i);
            client_attempt(o, &rt, &s);
            if (s.scope == SCOPE_WIRE)
                saw_wire = 1;
            else if (s.scope == SCOPE_MESSAGES)
                saw_msg = 1;
            summary_note(&sum, &s);
            sample_emit(jsonl, o, role, &s);
            if (s.ok) {
                fprintf(stderr,
                        "tls_bench client: conn=%d ok tcp=%.3fms dur=%.3fms cpu=%.3fms "
                        "wire_in=%llu wire_out=%llu ch=%llu/msg=%llu key_shares=%ld/%ld "
                        "group=%s segs=%u/%u rtt_us=%u\n",
                        i, (double)s.tcp_connect_ns / 1e6, (double)s.duration_ns / 1e6,
                        (double)s.cpu_ns / 1e6, (unsigned long long)s.wire_in,
                        (unsigned long long)s.wire_out,
                        (unsigned long long)s.clienthello_bytes,
                        (unsigned long long)s.handshake_message_bytes,
                        s.has_client_key_shares ? s.client_key_shares : -1L,
                        s.has_server_key_shares ? s.server_key_shares : -1L,
                        s.negotiated_group[0] ? s.negotiated_group : "?",
                        s.has_tcpinfo ? s.tcp_segs_in : 0,
                        s.has_tcpinfo ? s.tcp_segs_out : 0,
                        s.has_tcpinfo ? s.tcp_rtt_us : 0);
            } else {
                fprintf(stderr, "tls_bench client: conn=%d status=%s (%s)\n", i, s.status,
                        s.error);
            }
        }
    }

    close_jsonl(jsonl);
    jsonl = NULL;

    /* Effective bytes scope observed across records (never mixed silently). */
    if (saw_wire && saw_msg)
        sum.bytes_scope = "mixed";
    else if (saw_msg)
        sum.bytes_scope = "handshake_messages";
    else if (saw_wire)
        sum.bytes_scope = "wire";
    else
        sum.bytes_scope = NULL;

    if (sum.failed > 0) {
        char emsg[640];
        if (sum.first_failure_conn >= 0)
            set_err(emsg, sizeof(emsg),
                    "%d of %d connections failed; first failure at connection_index %d: %s",
                    sum.failed, o->total, sum.first_failure_conn, sum.first_error);
        else
            set_err(emsg, sizeof(emsg), "%d of %d connections failed: %s", sum.failed,
                    o->total, sum.first_error);
        fprintf(stderr, "tls_bench %s: FAILED %s\n", role, emsg);
        write_process_json(&pctx, o, &sum, &eg, "failed", PQB_EXIT_TARGET_FAILED, emsg);
        rc = PQB_EXIT_TARGET_FAILED;
    } else {
        fprintf(stderr, "tls_bench %s: OK %d/%d connections (group=%s)\n", role, sum.ok,
                o->total, o->group);
        write_process_json(&pctx, o, &sum, &eg, "ok", PQB_EXIT_OK, NULL);
        rc = PQB_EXIT_OK;
    }

cleanup:
    if (jsonl != NULL && jsonl != stdout)
        close_jsonl(jsonl);
    if (rt.ctx != NULL)
        SSL_CTX_free(rt.ctx);
    if (rt.listen_fd >= 0)
        close(rt.listen_fd);
    if (rt.oqs_prov != NULL)
        OSSL_PROVIDER_unload(rt.oqs_prov);
    if (rt.def_prov != NULL)
        OSSL_PROVIDER_unload(rt.def_prov);
    registry_free(&rt.reg);
    return rc;
}

/* ------------------------------------------------------------------------- */
/* --list-groups                                                              */
/* ------------------------------------------------------------------------- */

static int parse_baseline_list(const char *arg, char names[][160], int max, int *count)
{
    char buf[2048];
    char *p, *save = NULL;
    const char *src = (arg != NULL) ? arg : TLS_BASELINE_DEFAULT;
    int i;
    *count = 0;
    snprintf(buf, sizeof(buf), "%s", src);
    for (p = strtok_r(buf, ",; \t\r\n", &save); p != NULL;
         p = strtok_r(NULL, ",; \t\r\n", &save)) {
        int dup = 0;
        for (i = 0; i < *count; i++) {
            if (strcasecmp(names[i], p) == 0) {
                dup = 1;
                break;
            }
        }
        if (dup)
            continue;
        if (*count >= max)
            break;
        snprintf(names[*count], 160, "%s", p);
        (*count)++;
    }
    return 0;
}

static void print_group_entry(FILE *out, const group_cap *c, const char *name,
                              int is_baseline, const char *source, int *first)
{
    if (!*first)
        fputs(",\n", out);
    *first = 0;
    fputs("    {\"group\":", out);
    pqb_json_string(out, name);
    fputs(",\"name\":", out);
    pqb_json_string(out, name);
    fputs(",\"internal_name\":", out);
    pqb_json_string(out, c != NULL ? c->internal_name : NULL);
    fputs(",\"algorithm\":", out);
    pqb_json_string(out, c != NULL ? c->algorithm : NULL);
    fputs(",\"security_bits\":", out);
    if (c != NULL && c->has_security)
        fprintf(out, "%u", c->security_bits);
    else
        fputs("null", out);
    fputs(",\"id\":", out);
    if (c != NULL && c->has_id)
        fprintf(out, "%u", c->id);
    else
        fputs("null", out);
    fputs(",\"id_hex\":", out);
    if (c != NULL && c->has_id)
        fprintf(out, "\"0x%x\"", c->id);
    else
        fputs("null", out);
    fputs(",\"min_tls\":", out);
    if (c != NULL)
        fprintf(out, "%d", c->min_tls);
    else
        fputs("null", out);
    fputs(",\"max_tls\":", out);
    if (c != NULL)
        fprintf(out, "%d", c->max_tls);
    else
        fputs("null", out);
    fputs(",\"is_kem\":", out);
    if (c != NULL && c->has_is_kem)
        fputs(c->is_kem ? "true" : "false", out);
    else if (c != NULL && c->provider != NULL && strcmp(c->provider, "default") == 0)
        fputs("false", out); /* default provider TLS groups are classical, not KEM */
    else
        fputs("null", out);
    fputs(",\"provider\":", out);
    pqb_json_string(out, c != NULL ? c->provider : "unknown");
    fputs(",\"source\":", out);
    pqb_json_string(out, source);
    fprintf(out, ",\"baseline\":%s}", is_baseline ? "true" : "false");
}

static int run_list_groups(const char *provider_path, const char *baseline_arg)
{
    OSSL_PROVIDER *def = NULL, *oqs = NULL;
    group_registry reg;
    char err[640] = "";
    char baselines[TLS_MAX_BASELINES][160];
    int baseline_count = 0;
    int baseline_emitted[TLS_MAX_BASELINES];
    int i;
    size_t gi;
    int provider_groups = 0;
    int baseline_only = 0;
    int first = 1;

    if (load_providers(provider_path, &def, &oqs, err, sizeof(err)) != 0) {
        fprintf(stderr, "tls_bench: %s\n", err);
        return PQB_EXIT_ENV;
    }
    if (registry_build(def, oqs, &reg, err, sizeof(err)) != 0) {
        fprintf(stderr, "tls_bench: %s\n", err);
        OSSL_PROVIDER_unload(oqs);
        OSSL_PROVIDER_unload(def);
        return PQB_EXIT_ENV;
    }
    parse_baseline_list(baseline_arg, baselines, TLS_MAX_BASELINES, &baseline_count);
    memset(baseline_emitted, 0, sizeof(baseline_emitted));

    for (gi = 0; gi < reg.count; gi++) {
        if (reg.caps[gi].provider != NULL && strcmp(reg.caps[gi].provider, "oqsprovider") == 0)
            provider_groups++;
    }

    fprintf(stdout, "{\n  \"schema_version\": \"1.0\",\n  \"tool\": \"tls_bench\",\n");
    fprintf(stdout, "  \"tool_version\": \"%s\",\n  \"openssl_version\": ", TLS_BENCH_VERSION);
    pqb_json_string(stdout, OpenSSL_version(OPENSSL_VERSION));
    fputs(",\n  \"providers\": [\"default\", \"oqsprovider\"],\n", stdout);
    fputs("  \"baselines\": [", stdout);
    for (i = 0; i < baseline_count; i++) {
        if (i > 0)
            fputs(", ", stdout);
        pqb_json_string(stdout, baselines[i]);
    }
    fputs("],\n", stdout);
    fputs("  \"groups\": [\n", stdout);

    /* oqsprovider TLS-GROUP capabilities, in provider order. */
    for (gi = 0; gi < reg.count; gi++) {
        const group_cap *c = &reg.caps[gi];
        int is_base = 0;
        if (c->provider == NULL || strcmp(c->provider, "oqsprovider") != 0)
            continue;
        for (i = 0; i < baseline_count; i++) {
            if (strcasecmp(c->name, baselines[i]) == 0) {
                is_base = 1;
                baseline_emitted[i] = 1;
            }
        }
        print_group_entry(stdout, c, c->name, is_base, "provider_capability", &first);
    }
    /* Configured baselines not advertised by oqsprovider: add from the default
     * provider capability metadata when available (or minimal entry). */
    for (i = 0; i < baseline_count; i++) {
        const group_cap *c;
        if (baseline_emitted[i])
            continue;
        c = reg_find_exact(&reg, baselines[i], "default");
        if (c == NULL) {
            /* case-insensitive lookup among default caps */
            for (gi = 0; gi < reg.count; gi++) {
                const group_cap *cc = &reg.caps[gi];
                if (cc->provider != NULL && strcmp(cc->provider, "default") == 0
                    && strcasecmp(cc->name, baselines[i]) == 0) {
                    c = cc;
                    break;
                }
            }
        }
        print_group_entry(stdout, c, baselines[i], 1, "baseline_list", &first);
        baseline_only++;
    }
    fputs("\n  ],\n", stdout);
    fprintf(stdout,
            "  \"counts\": {\"oqsprovider_groups\": %d, \"baseline_only\": %d, \"total\": %d}\n}\n",
            provider_groups, baseline_only, provider_groups + baseline_only);
    fflush(stdout);
    registry_free(&reg);
    OSSL_PROVIDER_unload(oqs);
    OSSL_PROVIDER_unload(def);
    return PQB_EXIT_OK;
}

/* ------------------------------------------------------------------------- */
/* Help / version / argument parsing                                          */
/* ------------------------------------------------------------------------- */

static void print_usage(FILE *f)
{
    fputs(
        "tls_bench " TLS_BENCH_VERSION " — generic TLS 1.3 handshake benchmark driver\n"
        "\n"
        "Usage:\n"
        "  tls_bench server --group G --cert FILE --key FILE --port PORT\n"
        "                   [--bind-host HOST] [--handshakes N] [--warmup W]\n"
        "                   [--timeout-ms MS] [--idle-timeout-ms MS] [--ready-file PATH]\n"
        "                   [--jsonl PATH] [--process-json PATH] [--memory-probe]\n"
        "                   [--tcp-nodelay] [--rss-trace] [--provider-path DIR] [--allow-subnet CIDR]...\n"
        "                   [--scenario ID] [--algorithm NAME] [--family F]\n"
        "                   [--category C] [--classical-component NAME]\n"
        "                   [--run-id ID] [--profile P] [--environment-class C]\n"
        "                   [--tool-version T] [--bytes-scope auto|wire|messages]\n"
        "  tls_bench client --group G --cert FILE --host HOST --port PORT\n"
        "                   [--connect-timeout-ms MS]\n"
        "                   [--handshakes N] [--warmup W] [--timeout-ms MS]\n"
        "                   [--jsonl PATH] [--process-json PATH] [--memory-probe]\n"
        "                   [--tcp-nodelay] [--rss-trace] [--provider-path DIR] [--allow-subnet CIDR]...\n"
        "                   [--scenario ID] [--algorithm NAME] [--family F]\n"
        "                   [--category C] [--classical-component NAME]\n"
        "                   [--run-id ID] [--profile P] [--environment-class C]\n"
        "                   [--tool-version T] [--bytes-scope auto|wire|messages]\n"
        "  tls_bench --list-groups [--provider-path DIR] [--baseline x25519,P-256]\n"
        "  tls_bench --version | --help\n"
        "\n"
        "TLS configuration is fixed: TLS 1.3 only, TLS_AES_128_GCM_SHA256 only,\n"
        "ecdsa_secp256r1_sha256 only, self-signed ECDSA P-256 server certificate,\n"
        "no client auth, one target group, fresh TCP + fresh SSL per handshake,\n"
        "no tickets/session cache/early data/resumption, no HRR.\n"
        "\n"
        "Server: --port 0 picks an ephemeral port and writes it (atomic rename) to\n"
        "--ready-file after listen(); default bind 127.0.0.1.  Non-loopback hosts\n"
        "require --allow-subnet CIDR (repeatable) or PQ_BENCH_ALLOWED_SUBNETS\n"
        "(comma-separated IPv4 CIDRs); public addresses are refused (exit 2).\n"
        "Client: --cert is the trust anchor PEM; --key is server-only.\n"
        "Per-connection timeout: --timeout-ms (TCP connect + TLS handshake socket\n"
        "RCV/SND timeout; default 5000).  Server accept idle timeout:\n"
        "--idle-timeout-ms (default 15000).  --handshakes default 10, --warmup 2.\n"
        "\n"
        "Handshake bytes: pass-through counting BIO reports handshake_wire_bytes_in\n"
        "(received) / _out (sent) / _ (sum) with bytes_scope=wire.  If the counting\n"
        "BIO cannot be used, or --bytes-scope messages is passed, bytes_scope is\n"
        "handshake_messages and only handshake_message_bytes is reported; scopes\n"
        "are never mixed.\n"
        "\n"
        "--list-groups prints one JSON object with oqsprovider TLS-GROUP\n"
        "capabilities plus the configured --baseline groups (default x25519,P-256).\n"
        "--memory-probe needs LD_PRELOAD=.../libmemcount.so on both sides and wraps\n"
        "only SSL_connect/SSL_accept with memcount markers (timing_instrumented).\n"
        "\n"
        "Exit codes: 0 all connections ok; 2 usage/security; 3 provider/cert/setup\n"
        "or memory hook missing; 5 at least one handshake/invariant failure (JSONL\n"
        "records still written for connection-level failures).\n"
        "\n"
        "Per-connection status values: ok, connect_failed, handshake_failed,\n"
        "timeout, hrr, resumed, wrong_group, wrong_version, wrong_cipher,\n"
        "ticket_issued, early_data, cert_verify_failed, cert_fingerprint_mismatch,\n"
        "extra_key_share, missing_key_share, extra_group, missing_group,\n"
        "server_key_share_invalid, group_unavailable, memory_hook_missing,\n"
        "accept_failed, setup_failed.\n",
        f);
}

static int parse_list_args(int argc, char **argv, const char **provider_path,
                           const char **baseline, int *help)
{
    int i;
    *provider_path = NULL;
    *baseline = NULL;
    *help = 0;
    for (i = 2; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "--help") == 0 || strcmp(a, "-h") == 0) {
            *help = 1;
            continue;
        }
        if (opt_is(a, "--provider-path")) {
            const char *v = opt_value(argc, argv, &i);
            if (v == NULL) {
                fprintf(stderr, "tls_bench: --provider-path requires a value\n");
                return -1;
            }
            *provider_path = v;
            continue;
        }
        if (opt_is(a, "--baseline")) {
            const char *v = opt_value(argc, argv, &i);
            if (v == NULL) {
                fprintf(stderr, "tls_bench: --baseline requires a value\n");
                return -1;
            }
            *baseline = v;
            continue;
        }
        fprintf(stderr, "tls_bench: unknown option '%s' for --list-groups\n", a);
        return -1;
    }
    return 0;
}

static int parse_peer_args(int argc, char **argv, tls_opts *o)
{
    int i;
    memset(o, 0, sizeof(*o));
    o->command = argv[1];
    o->is_server = (strcmp(argv[1], "server") == 0);
    o->bind_host = "127.0.0.1";
    o->handshakes = 10;
    o->warmup = 2;
    o->timeout_ms = 5000;
    o->idle_timeout_ms = 15000;
    o->run_id = "unknown";
    o->profile = "unknown";
    o->environment_class = "unknown";
    o->tool_version = "unknown";
    o->scenario = "rtt_0ms";
    o->family = "unknown";
    o->bytes_scope = "auto";

    for (i = 2; i < argc; i++) {
        const char *a = argv[i];
        const char *v;
        if (strcmp(a, "--help") == 0 || strcmp(a, "-h") == 0) {
            print_usage(stdout);
            return 1; /* help requested */
        }
        if (strcmp(a, "--memory-probe") == 0) {
            o->memory_probe = 1;
            continue;
        }
        if (strcmp(a, "--tcp-nodelay") == 0) {
            o->tcp_nodelay = 1;
            continue;
        }
        if (strcmp(a, "--rss-trace") == 0) {
            o->rss_trace = 1;
            continue;
        }
        if (opt_is(a, "--group")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --group requires a value\n");
                return -1;
            }
            o->group = v;
        } else if (opt_is(a, "--cert")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --cert requires a value\n");
                return -1;
            }
            o->cert = v;
        } else if (opt_is(a, "--port")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --port requires a value\n");
                return -1;
            }
            if (parse_uint_opt(v, &o->port, 0, 65535) != 0) {
                fprintf(stderr, "tls_bench: invalid --port '%s' (0..65535)\n", v);
                return -1;
            }
            o->port_set = 1;
        } else if (opt_is(a, "--handshakes")) {
            if ((v = opt_value(argc, argv, &i)) == NULL
                || parse_uint_opt(v, &o->handshakes, 0, TLS_MAX_CONNECTIONS) != 0) {
                fprintf(stderr, "tls_bench: invalid --handshakes value\n");
                return -1;
            }
        } else if (opt_is(a, "--warmup")) {
            if ((v = opt_value(argc, argv, &i)) == NULL
                || parse_uint_opt(v, &o->warmup, 0, TLS_MAX_CONNECTIONS) != 0) {
                fprintf(stderr, "tls_bench: invalid --warmup value\n");
                return -1;
            }
        } else if (!o->is_server && opt_is(a, "--connect-timeout-ms")) {
            if ((v = opt_value(argc, argv, &i)) == NULL
                || parse_uint_opt(v, &o->connect_timeout_ms, 1, TLS_MAX_TIMEOUT_MS) != 0) {
                fprintf(stderr, "tls_bench: invalid --connect-timeout-ms value\n");
                return -1;
            }
        } else if (opt_is(a, "--timeout-ms")) {
            if ((v = opt_value(argc, argv, &i)) == NULL
                || parse_uint_opt(v, &o->timeout_ms, 1, TLS_MAX_TIMEOUT_MS) != 0) {
                fprintf(stderr, "tls_bench: invalid --timeout-ms value (1..%d)\n",
                        TLS_MAX_TIMEOUT_MS);
                return -1;
            }
        } else if (opt_is(a, "--idle-timeout-ms")) {
            if ((v = opt_value(argc, argv, &i)) == NULL
                || parse_uint_opt(v, &o->idle_timeout_ms, 1, TLS_MAX_TIMEOUT_MS) != 0) {
                fprintf(stderr, "tls_bench: invalid --idle-timeout-ms value\n");
                return -1;
            }
        } else if (opt_is(a, "--jsonl")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --jsonl requires a value\n");
                return -1;
            }
            o->jsonl = v;
        } else if (opt_is(a, "--process-json")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --process-json requires a value\n");
                return -1;
            }
            o->process_json = v;
        } else if (opt_is(a, "--provider-path")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --provider-path requires a value\n");
                return -1;
            }
            o->provider_path = v;
        } else if (opt_is(a, "--run-id")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --run-id requires a value\n");
                return -1;
            }
            o->run_id = v;
        } else if (opt_is(a, "--profile")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --profile requires a value\n");
                return -1;
            }
            o->profile = v;
        } else if (opt_is(a, "--environment-class")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --environment-class requires a value\n");
                return -1;
            }
            o->environment_class = v;
        } else if (opt_is(a, "--tool-version")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --tool-version requires a value\n");
                return -1;
            }
            o->tool_version = v;
        } else if (opt_is(a, "--scenario")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --scenario requires a value\n");
                return -1;
            }
            o->scenario = v;
        } else if (opt_is(a, "--algorithm")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --algorithm requires a value\n");
                return -1;
            }
            o->algorithm = v;
        } else if (opt_is(a, "--family")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --family requires a value\n");
                return -1;
            }
            o->family = v;
        } else if (opt_is(a, "--category")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --category requires a value\n");
                return -1;
            }
            o->category = v;
        } else if (opt_is(a, "--classical-component")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --classical-component requires a value\n");
                return -1;
            }
            o->classical_component = v;
        } else if (opt_is(a, "--bytes-scope")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --bytes-scope requires a value\n");
                return -1;
            }
            if (strcmp(v, "auto") != 0 && strcmp(v, "wire") != 0 && strcmp(v, "messages") != 0) {
                fprintf(stderr, "tls_bench: invalid --bytes-scope '%s' (auto|wire|messages)\n",
                        v);
                return -1;
            }
            o->bytes_scope = v;
        } else if (opt_is(a, "--allow-subnet")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --allow-subnet requires a value\n");
                return -1;
            }
            if (o->allow_subnet_count >= TLS_MAX_ALLOW_SUBNETS) {
                fprintf(stderr, "tls_bench: too many --allow-subnet values\n");
                return -1;
            }
            o->allow_subnets[o->allow_subnet_count++] = v;
        } else if (o->is_server && opt_is(a, "--key")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --key requires a value\n");
                return -1;
            }
            o->key = v;
        } else if (o->is_server && opt_is(a, "--bind-host")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --bind-host requires a value\n");
                return -1;
            }
            o->bind_host = v;
        } else if (o->is_server && opt_is(a, "--ready-file")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --ready-file requires a value\n");
                return -1;
            }
            o->ready_file = v;
        } else if (!o->is_server && opt_is(a, "--host")) {
            if ((v = opt_value(argc, argv, &i)) == NULL) {
                fprintf(stderr, "tls_bench: --host requires a value\n");
                return -1;
            }
            o->host = v;
        } else {
            fprintf(stderr, "tls_bench: unknown or misplaced option '%s'\n", a);
            return -1;
        }
    }

    if (o->group == NULL || o->group[0] == '\0') {
        fprintf(stderr, "tls_bench: --group is required\n");
        return -1;
    }
    if (o->cert == NULL || o->cert[0] == '\0') {
        fprintf(stderr, "tls_bench: --cert is required\n");
        return -1;
    }
    if (o->port_set == 0) {
        fprintf(stderr, "tls_bench: --port is required\n");
        return -1;
    }
    if (o->is_server) {
        if (o->key == NULL || o->key[0] == '\0') {
            fprintf(stderr, "tls_bench: --key is required for server\n");
            return -1;
        }
        if (o->bind_host == NULL || o->bind_host[0] == '\0') {
            fprintf(stderr, "tls_bench: --bind-host must not be empty\n");
            return -1;
        }
    } else {
        if (o->host == NULL || o->host[0] == '\0') {
            fprintf(stderr, "tls_bench: --host is required for client\n");
            return -1;
        }
        if (o->port < 1 || o->port > 65535) {
            fprintf(stderr, "tls_bench: client --port must be 1..65535\n");
            return -1;
        }
    }
    if (o->handshakes + o->warmup < 1) {
        fprintf(stderr, "tls_bench: --handshakes + --warmup must be at least 1\n");
        return -1;
    }
    if (o->handshakes + o->warmup > TLS_MAX_CONNECTIONS) {
        fprintf(stderr, "tls_bench: --handshakes + --warmup must be <= %d\n",
                TLS_MAX_CONNECTIONS);
        return -1;
    }
    if (!o->connect_timeout_ms)
        o->connect_timeout_ms = o->timeout_ms;
    o->total = o->handshakes + o->warmup;
    return 0;
}

static int run_version(void)
{
    printf("tls_bench %s (schema %s; %s)\n", TLS_BENCH_VERSION, PQB_SCHEMA_VERSION,
           OpenSSL_version(OPENSSL_VERSION));
    return PQB_EXIT_OK;
}

int main(int argc, char **argv)
{
    tls_opts opts;
    int rc;
    int help = 0;

    signal(SIGPIPE, SIG_IGN);
    if (argc < 2) {
        print_usage(stderr);
        return PQB_EXIT_USAGE;
    }
    if (strcmp(argv[1], "--version") == 0 || strcmp(argv[1], "version") == 0) {
        if (argc > 2) {
            fprintf(stderr, "tls_bench: unexpected arguments after --version\n");
            return PQB_EXIT_USAGE;
        }
        return run_version();
    }
    if (strcmp(argv[1], "--help") == 0 || strcmp(argv[1], "-h") == 0
        || strcmp(argv[1], "help") == 0) {
        print_usage(stdout);
        return PQB_EXIT_OK;
    }
    if (strcmp(argv[1], "--list-groups") == 0) {
        const char *provider_path = NULL;
        const char *baseline = NULL;
        if (parse_list_args(argc, argv, &provider_path, &baseline, &help) != 0)
            return PQB_EXIT_USAGE;
        if (help) {
            print_usage(stdout);
            return PQB_EXIT_OK;
        }
        return run_list_groups(provider_path, baseline);
    }
    if (strcmp(argv[1], "server") != 0 && strcmp(argv[1], "client") != 0) {
        fprintf(stderr, "tls_bench: unknown command '%s' (expected server|client|"
                        "--list-groups|--version)\n", argv[1]);
        print_usage(stderr);
        return PQB_EXIT_USAGE;
    }
    if (counting_bio_init() != 0) {
        fprintf(stderr, "tls_bench: cannot initialize counting BIO method\n");
        return PQB_EXIT_ENV;
    }
    rc = parse_peer_args(argc, argv, &opts);
    if (rc == 1) {
        counting_bio_cleanup();
        return PQB_EXIT_OK;
    }
    if (rc != 0) {
        counting_bio_cleanup();
        return PQB_EXIT_USAGE;
    }
    rc = run_peer(&opts, argc, argv);
    counting_bio_cleanup();
    return rc;
}
