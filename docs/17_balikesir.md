# Aşama 17 – Balıkesir

Üçüncü Marmara ili, ama İzmir gibi TM27 diliminde (EPSG:5253). İki denize kıyısı var: kuzeyde Marmara (Bandırma,
Erdek, Marmara Adası), batıda Ege (Edremit Körfezi, Ayvalık). Model ayarı yok, varsayılan model.

```bash
uv run python scripts/il_hazirla.py balikesir --dogrulama
```

~20 dakika: sınır 2 dk, vektör 6 dk, DEM 1 dk (paftaların çoğu İzmir'den inmişti), mesafe 4 dk, risk 1 dk, web paketi
ve doğrulama ~7 dk. Kod değişikliği gerekmedi.

## Veri

| | Kocaeli | Sakarya | İzmir | **Balıkesir** |
|---|---|---|---|---|
| Kara alanı | 3.431 km² | 4.804 km² | 11.969 km² | **14.571 km²** |
| İlçe (OSM) | 12 | 16 | 30 | 21 |
| Izgara (30 m, genişlik × yükseklik) | 2913 × 2549 | 2942 × 3283 | 6614 × 5821 | 6970 × 5903 |
| Web ızgarası | 80 m | 80 m | 121 m | 127 m |
| Medyan eğim | %16 | %17 | %18 | %18 |
| Yapılaşmış alanda eğim p50 / p90 | %7 / %19 | %3 / %14 | %5 / %18 | %5 / %18 |
| Hastane / medyan sürüş | 45 / 20 dk | 34 / 16 dk | 98 / 20 dk | 41 / 22 dk |
| En yakın diri fay (medyan) | 16 km | 10 km | 6 km | 9 km |
| Faya ≤ 2 km alan | 155 km² | 621 km² | 1.910 km² | **1.865 km²** |
| Kısıtlı alan (su, korunan, kıyı) | 79 km² | 95 km² | 279 km² | 602 km² |
| WorldCover: ağaç / tarım / çayır | %61 / %9 / %20 | %69 / %15 / %10 | %48 / %16 / %23 | %54 / **%20** / %22 |
| Web paketi | 28 MB | 35 MB | 96 MB | 98 MB |

- **Tarım ili:** WorldCover'da tarım arazisi ilin %20'si, altı ilin en yükseği (Balıkesir, Gönen, Manyas ovaları).
  OSM'deki tarlaların %88'i WorldCover'da da tarım: Tarla sınıflandırması bu ilde iyi çalışıyor.
- **Zeytin yine ağaç:** OSM'deki meyve bahçelerinin (Edremit Körfezi zeytinlikleri) %68'i WorldCover'da ağaç örtüsü.
  İzmir'deki gibi ([docs/14](14_izmir.md)), ayar yapılmadı.
- **Kısıtlı alan çok:** Manyas (Kuş) Gölü su, Kaz Dağları Milli Parkı ve Kuşcenneti korunan alan.
- **Adalar:** Marmara Adası ve Ayvalık adaları kara alanında. Web paketinin ızgarası büyük il kuralıyla 127 m'ye
  kabalaştı ([docs/15](15_antalya.md)).

## Referans noktalar

| Yer | Konut | Tarım | Not |
|---|---|---|---|
| Ayvalık (39,32 K, 26,70 D) | **91** | Kısıtlı (yapı) | faya uzak, eğim %10 |
| Gönen (40,105 K, 27,65 D) | 79 | Kısıtlı (yapı) | düz, ama faya 2,4 km: **−20 puan** |
| Balıkesir kent merkezi (39,648 K, 27,886 D) | 69 | Kısıtlı (yapı) | faya 3,0 km: −19 puan |
| Balıkesir ovası (39,62 K, 27,90 D) | 73 | Kısıtlı (yapı) | faya 2,9 km |
| Sındırgı (39,24 K, 28,18 D) | 63 | Kısıtlı (yapı) | düz, faya 3,5 km |

İl merkezi ve ilçe merkezlerinin çoğu konutta yalnızca "uygun". Puan kaybının neredeyse tamamı faydan geliyor. Kıyı
kasabaları (Ayvalık, Erdek) faydan uzak olduğu için daha yüksek.

## Doğrulama

| | Kocaeli | Sakarya | İzmir | Antalya | **Balıkesir** |
|---|---|---|---|---|---|
| Konut AUC | 0,80 | 0,83 | 0,82 | 0,94 | **0,84** |
| Yeni yapılaşma | 1.608 ha | 918 ha | 2.390 ha | 2.019 ha | 769 ha |
| Doğal kriterlerle AUC | 0,60 | 0,73 | 0,71 | 0,86 | 0,71 |
| **Fay tek başına** | 0,23 | 0,50 | 0,40 | 0,57 | **0,39** (ters) |
| Faya ≤ 5 km: alandaki / yeni yapılaşmadaki pay | %9 / %35 | %30 / %24 | %39 / %56 | %29 / %16 | %32 / **%53** |
| Tarım AUC | 0,64 | 0,69 | 0,86 | 0,91 | 0,80 |
| GES AUC (olay) | 0,89 (66 px) | – | 0,63 (4.851 px) | 0,80 (1.776 px) | 0,60 (811 px) |

### Fay: üçüncü "ters" il

Yeni yapılaşmanın %53'ü faya 5 km'den yakın, bu bant ilin %32'si. Kocaeli ve İzmir'le aynı tablo: Balıkesir ovası,
Gönen ve Manyas çevresi fay sistemleriyle sınırlanan havzalar. İl merkezi faya 3 km. Model faya en
yakın yerleri cezalandırıyor, geçmiş yapılaşma tam oralarda büyümüş. Veriden öğrenilen ağırlık fay için yine %0.

Altı ilin özeti: Fay kriteri yalnızca Antalya'da (faylar dağda, yapılaşma kıyıda) geçmiş yapılaşmayla aynı yönde.
Fayın ovayla çakıştığı üç ilde (Kocaeli, İzmir, Balıkesir) tersi, Sakarya ve Trabzon'da etkisiz.

### Öğrenilen ağırlıklar

Konut (CV AUC 0,84 → 0,92): okul/market %32, eğim %26, yol %20, hastane %15, taşkın %4, fay ve merkez %0. Diğer
illerle aynı desen: Veri hizmetlere erişime ve eğime ağırlık veriyor, doğal tehlikeleri yok sayıyor.

### GES

OSM'de 38 santral (~82 ha), AUC 0,60. İzmir (0,63) gibi zayıf. Örnek küçük, ama altı ilde de görülen şu: Gerçek
santrallerin yeri modelin GES kriterleriyle (eğim, bakı, şebeke) iyi açıklanmıyor. Balıkesir'in rüzgâr santralleri
çok, ama model rüzgâr senaryosu içermiyor.

## Testler

`tests/test_iller.py`'ye 2 test (web paketinin tamlık testi Balıkesir için de çalışıyor, toplam 90): TM27, Gönen ve
Ayvalık referansları (fay kaybı), doğrulamanın yapısı (fayın ters çalışması).

## Sıradaki

- **Rüzgâr senaryosu:** Balıkesir ve İzmir Türkiye'nin rüzgâr enerjisinin merkezinde. Rüzgâr hızı verisi (ör. Global
  Wind Atlas) ve OSM'deki rüzgâr türbinleriyle sınanabilir.
- **Yeni iller:** İç Anadolu, Doğu ve Güneydoğu Anadolu.
