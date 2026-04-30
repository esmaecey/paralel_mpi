# BIL4016 Paralel Bilgisayarlar - Ödev 1 Raporu

## MPI ile Paralel Matris-Matris Çarpımı ve Çoklu Dil Analizi

---

**Ders:** BIL4016 Paralel Bilgisayarlar
**Ödev:** Ödev 1 — MPI ile Paralel Matris-Matris Çarpımı
**Grup No:** \_\_\_\_\_
**Grup Üyeleri:**
1. \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_  (Numara: \_\_\_\_\_\_\_)
2. \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_  (Numara: \_\_\_\_\_\_\_)
3. \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_  (Numara: \_\_\_\_\_\_\_)

**Teslim Tarihi:** \_\_/\_\_/\_\_\_\_

---

## 1. Giriş ve Amaç

Bu ödevde MPI (Message-Passing Interface) kullanılarak iki kare matrisin
çarpımı (C = A × B) hem C hem de Python (mpi4py) dillerinde paralel olarak
gerçekleştirilmiştir. Amaç, ders kitabında (Pacheco - *An Introduction to
Parallel Programming*, Bölüm 3) anlatılan dağıtık bellekli paralel
programlama yaklaşımını uygulamak ve farklı işlemci sayıları ile farklı
donanımlarda hızlanma (speedup) ve verimliliği (efficiency) ölçmektir.

## 2. Algoritmanın Tasarımı (Foster Metodolojisi)

Ders notlarındaki Foster Metodolojisi (Bölüm 3.2) takip edilerek paralel
algoritma şu şekilde tasarlanmıştır:

### 2.1 Bölme (Partitioning)
C = A × B çarpımında C matrisinin her satırı bağımsız olarak
hesaplanabilir, çünkü:

> C[i][j] = Σ_k A[i][k] × B[k][j]

Burada i indisleri arasında veri bağımlılığı yoktur. Bu nedenle bölünme
**A matrisinin satırları üzerinden** yapılmıştır.

### 2.2 İletişim (Communication)
- A matrisinin satırları master'dan worker'lara dağıtılır → `MPI_Scatter`
- B matrisi tüm süreçlere yayınlanır → `MPI_Bcast` (her sürecin B'nin
  tamamına ihtiyacı vardır, çünkü A'nın bir satırı B'nin tüm sütunlarıyla
  çarpılır — ders notu 3.4.9 matris-vektör çarpımı kalıbı)
- C parçaları master'da toplanır → `MPI_Gather`
- En yavaş sürecin süresi → `MPI_Reduce` ile MPI_MAX operatörü

