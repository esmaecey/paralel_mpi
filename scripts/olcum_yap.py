#!/usr/bin/env python3
"""
BIL4016 - Odev 1 Otomatik Olcum Scripti

C ve Python MPI kodlarini 1, 2, 4, 8, 16 islemci ile calistirir,
sureleri toplar, T_paralel / S / E hesaplar ve sonuc.csv'ye yazar.

Ders notu 3.6.1: "minimum sureyi raporla" -> her senaryo birden fazla
calistirilir, en kisasi alinir.

Kullanim:
    python3 olcum_yap.py [--N 240] [--tekrar 3]
                          [--islemciler 1,2,4,8,16]
                          [--c-yolu ../c_kodu]
                          [--py-yolu ../python_kodu]
                          [--veri-yolu ../ornek_veriler]
                          [--cikti sonuc.csv]
"""
import argparse
import csv
import os
import subprocess
import sys
import time


def calistir(komut):
    """Komutu calistir, stderr'den 'CSV,N,P,T' satirini yakala."""
    print(f"  >>> {' '.join(komut)}")
    env = os.environ.copy()
    # Root olarak calistirma uyarisini bastir (CI/sandbox/Docker icin)
    # Normal kullanici hesabinda etkisi yoktur
    env.setdefault("OMPI_ALLOW_RUN_AS_ROOT", "1")
    env.setdefault("OMPI_ALLOW_RUN_AS_ROOT_CONFIRM", "1")
    sonuc = subprocess.run(
        komut, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env
    )
    if sonuc.returncode != 0:
        print(f"  HATA (rc={sonuc.returncode}):")
        print(sonuc.stderr[-500:])
        return None
    for satir in sonuc.stderr.splitlines():
        if satir.startswith("CSV,"):
            parcalar = satir.split(",")
            return float(parcalar[3])
    print("  UYARI: CSV satiri bulunamadi.")
    print("  stdout:", sonuc.stdout[-200:])
    return None


