# Aşama 7 – Web Arayüzü (Streamlit + folium)

## Amaç

Aşama 5–6'daki modeli kod bilmeyen birinin de kullanabileceği bir arayüze taşımak:
Haritaya tıkla ya da bir parsel çiz, üç senaryonun puanını ve nedenlerini gör.

Canlı: <https://arazi-degerleme.streamlit.app/>
Uygulama: [`web/app.py`](../web/app.py)
Veri paketi: [`scripts/web_veri.py`](../scripts/web_veri.py) → `web/iller/<il>/veri/`, `web/iller/<il>/katmanlar/`
(Aşama 10'dan önce `web/veri/` ve `web/katmanlar/`; bkz. [docs/10](10_coklu_il.md))

## Yerelde çalıştırma

```bash
uv sync --extra web
uv run --extra web streamlit run web/app.py
```

Tarayıcıda `http://localhost:8501` açılır. Notebook çalıştırmaya gerek yoktur, çünkü veri paketi repoda.

## Mimari

```
data/<il>/processed (13 katman, Kocaeli ~77 MB, git'e girmez)
        │  scripts/web_veri.py <il>
        ├──► web/iller/<il>/veri/        yuvarlanmış + zstd sıkıştırılmış 13 katman (Kocaeli ~22 MB, repoda)
        └──► web/iller/<il>/katmanlar/   EPSG:3857 renkli PNG'ler + sınırlar (Kocaeli ~7 MB, repoda)

web/app.py
  harita   : folium (OSM altlık + ilçe sınırları + çizim aracı)
             + dinamik gruplar: uygunluk katmanı, seçili nokta/parsel
  sorgu    : arazi.sorgu.nokta_sorgula / alan_sorgula(..., il=)  ← web/iller/<il>/veri (ARAZI_KAYNAK=web)
  ağırlık  : kenar çubuğu → önem puanları (1–9) → mcda.onemlerden_agirliklar (AHP) → harita + rapor
  rapor    : puanlar, öneri, güçlü ve zayıf yönler, katkı/kayıp grafiği

src/arazi/webharita.py   web ızgarası, EPSG:3857'ye taşıma, renklendirme (script ve uygulama ortak)
```

- **Aynı model, ayrı veri klasörü:** `config.veri_dizini(il)` katmanları `ARAZI_KAYNAK` ortam değişkenine göre
  `data/<il>/processed`'tan (tam) ya da `web/iller/<il>/veri`'den (web) okur. Uygulama ve testler `web` kullanır.
  (Aşama 7'de bu tek il için `ARAZI_VERI_DIR` değişkeniydi.)
- **Harita katmanı neden PNG?** Tarayıcı GeoTIFF gösteremez. Puanlar Web Mercator'a (EPSG:3857) dönüştürülüp
  renklendirildi ve PNG olarak `ImageOverlay` ile sınırlarına oturtuldu. Tile sunucusu gerektirmiyor.
- **Önbellek:** `st.cache_data` PNG'leri, ilçe sınırlarını ve sorgu sonuçlarını bellekte tutuyor.
  Aynı noktaya ikinci tıklama anında gelir.

## Ağırlıkları kullanıcı belirliyor

Aşama 5'in en önemli dersi, sonucun büyük ölçüde **değer yargısına** (özellikle fay ağırlığına) bağlı olmasıydı.
Arayüz bunu kullanıcının kendisinin görmesini sağlıyor:

- Kenar çubuğunda haritadaki senaryonun her kriteri için 1–9 önem kaydırıcısı var. *Uygula*'ya basınca
  ağırlıklar Aşama 5'teki AHP ile yeniden hesaplanır ve CR gösterilir.
- **Harita anında yeniden hesaplanır:** 13 katman bir kez web ızgarasına (EPSG:3857, 80 m) taşınıp bellekte tutuluyor (~96 MB).
  Yeni ağırlıkla puanlama ve PNG ~1 sn sürüyor. Varsayılan ağırlıkta hazır PNG kullanılıyor.
- `nearest` örnekleme her katmanda aynı kaynak pikseli seçtiği için "önce taşı, sonra puanla" ile
  "önce puanla, sonra taşı" piksel piksel aynı sonucu veriyor. Bunu bir test kontrol ediyor.
- Örnek: Gölcük kıyısı (40,717 / 29,820) varsayılan ağırlıkla 77. Fay önemi 8 → 1 olunca 98.

## Kararlılık (Monte Carlo)

Aşama 5'teki duyarlılık analizi uygulamaya taşındı. Ağırlıklar Dirichlet dağılımıyla (yoğunluk 100, ortalama = kullanılan ağırlıklar)
rastgele bozulup puan yeniden hesaplanıyor. Kararlılık = sınıfın aynı kaldığı denemelerin oranı.

- **Nokta ve parsel:** 500 deneme, veri yeniden okunmadan sorgudaki kriter puanlarıyla (~1 ms).
  Parselde puan = (1 − kısıtlı oran) × Σ ağırlık × (kısıtsız kısmın kriter ortalaması) olduğu için aynı formül parsele de uygulanabiliyor.
- **Harita:** 200 deneme, web ızgarasında, `scripts/web_veri.py` tarafından önceden hesaplanıp PNG olarak saklanıyor.
  Özel ağırlıkta anlık hesaplanıyor. Konutta kısıtsız alanın %61'i kararlı (≥ %90), %8'i kararsız (< %60).
- Tohum sabit olduğu için aynı yer her seferinde aynı kararlılığı alıyor.

## Rapor indirme

- **PDF** ([`src/arazi/pdf_rapor.py`](../src/arazi/pdf_rapor.py)): Ek bağımlılık yok, matplotlib `PdfPages`.
  Küçük haritalar web katmanından (EPSG:3857) seçimin çevresinden kesilip ilçe sınırlarıyla çiziliyor.
  Üretimi ~1–2 sn sürdüğü için her yeniden çalıştırmada değil, "PDF hazırla" düğmesine basınca üretiliyor ve önbelleğe alınıyor.
- **CSV:** `sorgu.csv_tablosu`, `;` ayraçlı, ondalık virgüllü, UTF-8 BOM'lu. Türkçe Excel'de doğrudan açılıyor.

## Karşılaştırma

Seçimler `st.session_state`'te tutuluyor (en fazla 3, harf etiketli). Haritada mor harfli işaretler olarak dinamik grupta çiziliyor.
"Farkı en çok yaratan kriterler", yerler arasındaki **katkı** farkına göre sıralanıyor. Ham değer farkı yanıltıcı olabilir,
çünkü bir kriter düşük ağırlıklıysa büyük ham fark puana az yansır.

## Testler

`uv run pytest`: 45 test, repodaki web veri paketiyle çalışır ve her push'ta GitHub Actions'ta koşar
([`.github/workflows/test.yml`](../.github/workflows/test.yml)).

| Dosya | Ne kontrol ediyor |
|---|---|
| `tests/test_mcda.py` | Üyelik fonksiyonları 0–1 aralığında, AHP tutarlı matriste CR = 0, senaryo CR < 0,10, kısıt = 0, il dışı = NaN |
| `tests/test_sorgu.py` | Referans puanlar (Çayırova 92/87/86, Gölcük 77), katkı + kayıp = 100, deniz ve il dışı hatası, alan sorgusu, kararlılık, CSV |
| `tests/test_webharita.py` | Renklendirme, harita sınırları, anlık hesaplanan uygunluk ve kararlılık haritası = repodaki PNG, PDF iki sayfa |

Son test bir **bayatlık alarmı**: Model değişip `scripts/web_veri.py` yeniden çalıştırılmazsa kırmızıya döner.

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
4. **Görünüm sıfırlanıyordu:** Noktaya tıklayınca işaretçi eklenir, ağırlık değişince katman değişir. İkisinde de haritanın HTML'i
   değiştiği için `st_folium` haritayı sıfırdan çiziyor, kullanıcının yakınlaştırdığı görünüm kayboluyordu.
   Değişen katmanlar `feature_group_to_add` ile "dinamik" gruplara taşındı. Ana harita artık sabit, görünüm korunuyor.
5. **Bulanık pikseller:** Yakınlaşınca tarayıcı 80 m pikselleri yumuşatıyordu. `pixelated=True` ile raster olduğu belli, net kareler.
6. **"Varsayılana dön" kaydırıcıyı sıfırlamıyordu:** Puan sıfırlanıyor ama form içindeki kaydırıcı eski değeri gösteriyordu.
   Widget durumunu silmek yerine varsayılan değeri yazmak gerekti.
7. **Bulutta eski modül ve önbellek:** Streamlit Cloud yeni commit'i çekince sadece `app.py`'yi yeniden çalıştırıyor.
   `src/arazi` modülleri bellekte eski haliyle kalıyor (yeni fonksiyon → `ImportError`) ve `st.cache_data` eski
   `katmanlar.json`'u vermeye devam ediyordu. Uygulama artık model ve katman dosyalarının değişme zamanına bakıyor.
   Değiştiyse modülleri yeniden yüklüyor ve önbellekleri temizliyor.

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

1. Kararlılık haritasında en kararsız şeritler nerede? Uydu altlığıyla bak: Hangi arazi tipine denk geliyor?
2. Ağırlık kaydırıcılarıyla Gölcük, Kartepe ve Başiskele'nin "çok uygun" alana girmesi için fay öneminin kaça inmesi gerekiyor?
3. PDF raporuna seçimin uydu görüntüsünü ekle.
4. Parsel modunda çizilen alanın sınıf dağılımını pasta grafikle göster.

## Öğrendiklerim

> Burayı kendin doldur.

-
