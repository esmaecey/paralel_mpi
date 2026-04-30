# BIL4016 - Paralel Bilgisayarlar - Ödev 1
## MPI ile Paralel Matris-Matris Çarpımı (C ve Python)

Grup üyeleri kendi bilgisayarlarında bu paketi alıp aşağıdaki adımları izleyecek.
Her üye kendi bilgisayarında ölçüm alacak, sonra grup tek bir rapor hazırlayacak.

---

## 0) Ön Gereksinimler

Ders notunda anlatılan kurulum (Bölüm 3.1):

### Linux / WSL üzerinde (önerilen)
```bash
sudo apt update
sudo apt install -y openmpi-bin libopenmpi-dev build-essential python3-pip python3-dev
pip install mpi4py numpy matplotlib
mpirun --version    # kurulum kontrolü
```

### Doğrulama
```bash
mpirun --version
python3 -c "from mpi4py import MPI; print('mpi4py OK')"
```

---

## 1) Proje Yapısı

```
grup_no_odev1/
├── c_kodu/
│   ├── matris_carpim_mpi.c     # Paralel C kodu
│   ├── matris_carpim_seri.c    # Seri (T_seri) C kodu
│   └── Makefile
├── python_kodu/
│   ├── matris_carpim_mpi.py    # Paralel Python (mpi4py) kodu
│   └── matris_carpim_seri.py   # Seri Python kodu
├── scripts/
│   ├── matris_uret.py          # Test için a.txt, b.txt üretir
│   ├── olcum_yap.py            # Tüm senaryoları otomatik çalıştırır
│   └── grafik_ciz.py           # Speedup/Efficiency grafikleri
├── ornek_veriler/
│   ├── a.txt                   # Test matrisi
│   └── b.txt
└── rapor_sablonu.md            # Rapor için doldurma şablonu
```

---

## 2) Adım Adım Çalıştırma

