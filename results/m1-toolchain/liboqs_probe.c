#include <stdio.h>
#include <string.h>
#include <oqs/oqs.h>
int main(void)
{
    const char *id; size_t i; int total = 0, mceliece = 0;
    const char *testids[2] = { OQS_KEM_alg_classic_mceliece_348864, OQS_KEM_alg_kyber_768 };
    int t;
    printf("liboqs version: %s\n", OQS_version());
    for (i = 0; (id = OQS_KEM_alg_identifier(i)) != NULL; i++) {
        printf("%03zu\t%s\n", i, id); total++;
        if (strstr(id, "McEliece") != NULL || strstr(id, "mceliece") != NULL) mceliece++;
    }
    printf("TOTAL_KEMS=%d MCELIECE_KEMS=%d\n", total, mceliece);
    for (t = 0; t < 2; t++) {
        OQS_KEM *kem = OQS_KEM_new(testids[t]);
        uint8_t *pk = NULL, *sk = NULL, *ct = NULL, *ss1 = NULL, *ss2 = NULL;
        OQS_STATUS r;
        if (kem == NULL) { printf("FUNCTIONAL %s: OQS_KEM_new failed\n", testids[t]); continue; }
        pk = malloc(kem->length_public_key); sk = malloc(kem->length_secret_key);
        ct = malloc(kem->length_ciphertext); ss1 = malloc(kem->length_shared_secret); ss2 = malloc(kem->length_shared_secret);
        r = OQS_KEM_keypair(kem, pk, sk);
        if (r != OQS_SUCCESS) { printf("FUNCTIONAL %s: keypair failed\n", testids[t]); goto next; }
        r = OQS_KEM_encaps(kem, ct, ss1, pk);
        if (r != OQS_SUCCESS) { printf("FUNCTIONAL %s: encaps failed\n", testids[t]); goto next; }
        r = OQS_KEM_decaps(kem, ss2, ct, sk);
        if (r != OQS_SUCCESS) { printf("FUNCTIONAL %s: decaps failed\n", testids[t]); goto next; }
        printf("FUNCTIONAL %s: pk=%zu sk=%zu ct=%zu ss=%zu match=%s\n",
               testids[t], kem->length_public_key, kem->length_secret_key,
               kem->length_ciphertext, kem->length_shared_secret,
               memcmp(ss1, ss2, kem->length_shared_secret) == 0 ? "YES" : "NO");
    next:
        free(pk); free(sk); free(ct); free(ss1); free(ss2); OQS_KEM_free(kem);
    }
    return 0;
}
