#include <stdio.h>
#include <string.h>
#include <openssl/provider.h>
#include <openssl/core_names.h>
#include <openssl/params.h>
#include <openssl/err.h>

static int group_cb(const OSSL_PARAM params[], void *arg)
{
    int *idx = (int *)arg;
    const OSSL_PARAM *p;
    const char *name = "", *internal = "", *alg = "";
    unsigned int gid = 0, secbits = 0, is_kem = 0;
    int mintls = 0, maxtls = 0, mindtls = 0, maxdtls = 0;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_NAME);
    if (p != NULL) name = p->data;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_NAME_INTERNAL);
    if (p != NULL) internal = p->data;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_ALG);
    if (p != NULL) alg = p->data;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_ID);
    if (p != NULL) OSSL_PARAM_get_uint(p, &gid);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_SECURITY_BITS);
    if (p != NULL) OSSL_PARAM_get_uint(p, &secbits);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MIN_TLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &mintls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MAX_TLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &maxtls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MIN_DTLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &mindtls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MAX_DTLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &maxdtls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_IS_KEM);
    if (p != NULL) OSSL_PARAM_get_uint(p, &is_kem);
    printf("%03d\t%s\t%s\t%s\t0x%04x\t%u\t%d\t%d\t%d\t%d\t%u\n",
           *idx, name, internal, alg, gid, secbits, mintls, maxtls,
           mindtls, maxdtls, is_kem);
    (*idx)++;
    return 1;
}

int main(int argc, char **argv)
{
    OSSL_LIB_CTX *libctx = OSSL_LIB_CTX_new();
    OSSL_PROVIDER *def = NULL, *oqs = NULL;
    int count = 0;
    if (libctx == NULL) return 1;
    if (argc > 1 && argv[1][0] != '\0')
        OSSL_PROVIDER_set_default_search_path(libctx, argv[1]);
    def = OSSL_PROVIDER_load(libctx, "default");
    oqs = OSSL_PROVIDER_load(libctx, "oqsprovider");
    if (def == NULL || oqs == NULL) {
        fprintf(stderr, "provider load failed: default=%p oqsprovider=%p\n",
                (void *)def, (void *)oqs);
        ERR_print_errors_fp(stderr);
        return 2;
    }
    printf("# provider: %s\n", OSSL_PROVIDER_get0_name(oqs));
    printf("# columns: index name internal algorithm group_id secbits mintls maxtls mindtls maxdtls is_kem\n");
    if (!OSSL_PROVIDER_get_capabilities(oqs, "TLS-GROUP", group_cb, &count)) {
        fprintf(stderr, "OSSL_PROVIDER_get_capabilities(TLS-GROUP) failed\n");
        ERR_print_errors_fp(stderr);
        return 3;
    }
    fprintf(stderr, "TOTAL_TLS_GROUPS=%d\n", count);
    OSSL_PROVIDER_unload(oqs);
    OSSL_PROVIDER_unload(def);
    OSSL_LIB_CTX_free(libctx);
    return 0;
}
