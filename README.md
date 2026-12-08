# Arazi Değerleme – Kocaeli Arazi Uygunluk Analizi

[![testler](https://github.com/EmirhanSaral1903/arazi-degerleme/actions/workflows/test.yml/badge.svg)](https://github.com/EmirhanSaral1903/arazi-degerleme/actions/workflows/test.yml)

Kocaeli ili için açık veriyle **arazi uygunluk / gelişme potansiyeli** analizi yapan bir CBS öğrenme projesi.
Bir arazinin konut, tarım gibi kullanımlara ne kadar uygun olduğunu çok kriterli karar analiziyle
(MCDA, ağırlıklı çakıştırma + AHP) 0–100 arası bir skorla değerlendirir.

**🌐 Canlı uygulama: [arazi-degerleme.streamlit.app](https://arazi-degerleme.streamlit.app/)** · Haritaya tıkla ya da parsel çiz, uygunluk raporunu gör.

![Web arayüzü demosu](docs/img/demo.gif)

*Gölcük kıyısı konut için 77 puan alıyor, kaybının çoğu faya yakınlıktan. Fayın önemi 8'den 1'e indirilince puan 98'e çıkıyor
ve körfez kıyısı haritada yeşile dönüyor. Sonuç büyük ölçüde bir değer yargısına bağlı.*

> Bu proje öğrenme ve portfolyo amaçlıdır. Skorlar bir "piyasa değeri" değil, seçilen kriterlere
> göre göreli bir uygunluk göstergesidir. İmar durumu gibi belirleyici bilgiler içermez.

## Neden Kocaeli?

- **Kuzey Anadolu Fayı** İzmit Körfezi'nden geçiyor (1999 depremi). Risk kriterleri gerçek ve önemli.
- Sanayi, konut, tarım ve orman alanları iç içe. Farklı senaryolar gerçekten farklı sonuç veriyor.
- Kıyı, düzlük ve dağlık arazi bir arada. Eğim analizi anlamlı oluyor.

## Yol haritası

| Aşama | Konu | Öğrenilen CBS kavramları | Durum |
|---|---|---|---|
| 0 | Hazırlık | Koordinat referans sistemleri, kara/deniz ayrımı | ✅ |
| 1 | Vektör veri (OSM) | Nokta/çizgi/poligon, clip, spatial join, choropleth, buffer | ✅ |
| 2 | Raster veri (DEM) | Mozaik, resampling, referans grid, eğim/bakı, zonal istatistik | ✅ |
| 3 | Mesafe analizi | Öklid mesafe dönüşümü, graf, Dijkstra, KD-tree | ✅ |
| 4 | Risk ve kısıtlar | COG, kategorik resampling, HAND, kısıt maskesi, maruziyet | ✅ |
| 5 | Uygunluk analizi | Üyelik fonksiyonları, AHP, WLC, duyarlılık, AUC doğrulama | ✅ |
| 6 | Nokta ve alan sorgusu | Koordinat/parsel → puan, kriter dökümü, açıklamalı rapor | ✅ |
| 7 | Web arayüzü | Streamlit + folium, Web Mercator, veri paketleme | ✅ |

![Kocaeli kara ve karasuları](outputs/maps/00_kocaeli_kara_deniz.png)

*Aşama 0: OSM il sınırı karasularını da içeriyor. Analiz yalnızca kara alanında (3.431 km²) ve TUREF/TM30 (EPSG:5254) sisteminde yapılıyor.*

![Kocaeli altyapı haritası](outputs/maps/01_kocaeli_altyapi.png)

*Aşama 1: OSM'den ana yollar, akarsular, eğitim/sağlık/market tesisleri ve ilçe merkezleri.*

![Kocaeli yükseklik ve eğim](outputs/maps/02_kocaeli_yukseklik_egim.png)

*Aşama 2: Copernicus DEM'den yükseklik ve eğim. Arazinin sadece %29'u %10'dan az eğimli.*

![Kocaeli hastane erişimi](outputs/maps/03_kocaeli_hastane_sure.png)

*Aşama 3: Sağlık tesisine kuş uçuşu mesafe ile yol ağı üzerinden hastaneye sürüş süresi karşılaştırması.*

![Kocaeli risk haritası](outputs/maps/04_kocaeli_risk.png)

*Aşama 4: Faya 2 km içindeki alan ilin %4,5'i, ama yapılaşmış alanın %15'i burada. Taşkın potansiyelli alan için oranlar %6 ve %20.*

![Kocaeli uygunluk haritaları](outputs/maps/05_kocaeli_uygunluk.png)

*Aşama 5: AHP ağırlıklı konut, tarım ve güneş enerjisi uygunluk haritaları. Gri alanlar kısıtlı.*

## Hızlı başlangıç: bir arazi sorgula

```bash
uv sync
# Önce notebook'ları 00'dan 05'e kadar sırayla çalıştır (veri indirilir ve katmanlar üretilir), sonra:
uv run python -m arazi.sorgu 40.8448 29.4080
```

```
ARAZİ UYGUNLUK RAPORU
=====================
Çayırova / Kocaeli

Senaryo puanları (0–100):
  Konut                     92   Çok uygun
  Tarım                     87   Çok uygun
  Güneş enerjisi (GES)      86   Çok uygun

Öneri: Bu arazi en çok KONUT kullanımına uygun (92 puan, çok uygun).

── Konut ──
  (+) eğim: eğim %7; faya uzaklık: diri faya 13.1 km; taşkın güvenliği: dereye 350 m, dereden 16 m yüksekte
...
```

Parsel sorgusu için `--wkt "POLYGON ((...))"` kullan. Ayrıntılar: [docs/06_sorgu.md](docs/06_sorgu.md).

## Web arayüzü

Haritaya tıkla ya da bir parsel çiz. Konut, tarım ve GES puanları nedenleriyle birlikte gelir.
Kenar çubuğundaki **⚖️ Ağırlıkları değiştir** ile kriterlerin önemini kendin belirleyebilirsin.
Ağırlıklar AHP ile yeniden hesaplanır, harita ve rapor anında güncellenir.

**Canlı:** <https://arazi-degerleme.streamlit.app/>. Uzun süre kullanılmazsa uyku moduna geçer, ilk açılış ~30 sn sürebilir.

Yerelde:

```bash
uv sync --extra web
uv run --extra web streamlit run web/app.py
```

Küçültülmüş veri paketi repoda olduğu için notebook çalıştırmaya gerek yoktur.
Mimari, yayına alma adımları ve yuvarlamanın etkisi: [docs/07_web.md](docs/07_web.md).

## Testler

```bash
uv run pytest
```

36 test: üyelik fonksiyonları, AHP tutarlılığı, kısıtlar, referans noktaların puanları (Çayırova 92, Gölcük 77),
özel ağırlıklar ve web haritasının hazır PNG'lerle aynı olması. Testler repodaki web veri paketiyle çalışır,
her push'ta GitHub Actions'ta otomatik koşar.

Her aşama önce **QGIS'te elle**, sonra **Python'da kodla** yapılır. Notlar `docs/`, kodlar `notebooks/` altındadır.

## Kurulum

[uv](https://docs.astral.sh/uv/) gerekir.

```bash
uv sync
uv run jupyter lab
```

## Klasör yapısı

```
data/raw/         indirilen ham veri (git'e girmez)
data/processed/   işlenmiş ara veri (git'e girmez)
notebooks/        aşama aşama analiz notebook'ları
src/arazi/        notebook'larda ortak kullanılan kod
docs/             aşama notları ve öğrenilenler
outputs/maps/     sonuç haritaları (seçilen PNG'ler repoya girer)
web/              Streamlit uygulaması, küçültülmüş veri paketi ve harita katmanları
scripts/          web veri paketini üreten script
tests/            pytest testleri (GitHub Actions'ta her push'ta çalışır)
```

## Veri kaynakları

| Veri | Kaynak | Lisans |
|---|---|---|
| Yollar, POI, su yolları, idari sınırlar | OpenStreetMap | ODbL |
| Sayısal yükseklik modeli | Copernicus GLO-30 DEM | Copernicus lisansı |
| Arazi örtüsü | ESA WorldCover 2021 | CC BY 4.0 |
| Diri faylar | GEM Global Active Faults | CC BY-SA 4.0 |

## Yorum kararları

- Marmara Denizi Özel Çevre Koruma Bölgesi kesin kısıt sayılmadı: Yapılaşmayı yasaklamıyor, planlama rejimini değiştiriyor.
- Orman (WorldCover ağaç örtüsü) kesin kısıt değil, senaryoya göre karar veriliyor.
- Deprem tehlikesi faya mesafe ile temsil edildi. AFAD TDTH makineyle indirilebilir formatta yayınlanmıyor.

## Kısıtlar

- İmar planı verisi yok. Gerçek kararlar için belediyeden imar durumu alınmalıdır.
- Kriter ağırlıkları ve eşikler özneldir (AHP önem puanları uzman paneliyle değil, gerekçeli varsayımlarla belirlendi). En belirleyici değer yargısı faya uzaklık ağırlığı (%23). Duyarlılık analizi: `notebooks/05_uygunluk.ipynb`.
- Sürüş süreleri trafiği hesaba katmaz. Hızlar OSM `maxspeed` etiketinden ya da yol sınıfı ortalamasından alınır.
- OSM gönüllü verisidir. Hizmet tesisleri (ör. okullar) eksik olabilir. Sonuçlar "OSM'de kayıtlı hizmete yakınlık" olarak okunmalı.
- DEM çözünürlüğü 30 m ve bir yüzey modeli (DSM): kent ve ormanlarda eğim gerçek zeminden yüksek çıkabilir. Parsel ölçeğinde ayrıntı sınırlıdır.
