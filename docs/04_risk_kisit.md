# Aşama 4 – Risk ve Kısıtlar

## Amaç

Uygunluk analizinin **risk faktörlerini** (sürekli ceza) ve **kısıtlarını** (kesin dışlama) üretmek.
Mevcut yerleşimin bu risklere ne kadar maruz kaldığını analiz etmek.

Notebook: [`notebooks/04_risk_kisit.ipynb`](../notebooks/04_risk_kisit.ipynb) (~1 dk)

Çıktılar (`data/processed/`, referans grid):

| Dosya | İçerik | Tip |
|---|---|---|
| `arazi_ortusu.tif` | ESA WorldCover sınıf kodları (10 orman, 30 çayır, 40 tarım, 50 yapı, 80 su...) | uint8, nodata 0 |
| `kisit.tif` | 0 serbest, 1 su, 2 korunan alan, 3 kıyı şeridi | uint8, nodata 255 |
| `mesafe_fay.tif` | Diri faya mesafe | m |
| `mesafe_akarsu.tif` | Dereye mesafe | m |
| `hand.tif` | En yakın dereden yükseklik | m |
| `mesafe_kiyi.tif` | Denize mesafe | m |
| `kocaeli_vektor.gpkg` → `faylar`, `korunan_alanlar` | Vektör katmanlar | |

## Veri kaynakları

| Veri | Kaynak | Lisans | Not |
|---|---|---|---|
| Arazi örtüsü | ESA WorldCover 2021 v200, 10 m | CC BY 4.0 | COG, sadece Kocaeli penceresi okundu |
| Diri faylar | GEM Global Active Faults | CC BY-SA 4.0 | ~1/250.000 ölçek |
| Korunan alanlar | OpenStreetMap | ODbL | |

## Kavramlar

| Kavram | Notebook'ta |
|---|---|
| Risk ve kısıt | Sürekli ceza mı, kesin dışlama mı? |
| COG + `/vsicurl/` | HTTP range request ile 150 MB yerine birkaç MB |
| `mode` resampling | Kategorik veride ortalama anlamsız, çoğunluk sınıfı alınır |
| EDT `return_indices` | En yakın dere pikselinin konumu ve yüksekliği → HAND |
| Overlay / maruziyet | Yapılaşmış alan ile risk katmanlarının kesişimi |

## Bulgular

- **Arazi örtüsü:** Orman %61, çayır/mera %20, tarım %9, yapılaşmış %8, su %0,7.
- **Kesin kısıtlar** sadece 79 km² (%2,3): su 26, korunan alan 48, kıyı şeridi 5 km².
  Orman da eklenince %62'ye çıkıyor. Senaryo kararı Aşama 5'te.
- **Diri faylar:** Kuzey Anadolu Fayı'nın körfezin doğusundan Sapanca'ya uzanan kolu, kayma hızı ~21 mm/yıl.
  İl alanının %4,5'i faya 2 km mesafede.
- **Taşkın potansiyeli** (dereye ≤ 500 m ve HAND ≤ 5 m): 204 km² (%5,9). En geniş alan İzmit–Sapanca ovası.
- **Maruziyet:**

  | Risk | İl alanının %'si | Yapılaşmanın %'si | Oran |
  |---|---|---|---|
  | Faya ≤ 2 km | 4,5 | 15,3 | 3,4× |
  | Taşkın potansiyeli | 5,9 | 19,9 | 3,4× |
  | Eğim > %30 | 18,9 | 2,2 | 0,1× |

  Kentler fay boyundaki düz kıyı bandında ve dere ovalarında kurulmuş. Gelişmeye en uygun ile en güvenli alanlar çatışıyor.

## Yorum kararları (README'de de var)

1. **Marmara Denizi ÖÇKB kesin kısıt değil.** Yapılaşmayı yasaklamıyor, sadece planlama rejimini değiştiriyor.
2. **Orman kesin kısıt değil, senaryoya bağlı.** WorldCover ağaç örtüsü, yasal orman vasfıyla birebir aynı değil.
3. **Kıyı şeridi 50 m** (Kıyı Kanunu'ndaki yapı yasağı). 30 m pikselle kaba bir yaklaşım.
4. **Deprem tehlikesi için faya mesafe kullanıldı.** AFAD TDTH (yer ivmesi haritası) makineyle indirilemiyor.

## Kısıtlar

- **Basitleştirilmiş HAND:** En yakın dere kuş uçuşu aranıyor, akış yönü dikkate alınmıyor. Sırt arkasındaki dereler hatalı eşleşebilir.
  Doğrusu için `pysheds` veya `whitebox` ile akış yönü analizi gerekir.
- **Taşkın eşikleri** (500 m, 5 m) gerçek taşkın kayıtlarıyla doğrulanmadı.
- **GEM fay konumları** yüzlerce metre hatalı olabilir. 1 km'den küçük fay mesafeleri dikkatle yorumlanmalı.
- **WorldCover sınıflandırma hatası** sınıfa göre %10–30 civarında.

## QGIS görevi (senin yapman gereken kısım)

1. **COG'u QGIS'te doğrudan aç:** *Layer → Add Raster Layer → Protocol: HTTP(S)*, URL olarak
   `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N39E027_Map.tif`.
   Yakınlaşıp uzaklaştıkça QGIS'in sadece gerekli kısmı indirdiğini gör.
2. **Paletli semboloji:** `arazi_ortusu.tif` → *Paletted/Unique values*. Sınıflara WorldCover renklerini ver.
3. **Overlay'i QGIS'te yap:** *Raster Calculator* ile `("arazi_ortusu@1" = 50) AND ("mesafe_fay@1" <= 2000)`.
   Sonucun piksel sayısını *Raster layer unique values report* ile bul. Notebook'taki 40,3 km² ile karşılaştır.
4. **Vektör overlay:** `faylar` katmanına 2 km *Buffer* uygula, `ilceler` ile *Intersection* yap.
   Hangi ilçelerin ne kadarı fay bandında?

## Kendin dene (notebook'un sonunda)

1. Taşkın eşiklerini değiştir. Sonuç ne kadar hassas?
2. İlçe bazında "yapılaşmanın yüzde kaçı faya 2 km mesafede?"
3. `mode` ile `nearest` resampling'i karşılaştır.

## Öğrendiklerim

> Burayı kendin doldur.

-
