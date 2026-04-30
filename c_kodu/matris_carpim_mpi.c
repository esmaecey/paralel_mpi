/*****************************************************************************
 * BIL4016 - Paralel Bilgisayarlar - Ödev 1
 * MPI ile Paralel Matris-Matris Çarpımı: C = A x B
 *
 * Ders notları (Bölüm 3) referans alınarak yazılmıştır:
 *   - SPMD yaklaşımı (Tek Program, Çoklu Veri) - 3.1
 *   - Foster Metodolojisi: Bölme/İletişim/Birleştirme - 3.2
 *   - Master-worker deseni: rank 0 I/O yapar - 3.3
 *   - Kolektif iletişim: Bcast / Scatter / Gather / Reduce - 3.4
 *   - Türetilmiş veri tipi (derived datatype) - 3.5
 *   - Performans: MPI_Barrier + MPI_Wtime + MPI_Reduce(MAX) - 3.6
 *
 * Foster Metodolojisi uygulaması:
 *   Bölme (Partitioning):
 *     C = A x B çarpımında C'nin her satırı bağımsız olarak hesaplanabilir.
 *     C[i][j] = sum_k A[i][k] * B[k][j]  -> i'ler arasında veri bağımlılığı yok.
 *   İletişim (Communication):
 *     - A satırlara bölünüp süreçlere dağıtılır (MPI_Scatter)
 *     - B her süreçte tam olarak gerekli (MPI_Bcast)
 *     - C parçaları master'da toplanır (MPI_Gather)
 *   Birleştirme (Agglomeration):
 *     N satır comm_sz sürece blok dağıtım ile atanır: local_m = N / comm_sz
 *     (Scatter/Gather tam bölünme varsayar - 3.4.7-3.4.8 notu).
 *
 * Derleme:  mpicc -O2 -Wall -o matris_carpim_mpi matris_carpim_mpi.c
 * Çalıştırma:
 *   mpirun -np 4 ./matris_carpim_mpi a.txt b.txt
 *   mpirun --oversubscribe -np 16 ./matris_carpim_mpi a.txt b.txt c.txt
 *****************************************************************************/

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <mpi.h>

/*----------------------------------------------------------------------------
 * Build_mpi_type:
 * (a, b, n) yerine (N) tek tamsayı yayınlıyoruz; yine de ders notlarındaki
 * türetilmiş veri tipi örneği (3.5) ödevde de uygulanabilir olduğundan
 * matris boyutunu BCAST etmeden önce tek mesaj paketinde kullanma seçeneğini
 * gösteren bir yapı kuruyoruz. Burada sadece N (int) var ama yapı genişletilebilir
 * (örn. başka parametreler eklenirse).
 *--------------------------------------------------------------------------*/
void Build_mpi_type_N(int *N_p, MPI_Datatype *yeni_tip_p) {
    /* Bu fonksiyon ders notu Program 3.13'tek mantığı izler.
     * Tek bir int'imiz olsa bile, yapı genişletilebilir olsun diye struct kuruyoruz. */
    int          array_of_blocklengths[1]    = {1};
    MPI_Datatype array_of_types[1]           = {MPI_INT};
    MPI_Aint     array_of_displacements[1]   = {0};
    MPI_Aint     N_addr;

    MPI_Get_address(N_p, &N_addr);
    array_of_displacements[0] = 0;  /* tek eleman, başlangıçta */

    MPI_Type_create_struct(1, array_of_blocklengths, array_of_displacements,
                           array_of_types, yeni_tip_p);
    MPI_Type_commit(yeni_tip_p);
}

/*----------------------------------------------------------------------------
 * Matris dosyasını master tarafından okur. İlk satır N, sonraki satırlar veri.
 * Hata durumunda NULL döner.
 *--------------------------------------------------------------------------*/
double* Matris_oku(const char* yol, int* N_cikti) {
    FILE *fp = fopen(yol, "r");
    if (fp == NULL) {
        fprintf(stderr, "HATA: '%s' dosyasi acilamadi.\n", yol);
        return NULL;
    }
    int N;
    if (fscanf(fp, "%d", &N) != 1 || N <= 0) {
        fprintf(stderr, "HATA: '%s' dosyasinda gecerli N okunamadi.\n", yol);
        fclose(fp);
        return NULL;
    }
    double *M = malloc((size_t)N * (size_t)N * sizeof(double));
    if (M == NULL) {
        fprintf(stderr, "HATA: Bellek ayrilamadi (N=%d).\n", N);
        fclose(fp);
        return NULL;
    }
    for (long i = 0; i < (long)N * N; i++) {
        if (fscanf(fp, "%lf", &M[i]) != 1) {
            fprintf(stderr, "HATA: '%s' dosyasinda eksik veri.\n", yol);
            free(M);
            fclose(fp);
            return NULL;
        }
    }
    fclose(fp);
    *N_cikti = N;
    return M;
}

