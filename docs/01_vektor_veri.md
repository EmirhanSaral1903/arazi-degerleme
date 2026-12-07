# Aşama 1 – Vektör Veri (OpenStreetMap)

## Amaç

Uygunluk analizinin vektör katmanlarını hazırlamak (ilçeler, ana yollar, hizmetler, akarsular, yerleşimler)
ve temel vektör işlemlerini öğrenmek.

Notebook: [`notebooks/01_osm_vektor.ipynb`](../notebooks/01_osm_vektor.ipynb)
Çıktı: `data/processed/kocaeli_vektor.gpkg` (6 katman, EPSG:5254)

## Kavramlar

| Kavram | Ne işe yarar | Notebook'ta |
|---|---|---|
| Geometri tipleri | Nokta / çizgi / poligon | Hizmetler karışık geldi, poligonlar noktaya çevrildi |
| Clip | Katmanı bir sınıra kesmek | "Geniş indir, hassas kes" |
| Explode | Çok parçalı geometriyi tekli parçalara ayırmak | Kıyıda kesilen yollar |
| representative_point | Poligonun **içinde** garantili nokta | Centroid içbükey şekillerde dışarı düşebilir |
| Spatial join | Konuma göre birleştirme | Hizmet → ilçe |
| Choropleth + sınıflandırma | Değerleri renge eşleme | Doğrusal ve quantile karşılaştırması |
| Buffer + dissolve | "X metre içinde" alanı | Arterlere ve hizmetlere yakınlık |

## Bulgular

- **12 ilçe, toplam 3.431,5 km².** Aşama 0'daki kara alanıyla örtüşüyor. İlçe sınırları denizi kapsamıyor.
- **osmnx tuzağı:** Etiket sözlüğü VEYA ile birleşiyor. İlçe sorgusu 2.128 nesne döndü (mahalleler, komşu iller), filtre gerekti.
- **Yollar:** ~4.300 km ana yol. Tertiary (köy/bağlantı) yolları toplamın yarısından fazla.
- **Hizmetler:** 478 eğitim, 486 sağlık (368'i eczane), 334 market. Nesnelerin %40'ı OSM'de poligon olarak çizilmiş.
- **Eşitsizlik:** Eğitim tesisi yoğunluğu Darıca'da 190, Kandıra'da 1,5 / 100 km². Yani 100 kattan fazla fark var.
- **Kapsama:** Kara alanının %24'ü bir ana artere 1 km, %17'si bir sağlık tesisine 2 km mesafede.
- **Performans:** Tüm yollarla vektör tampon dakikalar sürüyor, `union_all().buffer()` sırası ise ~200 kat daha yavaş.
  Bu, Aşama 3'te raster mesafeye geçmenin gerekçesi.

## Veri kalitesi ve kısıtlar

- OSM gönüllü verisi. Okul sayısı (~450) resmî sayıdan muhtemelen düşük. Sonuçlar "OSM'de kayıtlı hizmete yakınlık" olarak okunmalı.
- `name` alanı birçok nesnede boş. Analizde isim kullanılmıyor, sadece konum ve tür kullanılıyor.

## QGIS görevi (senin yapman gereken kısım)

1. `data/processed/kocaeli_vektor.gpkg` dosyasını QGIS'e sürükle. Altı katmanı birden seçip ekle.
2. **Kategorize sembolizasyon:** `yollar` katmanı → Özellikler → Semboloji → *Categorized*, sütun `sinif`.
   Otoyolu kalın kırmızı, tertiary yolu ince gri yap.
3. **Spatial join'i QGIS'te tekrarla:** *Vector → Analysis Tools → Count Points in Polygon*
   (ilçeler + hizmetler). Notebook'taki sayılarla aynı mı?
4. **Buffer'ı QGIS'te tekrarla:** *Vector → Geoprocessing → Buffer*. `hizmetler`'i `kategori = 'saglik'` ile filtrele,
   2000 m tampon oluştur ve **Dissolve** kutusunu işaretle. Sonra *Clip* ile kara alanına kes.
   Alanı öznitelik tablosunda `$area / 1e6` ile hesapla.
5. Projeyi `qgis/kocaeli.qgz` olarak kaydet.

## Kendin dene (notebook'un sonunda)

1. Sağlık tesislerini `.explore()` ile interaktif haritada aç. Hangi bölgeler boş kalıyor?
2. Market yoğunluğu en yüksek ilçe hangisi?
3. Kara alanının yüzde kaçı bir dereye 100 m mesafede?

## Öğrendiklerim

> Burayı kendin doldur.

-