def matris_boyutu_oku(yol):
    """Dosyanin ilk satirindan N degerini oku."""
    try:
        with open(yol, "r", encoding="utf-8") as f:
            ilk_satir = f.readline().strip()
        return int(ilk_satir)
    except Exception as e:
        raise ValueError(f"'{yol}' icin matris boyutu okunamadi: {e}") from e


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--N", type=int, default=240,
                   help="Matris boyutu (varsayilan 240, 16'ya bolunur)")
    p.add_argument("--tekrar", type=int, default=3,
                   help="Her senaryo kac kere calistirilsin (3.6.1: min raporla)")
    p.add_argument("--islemciler", default="1,2,4,8,16",
                   help="Virgulle ayrilmis P listesi")
    p.add_argument("--c-yolu", default="../c_kodu")
    p.add_argument("--py-yolu", default="../python_kodu")
    p.add_argument("--veri-yolu", default="../ornek_veriler")
    p.add_argument("--cikti", default="sonuc.csv")
    p.add_argument("--sadece-c", action="store_true",
                   help="Sadece C olcumlerini al (hizli)")
    p.add_argument("--sadece-python", action="store_true",
                   help="Sadece Python olcumlerini al")
    args = p.parse_args()

    P_listesi = [int(x) for x in args.islemciler.split(",")]

    bu = os.path.dirname(os.path.abspath(__file__))
    c_yolu = os.path.abspath(os.path.join(bu, args.c_yolu))
    py_yolu = os.path.abspath(os.path.join(bu, args.py_yolu))
    veri_yolu = os.path.abspath(os.path.join(bu, args.veri_yolu))

    a_txt = os.path.join(veri_yolu, "a.txt")
    b_txt = os.path.join(veri_yolu, "b.txt")

    # 1) Veri dosyalari zorunlu: otomatik uretim yok
    if not (os.path.exists(a_txt) and os.path.exists(b_txt)):
        print("HATA: Veri dosyalari bulunamadi.", file=sys.stderr)
        print(f"Beklenen dosyalar: '{a_txt}' ve '{b_txt}'", file=sys.stderr)
        print(
            "Lutfen bu dosyalari manuel olarak hazirla ve tekrar dene.",
            file=sys.stderr
        )
        sys.exit(1)

    # 2) Dosya basliklarindaki N degerini dogrula
    try:
        N_a = matris_boyutu_oku(a_txt)
        N_b = matris_boyutu_oku(b_txt)
    except ValueError as e:
        print(f"HATA: {e}", file=sys.stderr)
        sys.exit(1)

    if N_a != N_b:
        print(f"HATA: Boyut uyusmazligi var: a.txt N={N_a}, b.txt N={N_b}", file=sys.stderr)
        sys.exit(1)

    if args.N != N_a:
        print(
            f"HATA: --N={args.N} ama dosyalardaki matris boyutu N={N_a}.",
            file=sys.stderr
        )
        print(
            "Lutfen --N parametresini dosyaya gore duzelt veya dogru boyutta a.txt/b.txt hazirla.",
            file=sys.stderr
        )
        sys.exit(1)

    # 3) C kodlarini derle
    c_bin_mpi = os.path.join(c_yolu, "matris_carpim_mpi")
    c_bin_seri = os.path.join(c_yolu, "matris_carpim_seri")
    print("\n=== C kodlari derleniyor ===")
    subprocess.run(["make", "-C", c_yolu], check=True)

    py_betik_mpi = os.path.join(py_yolu, "matris_carpim_mpi.py")

    sonuclar = []  # (Dil, P, T)

    # Her olcumde C sonuc matrisi bu dosyaya yazilacak (her seferinde uzerine yazilir)
    c_txt = os.path.join(veri_yolu, "c.txt")

    # 3) C olcumleri
    if not args.sadece_python:
        print("\n=== C olcumleri ===")
        for P in P_listesi:
            print(f"\n-- C, P = {P} --")
            sureler = []
            for k in range(args.tekrar):
                komut = ["mpirun", "--oversubscribe", "-np", str(P),
                         c_bin_mpi, a_txt, b_txt, c_txt]
                t = calistir(komut)
                if t is not None:
                    sureler.append(t)
                time.sleep(0.2)
            if sureler:
                en_iyi = min(sureler)
                ortalama = sum(sureler) / len(sureler)
                print(f"  Sureler: {[f'{x:.4f}' for x in sureler]}")
                print(f"  -> en iyi {en_iyi:.4f} sn (ort {ortalama:.4f})")
                sonuclar.append(("C", P, en_iyi))
            else:
                sonuclar.append(("C", P, None))

    # 4) Python olcumleri
    if not args.sadece_c:
        print("\n=== Python olcumleri ===")
        for P in P_listesi:
            print(f"\n-- Python, P = {P} --")
            sureler = []
            for k in range(args.tekrar):
                komut = ["mpirun", "--oversubscribe", "-np", str(P),
                         sys.executable, py_betik_mpi, a_txt, b_txt, c_txt]
                t = calistir(komut)
                if t is not None:
                    sureler.append(t)
                time.sleep(0.2)
            if sureler:
                en_iyi = min(sureler)
                ortalama = sum(sureler) / len(sureler)
                print(f"  Sureler: {[f'{x:.4f}' for x in sureler]}")
                print(f"  -> en iyi {en_iyi:.4f} sn (ort {ortalama:.4f})")
                sonuclar.append(("Python", P, en_iyi))
            else:
                sonuclar.append(("Python", P, None))

    # 5) CIKTILAR - 4 ayri format uretiyoruz
    print("\n" + "=" * 70)
    print("  OLCUM TAMAMLANDI - SONUCLARI HAZIRLIYORUM...")
    print("=" * 70)

    # T_seri'leri hesapla (P=1 olcumu)
    T_seri = {}
    for dil, P, T in sonuclar:
        if P == 1 and T is not None:
            T_seri[dil] = T

    # Tum sonuclari S ve E ile zenginlestirilmis liste yapalim
    zengin = []  # (Dil, P, T, T_seri, S, E)
    for dil, P, T in sonuclar:
        if T is None:
            zengin.append((dil, P, None, None, None, None))
            continue
        ts = T_seri.get(dil)
        if ts:
            S = ts / T
            E = S / P
            zengin.append((dil, P, T, ts, S, E))
        else:
            zengin.append((dil, P, T, None, None, None))

    # === A) Excel-uyumlu CSV (Turkce Excel icin) ===
    cikti_yolu = os.path.join(bu, args.cikti)
    with open(cikti_yolu, "w", newline="", encoding="utf-8-sig") as f:
        # Excel Turkce versiyonu noktali virgul ile ayrilmis CSV bekler,
        # ondalik ayracin virgul olmasi gerekir. utf-8-sig BOM Excel'de
        # Turkce karakterlerin dogru gorunmesini saglar.
        w = csv.writer(f, delimiter=";")
        w.writerow(["Dil", "Islemci Sayisi (P)", "T_paralel (sn)",
                    "T_seri (sn)", "Speedup (S)", "Efficiency (E)",
                    "Verim %"])
        for dil, P, T, ts, S, E in zengin:
            if T is None:
                w.writerow([dil, P, "HATA", "", "", "", ""])
                continue
            # Turkce Excel ondalik = virgul
            tr = lambda x, n=6: f"{x:.{n}f}".replace(".", ",") if x is not None else ""
            verim = f"%{E*100:.1f}".replace(".", ",") if E is not None else ""
            w.writerow([dil, P, tr(T), tr(ts) if ts else "",
                        tr(S, 4) if S else "",
                        tr(E, 4) if E else "",
                        verim])
    print(f"\n[1/4] Excel CSV: {cikti_yolu}")

    # === B) Hizali terminal tablosu ===
    print("\n[2/4] OLCUM TABLOSU (terminalde):\n")
    _ekrana_tablo_bas(zengin)

    # === C) HTML rapor (renkli, sov) ===
    html_yolu = os.path.join(bu, "sonuc_rapor.html")
    _html_rapor_uret(html_yolu, zengin, args.N, args.tekrar)
    print(f"\n[3/4] HTML rapor: {html_yolu}")
    print(f"      (Windows'ta acmak icin tarayicida: file://{html_yolu})")

    # === D) Markdown tablo (rapora yapistirilabilir) ===
    md_yolu = os.path.join(bu, "sonuc_tablo.md")
    _md_tablo_yaz(md_yolu, zengin)
    print(f"\n[4/4] Markdown tablo: {md_yolu}")

    print("\n" + "=" * 70)
    print("  HEPSI HAZIR. Grafikler icin: python3 grafik_ciz.py")
    print("=" * 70)


