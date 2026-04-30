#!/usr/bin/env python3
import csv
import sys
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def sayiya_cevir(deger):
    return float(
        deger.replace("%", "")
             .replace(",", ".")
             .replace(";", "")
             .strip()
    )


def main():
    yol = sys.argv[1] if len(sys.argv) >= 2 else "sonuc.csv"

    if not os.path.exists(yol):
        print(f"HATA: '{yol}' bulunamadi.")
        sys.exit(1)

    veri = {}

    with open(yol, newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f, delimiter=";")

        print("Okunan basliklar:", r.fieldnames)

        for no, satir in enumerate(r, start=2):
            satir = {
                k.strip(): v.strip()
                for k, v in satir.items()
                if k is not None and v is not None
            }

            try:
                dil = satir["Dil"]
                P = int(satir["Islemci Sayisi (P)"])
                S = sayiya_cevir(satir["Speedup (S)"])
                E = sayiya_cevir(satir["Efficiency (E)"])
            except Exception as hata:
                print(f"{no}. satir atlandi:", hata)
                print(satir)
                continue

            veri.setdefault(dil, {})[P] = (S, E)

    if not veri:
        print("HATA: CSV'de gecerli veri yok.")
        sys.exit(2)

    plt.figure(figsize=(8, 5))
    P_max = 1

    for dil, noktalar in veri.items():
        Ps = sorted(noktalar.keys())
        Ss = [noktalar[P][0] for P in Ps]
        plt.plot(Ps, Ss, marker="o", label=dil)
        P_max = max(P_max, max(Ps))

    plt.plot([1, P_max], [1, P_max], "k--", alpha=0.5, label="Ideal (linear)")
    plt.xlabel("Islemci Sayisi (P)")
    plt.ylabel("Speedup S = T_seri / T_paralel")
    plt.title("Islemci Sayisi vs Speedup")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig("speedup.png", dpi=150)
    print("speedup.png yazildi.")

    plt.figure(figsize=(8, 5))

    for dil, noktalar in veri.items():
        Ps = sorted(noktalar.keys())
        Es = [noktalar[P][1] for P in Ps]
        plt.plot(Ps, Es, marker="s", label=dil)

    plt.axhline(1.0, color="k", linestyle="--", alpha=0.5, label="Ideal (E=1)")
    plt.xlabel("Islemci Sayisi (P)")
    plt.ylabel("Efficiency E = S / P")
    plt.title("Islemci Sayisi vs Efficiency")
    plt.ylim(0, 1.6)
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig("efficiency.png", dpi=150)
    print("efficiency.png yazildi.")


if __name__ == "__main__":
    main()