/*----------------------------------------------------------------------------
 * Master matrisi dosyaya yazar.
 *--------------------------------------------------------------------------*/
void Matris_yaz(const char* yol, double* M, int N) {
    FILE *fp = fopen(yol, "w");
    if (fp == NULL) {
        fprintf(stderr, "HATA: '%s' yazmak icin acilamadi.\n", yol);
        return;
    }
    fprintf(fp, "%d\n", N);
    for (int i = 0; i < N; i++) {
        for (int j = 0; j < N; j++) {
            fprintf(fp, "%.6f%c", M[(long)i * N + j], (j == N - 1) ? '\n' : ' ');
        }
    }
    fclose(fp);
}

/*----------------------------------------------------------------------------
 * Yerel matris-matris çarpımı.
 * Her süreç kendi local_m kadar A satırını B'nin TAMAMI ile çarpar.
 * Ders notu Program 3.11/3.12 (matris-vektör) kalıbının matris-matris uyarlaması.
 *
 *   local_C[i][j] = sum_k local_A[i][k] * B[k][j]
 *
 * "ikj" sırası seçildi: B'nin satırları sırayla okunur (cache-friendly).
 *--------------------------------------------------------------------------*/
void Yerel_carpim(double local_A[], double B[], double local_C[],
                  int local_m, int N) {
    /* local_C'yi sifirla */
    for (long i = 0; i < (long)local_m * N; i++) {
        local_C[i] = 0.0;
    }

    for (int i = 0; i < local_m; i++) {
        for (int k = 0; k < N; k++) {
            double a_ik = local_A[(long)i * N + k];
            for (int j = 0; j < N; j++) {
                local_C[(long)i * N + j] += a_ik * B[(long)k * N + j];
            }
        }
    }
}


/*============================================================================
 * Ana Program - SPMD yaklaşımı (3.1)
 *==========================================================================*/
