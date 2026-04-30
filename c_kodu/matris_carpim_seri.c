/*****************************************************************************
 * BIL4016 - Paralel Bilgisayarlar - Ödev 1
 * SERİ (tek çekirdekli) Matris-Matris Çarpımı: C = A x B
 *
 * Bu kod, T_seri'nin saf seri ölçümünü almak için MPI olmadan derlenir.
 * Ders notu 3.6.3'e göre: S(n,p) = T_seri(n) / T_paralel(n,p)
 *
 * NOT: Ödevde "1 işlemci" senaryosu için mpirun -np 1 ile çalıştırma da yapılır.
 *      İkisi de raporda listelenir; tek-işlemci MPI çalıştırmasının az miktarda
 *      MPI yükü olduğu için saf seri sürümle küçük fark olabilir.
 *
 * Derleme:    gcc -O2 -o matris_carpim_seri matris_carpim_seri.c
 * Çalıştırma: ./matris_carpim_seri a.txt b.txt
 *****************************************************************************/

#include <stdio.h>
#include <stdlib.h>
#include <time.h>

double* Matris_oku(const char* yol, int* N_cikti) {
    FILE *fp = fopen(yol, "r");
    if (fp == NULL) { fprintf(stderr, "HATA: '%s' acilamadi.\n", yol); return NULL; }
    int N;
    if (fscanf(fp, "%d", &N) != 1 || N <= 0) {
        fprintf(stderr, "HATA: '%s' icinden N okunamadi.\n", yol);
        fclose(fp); return NULL;
    }
    double *M = malloc((size_t)N * N * sizeof(double));
    for (long i = 0; i < (long)N * N; i++) {
        if (fscanf(fp, "%lf", &M[i]) != 1) {
            fprintf(stderr, "HATA: '%s' icinden eksik veri.\n", yol);
            free(M); fclose(fp); return NULL;
        }
    }
    fclose(fp);
    *N_cikti = N;
    return M;
}

int main(int argc, char* argv[]) {
    if (argc < 3) {
        fprintf(stderr, "Kullanim: %s a.txt b.txt\n", argv[0]);
        return 1;
    }
    int Na, Nb;
    double *A = Matris_oku(argv[1], &Na);
    double *B = Matris_oku(argv[2], &Nb);
    if (A == NULL || B == NULL || Na != Nb) {
        fprintf(stderr, "HATA: Matris okuma basarisiz veya boyut uyumsuz.\n");
        return 2;
    }
    int N = Na;
    double *C = calloc((size_t)N * N, sizeof(double));

    /* Duvar saati zamanı (wall clock time) - 3.6.1 */
    struct timespec t_baslangic, t_bitis;
    clock_gettime(CLOCK_MONOTONIC, &t_baslangic);

    /* ikj sıralı, cache-friendly çarpım */
    for (int i = 0; i < N; i++) {
        for (int k = 0; k < N; k++) {
            double a_ik = A[(long)i * N + k];
            for (int j = 0; j < N; j++) {
                C[(long)i * N + j] += a_ik * B[(long)k * N + j];
            }
        }
    }

    clock_gettime(CLOCK_MONOTONIC, &t_bitis);
    double T_seri = (t_bitis.tv_sec - t_baslangic.tv_sec)
                  + (t_bitis.tv_nsec - t_baslangic.tv_nsec) / 1e9;

    printf("=== Seri Matris-Matris Carpimi (C) ===\n");
    printf("N = %d\n", N);
    printf("T_seri = %.6f sn\n", T_seri);
    fprintf(stderr, "CSV,%d,1,%.6f\n", N, T_seri);

    free(A); free(B); free(C);
    return 0;
}
