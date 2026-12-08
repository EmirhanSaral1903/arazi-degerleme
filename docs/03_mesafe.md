# Aşama 3 – Mesafe Analizi: Kuş Uçuşu ve Yol Ağı

## Amaç

Uygunluk analizinin **ulaşılabilirlik** kriterleri için her pikselden yollara, hizmetlere ve merkezlere mesafe/süre rasterları üretmek.
Kuş uçuşu (Öklid) mesafeyle yol ağı üzerinden sürüş süresini karşılaştırmak.

Notebook: [`notebooks/03_mesafe.ipynb`](../notebooks/03_mesafe.ipynb) (~3,5 dk; çoğu yol ağını yükleme süresi)

Çıktılar (`data/processed/`, hepsi referans grid üzerinde):

| Dosya | İçerik | Birim |
|---|---|---|
| `mesafe_yol.tif` | Herhangi bir ana yola (tertiary dahil) | m |
| `mesafe_arter.tif` | Otoyol, bölünmüş yol, devlet yolu | m |
| `mesafe_egitim.tif` | Okul, anaokulu, üniversite | m |
| `mesafe_saglik.tif` | Hastane, klinik, eczane | m |
| `mesafe_market.tif` | Süpermarket | m |
| `mesafe_merkez.tif` | İl ve ilçe merkezleri | m |
| `sure_hastane.tif` | **Yol ağı üzerinden** en yakın hastaneye sürüş süresi | dakika |
| `yol_agi.graphml` | Araç yol ağı (58 bin düğüm, 156 bin kenar) | — |

## Kavramlar

| Kavram | Notebook'ta |
|---|---|
| Rasterize + Öklid mesafe dönüşümü (EDT) | Tüm grid için tek geçişte mesafe, 3 sn |
| Graf: düğüm / kenar / ağırlık | Kavşak / yol parçası / geçiş süresi |
| Dijkstra | En az maliyetli yol |
| Çok kaynaklı Dijkstra + ters graf | "Her kavşaktan en yakın hastaneye" tek hesapta, 0,6 sn |
| KD-tree | 3,8 milyon piksel için en yakın kavşak, 4 sn |
| Etkin hız | Kuş uçuşu mesafe / sürüş süresi. Kuş uçuşunun yanıldığı yerleri gösteriyor |

## Bulgular

- **Raster ve vektör tutarlı:** Arterlere 1 km içindeki alan raster yöntemiyle 848 km², Aşama 1'deki vektör tamponla 842 km².
- **Hız farkı:** Tüm yollar için vektör tampon dakikalar sürüyordu, EDT 3 saniyede bitti.
- **Medyan kuş uçuşu mesafeler:** Ana yol 0,4 km, eğitim 5,5 km, sağlık 6,6 km, market 8,5 km, merkez 11,5 km.
- **Yol ağı:** 20.700 km. Yarıya yakını `residential` (sokak).
- **Hastaneye sürüş süresi (ilçe alanının medyanı):** Darıca 2,7 dk, Çayırova 4,7 dk … Kartepe 21 dk, Gebze 26 dk.
  Gebze'nin kötü çıkmasının sebebi ilçenin kuzeyindeki geniş orman kuşağı.
- **Kuş uçuşu nerede yanıltıyor:** Körfez–Derince arkasındaki tepeler, Dilovası, Karamürsel'in iç kesimi.
  Vadiler ve dolambaçlı yollar yüzünden kuş uçuşu mesafe erişimi olduğundan iyi gösteriyor.

## Model varsayımları ve kısıtlar

- **Hızlar:** OSM `maxspeed` etiketi varsa o, yoksa aynı yol sınıfının ortalaması. **Trafik yok.**
  İzmit–Gebze hattında yoğun saatte gerçek süre çok daha uzun olabilir.
- **Ağa erişim:** Pikselden en yakın kavşağa 20 km/sa varsayıldı (OSM'de olmayan tarla yolu, patika).
- **Alan ve nüfus farkı:** İlçe istatistikleri **alan** bazında. Nüfus ağırlıklı erişim için nüfus rasterı (WorldPop, GHSL) gerekir.
- **Hastane listesi OSM'den:** Eksik veya kapanmış hastaneler olabilir.
- Kuş uçuşu mesafeler denizi ve il sınırını görmez. Sınırdaki pikseller için komşu ildeki hizmetler hesaba katılmadı.

## QGIS görevi (senin yapman gereken kısım)

1. **Proximity:** *Raster → Analysis → Proximity (Raster Distance)*. Önce `hizmetler` katmanını sağlık filtresiyle
   *Rasterize* et (referans grid: `dem.tif` ile aynı extent ve 30 m), sonra Proximity çalıştır.
   Sonucu `mesafe_saglik.tif` ile *Raster Calculator*'da karşılaştır.
2. **Ağ analizi:** *Processing Toolbox → Network analysis → Service area (from layer)*. Yol katmanı olarak
   `yollar`'ı, başlangıç noktası olarak hastaneleri ver, 10 km'lik hizmet alanı çiz.
   (QGIS'in ağ araçları sadece mesafe veya sabit hızla süre hesaplar. Python'daki kadar esnek değil, ama mantığı aynı.)
3. **QNEAT3 eklentisi** (isteğe bağlı): *Iso-Area as Contours* aracıyla hastanelerden eş-süre (izokron) haritası çiz.

## Kendin dene (notebook'un sonunda)

1. `ERISIM_HIZI`'nı 5 km/sa (yürüme) yap. Hangi bölgelerin süresi en çok değişiyor?
2. Merkezlere sürüş süresi rasterı üret.
3. Karamürsel merkezinden en yakın hastaneye rotayı çiz (`ox.shortest_path`, `ox.plot_graph_route`).

## Öğrendiklerim

> Burayı kendin doldur.

-
