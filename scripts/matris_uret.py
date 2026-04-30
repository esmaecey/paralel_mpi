#!/usr/bin/env python3
"""
Test matrisi (a.txt, b.txt) uretir.

NOT: N degeri 1, 2, 4, 8, 16'nin tamamina tam bolunmelidir!
     16'ya tam bolunen guzel sayilar: 240, 320, 480, 800, 960, 1600, 3200 vs.

Kullanim:
    python3 matris_uret.py 240              # 240x240 a.txt ve b.txt
    python3 matris_uret.py 480 ./veriler/   # belirli klasor
"""
import sys
import os
import numpy as np


def yaz(yol, M):
    N = M.shape[0]
    with open(yol, "w") as f:
        f.write(f"{N}\n")
        for i in range(N):
            f.write(" ".join(f"{x:.6f}" for x in M[i]))
            f.write("\n")


def main():
    if len(sys.argv) < 2:
        print("Kullanim: python3 matris_uret.py N [klasor]")
        print("ONERILEN N: 1, 2, 4, 8, 16'ya tam bolunen sayilar")
        print("  Kucuk test: 80, 160, 240, 320")
        print("  Orta test:  480, 640, 800, 960")
        print("  Buyuk test: 1600, 3200")
        sys.exit(1)

    N = int(sys.argv[1])
    klasor = sys.argv[2] if len(sys.argv) >= 3 else "."
    os.makedirs(klasor, exist_ok=True)

    # Tum tabloda kullanacagimiz islemci sayilarina (1,2,4,8,16) tam bolunsun
    for p in (1, 2, 4, 8, 16):
        if N % p != 0:
            print(f"UYARI: N={N}, {p} islemciye tam bolunmuyor! "
                  f"Scatter/Gather sorun cikartabilir.")

    rng = np.random.default_rng(42)  # tekrar uretilebilirlik
    A = rng.uniform(-1.0, 1.0, size=(N, N))
    B = rng.uniform(-1.0, 1.0, size=(N, N))

    a_yolu = os.path.join(klasor, "a.txt")
    b_yolu = os.path.join(klasor, "b.txt")
    yaz(a_yolu, A)
    yaz(b_yolu, B)
    print(f"Yazildi: {a_yolu}, {b_yolu} (N={N})")


if __name__ == "__main__":
    main()