### 2.3 Birleştirme (Agglomeration) ve Eşleme (Mapping)
N satır, comm_sz işlemciye ardışık bloklar halinde dağıtılır:
`local_m = N / comm_sz`. Her sürece N/comm_sz adet ardışık satır atanır
(blok dağıtım — ders notu Bölüm 3.4.6, Tablo 3.4'teki "Block Partition").

### 2.4 Algoritmanın Akışı (SPMD)
```
1.  MPI_Init()
2.  Master (rank 0):
       a.txt ve b.txt dosyalarını oku → A, B matrisleri
3.  MPI_Bcast(N)        // boyut bilgisi tüm süreçlere
4.  MPI_Bcast(B)        // B matrisi tüm süreçlere
5.  MPI_Scatter(A)      // A'nın satır blokları local_A'lara
6.  MPI_Barrier() + MPI_Wtime()  // ölçüm başlangıcı
7.  Yerel hesaplama: local_C = local_A × B
8.  MPI_Wtime() + MPI_Reduce(MAX)  // T_paralel = max(yerel_süre)
9.  MPI_Gather(C)       // sonuçları master'da topla
10. MPI_Finalize()
```

## 3. Uygulama Detayları

### 3.1 Kullanılan MPI Fonksiyonları
| Fonksiyon | Amaç | Ders Notu Bölümü |
|-----------|------|---|
| `MPI_Init` / `MPI_Finalize` | MPI ortamı yönetimi | 3.1 |
| `MPI_Comm_rank` / `MPI_Comm_size` | SPMD için ID/sayı | 3.1 |
| `MPI_Bcast` | N ve B matrisini yayma | 3.4.5 |
| `MPI_Scatter` | A satırlarını dağıtma | 3.4.7 |
| `MPI_Gather` | C parçalarını toplama | 3.4.8 |
| `MPI_Reduce` (MAX) | En yavaş süreci bulma | 3.6.1 |
| `MPI_Barrier` | Ölçüm senkronizasyonu | 3.6.1 |
| `MPI_Wtime` | Duvar saati zamanı | 3.6.1 |
| `MPI_Type_create_struct` | Türetilmiş veri tipi | 3.5 |

### 3.2 Hesaplama Çekirdeği
Yerel matris çarpımı `ikj` döngü sırasıyla yazılmıştır (cache-friendly):
```c
for (i = 0; i < local_m; i++)
    for (k = 0; k < N; k++) {
        a_ik = local_A[i*N + k];
        for (j = 0; j < N; j++)
            local_C[i*N + j] += a_ik * B[k*N + j];
    }
```
Bu sıra B'nin satırlarını ardışık okuduğu için L1/L2 cache'i etkili kullanır
ve standart `ijk` sırasına göre belirgin hız avantajı sağlar.

### 3.3 Performans Ölçümü Yöntemi
Ders notu 3.6.1'in tavsiyelerine uygun olarak:
1. Hesaplama öncesi `MPI_Barrier` ile tüm süreçler senkronlanır.
2. `MPI_Wtime()` (duvar saati zamanı, CPU zamanı değil) kullanılır.
3. Hesaplama sonrası her sürecin süresi `MPI_Reduce(MAX)` ile birleştirilir.
   T_paralel = en yavaş sürecin süresi.
4. Her senaryo **3 kez** çalıştırılır, **minimum** süre raporlanır
   (dış etkenler programı sadece yavaşlatabilir).

## 4. Test Düzeni

- **Matris boyutu (N):** \_\_\_\_\_\_  (1, 2, 4, 8, 16'ya tam bölünür şekilde)
- **İşlemci sayıları (P):** 1, 2, 4, 8, 16
- **Veri kaynağı:** `a.txt` ve `b.txt` dosyalarından okunur
  (rastgele üretildi, seed=42, [-1, 1] aralığında uniform dağılım)
- **Her senaryoda ölçüm sayısı:** 3 (en kısa süre raporlanır)

---

## 5. Ölçüm Sonuçları

### 5.1 Üye 1: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

**Donanım:**
- İşlemci modeli: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
- Çekirdek sayısı (fiziksel / mantıksal): \_\_ / \_\_
- RAM: \_\_ GB
- İşletim sistemi: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

**C Sonuçları:**

| P | T_paralel (sn) | Speedup S | Efficiency E |
|----|------|------|------|
| 1  |      | 1.00 | 1.00 |
| 2  |      |      |      |
| 4  |      |      |      |
| 8  |      |      |      |
| 16 |      |      |      |

**Python Sonuçları:**

| P | T_paralel (sn) | Speedup S | Efficiency E |
|----|------|------|------|
| 1  |      | 1.00 | 1.00 |
| 2  |      |      |      |
| 4  |      |      |      |
| 8  |      |      |      |
| 16 |      |      |      |

**Speedup Grafiği (P vs S):**
*(speedup.png buraya eklenecek)*

---

### 5.2 Üye 2: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

**Donanım:**
- İşlemci modeli: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
- Çekirdek sayısı (fiziksel / mantıksal): \_\_ / \_\_
- RAM: \_\_ GB
- İşletim sistemi: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

**C Sonuçları:**

| P | T_paralel (sn) | Speedup S | Efficiency E |
|----|------|------|------|
| 1  |      | 1.00 | 1.00 |
| 2  |      |      |      |
| 4  |      |      |      |
| 8  |      |      |      |
| 16 |      |      |      |

**Python Sonuçları:**

| P | T_paralel (sn) | Speedup S | Efficiency E |
|----|------|------|------|
| 1  |      | 1.00 | 1.00 |
| 2  |      |      |      |
| 4  |      |      |      |
| 8  |      |      |      |
| 16 |      |      |      |

**Speedup Grafiği (P vs S):**
*(speedup.png buraya eklenecek)*

---

### 5.3 Üye 3: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

**Donanım:**
- İşlemci modeli: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
- Çekirdek sayısı (fiziksel / mantıksal): \_\_ / \_\_
- RAM: \_\_ GB
- İşletim sistemi: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

**C Sonuçları:**

| P | T_paralel (sn) | Speedup S | Efficiency E |
|----|------|------|------|
| 1  |      | 1.00 | 1.00 |
| 2  |      |      |      |
| 4  |      |      |      |
| 8  |      |      |      |
| 16 |      |      |      |

**Python Sonuçları:**

| P | T_paralel (sn) | Speedup S | Efficiency E |
|----|------|------|------|
| 1  |      | 1.00 | 1.00 |
| 2  |      |      |      |
| 4  |      |      |      |
| 8  |      |      |      |
| 16 |      |      |      |

**Speedup Grafiği (P vs S):**
*(speedup.png buraya eklenecek)*

---

## 6. Analiz ve Tartışma

### 6.1 C ile Python Performans Karşılaştırması (Aynı Donanımda)

*(Üye 1'in donanımında C ve Python sonuçlarını karşılaştırın. Saf Python
döngüleri C'den \_\_x kat daha yavaştır. Bu farkın sebebi
nedir? — Python yorumlanan dildir, her döngü adımında tip kontrolü ve
nesne yönetimi yapar; C ise doğrudan makine kodu üretir ve cache'i etkili
kullanır.)*

**Bulgular:**
- C'nin Python'a göre hız oranı (P=4'te): \_\_\_\_x
- Bu oran P arttıkça nasıl değişiyor? Niye?

### 6.2 Donanım Farklarının Speedup'a Etkisi

*(Grup üyeleri farklı donanımlara sahip. Speedup farklarını şu açılardan
tartışın:)*

- **Çekirdek sayısının etkisi:** 4 fiziksel çekirdekli bir bilgisayar
  P=8'de hiper-threading (mantıksal çekirdek) devreye girer ve speedup
  ideale göre düşer. 8 fiziksel çekirdekli bilgisayarda P=8'e kadar
  speedup neredeyse lineerdir.
- **Bellek bant genişliğinin etkisi:** Matris çarpımı bellek-yoğun bir
  iştir. Bellek bant genişliği yüksek olan sistemler daha iyi ölçeklenir.
- **Cache hiyerarşisi:** L3 cache büyüklüğü farklı CPU'larda speedup'ı
  etkiler.

### 6.3 Süreç Sayısı Çekirdek Sayısını Aştığında

P=16 ve fiziksel çekirdek sayısı 8 olduğunda:
- Süreçler aynı çekirdeği paylaşır (oversubscription)
- Bağlam değiştirme (context switching) maliyeti artar
- Speedup artmaz, hatta düşebilir

Tablolarımızda bu durum gözleniyor mu? *(Verilerinizi buradan tartışın)*

### 6.4 İletişim Maliyeti (Overhead)

Ders notu 3.6.2'ye göre:
> T_paralel(n,p) = T_seri(n)/p + T_overhead

Bizim algoritmamızda T_overhead şunlardan oluşur:
- `MPI_Bcast(B)`: O(N²) veri yayını
- `MPI_Scatter(A)`: O(N²/p) veri dağıtımı (her sürece)
- `MPI_Gather(C)`: O(N²/p) veri toplaması (her süreçten)

**Küçük N'de** iletişim maliyeti hesaplama maliyetinin önüne geçebilir
(O(N²) iletişim vs O(N³)/p hesaplama). N büyüdükçe oran hesaplama lehine
döner ve speedup ideale yaklaşır.

### 6.5 Ölçeklenebilirlik Yorumu

Ders notu 3.6.4'e göre:
- **Güçlü ölçeklenebilir (strongly scalable):** N sabit tutulurken P
  artırılınca verimlilik (E) sabit kalır.
- **Zayıf ölçeklenebilir (weakly scalable):** P arttıkça N de aynı oranda
  artırılırsa verimlilik korunur.

Bizim matris çarpımı algoritmamız büyük N için güçlü ölçeklenebilir
davranır (ancak P çok büyüdüğünde iletişim baskın olur). Küçük N için
zayıf ölçeklenebilir kategoride değerlendirilebilir.

---

## 7. Sonuç

Bu ödevde MPI'ın temel kolektif iletişim fonksiyonları (`Bcast`,
`Scatter`, `Gather`, `Reduce`) kullanılarak matris-matris çarpımı paralel
olarak gerçekleştirildi. Ders kitabındaki Foster Metodolojisi'nin (Bölüm
3.2) tüm adımları uygulandı.

**Çıkarılan dersler:**
1. C, saf Python'dan ortalama \_\_\_x daha hızlı; bu fark dilin doğasından
   kaynaklanıyor.
2. Her iki dilde de speedup, P fiziksel çekirdek sayısını aşana kadar
   neredeyse lineer artıyor.
3. Donanım mimarisi (cache, bellek bant genişliği, çekirdek topolojisi)
   gerçek speedup'ı belirleyen ana etken.
4. P büyüdükçe iletişim overhead'i belirgin hale geliyor; bu nedenle
   sonsuz ölçeklenebilirlik mümkün değil.

---

## 8. Kaynaklar

1. Pacheco, P. (2011). *An Introduction to Parallel Programming.* Morgan Kaufmann. (Bölüm 3 — MPI ile Dağıtık Bellek Programlama)
2. BIL4016 Paralel Bilgisayarlar Ders Notları, 2025-2026.
3. OpenMPI Documentation: https://www.open-mpi.org/doc/
4. mpi4py Documentation: https://mpi4py.readthedocs.io/