int main(int argc, char* argv[]) {
    int  my_rank;       /* Süreç ID'si - ders notu standart isimlendirmesi */
    int  comm_sz;       /* Toplam süreç sayısı */
    int  N;             /* Matris boyutu (NxN) - global değişken */
    int  local_m;       /* Her sürecin işleyeceği satır sayısı (= N/comm_sz) */
    int  local_ok = 1;  /* Tüm süreçlerde kontrol */

    double *A        = NULL;  /* Sadece master'da tam matris */
    double *B        = NULL;  /* Tüm süreçlerde olacak (Bcast sonrası) */
    double *C        = NULL;  /* Sadece master'da tam matris */
    double *local_A  = NULL;  /* Her sürecin payına düşen A satırları */
    double *local_C  = NULL;  /* Her sürecin payına düşen C satırları */

    double yerel_t_baslangic, yerel_t_bitis, yerel_sure;
    double T_paralel;  /* En yavaş sürecin süresi - 3.6.1 */

    char *a_yolu, *b_yolu, *c_yolu = NULL;

    /*--- 1) MPI altyapısının kurulması (3.1) ---*/
    MPI_Init(NULL, NULL);
    MPI_Comm_size(MPI_COMM_WORLD, &comm_sz);
    MPI_Comm_rank(MPI_COMM_WORLD, &my_rank);

    /*--- 2) Komut satırı argümanlarını kontrol et ---*/
    if (argc < 3) {
        if (my_rank == 0) {
            fprintf(stderr, "Kullanim: %s a.txt b.txt [c.txt]\n", argv[0]);
        }
        MPI_Finalize();
        return 1;
    }
    a_yolu = argv[1];
    b_yolu = argv[2];
    if (argc >= 4) c_yolu = argv[3];

    /*--- 3) Master dosyaları okur (3.3.2 - sadece rank 0 I/O) ---*/
    if (my_rank == 0) {
        int Na = 0, Nb = 0;
        A = Matris_oku(a_yolu, &Na);
        B = Matris_oku(b_yolu, &Nb);
        if (A == NULL || B == NULL || Na != Nb) {
            fprintf(stderr, "HATA: Matris okuma basarisiz veya boyut uyumsuz.\n");
            local_ok = 0;
        } else {
            N = Na;
            /* Tam bölünme şartı (Scatter varsayımı - 3.4.7) */
            if (N % comm_sz != 0) {
                fprintf(stderr,
                    "HATA: N=%d, comm_sz=%d'ye tam bolunmuyor. "
                    "(Ders notu 3.4.7: Scatter blok dagitim icin tam bolunme gerekir.)\n",
                    N, comm_sz);
                local_ok = 0;
            }
        }
    }

    /*--- 4) Tüm süreçlere durum bilgisini yay (Bcast) ---*/
    MPI_Bcast(&local_ok, 1, MPI_INT, 0, MPI_COMM_WORLD);
    if (!local_ok) {
        if (my_rank == 0) { free(A); free(B); }
        MPI_Finalize();
        return 2;
    }

    /*--- 5) N'i türetilmiş veri tipi ile yay (3.5) ---
     * Tek bir int olduğu için aslında sade MPI_Bcast yetiyordu, ama ders
     * notunda anlatılan türetilmiş veri tipi mantığını kullanım için gösterelim:
     */
    {
        MPI_Datatype tip_N;
        Build_mpi_type_N(&N, &tip_N);
        MPI_Bcast(&N, 1, tip_N, 0, MPI_COMM_WORLD);
        MPI_Type_free(&tip_N);
    }

    local_m = N / comm_sz;  /* her sürece düşen satır sayısı */

    /*--- 6) Worker'lar B için yer ayırır, sonra B yayılır (Bcast) ---
     * B her sürecin tamamına lazım çünkü local_A satırları B'nin tüm sütunlarıyla
     * çarpılır (matris-vektör örneğindeki x vektörünün rolü gibi - 3.4.9).
     */
    if (my_rank != 0) {
        B = malloc((size_t)N * N * sizeof(double));
        if (B == NULL) {
            fprintf(stderr, "HATA [rank %d]: B icin bellek ayrilamadi.\n", my_rank);
            MPI_Abort(MPI_COMM_WORLD, 3);
        }
    }
    MPI_Bcast(B, N * N, MPI_DOUBLE, 0, MPI_COMM_WORLD);

    /*--- 7) Yerel A ve C için yer ayır (her süreç) ---*/
    local_A = malloc((size_t)local_m * N * sizeof(double));
    local_C = malloc((size_t)local_m * N * sizeof(double));
    if (local_A == NULL || local_C == NULL) {
        fprintf(stderr, "HATA [rank %d]: yerel matrisler icin bellek yok.\n", my_rank);
        MPI_Abort(MPI_COMM_WORLD, 4);
    }

    /*--- 8) A'yı satır blokları halinde dağıt (MPI_Scatter - 3.4.7) ---
     * send_count = local_m * N : HER SÜRECE gidecek eleman sayısı
     * (Önemli not: tüm dizinin boyutu N*N değil!)
     */
    MPI_Scatter(A,       local_m * N, MPI_DOUBLE,
                local_A, local_m * N, MPI_DOUBLE,
                0, MPI_COMM_WORLD);

    /*--- 9) Performans ölçümü başlangıcı (3.6.1) ---
     * Bariyer: tüm süreçler aynı çizgide başlasın.
     */
    MPI_Barrier(MPI_COMM_WORLD);
    yerel_t_baslangic = MPI_Wtime();

    /*--- 10) Yerel hesaplama: local_C = local_A x B ---*/
    Yerel_carpim(local_A, B, local_C, local_m, N);

    yerel_t_bitis = MPI_Wtime();
    yerel_sure = yerel_t_bitis - yerel_t_baslangic;

    /*--- 11) En yavaş sürecin süresini bul (3.6.1: T_paralel = max(T_i)) ---*/
    MPI_Reduce(&yerel_sure, &T_paralel, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);

    /*--- 12) Master'da C'yi topla (MPI_Gather - 3.4.8) ---*/
    if (my_rank == 0) {
        C = malloc((size_t)N * N * sizeof(double));
        if (C == NULL) {
            fprintf(stderr, "HATA: C icin bellek ayrilamadi.\n");
            MPI_Abort(MPI_COMM_WORLD, 5);
        }
    }
    MPI_Gather(local_C, local_m * N, MPI_DOUBLE,
               C,       local_m * N, MPI_DOUBLE,
               0, MPI_COMM_WORLD);

    /*--- 13) Sadece master sonucu yazdırır (3.3.1) ---*/
    if (my_rank == 0) {
        printf("=== MPI Matris-Matris Carpimi (C) ===\n");
        printf("N = %d, comm_sz = %d, local_m = %d\n", N, comm_sz, local_m);
        printf("T_paralel = %.6f sn (en yavas surecin suresi)\n", T_paralel);

        if (c_yolu != NULL) {
            Matris_yaz(c_yolu, C, N);
            printf("Sonuc '%s' dosyasina yazildi.\n", c_yolu);
        }
        /* Olcum scripti icin makine-okur format - stderr'e */
        fprintf(stderr, "CSV,%d,%d,%.6f\n", N, comm_sz, T_paralel);
    }

    /*--- 14) Bellek temizliği ---*/
    free(local_A);
    free(local_C);
    free(B);
    if (my_rank == 0) {
        free(A);
        free(C);
    }

    /*--- 15) MPI'yı kapat (3.1) ---*/
    MPI_Finalize();
    return 0;
}
