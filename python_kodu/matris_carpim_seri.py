#!/usr/bin/env python3
"""
BIL4016 - Paralel Bilgisayarlar - Ödev 1
SERI Python Matris-Matris Çarpımı (T_seri olcumu icin)

Saf Python iclice donguler ile - Python paralel kodu ile ayni hesaplama
modeline sahip ki speedup karsilastirmasi adil olsun.

Calistirma: python3 matris_carpim_seri.py a.txt b.txt
"""
import sys
import time
import numpy as np


def matris_oku(yol):
    with open(yol, "r") as f:
        N = int(f.readline().strip())
        veri = np.fromstring(f.read(), sep=" ", dtype=np.float64)
    return veri.reshape(N, N)


def main():
    if len(sys.argv) < 3:
        print(f"Kullanim: {sys.argv[0]} a.txt b.txt", file=sys.stderr)
        sys.exit(1)

    A = matris_oku(sys.argv[1])
    B = matris_oku(sys.argv[2])
    N = A.shape[0]
    C = np.zeros((N, N), dtype=np.float64)

    t_baslangic = time.perf_counter()

    # Saf Python iclice dongu - C koduyla ayni mantik
    for i in range(N):
        for k in range(N):
            a_ik = A[i, k]
            for j in range(N):
                C[i, j] += a_ik * B[k, j]

    t_bitis = time.perf_counter()
    T_seri = t_bitis - t_baslangic

    print("=== Seri Matris-Matris Carpimi (Python) ===")
    print(f"N = {N}")
    print(f"T_seri = {T_seri:.6f} sn")
    print(f"CSV,{N},1,{T_seri:.6f}", file=sys.stderr)


if __name__ == "__main__":
    main()