# ============================================================================
# Cikti yardimci fonksiyonlari
# ============================================================================

# ANSI renk kodlari (terminalde renkli yazi icin)
class Renk:
    BASLIK     = "\033[1;36m"   # cyan koyu
    YESIL      = "\033[1;32m"   # iyi sonuc
    SARI       = "\033[1;33m"   # orta
    KIRMIZI    = "\033[1;31m"   # kotu / hata
    GRI        = "\033[0;90m"
    KOYU       = "\033[1m"
    SIFIRLA    = "\033[0m"


def _verim_rengi(E):
    """Efficiency degerine gore renk sec."""
    if E is None: return Renk.KIRMIZI
    if E >= 0.85: return Renk.YESIL    # mukemmel
    if E >= 0.60: return Renk.SARI     # idare eder
    return Renk.KIRMIZI                # zayif


def _ekrana_tablo_bas(zengin):
    """Hizali, renkli tablo yazdir."""
    # Basliklar
    bsl = ["Dil", "P", "T_paralel (sn)", "T_seri (sn)", "Speedup S", "Efficiency E", "Verim"]
    gen = [8, 4, 16, 14, 12, 14, 10]   # sutun genislikleri

    cizgi = "+" + "+".join("-" * (g + 2) for g in gen) + "+"
    print(cizgi)
    print("|", end="")
    for b, g in zip(bsl, gen):
        print(f" {Renk.BASLIK}{b:^{g}}{Renk.SIFIRLA} |", end="")
    print()
    print(cizgi)

    onceki_dil = None
    for dil, P, T, ts, S, E in zengin:
        # Diller arasi ayrac
        if onceki_dil is not None and dil != onceki_dil:
            print(cizgi)
        onceki_dil = dil

        if T is None:
            print(f"| {dil:^{gen[0]}} | {P:^{gen[1]}} | {Renk.KIRMIZI}{'HATA':^{gen[2]}}{Renk.SIFIRLA} | "
                  f"{'':^{gen[3]}} | {'':^{gen[4]}} | {'':^{gen[5]}} | {'':^{gen[6]}} |")
            continue

        renk = _verim_rengi(E)
        T_str = f"{T:.6f}"
        ts_str = f"{ts:.6f}" if ts else "—"
        S_str = f"{S:.4f}" if S else "—"
        E_str = f"{E:.4f}" if E else "—"
        verim_str = f"%{E*100:.1f}" if E else "—"
        # Verim yildiz (gorsellestirme)
        if E:
            yildiz = "★" * min(5, max(1, int(E * 5 + 0.5)))
        else:
            yildiz = ""

        print(f"| {dil:^{gen[0]}} | {P:^{gen[1]}} | {T_str:^{gen[2]}} | "
              f"{ts_str:^{gen[3]}} | {renk}{S_str:^{gen[4]}}{Renk.SIFIRLA} | "
              f"{renk}{E_str:^{gen[5]}}{Renk.SIFIRLA} | "
              f"{renk}{verim_str:^{gen[6]}}{Renk.SIFIRLA} |")
    print(cizgi)
    print(f"\n  {Renk.GRI}Renk anlami:{Renk.SIFIRLA}  "
          f"{Renk.YESIL}YESIL = E≥85% (mukemmel){Renk.SIFIRLA}  "
          f"{Renk.SARI}SARI = E≥60%{Renk.SIFIRLA}  "
          f"{Renk.KIRMIZI}KIRMIZI = E<60%{Renk.SIFIRLA}")