### Adım 1: Test matrislerini oluştur
```bash
cd grup_no_odev1
python3 scripts/matris_uret.py 480 ornek_veriler/
```
**N seçimi**: 1, 2, 4, 8, 16'ya tam bölünmeli. Önerilen değerler:
- Hızlı test (gerçekçi ama küçük): **N=240** veya **N=480**
- Orta test: **N=800**
- Büyük test (C için iyi, Python'da uzun sürer): **N=1600**

Saf Python döngüsü çok yavaştır. **Python ölçümleri için N=240** önerilir,
**C ölçümleri için N=480 veya 800** daha anlamlı sonuç verir.

### Adım 2: C kodlarını derle
```bash
cd c_kodu
make
cd ..
```

### Adım 3: Manuel test (her senaryoyu tek tek çalıştırma)
```bash
# Seri (T_seri için referans)
./c_kodu/matris_carpim_seri ornek_veriler/a.txt ornek_veriler/b.txt

# Paralel - 1, 2, 4, 8, 16 işlemci
mpirun -np 1 ./c_kodu/matris_carpim_mpi ornek_veriler/a.txt ornek_veriler/b.txt
mpirun -np 2 ./c_kodu/matris_carpim_mpi ornek_veriler/a.txt ornek_veriler/b.txt
mpirun -np 4 ./c_kodu/matris_carpim_mpi ornek_veriler/a.txt ornek_veriler/b.txt
mpirun --oversubscribe -np 8 ./c_kodu/matris_carpim_mpi ornek_veriler/a.txt ornek_veriler/b.txt
mpirun --oversubscribe -np 16 ./c_kodu/matris_carpim_mpi ornek_veriler/a.txt ornek_veriler/b.txt

# Python tarafı
mpirun -np 4 python3 python_kodu/matris_carpim_mpi.py ornek_veriler/a.txt ornek_veriler/b.txt
```

`--oversubscribe`: bilgisayarın gerçek çekirdek sayısı 8'den azsa gerekli olur
(ders notu sayfa 5'teki açıklama).

### Adım 4: OTOMATİK ÖLÇÜM (Önerilen yol)
```bash
cd scripts
python3 olcum_yap.py --N 480 --tekrar 3
```
Bu script:
- Tüm P değerleri (1, 2, 4, 8, 16) için C ve Python kodunu çalıştırır
- Her senaryoyu 3 kez koşturur, **en kısa süreyi alır** (ders notu 3.6.1: minimum raporla)
- T_paralel, Speedup, Efficiency hesaplar
- `sonuc.csv` üretir

Sadece C ölçümü için (Python yavaş olduğu için): `--sadece-c`
Sadece Python için: `--sadece-python`

### Adım 5: Grafikleri çiz
```bash
python3 grafik_ciz.py sonuc.csv
# speedup.png ve efficiency.png üretilir
```

---

## 3) Hocaya Teslim

Ödev metni: `grup_no_odev1.zip` formatında teslim.

Zip içeriği:
- `c_kodu/` (kodlar + Makefile)
- `python_kodu/` (kodlar)
- `scripts/` (yardımcı scriptler)
- `ornek_veriler/a.txt`, `ornek_veriler/b.txt`
- **`rapor.pdf`** (rapor_sablonu.md doldurularak PDF'e dönüştürülmeli)

---

## 4) Rapor İçin Bilgi Toplama (Her Üye)

### Donanım bilgisi (rapor için lazım)
```bash
# Linux'ta
lscpu | grep -E "Model name|CPU\(s\)|Core|Thread"
cat /proc/meminfo | head -3

# Çıktı örneği:
# Model name: AMD Ryzen 7 5800H with Radeon Graphics
# CPU(s): 16
# Core(s) per socket: 8
# Thread(s) per core: 2
```

### Ölçüm tablosu doldurma
Her üye `sonuc.csv` dosyasını alır. Bu dosya zaten T_P, S, E içerir.
Raporda bu tablo + speedup grafiği yer alır.

---

## 5) Sıkça Karşılaşılan Sorunlar

**"N comm_sz'ye tam bölünmüyor" hatası**: Matris boyutu N, kullanılan işlemci sayısına
tam bölünmeli. 1, 2, 4, 8, 16 hepsine bölünen N değerleri: 16, 32, 48, 80, 240, 480, 800, 1600...

**"There are not enough slots available" hatası**: Bilgisayarınızın gerçek çekirdeği az.
Komuta `--oversubscribe` ekleyin: `mpirun --oversubscribe -np 16 ...`

**Python çok yavaş**: Saf Python döngüleri çok yavaş, BU NORMAL ve ödevin amacının
bir parçası (C vs Python karşılaştırması). N'i küçültün (240 vb.).

**MPI bulunamadı**: Yukarıdaki kurulum adımlarını yapın.

---

## 6) Ders Notlarındaki Hangi Konular Kullanıldı?

Kodlar Sundpiper / "An Introduction to Parallel Programming" kitabının ders notlarına
(Bölüm 3) sıkıca bağlıdır:

- **3.1**: SPMD yaklaşımı (`my_rank`, `comm_sz`, if-else dallanma)
- **3.2**: Foster Metodolojisi (Bölme/İletişim/Birleştirme/Eşleme)
- **3.3**: Master-worker I/O (sadece rank 0 dosya okur)
- **3.4.5**: `MPI_Bcast` (B matrisini ve N'i yaymak için)
- **3.4.7**: `MPI_Scatter` (A satırlarını dağıtmak için)
- **3.4.8**: `MPI_Gather` (C parçalarını toplamak için)
- **3.5**: Türetilmiş veri tipi (`MPI_Type_create_struct`, örnek kullanım)
- **3.6.1**: `MPI_Barrier` + `MPI_Wtime` + `MPI_Reduce(MAX)` ile zamanlama
- **3.6.3**: Speedup S = T_seri / T_paralel, Efficiency E = S / P
- **3.6.4**: Ölçeklenebilirlik tartışması (raporda yer alacak)
