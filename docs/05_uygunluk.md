# Aşama 5 – Uygunluk Analizi (MCDA + AHP)

## Amaç

Aşama 2–4'teki katmanları birleştirip **konut**, **tarım** ve **güneş enerjisi (GES)** senaryoları için 0–100 uygunluk haritaları üretmek.

Notebook: [`notebooks/05_uygunluk.ipynb`](../notebooks/05_uygunluk.ipynb) (~1 dk)
Model: [`src/arazi/mcda.py`](../src/arazi/mcda.py). Aşama 6'daki sorgu da aynı modeli kullanıyor.
Çıktılar: `data/processed/uygunluk_konut.tif`, `uygunluk_tarim.tif`, `uygunluk_ges.tif`

## Yöntem

```
ham katmanlar → normalizasyon (0–1) → AHP ağırlıkları → ağırlıklı toplam (WLC) → kısıtlar → puan (0–100)
```

| Adım | Ne yapıldı |
|---|---|
| Normalizasyon | Doğrusal üyelik fonksiyonları (`azalan`, `artan`), arazi örtüsü için sınıf tabloları |
| AHP | Her kritere 1–9 önem puanı verildi, ikili karşılaştırma matrisi puan farklarından türetildi, ağırlıklar ana özvektörden hesaplandı |
| Tutarlılık | CR: konut 0,021, tarım 0,029, GES 0,026 (hepsi < 0,10) |
| Kısıtlar | Su, korunan alan, kıyı şeridi. Konutta orman, tarım ve GES'te orman ve yapı |
| Sınıflar | 0–20 uygun değil, 20–40 düşük, 40–60 orta, 60–80 uygun, 80–100 çok uygun |

## Ağırlıklar (%)

| Kriter | Konut | Tarım | GES |
|---|---|---|---|
| Eğim | 32,9 | 29,9 | 38,3 |
| Faya uzaklık | 22,7 | 3,2 | 3,4 |
| Taşkın güvenliği | 15,2 | 6,7 | 6,7 |
| Yola erişim | 9,9 | 10,8 | — |
| Hastaneye süre (ağ) | 6,2 | — | — |
| Okul ve markete yakınlık | 6,2 | — | — |
| Merkeze/pazara yakınlık | 4,0 | 6,7 | — |
| Arazi örtüsü | 2,8 | 42,6 | 10,3 |
| Güneye bakış | — | — | 25,1 |
| Artere (şebekeye) yakınlık | — | — | 16,1 |

## Bulgular

- **Sınıf alanları (km²):**

  | | Kısıtlı | Düşük | Orta | Uygun | Çok uygun |
  |---|---|---|---|---|---|
  | Konut | 2.126 | 6 | 277 | 743 | 279 |
  | Tarım | 2.388 | 7 | 145 | 388 | 504 |
  | GES | 2.388 | 46 | 226 | 449 | 323 |

- **Konut** için en geniş "çok uygun" alanlar Kandıra (117 km²) ve Gebze (58 km²). **Gölcük, Kartepe, Başiskele'de ~0**:
  İlçelerin tamamı faya yakın, dik yamaçları da ormanla kaplı.
- **Çatışma:** 182 km² hem konut hem tarım için çok uygun. Büyük kısmı Kandıra'da.
- **Duyarlılık:** 200 Monte Carlo denemesinde puanın standart sapması medyan 3,3 puan.
  "Çok uygun" alanların %64'ü denemelerin ≥ %90'ında sınıfını korudu. Gebze–Çayırova platosu en kararlı bölge.
- **Doğrulama (AUC, bugünkü yapılaşmış alan):**

  | Kriterler | AUC |
  |---|---|
  | Eğim + erişim | 0,89 |
  | Tümü (arazi örtüsü hariç) | 0,74 |
  | Sadece risk (fay, taşkın) | 0,22 |

  Bugünkü yerleşim düz ve ulaşılabilir yerlerde, ama faya ve dereye **yakın**. Model mevcut riskli deseni kopyalamıyor, kısmen düzeltiyor.

## Model geliştirme günlüğü

1. **Puan sıkışması:** İlk sürümde faya mesafe 5 km'de tam puana ulaşıyordu. İlin %89'u tam puan aldığı için bu kriter (%23 ağırlık)
   sabit bir bonus gibi çalıştı ve orman dışındaki neredeyse her yer "uygun" çıktı. Eşik 15 km'ye çıkarıldı.
   Konutun diğer eşikleri de daha ayırt edici hale getirildi. Konut medyan puanı 79'dan 70'e indi.
2. **Döngüsellik:** Doğrulamada arazi örtüsü kriteri ve kısıtlar dışarıda tutuldu.
   Yoksa model "yapılaşmış alan = yapılaşmış alan" diyerek kendi cevabını kopyalardı.

## Kısıtlar ve değer yargıları

- **Önem puanları ve eşikler öznel.** Gerçek bir çalışmada uzman paneliyle belirlenir.
- **Fay ağırlığı (%23) sonucu belirleyen en güçlü değer yargısı.** Düşürülürse körfez kıyısı ilçeleri haritaya geri döner.
- **WLC telafi edicidir:** Bir kriterdeki kötü puan diğerlerindeki iyi puanla telafi edilebilir.
  Bunun alternatifi OWA (Ordered Weighted Averaging) veya kriter bazlı eşikler.
- Puan **göreli** bir uygunluk ölçüsüdür, piyasa değeri değildir.

## QGIS görevi (senin yapman gereken kısım)

1. Üç `uygunluk_*.tif`'i aç. Ortak bir renk rampası kullan (*Singleband pseudocolor*, 20–100, RdYlGn).
2. *Raster Calculator* ile WLC'yi **elle** kur: Örneğin sadece eğim ve fay ile
   `0.6 * max(0, min(1, (25 - "egim@1") / 20)) + 0.4 * max(0, min(1, ("mesafe_fay@1" - 1000) / 14000))`.
   Sonucu `uygunluk_konut.tif` ile karşılaştır.
3. **Çatışma haritası:** `("uygunluk_konut@1" >= 80) AND ("uygunluk_tarim@1" >= 80)`.
4. *Print Layout* ile üç senaryoyu yan yana gösteren bir A3 pafta hazırla. Portfolyonun vitrin görseli olabilir.

## Kendin dene

1. Konutta fay önemini 8'den 4'e indir. Harita ve AUC nasıl değişiyor?
2. Elle bir ikili karşılaştırma matrisi yaz, bilerek tutarsız yap. CR kaç çıkıyor?
3. Yeni bir **sanayi** senaryosu ekle.

## Öğrendiklerim

> Burayı kendin doldur.

-