def _md_tablo_yaz(yol, zengin):
    """Rapor icin Markdown tablo."""
    with open(yol, "w", encoding="utf-8") as f:
        f.write("# Ölçüm Sonuçları\n\n")
        # Dile gore grupla
        diller = sorted(set(d for d, *_ in zengin))
        for dil in diller:
            f.write(f"## {dil}\n\n")
            f.write("| P | T_paralel (sn) | T_seri (sn) | Speedup S | Efficiency E | Verim |\n")
            f.write("|---|----------------|-------------|-----------|--------------|-------|\n")
            for d, P, T, ts, S, E in zengin:
                if d != dil: continue
                if T is None:
                    f.write(f"| {P} | HATA | — | — | — | — |\n")
                    continue
                T_s = f"{T:.6f}"
                ts_s = f"{ts:.6f}" if ts else "—"
                S_s = f"{S:.4f}" if S else "—"
                E_s = f"{E:.4f}" if E else "—"
                verim = f"%{E*100:.1f}" if E else "—"
                f.write(f"| {P} | {T_s} | {ts_s} | {S_s} | {E_s} | {verim} |\n")
            f.write("\n")


def _html_rapor_uret(yol, zengin, N, tekrar):
    """Sov HTML rapor - renkli tablo, ozet kartlar, gomulu grafikler."""
    # Ozet istatistikler
    en_iyi_C = None
    en_iyi_Py = None
    for dil, P, T, ts, S, E in zengin:
        if T is None: continue
        if dil == "C" and (en_iyi_C is None or S > en_iyi_C[1]):
            en_iyi_C = (P, S, E)
        if dil == "Python" and (en_iyi_Py is None or S > en_iyi_Py[1]):
            en_iyi_Py = (P, S, E)

    # Tablo satirlari
    satirlar = []
    onceki_dil = None
    for dil, P, T, ts, S, E in zengin:
        if onceki_dil is not None and dil != onceki_dil:
            satirlar.append('<tr class="ayrac"><td colspan="7"></td></tr>')
        onceki_dil = dil

        if T is None:
            satirlar.append(f'<tr><td>{dil}</td><td>{P}</td><td colspan="5" class="hata">HATA</td></tr>')
            continue

        # Verim sinifi
        if E is None:    cls = "yok"
        elif E >= 0.85:  cls = "iyi"
        elif E >= 0.60:  cls = "orta"
        else:            cls = "kotu"

        T_s = f"{T:.6f}"
        ts_s = f"{ts:.6f}" if ts else "—"
        S_s = f"{S:.4f}" if S else "—"
        E_s = f"{E:.4f}" if E else "—"
        verim = f"%{E*100:.1f}" if E else "—"

        # Verim cubugu (CSS bar)
        bar_genislik = int(min(100, E * 100)) if E else 0
        verim_html = (f'<div class="bar-arka">'
                      f'<div class="bar bar-{cls}" style="width:{bar_genislik}%">{verim}</div>'
                      f'</div>')

        satirlar.append(
            f'<tr class="r-{cls}">'
            f'<td class="dil">{dil}</td>'
            f'<td class="p">{P}</td>'
            f'<td>{T_s}</td>'
            f'<td>{ts_s}</td>'
            f'<td class="num">{S_s}</td>'
            f'<td class="num">{E_s}</td>'
            f'<td>{verim_html}</td>'
            f'</tr>'
        )

    # Ozet kartlar
    kartlar = []
    if en_iyi_C:
        kartlar.append(f"""
        <div class="kart">
          <div class="kart-baslik">C — En iyi hızlanma</div>
          <div class="kart-buyuk">{en_iyi_C[1]:.2f}x</div>
          <div class="kart-alt">P = {en_iyi_C[0]} işlemcide, E = {en_iyi_C[2]*100:.1f}%</div>
        </div>""")
    if en_iyi_Py:
        kartlar.append(f"""
        <div class="kart">
          <div class="kart-baslik">Python — En iyi hızlanma</div>
          <div class="kart-buyuk">{en_iyi_Py[1]:.2f}x</div>
          <div class="kart-alt">P = {en_iyi_Py[0]} işlemcide, E = {en_iyi_Py[2]*100:.1f}%</div>
        </div>""")

    # C vs Python karsilastirma kart
    if en_iyi_C and en_iyi_Py:
        # Aynı P icin C/Python oranina bak
        c_p4 = py_p4 = None
        for d, P, T, *_ in zengin:
            if P == 4 and T:
                if d == "C": c_p4 = T
                if d == "Python": py_p4 = T
        if c_p4 and py_p4:
            oran = py_p4 / c_p4
            kartlar.append(f"""
            <div class="kart kart-vurgu">
              <div class="kart-baslik">C vs Python (P=4)</div>
              <div class="kart-buyuk">{oran:.0f}x</div>
              <div class="kart-alt">C, Python'dan bu kadar daha hızlı</div>
            </div>""")

    from datetime import datetime
    tarih = datetime.now().strftime("%d.%m.%Y %H:%M")

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>BIL4016 Ödev 1 - Ölçüm Sonuçları</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    background: linear-gradient(135deg, #1e3a5f 0%, #0d1b2a 100%);
    color: #e8eef5; padding: 30px; min-height: 100vh;
  }}
  .konteyner {{ max-width: 1100px; margin: 0 auto; }}
  h1 {{
    font-size: 2em; margin-bottom: 8px;
    background: linear-gradient(90deg, #4fc3f7, #81d4fa);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    background-clip: text;
  }}
  .alt-baslik {{ color: #90a4ae; margin-bottom: 30px; font-size: 0.95em; }}
  .kartlar {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 16px; margin-bottom: 30px;
  }}
  .kart {{
    background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.1);
    border-radius: 12px; padding: 20px; backdrop-filter: blur(10px);
  }}
  .kart-vurgu {{
    background: linear-gradient(135deg, rgba(76,175,80,0.2), rgba(33,150,243,0.2));
    border-color: rgba(76,175,80,0.4);
  }}
  .kart-baslik {{ color: #90a4ae; font-size: 0.85em; text-transform: uppercase;
    letter-spacing: 1px; margin-bottom: 8px; }}
  .kart-buyuk {{ font-size: 2.5em; font-weight: bold; color: #4fc3f7; }}
  .kart-alt {{ color: #b0bec5; font-size: 0.85em; margin-top: 4px; }}

  .tablo-konteyner {{
    background: rgba(255,255,255,0.05); border-radius: 12px;
    padding: 20px; overflow-x: auto;
  }}
  table {{ width: 100%; border-collapse: collapse; }}
  th {{
    background: rgba(79,195,247,0.15); color: #4fc3f7;
    padding: 14px 12px; text-align: left; font-weight: 600;
    text-transform: uppercase; font-size: 0.8em; letter-spacing: 0.5px;
    border-bottom: 2px solid #4fc3f7;
  }}
  td {{ padding: 12px; border-bottom: 1px solid rgba(255,255,255,0.07); }}
  td.dil {{ font-weight: bold; color: #81d4fa; }}
  td.p {{ font-family: 'Courier New', monospace; font-size: 1.1em; font-weight: bold; }}
  td.num {{ font-family: 'Courier New', monospace; font-weight: bold; }}
  td.hata {{ color: #ef5350; text-align: center; font-weight: bold; }}
  tr.r-iyi td.num {{ color: #66bb6a; }}
  tr.r-orta td.num {{ color: #ffa726; }}
  tr.r-kotu td.num {{ color: #ef5350; }}
  tr.ayrac td {{ height: 8px; padding: 0; border: none; }}

  .bar-arka {{
    background: rgba(255,255,255,0.1); border-radius: 6px;
    height: 24px; overflow: hidden; position: relative;
  }}
  .bar {{
    height: 100%; display: flex; align-items: center;
    padding: 0 8px; font-size: 0.8em; font-weight: bold;
    color: white; min-width: 40px;
    transition: width 0.5s ease;
  }}
  .bar-iyi {{ background: linear-gradient(90deg, #43a047, #66bb6a); }}
  .bar-orta {{ background: linear-gradient(90deg, #fb8c00, #ffa726); }}
  .bar-kotu {{ background: linear-gradient(90deg, #e53935, #ef5350); }}
  .bar-yok {{ background: #555; }}

  .lejant {{
    margin-top: 20px; padding: 15px; background: rgba(255,255,255,0.04);
    border-radius: 8px; display: flex; gap: 24px; flex-wrap: wrap;
    font-size: 0.9em;
  }}
  .lejant-nokta {{
    display: inline-block; width: 12px; height: 12px;
    border-radius: 3px; margin-right: 6px; vertical-align: middle;
  }}
  .footer {{
    margin-top: 30px; text-align: center; color: #607d8b;
    font-size: 0.85em; padding-top: 20px;
    border-top: 1px solid rgba(255,255,255,0.1);
  }}
  .formul {{
    background: rgba(0,0,0,0.3); padding: 8px 12px;
    border-radius: 6px; font-family: 'Courier New', monospace;
    color: #80deea; display: inline-block; margin: 4px 0;
  }}
</style>
</head>
<body>
<div class="konteyner">

  <h1>📊 MPI Paralel Matris Çarpımı — Ölçüm Sonuçları</h1>
  <div class="alt-baslik">
    BIL4016 Paralel Bilgisayarlar &nbsp;•&nbsp; Ödev 1 &nbsp;•&nbsp;
    N = {N} &nbsp;•&nbsp; Her senaryo {tekrar} kez çalıştırıldı (en iyi alındı)
    &nbsp;•&nbsp; {tarih}
  </div>

  <div class="kartlar">
    {''.join(kartlar)}
  </div>

  <div class="tablo-konteyner">
    <table>
      <thead>
        <tr>
          <th>Dil</th>
          <th>P</th>
          <th>T_paralel (sn)</th>
          <th>T_seri (sn)</th>
          <th>Speedup S</th>
          <th>Efficiency E</th>
          <th>Verim Çubuğu</th>
        </tr>
      </thead>
      <tbody>
        {''.join(satirlar)}
      </tbody>
    </table>

    <div class="lejant">
      <div><span class="lejant-nokta" style="background:#66bb6a"></span>E ≥ 85% &nbsp; mükemmel ölçeklenme</div>
      <div><span class="lejant-nokta" style="background:#ffa726"></span>60% ≤ E &lt; 85% &nbsp; orta ölçeklenme</div>
      <div><span class="lejant-nokta" style="background:#ef5350"></span>E &lt; 60% &nbsp; zayıf ölçeklenme</div>
    </div>
  </div>

  <div class="footer">
    <div>
      <span class="formul">S = T_seri / T_paralel</span>
      &nbsp;&nbsp;
      <span class="formul">E = S / P</span>
    </div>
    <div style="margin-top:12px">Pacheco, <i>An Introduction to Parallel Programming</i> — Bölüm 3.6.3</div>
  </div>

</div>
</body>
</html>
"""
    with open(yol, "w", encoding="utf-8") as f:
        f.write(html)


if __name__ == "__main__":
    main()
