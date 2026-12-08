# Aşama 2 – Raster Veri: Yükseklik, Eğim ve Bakı

## Amaç

Copernicus GLO-30 DEM'den Kocaeli'nin yükseklik, eğim ve bakı rasterlarını üretmek,
raster verinin temel kavramlarını öğrenmek ve projenin **referans grid**'ini kurmak.

Notebook: [`notebooks/02_dem_egim.ipynb`](../notebooks/02_dem_egim.ipynb)
Çıktılar (`data/processed/`, hepsi EPSG:5254, 30 m, 2913 × 2549 piksel):

| Dosya | İçerik | Birim |
|---|---|---|
| `dem.tif` | Yükseklik (**referans grid**) | m |
| `egim.tif` | Eğim | % |
| `baki.tif` | Bakı (düz alanlarda NaN) | derece, kuzeyden saat yönünde |

## Kavramlar

| Kavram | Notebook'ta |
|---|---|
| Raster metadata | CRS, çözünürlük, transform, nodata |
| Mozaik | 4 adet 1°×1° pafta tek rastera birleştirildi |
| Yeniden projeksiyon + resampling | Sürekli veri → `bilinear`, kategorik → `nearest` |
| Referans grid | TM30, 30 m, köşe 30'un katına hizalı. Sonraki bütün rasterlar buna uyacak |
| Maskeleme | `geometry_mask`. Eğim, kenar etkisi olmasın diye maskelemeden önce hesaplandı |
| Komşuluk (focal) analizi | Horn yöntemiyle eğim ve bakı (`src/arazi/dem.py`) |
| Tepe gölgesi | Görselleştirme için 3B etki |
| Zonal istatistik | İlçeleri rasterize et, sonra `groupby` ile özetle |

## Bulgular

- **Derece pikseli kare değil:** 41°K'de 1 yay saniyesi K-G yönünde 30,8 m, D-B yönünde 23,5 m.
  Eğim hesabından önce metrik CRS'e dönüştürmek şart.
- **Kara alanı rasterda da 3.431,4 km².** Kıyı çizgisi, ilçe toplamı ve raster maske: üç bağımsız yöntem tutarlı.
- **Yükseklik:** −12 ile 1.596 m arası, medyan 215 m. En yüksek nokta Kartepe'de.
- **Eğim sınıfları:**

  | Eğim | Alan (km²) | % |
  |---|---|---|
  | %0–5 | 447 | 13,0 |
  | %5–10 | 537 | 15,7 |
  | %10–20 | 1.145 | 33,4 |
  | %20–30 | 655 | 19,1 |
  | > %30 | 648 | 18,9 |

  Arazinin sadece **%29'u** %10'dan az eğimli. Düz arazi kıt.
- **İlçeler:** En düz olanlar Darıca (%66) ve Çayırova (%58), en dik olanlar Gölcük ve Karamürsel (%12).
  Kartepe hem en yüksek noktaya hem %43 düz alana sahip (İzmit–Sapanca ovası). Ortalama eğim bu ikiliği gizliyor.
- **Bakı:** Oldukça dengeli dağılmış. Güneye bakan (GD–G–GB) alan payı %36.

## Kısıtlar

- **DSM:** Copernicus binaların ve ağaçların tepesini ölçer. Kentlerde ve ormanlarda eğim gerçek zeminden yüksek çıkabilir.
- **Negatif yükseklikler** (−12 m'ye kadar): Kıyı pikselleri ve geoid/elipsoid farkı. Analizde etkisi ihmal edilebilir.
- **Su yüzeyleri düz görünür:** Sapanca Gölü'nün Kocaeli sınırındaki kısmı DEM'de "düz arazi" çıkıyor.
  Aşama 4'te su yüzeyleri maskelenecek.

## QGIS görevi (senin yapman gereken kısım)

1. `dem.tif`'i aç. Semboloji → *Singleband pseudocolor*, renk rampası seç.
2. *Raster → Analysis → Hillshade* ile tepe gölgesi üret. Yükseklik katmanını üstüne koyup **Blending mode = Multiply** yap.
3. *Raster → Analysis → Slope* çalıştır (derece verir). *Raster Calculator* ile
   `tan("slope@1" * pi() / 180) * 100 - "egim@1"` farkını hesapla. Sıfıra yakın mı? Kenarlarda neden fark var?
4. **Zonal statistics:** *Processing Toolbox → Zonal statistics*, ilçeler + `egim.tif` (ortalama).
   Notebook'taki `ort_egim` ile karşılaştır.
5. Bir eğim haritası düzeni (*Print Layout*): başlık, lejant, ölçek çubuğu, kuzey oku. PNG olarak dışa aktar.

## Kendin dene (notebook'un sonunda)

1. QGIS'in eğimi ile bizimkini karşılaştır (yukarıdaki görev 3).
2. Horn yerine `np.gradient` kullan. Fark ne kadar?
3. Güneye bakan **ve** eğimi %5–20 olan alan kaç km²? (GES senaryosu taslağı)

## Öğrendiklerim

> Burayı kendin doldur.

-
