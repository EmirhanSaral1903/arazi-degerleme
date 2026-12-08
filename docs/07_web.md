# Aşama 7 – Web Arayüzü (Streamlit + folium)

## Amaç

Aşama 5–6'daki modeli kod bilmeyen birinin de kullanabileceği bir arayüze taşımak:
Haritaya tıkla ya da bir parsel çiz, üç senaryonun puanını ve nedenlerini gör.

Canlı: <https://arazi-degerleme.streamlit.app/>
Uygulama: [`web/app.py`](../web/app.py)
Veri paketi: [`scripts/web_veri.py`](../scripts/web_veri.py) → `web/veri/`, `web/katmanlar/`

## Yerelde çalıştırma

```bash
uv sync --extra web
uv run --extra web streamlit run web/app.py
```

Tarayıcıda `http://localhost:8501` açılır. Notebook çalıştırmaya gerek yoktur, çünkü veri paketi repoda.

## Mimari

```
data/processed (13 katman, ~77 MB, git'e girmez)
        │  scripts/web_veri.py
        ├──► web/veri/        yuvarlanmış + zstd sıkıştırılmış 13 katman (~22 MB, repoda)
        └──► web/katmanlar/   EPSG:3857 renkli PNG'ler + sınırlar (~4 MB, repoda)

web/app.py
  harita   : folium (OSM altlık + ImageOverlay + ilçe sınırları + çizim aracı)
  sorgu    : arazi.sorgu.nokta_sorgula / alan_sorgula  ← web/veri (ARAZI_VERI_DIR)
  rapor    : puanlar, öneri, güçlü ve zayıf yönler, katkı/kayıp grafiği
```

- **Aynı model, ayrı veri klasörü:** `config.py` veri klasörünü `ARAZI_VERI_DIR` ortam değişkeninden okuyor.
  Uygulama bunu `web/veri` yapıyor, böylece `mcda.py` ve `sorgu.py` hiç değişmeden çalışıyor.
- **Harita katmanı neden PNG?** Tarayıcı GeoTIFF gösteremez. Puanlar Web Mercator'a (EPSG:3857) dönüştürülüp
  renklendirildi ve PNG olarak `ImageOverlay` ile sınırlarına oturtuldu. Tile sunucusu gerektirmiyor.
- **Önbellek:** `st.cache_data` PNG'leri, ilçe sınırlarını ve sorgu sonuçlarını bellekte tutuyor.
  Aynı noktaya ikinci tıklama anında gelir.

## Yuvarlamanın etkisi

Paketi küçültmek için sürekli katmanlar yuvarlandı (eğim 0,5 %, bakı 1°, HAND 0,5 m, süre 0,1 dk, mesafeler 10 m).
Kategorik katmanlar (arazi örtüsü, kısıt) aynen kaldı.

| | Değer |
|---|---|
| Boyut | 77 MB → 21,8 MB |
| Puan farkı (en büyük) | 0,95 puan |
| Sınıfı değişen piksel | %0,2–0,3 (hepsi sınıf sınırına çok yakın pikseller) |

## Yolda düzeltilen hatalar

1. **Sahte kırmızı benekler:** Katmanı web projeksiyonuna `average` ile örneklemek, kısıtlı (0) ve yüksek puanlı
   pikselleri karıştırıp gerçekte olmayan düşük puanlar üretiyordu. Puan bir *sınıf sınırı* içerdiği için `nearest` kullanıldı.
   Sonrasında da benekler görünmeye devam etti, çünkü çalışan sunucu eski PNG'yi `st.cache_data` önbelleğinden veriyordu.
   Ders: Önbellekli bir uygulamada veriyi değiştirdikten sonra sunucuyu yeniden başlat.
2. **Çizim kayboluyordu:** Poligon çizerken her köşe tıklaması "nokta tıklaması" olarak sunucuya gidiyor, sayfa yeniden
   çalışıyor ve yarım çizim siliniyordu. Çözüm: **Nokta / Parsel** modu. Her mod `st_folium`'dan yalnızca kendi olayını istiyor.
3. **Altlık:** CARTO altlığı anahtar istediği için filigran gösteriyordu. Varsayılan OSM yapıldı. Sade gri ve uydu görüntüsü katman menüsünde.

## Yayına alma (Streamlit Community Cloud, ücretsiz)

1. <https://share.streamlit.io> adresine git, **GitHub hesabınla** giriş yap.
2. **Create app → Deploy a public app from GitHub**.
3. Ayarlar:
   - Repository: `EmirhanSaral1903/arazi-degerleme`
   - Branch: `main`
   - Main file path: `web/app.py`
   - App URL: istediğin bir ad (ör. `kocaeli-arazi`)
   - *Advanced settings* → Python **3.12**
4. **Deploy**. İlk kurulum birkaç dakika sürer. Bağımlılıklar `web/requirements.txt`'den kurulur
   (Streamlit önce ana dosyanın klasörüne bakar).
5. Çıkan adresi README'deki "Canlı uygulama" satırına ekle. Bu projeninki: <https://arazi-degerleme.streamlit.app/>

Not: Ücretsiz uygulamalar bir süre kullanılmazsa uyku moduna geçer. İlk açılış ~30 sn sürebilir.

## Kısıtlar

- Harita katmanı ~80 m pikselle gösteriliyor (görüntü için). Sorgu ise her zaman 30 m'lik gerçek veriyi okur.
- Bulut sürümü tek bir küçük sunucuda çalışır. Çok büyük parseller (ör. bir ilçenin tamamı) yavaş olabilir.
- Veri paketi notebook'lar yeniden çalıştırıldığında otomatik güncellenmez: `uv run python scripts/web_veri.py`.

## QGIS görevi (senin yapman gereken kısım)

1. `web/katmanlar/uygunluk_konut.png`'yi QGIS'e sürükle. Neden yanlış yere oturuyor ya da hiç oturmuyor?
   (İpucu: PNG'nin koordinat bilgisi yok. Sınırlar `katmanlar.json`'da.)
2. *Raster → Georeferencer* ile PNG'yi `katmanlar.json`'daki köşe koordinatlarıyla (EPSG:4326) yerine oturt.
   `uygunluk_konut.tif` ile üst üste koyup karşılaştır.
3. Aynı noktayı hem web arayüzünde hem QGIS'te *Identify* ile sorgula. Puanlar ne kadar tutuyor?

## Kendin dene

1. Sidebar'a "fay ağırlığı" kaydırıcısı ekle ve puanı anlık yeniden hesapla (`uygunluk(senaryo, L, agirliklar=...)`).
2. Alan raporunu CSV veya PDF olarak indirme düğmesi ekle (`st.download_button`).
3. Parsel modunda çizilen alanın sınıf dağılımını pasta grafikle göster.

## Öğrendiklerim

> Burayı kendin doldur.

-
