# Aşama 0 – Hazırlık ve Koordinat Sistemleri

## Amaç

Analiz yapmadan önce CBS'deki en temel ve en çok hata çıkaran konuyu oturtmak:
**Koordinat Referans Sistemi (CRS).**

## Kavram: neden önemli?

- **EPSG:4326 (WGS84)** derece cinsindendir (enlem/boylam). GPS ve web haritaları bunu kullanır.
  Ama 1 derece boylamın metre karşılığı enleme göre değişir. Bu yüzden 4326'da
  `buffer(500)` dersen 500 **derece** tampon alırsın, yani dünyanın yarısını.
- **Projeksiyonlu (metrik) CRS'ler** dünyayı düzleme yansıtır ve birimi metredir.
  Mesafe, alan ve tampon hesapları bunlarla yapılır.
- Her projeksiyon bir şeyi bozar (alan, açı veya mesafe). Bozulma, projeksiyonun
  **merkez meridyenine** yakın yerlerde en azdır.

## Görevler (sen yapacaksın)

### Görev 1: Kocaeli için doğru CRS'i bul

Kocaeli kabaca **29.3°D – 30.4°D** boylamları arasında.

1. UTM dilimlerinin sınırlarını araştır. UTM 35N ve 36N'in merkez meridyenleri nedir,
   sınırları nerededir? Kocaeli hangi dilime düşüyor? Bunun neden bir sorun olduğunu düşün.
2. Türkiye'nin ulusal koordinat sistemi **TUREF**'e ve onun **3 derecelik TM** dilimlerine bak.
   Merkez meridyeni Kocaeli'ye en yakın olan hangisi? EPSG kodu nedir?
   (İpucu: [epsg.io](https://epsg.io) adresinde "TUREF TM" diye ara.)
3. Bulduğun kodu `src/arazi/config.py` içindeki `CRS_METRIC` değişkenine yaz.

### Görev 2: Kendin doğrula (Python)

`notebooks/00_crs.ipynb` adında bir notebook aç ve şunları yap:

1. `osmnx.geocode_to_gdf("Kocaeli, Türkiye")` ile il sınırını çek. CRS'i ne çıkıyor?
2. Sınırın alanını hesapla:
   - doğrudan 4326'da (`.area`), çıkan uyarıyı oku,
   - UTM 35N'e dönüştürüp,
   - UTM 36N'e dönüştürüp,
   - kendi seçtiğin CRS'e dönüştürüp.
3. Sonuçları km² olarak karşılaştır. Kocaeli'nin resmi yüzölçümü yaklaşık **3.400 km²**.
   Hangisi en yakın? Farklar neden bu kadar büyük ya da küçük?
4. Sınırı `data/raw/kocaeli_sinir.gpkg` olarak kaydet.
   (GeoPackage, shapefile'ın modern ve tek dosyalık karşılığıdır.)

### Görev 3: QGIS'te gör

1. `kocaeli_sinir.gpkg` dosyasını QGIS'e sürükle.
2. Sağ alttaki proje CRS'ini önce 4326, sonra senin seçtiğin CRS yap. Şekil nasıl değişiyor?
3. *Ölçüm aracı* (cetvel) ile İzmit ile Gebze arası mesafeyi iki CRS'te ölç.
4. Arka plana OSM altlığı ekle (Tarayıcı paneli → XYZ Tiles → OpenStreetMap).

## Bitirme kriteri

- [x] `CRS_METRIC` dolduruldu → **EPSG:5254 (TUREF / TM30)**, gerekçe notebook'ta
- [x] Notebook çalışıyor, alan karşılaştırma tablosu var (`notebooks/00_crs.ipynb`)
- [ ] QGIS'te sınır görüntülendi (Görev 3, **senin yapman gereken kısım**)

## Sonuçlar

| CRS | Kara alanı (km²) | Jeodezik alana göre hata |
|---|---|---|
| Jeodezik (referans) | 3.431,4 | — |
| EPSG:4326 | 0,00 | anlamsız (birim derece²) |
| Web Mercator | 6.003,2 | +%75 |
| UTM 35N | 3.433,7 | +%0,066 |
| UTM 36N | 3.434,5 | +%0,091 |
| **TUREF / TM30** | **3.431,4** | **+%0,001** |

**Beklenmedik bulgu:** OSM'deki il sınırı karasularını da içeriyor (4.775 km², resmi değerden %40 fazla).
Sınır `natural=coastline` çizgileriyle kesildi: Karadeniz şeridi 1.072 km², İzmit Körfezi 271 km².
Bu iş için `src/arazi/osm.py` dosyasına `kara_alani()` fonksiyonu eklendi.
`data/raw/kocaeli_sinir.gpkg` dosyasında iki katman var: `il_sinir_osm` (resmi sınır) ve `il_kara` (analizde kullanılacak).

**Teknik not:** Ana Overpass sunucusu 504 veriyordu. `osm_ayarla()` alternatif sunucuya geçiyor,
sorgu alanı sınırını büyütüyor ve önbelleği açıyor.

## Öğrendiklerim

> Burayı kendin doldur. Portfolyoda en çok değer gören kısım bu olacak.

-
