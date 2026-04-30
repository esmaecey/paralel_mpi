#!/usr/bin/env python3
"""
BIL4016 - Paralel Bilgisayarlar - Ödev 1
mpi4py ile Paralel Matris-Matris Çarpımı: C = A x B

Ders notlari (Bolum 3) referans alinmistir:
  - SPMD yaklasimi (Tek Program, Coklu Veri) - 3.1
  - Foster Metodolojisi - 3.2
  - Master-worker (rank 0 I/O yapar) - 3.3
  - Kolektif iletisim: Bcast / Scatter / Gather / Reduce - 3.4
  - Performans: Barrier + Wtime + Reduce(MAX) - 3.6

Calistirma:
    mpirun -np 4 python3 matris_carpim_mpi.py a.txt b.txt
    mpirun --oversubscribe -np 16 python3 matris_carpim_mpi.py a.txt b.txt c.txt

Foster Metodolojisi uygulamasi:
  Bolme: A'nin satirlari surecler arasinda dagitilir.
  Iletisim:
    - A satirlari -> Scatter
    - B tum surecler  -> Bcast
    - C parcalari    -> Gather
    - Sure        -> Reduce(MAX)
"""
import sys
import numpy as np
from mpi4py import MPI


def matris_oku(yol):
    """Master tarafından dosyadan kare matris okur."""
    with open(yol, "r") as f:
        N = int(f.readline().strip())
        veri = np.fromstring(f.read(), sep=" ", dtype=np.float64)
    if veri.size != N * N:
        raise ValueError(
            f"'{yol}': N={N} ama {veri.size} eleman bulundu (beklenen {N*N})."
        )
    return veri.reshape(N, N)


def matris_yaz(yol, M):
    """Sonucu dosyaya yazar."""
    N = M.shape[0]
    with open(yol, "w") as f:
        f.write(f"{N}\n")
        for i in range(N):
            f.write(" ".join(f"{x:.6f}" for x in M[i]))
            f.write("\n")


def yerel_carpim(local_A, B, N, local_m):
    """
    Yerel matris carpimi - saf Python iclice donguyle.
    Bu, ders notlarindaki "yerel hesaplama" adimina karsilik gelir
    (Program 3.11/3.12 kalibinin matris-matris uyarlamasi).

    NOT: Saf Python donguleri C'ye kiyasla yavastir; bu bilincli secim
    hocanin istegi olan "C vs Python" performans karsilastirmasini
    anlamli kilmak icindir. NumPy/BLAS kullansaydik dil farki silinirdi.
    """
    local_C = np.zeros((local_m, N), dtype=np.float64)
    for i in range(local_m):
        for k in range(N):
            a_ik = local_A[i, k]
            for j in range(N):
                local_C[i, j] += a_ik * B[k, j]
    return local_C


def main():
    # === 1) MPI altyapisinin kurulmasi (3.1) ===
    comm = MPI.COMM_WORLD
    my_rank = comm.Get_rank()
    comm_sz = comm.Get_size()

    # === 2) Komut satiri argumanlari ===
    if len(sys.argv) < 3:
        if my_rank == 0:
            print(f"Kullanim: {sys.argv[0]} a.txt b.txt [c.txt]", file=sys.stderr)
        sys.exit(1)

    a_yolu = sys.argv[1]
    b_yolu = sys.argv[2]
    c_yolu = sys.argv[3] if len(sys.argv) >= 4 else None

    # === 3) Master dosyalari okur (3.3.2) ===
    A = None
    B = None
    C = None
    N = None
    local_ok = 1

    if my_rank == 0:
        try:
            A = matris_oku(a_yolu)
            B = matris_oku(b_yolu)
            if A.shape != B.shape:
                print(f"HATA: A {A.shape} ve B {B.shape} boyutlari uyumsuz.",
                      file=sys.stderr)
                local_ok = 0
            else:
                N = A.shape[0]
                # Tam bolunme sarti - 3.4.7
                if N % comm_sz != 0:
                    print(
                        f"HATA: N={N}, comm_sz={comm_sz}'ye tam bolunmuyor. "
                        f"(Ders notu 3.4.7: Scatter blok dagitim icin tam bolunme gerekir.)",
                        file=sys.stderr,
                    )
                    local_ok = 0
        except Exception as e:
            print(f"HATA: {e}", file=sys.stderr)
            local_ok = 0

    # === 4) Tum sureclere durum yayini ===
    local_ok = comm.bcast(local_ok, root=0)
    if not local_ok:
        sys.exit(2)

    # === 5) N'yi yay (3.4.5 - Bcast) ===
    N = comm.bcast(N, root=0)
    local_m = N // comm_sz

    # === 6) Worker'lar B icin yer ayirir, B yayilir ===
    if my_rank != 0:
        B = np.empty((N, N), dtype=np.float64)
    comm.Bcast([B, MPI.DOUBLE], root=0)

    # === 7) Yerel A icin yer ayir; A satirlarini Scatter ile dagit (3.4.7) ===
    local_A = np.empty((local_m, N), dtype=np.float64)
    comm.Scatter([A, MPI.DOUBLE], local_A, root=0)

    # === 8) Performans olcumu basligi (3.6.1) ===
    comm.Barrier()
    yerel_t_baslangic = MPI.Wtime()

    # === 9) Yerel hesaplama ===
    local_C = yerel_carpim(local_A, B, N, local_m)

    yerel_t_bitis = MPI.Wtime()
    yerel_sure = yerel_t_bitis - yerel_t_baslangic

    # === 10) En yavas surecin suresi - T_paralel (3.6.1) ===
    T_paralel = comm.reduce(yerel_sure, op=MPI.MAX, root=0)

    # === 11) Master'da C'yi topla (3.4.8 - Gather) ===
    if my_rank == 0:
        C = np.empty((N, N), dtype=np.float64)
    comm.Gather(local_C, [C, MPI.DOUBLE], root=0)

    # === 12) Master cikti (3.3.1) ===
    if my_rank == 0:
        print("=== MPI Matris-Matris Carpimi (Python) ===")
        print(f"N = {N}, comm_sz = {comm_sz}, local_m = {local_m}")
        print(f"T_paralel = {T_paralel:.6f} sn (en yavas surecin suresi)")
        if c_yolu is not None:
            matris_yaz(c_yolu, C)
            print(f"Sonuc '{c_yolu}' dosyasina yazildi.")
        # Olcum scripti icin makine-okur format
        print(f"CSV,{N},{comm_sz},{T_paralel:.6f}", file=sys.stderr)


if __name__ == "__main__":
    main()
