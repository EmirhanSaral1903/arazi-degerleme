# Aşama 6 – Nokta ve Alan Sorgusu

## Amaç

Uygunluk haritasından **karar desteğine** geçmek: Bir koordinat veya parsel için üç senaryonun puanını,
puanın nedenlerini (güçlü ve zayıf yönler, kısıt nedeni) ve en uygun kullanımı raporlamak.

Notebook: [`notebooks/06_sorgu.ipynb`](../notebooks/06_sorgu.ipynb) (~15 sn)
Modül: [`src/arazi/sorgu.py`](../src/arazi/sorgu.py)

## Kullanım

```bash
# Nokta (enlem boylam, WGS84)
uv run python -m arazi.sorgu 40.8448 29.4080

# Alan (WGS84 WKT, boylam enlem sırası)
uv run python -m arazi.sorgu --wkt "POLYGON ((29.44 40.84, 29.46 40.84, 29.46 40.855, 29.44 40.855, 29.44 40.84))"
```

Python'dan:

```python
from arazi.sorgu import nokta_sorgula, alan_sorgula, rapor, kriter_tablosu
s = nokta_sorgula(40.8448, 29.4080)
print(rapor(s))
kriter_tablosu(s, "konut")      # katkı/kayıp dökümü
```

## Nasıl çalışıyor?

| Adım | Nokta | Alan |
|---|---|---|
| Koordinat dönüşümü | WGS84 → TM30 (pyproj) | Aynı |
| Okuma | `rasterio.sample`: 13 katmandan tek piksel | `rasterio.mask`: poligonun penceresi |
| Model | `mcda.uygunluk()`, Aşama 5'in aynısı | Aynı, sonra ortalama ve sınıf dağılımı |
| Açıklama | Katkı = ağırlık × puan, kayıp = ağırlık × (1 − puan) | Kriterler alanın kısıtsız kısmı üzerinden özetlenir |

## Bulgular

- **Tutarlılık testi:** 7 nokta × 3 senaryo = 21 karşılaştırmada sorgu ile harita arasındaki fark **0**.
- **Hız:** Nokta sorgusu ~0,05 sn.
- **Örnek karşılaştırma:** Gebze–Çayırova platosundaki açık arazi konut için 92, Gölcük kıyısı 77.
  Gölcük fay kriterinden ~22 puan kaybediyor, ama diğer kriterlerde platodan biraz önde.
  İki yerin risk profilleri tek sayının gösterdiğinden çok daha farklı.

## Yolda düzeltilen hatalar

1. **Kategorik ortalama:** Alan sorgusunun ilk sürümü arazi örtüsünü sınıf kodlarının ortalamasıyla veriyordu
   (orman 10 + yapı 50 → "çayır" 30). Şimdi en sık sınıflar yüzdeleriyle veriliyor. Bakı için de aynı şekilde.
2. **Kısıtlı piksellerin kriter özetine girmesi:** Alan sorgusunda orman pikselleri tarım senaryosunda "arazi örtüsü kötü" gibi görünüyordu.
   Kriterler artık alanın kısıtsız kısmı üzerinden özetleniyor.
3. **HAND'ın uzakta anlamsızlığı:** Dereye 2 km uzakta "dereden 0 m yüksekte" yazıyordu.
   Dereye 1 km'den uzak yerlerde sadece mesafe yazılıyor.

## Kısıtlar

- Nokta sorgusu tek bir 30 m pikseli okur. Parsel ölçeğindeki kararlar için alan sorgusu kullanılmalı.
- Alan puanı kısıtlı pikselleri 0 olarak ortalamaya katar. Kısıtlı oran raporda ayrıca veriliyor.
- Rapor bir **uygunluk** değerlendirmesidir. İmar durumu, mülkiyet ve zemin etüdü yerine geçmez.

## QGIS görevi (senin yapman gereken kısım)

1. QGIS'te bir parsel çiz (yeni geçici katman, Polygon, EPSG:4326).
2. Poligonu seç, sağ tık → *Copy Features* (WKT olarak kopyalanır).
3. `uv run python -m arazi.sorgu --wkt "<yapıştır>"` ile sorgula.
4. Aynı parsel için *Zonal statistics* ile `uygunluk_konut.tif` ortalamasını al ve raporla karşılaştır.

## Kendin dene

1. Kendi mahalleni sorgula. Sonuç sezgine uyuyor mu?
2. Rapora "en yakın hastane" bilgi satırı ekle.
3. **Aşama 7 (isteğe bağlı):** Streamlit + folium ile tıklanabilir web arayüzü.

## Öğrendiklerim

> Burayı kendin doldur.

-
