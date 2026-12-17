# Arazi Değerleme – Türkiye İlleri İçin Arazi Uygunluk Analizi

[![testler](https://github.com/EmirhanSaral1903/arazi-degerleme/actions/workflows/test.yml/badge.svg)](https://github.com/EmirhanSaral1903/arazi-degerleme/actions/workflows/test.yml)

Açık veriyle **arazi uygunluk / gelişme potansiyeli** analizi yapan bir CBS öğrenme projesi.
Bir arazinin konut, tarım gibi kullanımlara ne kadar uygun olduğunu çok kriterli karar analiziyle
(MCDA, ağırlıklı çakıştırma + AHP) 0–100 arası bir skorla değerlendirir.

Yöntem **Kocaeli** üzerinde adım adım geliştirildi (Aşama 0–9). Aşama 10'dan itibaren veri hazırlama il bağımsız:
Yeni bir il tek komutla eklenir, web arayüzünde il seçilir. Hedef her coğrafi bölgeden iller (Marmara, Karadeniz,
Ege, Akdeniz, Anadolu). Aşama 18'de ilk kez Türkiye dışında bir alan eklendi: Williamsburg, Virginia (ABD).

| İl | Bölge | Konut doğrulama AUC | Not |
|---|---|---|---|
| Kocaeli | Marmara | 0,80 | Yapılaşma fay hattına yığılmış (fay AUC 0,23) |
| Sakarya | Marmara | 0,83 | Fay ilin ortasından geçiyor ama yapılaşma faya ne yaklaşmış ne uzaklaşmış (0,50). [docs/11](docs/11_sakarya.md) |
| Trabzon | Karadeniz | 0,96 | Medyan eğim %47, fındık uydu verisinde "orman". İle özgü ayarlar: eğim eşikleri, ağaç tarımı, heyelan. [docs/12](docs/12_trabzon.md), [docs/13](docs/13_karadeniz_ayarlari.md) |
| İzmir | Ege | 0,82 | En büyük il (11.969 km²). Yapılaşma graben ovalarında, faya yakın (fay AUC 0,40). İlk gerçek GES sınaması: 0,63, zayıf. [docs/14](docs/14_izmir.md) |
| Antalya | Akdeniz | 0,94 | En büyük il (20.514 km²). Fay ilk kez doğru yönde (0,59). Seralar uydu verisinde "yapı" görünüyordu, OSM'yle düzeltildi. [docs/15](docs/15_antalya.md), [docs/16](docs/16_sera.md) |
| Williamsburg | Virginia, ABD | 0,83 | Türkiye dışında ilk alan (Historic Triangle). Diri fay yok, orman kısıtı kapalı (ormanlar özel mülk), Chesapeake 30 m kıyı tamponu. Taşkın kriteri FEMA taşkın haritasından (AUC 0,71 → 0,83). [docs/18](docs/18_williamsburg.md), [docs/19](docs/19_fema.md) |
| Balıkesir | Marmara | 0,84 | İki denize kıyı, tarım arazisi en yüksek (%20). Fay ters (0,39): il ve ilçe merkezleri faya 2–3 km. [docs/17](docs/17_balikesir.md) |

**🌐 Canlı uygulama: [arazi-degerleme.streamlit.app](https://arazi-degerleme.streamlit.app/)** · Haritaya tıkla ya da parsel çiz, uygunluk raporunu gör.

![Web arayüzü demosu](docs/img/demo.gif)

*Gölcük kıyısı konut için 77 puan alıyor, kaybının çoğu faya yakınlıktan. Fayın önemi 8'den 1'e indirilince puan 98'e çıkıyor
ve körfez kıyısı haritada yeşile dönüyor. Sonuç büyük ölçüde bir değer yargısına bağlı.*

> Bu proje öğrenme ve portfolyo amaçlıdır. Skorlar bir "piyasa değeri" değil, seçilen kriterlere
> göre göreli bir uygunluk göstergesidir. İmar durumu gibi belirleyici bilgiler içermez.

## Neden önce Kocaeli?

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
| 7 | Web arayüzü | Streamlit + folium, Web Mercator, veri paketleme, Monte Carlo kararlılık, PDF rapor, test + CI | ✅ |
| 8 | Doğrulama ve yer seçimi | Zamansal doğrulama (GHSL 2000→2020), ROC/AUC, bağlantılı bileşenler, morfolojik açma | ✅ |
| 9 | Veriden öğrenilen ağırlıklar | Lojistik regresyon, mekânsal çapraz doğrulama, SoilGrids, betimleyici ve kuralcı model | ✅ |
| 10 | Çok il altyapısı | İl tanımları, TM dilimi seçimi, tek komutla veri hazırlama, notebook'ların yeniden üretilmesi | ✅ |
| 11 | Sakarya | İkinci il, iller arası karşılaştırma, öğrenilen ağırlıkların ile özgü olması | ✅ |
| 12 | Trabzon | İlk Karadeniz ili, TM39, modelin aktarılabilirliğinin sınırları | ✅ |
| 13 | İle özgü model ayarları | İl bazında eşikler, sınıf türetme (ağaç tarımı), küresel heyelan duyarlılığı, çözünürlük uyumsuzluğu | ✅ |
| 14 | İzmir | İlk Ege ili, TM27, büyük il, örneklem büyüklüğünün doğrulamaya etkisi (GES) | ✅ |
| 15 | Antalya | İlk Akdeniz ili, büyük il için web ızgarası, sınıf karışıklığının (sera) doğrulamaya etkisi | ✅ |
| 16 | Seralar | Gönüllü veriyle (OSM) uydu sınıflandırmasını düzeltme, tahmini ölçerek sınama | ✅ |
| 17 | Balıkesir | Üçüncü Marmara ili (TM27), altı ilde fay kriterinin karşılaştırması | ✅ |
| 18 | Williamsburg (ABD) | Türkiye dışında ilk alan: UTM, Batı Yarıküre, birden fazla sınır, ülkeye özgü yasal kısıtlar | ✅ |
| 19 | FEMA taşkın haritası | Yanlış ölçünün (HAND) yerine resmi taşkın bölgeleri, ülkeye özgü veri kaynağı | ✅ |
| 20 | Tarihi bölge | OSM'de yanlış etiketlenmiş bir alanı kısıta katma, referans noktayı denetleme | ✅ |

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
uv run python scripts/il_hazirla.py kocaeli     # veriyi indirir, katmanları üretir (~5 dk)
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

Parsel sorgusu için `--wkt "POLYGON ((...))"`, başka bir il için `--il sakarya` kullan.
Ayrıntılar: [docs/06_sorgu.md](docs/06_sorgu.md).

## Yeni bir il eklemek

1. `src/arazi/iller.toml`'a ilin bölümünü ekle (ad, OSM adı, bölge, TM dilimi).
2. `uv run python scripts/il_hazirla.py <il> --dogrulama` çalıştır.
3. Web paketi `web/iller/<il>/` altına yazılır, arayüzdeki il listesine kendiliğinden girer.

Adımlar, klasörler ve Kocaeli'de yeniden üretim sınaması: [docs/10_coklu_il.md](docs/10_coklu_il.md).

## Web arayüzü

Haritaya tıkla ya da bir parsel çiz. Konut, tarım ve GES puanları nedenleriyle birlikte gelir.
Her öğenin ne yaptığı ve sayıların nasıl okunacağı: **[Uygulama kılavuzu](#uygulama-kılavuzu)**.

| Özellik | Ne işe yarar |
|---|---|
| 🗺️ **Uygunluk haritası** | Konut, tarım veya GES için il genelinde 0–100 puan haritası |
| 📍 **Nokta ve ⬟ parsel sorgusu** | Tıklanan noktanın ya da çizilen alanın raporu: puan, sınıf, öneri, güçlü ve zayıf yönler, katkı/kayıp dökümü |
| ⚖️ **Ağırlıkları değiştir** | Kriterlerin önemini kendin ver (AHP, CR kontrolü) ya da **veriden öğrenilen** ağırlıkları seç. Harita ve rapor anında güncellenir |
| 🎯 **Kararlılık** | "Ağırlıklar biraz farklı olsaydı sonuç değişir miydi?" Monte Carlo ile her yer için güven ölçüsü, haritada ayrı katman |
| 🔀 **Karşılaştırma** | En fazla üç yeri yan yana koy: puanlar, kriterler ve farkı en çok yaratan kriterler |
| 📥 **Rapor indirme** | İki sayfalık PDF (puanlar, kararlılık, küçük haritalar, kriter dökümü), Excel'de açılan CSV, düz metin |
| 🔎 **Alan bul** | "Nereye yapmalıyım?" İl veya ilçede puanı eşiğin üstünde, yeterince büyük ve toplu en iyi alanları bulur, haritada numaralı gösterir |
| ✅ **Doğrulama** | Model gerçeği ne kadar tahmin ediyor? 2000–2020 yapılaşmasıyla ROC eğrisi, AUC, kriter bazında sonuç. Uzman ve veri ağırlıklarının karşılaştırması, toprak deneyi |

**Canlı:** <https://arazi-degerleme.streamlit.app/>. Uzun süre kullanılmazsa uyku moduna geçer, ilk açılış ~30 sn sürebilir.

Yerelde:

```bash
uv sync --extra web
uv run --extra web streamlit run web/app.py
```

Küçültülmüş veri paketi (`web/iller/<il>/`) repoda olduğu için veri hazırlamaya gerek yoktur.
Mimari, yayına alma adımları ve yuvarlamanın etkisi: [docs/07_web.md](docs/07_web.md).

## Uygulama kılavuzu

Bu bölüm [web arayüzündeki](https://arazi-degerleme.streamlit.app/) her öğenin ne yaptığını ve ekrandaki sayıların ne anlama geldiğini anlatır.

### Temel fikir: Puan neyi ölçüyor?

Her yer, üç farklı kullanım için ayrı ayrı **0–100 arası bir uygunluk puanı** alır:

| Senaryo | Sorduğu soru |
|---|---|
| **Konut** | Burası yerleşime açılırsa güvenli olur mu, hizmetlere erişim iyi mi? |
| **Tarım** | Burası tarım için verimli kullanılabilir mi (düz, zaten tarım/mera, pazara ulaşılabilir)? |
| **Güneş enerjisi (GES)** | Burası güneş paneli tarlası için uygun mu (güneye bakan, az eğimli, şebekeye yakın açık alan)? |

Puan şöyle hesaplanır:

1. Her kriterin ham değeri (ör. "eğim %12", "faya 3,4 km") **0 ile 1 arasında bir puana** çevrilir. 1 o kriter açısından ideal, 0 en kötü demektir.
2. Her kriterin bir **ağırlığı** vardır (ör. konutta eğim %32,9). Ağırlıklar AHP yöntemiyle belirlenir ve toplamları %100'dür.
3. **Puan = Σ (ağırlık × kriter puanı) × 100.** Yani puan, kriterlerin ağırlıklı ortalamasıdır.
4. Yer bir **kısıta** takılıyorsa (su, korunan alan, kıyı şeridi, senaryoya göre orman veya yapılaşmış alan),
   diğer kriterler ne kadar iyi olursa olsun puan **0** olur ve "Kısıtlı" yazar.

> **Puan bir fiyat değildir.** "Bu arazi kaç TL eder?" sorusuna değil, "bu arazi bu kullanım için seçilen kriterlere göre ne kadar elverişli?"
> sorusuna cevap verir. İmar durumu, mülkiyet ve zemin etüdü hesaba katılmaz.

### Harita

| Öğe | Ne yapar, nasıl okunur |
|---|---|
| **Renkli katman** | Kenar çubuğunda seçili senaryonun puan haritası. Kırmızı → sarı → yeşil, düşükten yükseğe. |
| **Gri alanlar** | Kısıtlı (puanı 0). Konutta çoğunlukla orman, tarım ve GES'te orman ve mevcut yapılaşma. |
| **Saydam alanlar** | Analiz dışı: deniz ve il sınırı dışı. |
| **Piksel boyutu** | Harita görüntüde ~60–80 m'lik karelerle gösterilir (hızlı yüklensin diye). **Sorgu ise her zaman 30 m'lik asıl veriyi okur.** Karelerin kenarında haritadaki renk ile rapordaki puan arasında küçük farklar olabilir. |
| **İlçe sınırları** | Siyah çizgiler. Fareyle üzerine gelince ilçe adı görünür. |
| **Katman menüsü** (sağ üst) | Altlık seçimi: *OpenStreetMap* (varsayılan), *Sade gri harita* (renkleri daha iyi gösterir), *Uydu görüntüsü* (arazide gerçekte ne olduğunu görmek için). Uygunluk katmanı, ilçe sınırları ve seçim işareti buradan açılıp kapatılabilir. |
| **Yakınlaştırma** | Fare tekerleği veya +/− düğmeleri. Tıklama ve ağırlık değişikliğinden sonra görünüm korunur. |

### Kenar çubuğu

| Öğe | Ne yapar |
|---|---|
| **İl** | Analiz edilen il. Değiştirince seçimler, karşılaştırma ve özel ağırlıklar sıfırlanır (veriden öğrenilen ağırlıklar ile özgüdür). |
| **Haritada gösterilen senaryo** | Haritadaki renkli katmanı değiştirir. Rapor her zaman üç senaryoyu birden gösterir. Burada seçilen senaryonun ayrıntısı açık gelir. |
| **Seçim modu: Nokta** | Haritaya tıklanan noktanın raporu çıkar. Tek bir 30 m × 30 m pikseli değerlendirir. |
| **Seçim modu: Parsel** | Haritanın sol üstünde çizim araçları belirir: ⬟ çokgen (köşelere tek tek tıkla, ilk noktaya tıklayarak veya *Finish* ile bitir) ve ▭ dikdörtgen (sürükle). Çizilen alanın ortalama raporu çıkar. Parsel ölçeğindeki kararlar için nokta sorgusundan daha güvenilirdir. |
| **Harita katmanı** | *Uygunluk puanı* (varsayılan) veya *Kararlılık*. Kararlılık aşağıda ayrıca anlatılıyor. |
| **Katman saydamlığı** | Renkli katmanın opaklığı. Düşürünce altlıktaki yolları ve yerleşimleri görmek kolaylaşır. |
| **⚖️ Ağırlıkları değiştir** | Aşağıda, "Ağırlıkları değiştirmek" başlığında ayrıca anlatılıyor. |
| **Renkler** | Puan sınıfları: Çok uygun (80–100), Uygun (60–80), Orta (40–60), Düşük (20–40), Uygun değil (0–20), Kısıtlı. |
| **Koordinatla sorgula** | Enlem ve boylamı (WGS84, ondalık derece, ör. 40.8448 / 29.4080) yazıp *Sorgula*'ya bas. Google Haritalar'da bir yere sağ tıklayınca çıkan koordinat doğrudan kullanılabilir. |

### Rapor (sağ panel)

**Başlık:** Noktanın ilçesi ve koordinatı. Parselde ilçe ve alan (hektar; 1 ha = 10.000 m²).

**Üç puan kartı:** Her senaryonun puanı, sınıfı ve kararlılığı (🎯 %72 kısmen kararlı gibi). Parselde puan, alandaki tüm
piksellerin ortalamasıdır. Kısıtlı pikseller ortalamaya 0 olarak girer. Alanın yarısından fazlası kısıtlıysa sınıf "Kısıtlı" yazar.

**Öneri:** Kısıtlı olmayan senaryolar arasında puanı en yüksek olan. "Burası en çok neye elverişli?" sorusunun cevabıdır,
"buraya mutlaka bu yapılmalı" anlamına gelmez. Üç senaryo da kısıtlıysa kırmızı uyarı çıkar.

**Senaryo ayrıntısı** (açılır bölümler):

| Öğe | Anlamı |
|---|---|
| **Kısıt** (sarı kutu) | Puanın neden 0 olduğu: su yüzeyi, korunan alan, kıyı şeridi (50 m), orman alanı veya mevcut yapılaşmış alan. Parselde kısıtlı alanın yüzdesi. |
| ✅ **Güçlü yönler** | Kriter puanı 0,7 ve üstü olan, puana en çok katkı yapan en fazla 3 kriter ve ham değerleri. |
| ⚠️ **Zayıf yönler** | Kriter puanı 0,5 ve altı olan, en çok puan kaybettiren en fazla 3 kriter. Parantezdeki *(−22 puan)*, bu kriter ideal olsaydı puanın ne kadar artacağını gösterir. |
| **Katkı / kayıp grafiği** | Her kriter için yeşil çubuk puana **katkıyı**, turuncu çubuk **kaybı** gösterir. Bir kriterin iki çubuğunun toplamı o kriterin ağırlığına eşittir. Yeşil çubukların toplamı puanı verir. |
| **Tablo** | *ham değer*: ölçülen değer. *normalize*: 0–1 kriter puanı. *ağırlık %*. *katkı* = ağırlık × normalize × 100. *kayıp* = ağırlık × (1 − normalize) × 100. |
| **Alan dağılımı** (parsel) | Parselin yüzde kaçının hangi sınıfta olduğu, ör. "Kısıtlı %21, Uygun %45, Çok uygun %30". Ortalama tek başına yanıltıcı olabilir: Yarısı çok iyi, yarısı kısıtlı bir parsel ile her yeri orta olan bir parsel benzer ortalama alabilir. |
| 🎯 **Kararlılık** | Ağırlıklar rastgele oynatıldığında puanın hangi aralıkta kaldığı ve denemelerin yüzde kaçında hangi sınıfın çıktığı. Aşağıda ayrıca anlatılıyor. |
| **Düz metin rapor** | Aynı raporun kopyalanabilir metin hali. Komut satırındaki `python -m arazi.sorgu` çıktısının aynısıdır. |

**📌 Karşılaştırmaya ekle:** Bu yeri *Karşılaştırma* sekmesine ekler (aşağıda anlatılıyor).

**📥 Raporu indir:**

| Düğme | Ne indirir |
|---|---|
| **📄 PDF hazırla → ⬇️ PDF** | İki sayfalık A4 rapor. 1. sayfa: konum, üç senaryonun puanı, sınıfı, kararlılığı ve puan aralığı, öneri, seçimin çevresini gösteren üç küçük uygunluk haritası. 2. sayfa: her senaryo için katkı/kayıp grafiği, güçlü ve zayıf yönler. Özel ağırlık kullanıldıysa raporda not düşülür. PDF bir kez hazırlanır, sonra düğme indirmeye dönüşür. |
| **⬇️ CSV** | Üç senaryonun bütün kriterleri tek tabloda: ham değer, kriter puanı, ağırlık, katkı, kayıp, kararlılık. `;` ayraçlı ve Türkçe karakterli, Excel'de doğrudan açılır. |
| **⬇️ Metin** | Düz metin rapor (`.txt`). |

**Örnek okuma:** Gölcük kıyısı konut için **77** alıyor. Düz (eğim %2), ana yola 30 m, dereden uzak. Ama diri faya 1,1 km.
Fay kriterinin ağırlığı %22,7 ve puanı ~0 olduğu için tek başına **~22 puan** kaybettiriyor. Diğer kriterler neredeyse tam puanlı.

### Ağırlıkları değiştirmek (⚖️)

Hangi kriterin ne kadar önemli olduğu bilimsel bir sabit değil, bir **değer yargısıdır**. Bu bölüm o yargıyı senin vermeni sağlar.

1. Haritada gösterilen senaryonun her kriteri için **1–9 arası bir önem** seç (9 = en önemli). Sayıların kendisi değil, birbirine göre farkları önemlidir.
2. **Uygula**'ya bas. Önem puanlarından AHP ile ağırlıklar hesaplanır (bkz. [Aşama 5](docs/05_uygunluk.md)).
   Tablo yeni ağırlıkları varsayılanlarla yan yana gösterir.
3. Harita ve rapor yeni ağırlıklarla yeniden hesaplanır (~1 sn). Raporun üstünde "Özel ağırlıklar kullanılıyor" uyarısı çıkar.
4. **Varsayılana dön** her şeyi ilk haline getirir. Ayarlar her senaryo için ayrı saklanır, senaryo değiştirince kaybolmaz.

**CR (tutarlılık oranı):** AHP'nin kendi kalite kontrolü. 0,10'un altındaysa önem karşılaştırmaları tutarlı kabul edilir.
Üstüne çıkarsa uyarı görünür. Bu, kriterler arasındaki farkların çok uç olduğu anlamına gelir. Sonuç yine hesaplanır ama temkinli yorumlanmalıdır.

**Denemeye değer:** Konutta *Faya uzaklık* önemini 8'den 1'e indir. Gölcük kıyısı 77'den 98'e çıkar, körfez kıyısı yeşile döner.
Model "en uygun yer" hakkında kesin bir cevap vermez. Cevap, risk konusunda ne kadar temkinli olduğuna bağlıdır.

**Ağırlık kaynağı: Uzman (AHP) / Veriden öğrenilen.** Konut ve tarımda ağırlıkları önem puanları yerine **gerçekte
olandan** da alabilirsin. Konutta ağırlıklar 2000–2020'de nerenin yapılaştığından, tarımda bugün nerede tarım
yapıldığından lojistik regresyonla öğrenildi. *Veriden öğrenilen* seçilince kaydırıcılar kapanır, tablo öğrenilen
ağırlıkları uzman ağırlıklarıyla yan yana gösterir. CR hesaplanmaz, çünkü AHP kullanılmadı. GES için bu seçenek yok
(örnek çok küçük).

| | Uzman (AHP) | Veriden öğrenilen |
|---|---|---|
| Cevapladığı soru | *Nereye yapılaşılmalı?* (kuralcı) | *Bugüne kadar nereye yapılaşıldı?* (betimleyici) |
| Konutta faya uzaklık ağırlığı | %23 | %0,3 |
| Gölcük kıyısı (faya ~1 km) | 77 | **100** |
| Gerçek yapılaşmayı sıralama (AUC) | 0,81 | 0,96 |

Veri daha iyi tahmin ediyor ama fayı görmezden geliyor. Deprem bölgesinde planlama ilk soruyu sormalı. Ayrıntı:
✅ Doğrulama sekmesi ve [docs/09](docs/09_veri_agirliklari_ve_toprak.md).

### Kararlılık (🎯): Bu sonuca ne kadar güvenebilirim?

Ağırlıklar bir değer yargısı olduğu için "ağırlıklar biraz farklı olsaydı sonuç değişir miydi?" sorusu önemlidir.
Kararlılık bunu **Monte Carlo** yöntemiyle ölçer:

1. Kullanılan ağırlıklar (varsayılan ya da senin verdiğin) **500 kez rastgele bozulur**. Dirichlet dağılımı kullanılır:
   Her denemede ağırlıklar ortalamaları etrafında ~%10–20 oynar, toplamları yine %100'dür.
2. Her denemede puan yeniden hesaplanır.
3. **Kararlılık oranı** = denemelerin yüzde kaçında sınıfın aynı kaldığı.

| Oran | Yorum |
|---|---|
| ≥ %90 | **Kararlı.** Ağırlıklar biraz değişse de sonuç aynı. |
| %60–90 | **Kısmen kararlı.** Puan bir sınıf sınırına yakın, sınıf ağırlık seçimine bağlı. |
| < %60 | **Kararsız.** Sonuç büyük ölçüde ağırlık seçimine bağlı, temkinli yorumla. |

**Puan aralığı** (ör. 70–84): Denemelerin %90'ının düştüğü aralık (%5 ve %95'lik değerler).
Kısıtlı yerlerin kararlılığı hesaplanmaz, çünkü kısıt ağırlıktan bağımsızdır.

**Örnek:** Çayırova platosu konut için 92, kararlılık %100: Hangi makul ağırlık seçilirse seçilsin "çok uygun".
Gölcük kıyısı 77, kararlılık ~%72, puan aralığı 70–84: Denemelerin ~%28'inde "çok uygun" çıkıyor.
Yani Gölcük'ün sınıfı, faya ne kadar önem verildiğine bağlı.

**Kararlılık haritası:** Kenar çubuğunda *Harita katmanı → Kararlılık* seçilince her pikselin kararlılığı gösterilir
(200 deneme). Sarı kararlı, koyu mor kararsız, gri kısıtlı. Kararsız piksellerin çoğu iki sınıfın sınırındaki
şeritlerde toplanır. Konutta kısıtsız alanın %61'i kararlı, %8'i kararsız. Özel ağırlık verilince harita o ağırlıklar
etrafında yeniden hesaplanır (birkaç saniye).

### Karşılaştırma (🔀)

İki ya da üç yeri yan yana koymak için:

1. Bir yeri seç (nokta veya parsel), raporda **📌 Karşılaştırmaya ekle**'ye bas. Yer haritada mor bir harfle (A, B, C) işaretlenir.
2. Başka bir yer seçip onu da ekle. En fazla üç yer tutulur, dördüncü eklenince en eski çıkar.
3. **🔀 Karşılaştırma** sekmesine geç.

| Bölüm | Ne gösterir |
|---|---|
| **Yer listesi** | Her yerin harfi, türü ve konumu. ✕ ile tek tek çıkarılabilir. |
| **Puanlar** | Satırlar senaryo, sütunlar yer. Her hücrede puan, sınıf (renkli) ve kararlılık. Altında her senaryo için en uygun yer. |
| **Kriterler** | Seçilen senaryonun kriter puanları (0–1) yan yana çubuk grafikte ve ham değerler tabloda. |
| **Farkı en çok yaratan kriterler** | Puan farkını en çok açıklayan kriterler, ör. "Faya uzaklık: B 20, A 0 puan alıyor → 19 puan fark (B: diri faya 13,1 km; A: 1,1 km)". 3 puandan küçük farklar listelenmez. |

Karşılaştırma da aktif ağırlıklarla hesaplanır. Ağırlık değiştirince tablolar güncellenir.

### Alan bul (🔎): Nereye yapmalıyım?

Rapor bir yerin *ne kadar* uygun olduğunu söyler. **🔎 Alan bul** sekmesi tersini yapar: Kenar çubuğunda seçili senaryo
için en iyi alanları bulur.

| Ayar | Ne demek |
|---|---|
| **Nerede?** | *Tüm il* veya tek bir ilçe. |
| **En düşük puan** | Alanın **her pikseli** bu puanın üstünde olmalı. 80 = *çok uygun* sınıfı. Düşürdükçe daha büyük alanlar çıkar. |
| **En küçük alan (ha)** | Bundan küçük alanlar listelenmez. 1 ha = 10.000 m². |
| **Kaç alan?** | 1–10. |
| **Sıralama** | *Ortalama puan*: en iyi alanlar (çoğu zaman küçük ve çok yüksek puanlı). *Büyüklük*: eşiği geçen en geniş alanlar. |

**🔎 Bul**'a basınca alanlar haritada **turuncu**, sıra numarasıyla çizilir. Listede her alanın ilçesi, büyüklüğü,
ortalama puanı ve koordinatı var:

- **📋** o alanın parsel raporunu açar (*📋 Rapor* sekmesine geç).
- **📌** alanı karşılaştırmaya ekler. Örneğin en iyi üç alanı yan yana koymak için.

Nasıl çalışıyor: Eşiği geçen pikseller bitişik gruplara ayrılır. Yol kenarı gibi 3 pikselden (~180 m) dar şeritler
atılır, çünkü bir yapı alanı için genişlik de gerekir. Arama ~60 m'lik web ızgarasında yapılır. 📋 ile açılan rapor 30 m'lik
asıl veriden hesaplanır ve kısıtlı pikselleri de katar, bu yüzden birkaç puan düşük çıkabilir. Özel ağırlık verdiysen
arama o ağırlıklarla yapılır.

### Doğrulama (✅): Model gerçeği tahmin edebiliyor mu?

Ağırlıklar uzman görüşü. **✅ Doğrulama** sekmesi, modelin **modele girmemiş gerçek veriyle** ne kadar örtüştüğünü
gösterir. Konut için soru şu: *2000'de boş olup 2020'ye kadar yapılaşan yerler, boş kalan yerlerden daha yüksek puan
almış mı?* (Kaynak: AB Ortak Araştırma Merkezi'nin GHSL uydu tabanlı yapılaşma verisi.)

| Gösterge | Nasıl okunur |
|---|---|
| **AUC** | Rastgele seçilen bir yapılaşan pikselin, rastgele seçilen boş kalan bir pikselden daha yüksek puan alma olasılığı. 0,5 = yazı tura (model işe yaramıyor), 1 = kusursuz. 0,7 kabul edilebilir, 0,8 iyi, 0,9 çok iyi. |
| **En iyi %20'lik alanın yakaladığı** | Modelin en yüksek puan verdiği %20'lik alan, yapılaşmanın yüzde kaçını içeriyor? Rastgele seçimde %20 olurdu. |
| **ROC eğrisi** | Eşik düştükçe model daha çok yer gösterir: hem gerçek olayları (dikey) hem boş alarmı (yatay) artırır. Sol üst köşeye ne kadar yakınsa o kadar iyi. Kesikli çizgi rastgele tahmin. |
| **Sınıflara göre** | Gri: sınıfın alandaki payı. Kırmızı: yapılaşmadaki payı. Kırmızı griden yüksekse yapılaşma o sınıfta yoğunlaşmış. |
| **Her kriter tek başına** | Kriterin tek başına AUC'si. 0,5'in altı (kırmızı) kriterin gerçekte **ters** çalıştığını gösterir. |

**Sonuçlar:**

![Doğrulama](docs/img/dogrulama_kocaeli.png)

| Senaryo | Neyle karşılaştırıldı | AUC | En iyi %20'lik alan |
|---|---|---|---|
| **Konut** | 2000–2020'de yapılaşan 1.608 ha (GHSL) | **0,80** iyi | yapılaşmanın %56'sını içeriyor |
| **Tarım** | Bugünkü tarım arazisi, diğer açık arazilere karşı | 0,64 orta | %26 |
| **GES** | OSM'deki arazi tipi güneş santralleri (~6 ha, çok küçük örnek) | 0,89 | %86 |

- Konutta yapılaşmanın **%91'i** modelin *uygun* veya *çok uygun* dediği yerlerde, oysa bu sınıflar boş arazinin %50'si.
- ⚠️ **Asıl bulgu: Faya uzaklık ters çalışıyor** (tek başına AUC 0,23). Faya 5 km'den yakın bant boş arazinin %9'u, ama
  yeni yapılaşmanın **%35'i** orada. Model *olması gerekeni* söylüyor (fay hattından uzak dur). Kocaeli ise 1999
  depreminden sonra da sanayi ve ulaşım koridoru boyunca, fay hattının hemen yanında büyümüş.
- Tarımda yer seçimini model dışındaki şeyler (su, mülkiyet, toprak) belirliyor. Toprak verisi denendi, işe yaramadı
  (aşağıdaki *Toprak deneyi*).

**🧠 Uzman mı, veri mi?** (konut ve tarım) Ağırlıklar veriden öğrenilince sonuç nasıl değişiyor?

| Gösterge | Nasıl okunur |
|---|---|
| **Uzman / Veriden öğrenilen AUC** | İki ağırlık setinin gerçek olayları sıralama başarısı. **Mekânsal çapraz doğrulamayla** ölçülür: İl 5 km'lik karelere bölünür, ağırlıklar bir grup karede öğrenilip hiç görmediği karelerde sınanır. |
| **Ağırlık grafiği** | Her kriter için uzman (gri) ve veri (mavi) ağırlığı. |
| **Kısıtsız model** | Ağırlığın eksi olmasına izin verilince her kriterin yönü: ＋ olayı artırıyor, − azaltıyor, ≈0 etkisiz. |
| **⚖️ Bu ağırlıkları haritada kullan** | Kenar çubuğundaki ağırlık kaynağını *Veriden öğrenilen* yapar. |

Konutta veri AUC'yi 0,81'den 0,96'ya çıkarıyor. Fay tek başına ters görünüyordu, ama diğer kriterler sabit tutulunca
etkisi ~0. Yapılaşma faya yakın olduğu için değil, yollar ve hizmetler fay koridorunda olduğu için orada. Not: Verinin
en çok önem verdiği hastane, yol ve okul/market OSM'nin bugünkü hali; bir kısmı yapılaşmanın ardından gelmiş olabilir.

**🧪 Toprak deneyi** (tarım) SoilGrids'ten (ISRIC, 250 m) pH, kil, organik karbon ve taşlılık indirilip tarıma
*toprak kalitesi* kriteri olarak denendi:

| Sürüm | Toprak tek başına AUC | Tarım modeli AUC |
|---|---|---|
| Toprak yok (bugünkü model) | — | **0,642** |
| Ders kitabı eşikleri | 0,52 (her yer ~tam puan) | 0,643 |
| Kocaeli aralığına göre eşikler | 0,40 (ters!) | 0,631 |

**Toprak modele eklenmedi.** SoilGrids Kocaeli'nin açık arazilerini tarım için neredeyse tekdüze uygun gösteriyor.
Tarım arazisinde organik karbon *düşük*, çünkü sürüm onu azaltır: Bu özellik tarımın nedeni değil sonucu. Ölçmeden
eklenseydi model sessizce kötüleşecekti.

Arazi örtüsü kriteri doğrulamada çıkarıldı. Bugünkü yapılaşmayı içerdiği için model cevabı kopyalardı. Ayrıntılar,
tanımlar ve sınırlar: [docs/08_dogrulama_ve_yer_secimi.md](docs/08_dogrulama_ve_yer_secimi.md).

### Kriterler ne demek?

Her kriter için tam puan (1) ve sıfır puan (0) eşikleri. Arada puan doğrusal değişir. Parantez içindeki yüzde, varsayılan ağırlıktır.

**Konut**

| Kriter | Tam puan (1) | Sıfır puan (0) | Neden |
|---|---|---|---|
| Eğim (%32,9) | ≤ %5 | ≥ %25 | Dik yamaçta yapı maliyetlidir ve heyelan riski taşır. |
| Faya uzaklık (%22,7) | ≥ 15 km | ≤ 1 km | Deprem sarsıntısı ve yüzey kırığı riski faya yaklaştıkça artar (1999 İzmit depremi). |
| Taşkın güvenliği (%15,2) | dereden ≥ 10 m yüksekte **veya** dereye ≥ 1 km | dereden ≤ 2 m yüksekte **ve** dereye ≤ 200 m | Dere yatağına yakın ve alçak yerler taşkına açıktır. İki ölçüden iyi olanı geçerlidir. |
| Yola erişim (%9,9) | ≤ 100 m | ≥ 2 km | Ulaşım ve altyapı (su, kanalizasyon) yol boyunca gelir. |
| Hastaneye süre (%6,2) | ≤ 5 dk | ≥ 30 dk | Kuş uçuşu değil, **yol ağı üzerinden** sürüş süresi (trafik hariç). |
| Okul ve markete yakınlık (%6,2) | ≤ 500 m | okul ≥ 5 km, market ≥ 7 km | Günlük hizmetler. İkisinin ortalaması alınır. |
| Merkeze yakınlık (%4,0) | ≤ 2 km | ≥ 15 km | İl/ilçe merkezindeki iş ve hizmetler. |
| Arazi örtüsü (%2,8) | yapılaşmış alan | — | Çayır 0,8, çalılık 0,7, çıplak 0,6, tarım 0,4. Tarım arazisini konuta açmak daha az istenir. |

**Tarım**

| Kriter | Tam puan (1) | Sıfır puan (0) | Neden |
|---|---|---|---|
| Arazi örtüsü (%42,6) | tarım arazisi | — | Çayır/mera 0,7, çalılık 0,4, çıplak 0,2. Mevcut tarım alanı en iyi göstergedir. |
| Eğim (%29,9) | ≤ %8 | ≥ %25 | Makineli tarım ve erozyon. |
| Yola erişim (%10,8) | ≤ 500 m | ≥ 5 km | Ürünü taşımak. |
| Taşkın güvenliği (%6,7) | konuttaki gibi | | |
| Pazara (merkeze) yakınlık (%6,7) | ≤ 5 km | ≥ 30 km | |
| Faya uzaklık (%3,2) | ≥ 5 km | ≤ 500 m | Tarımda düşük önem: Yapı olmadığı için can kaybı riski düşük. |

**Güneş enerjisi (GES)**

| Kriter | Tam puan (1) | Sıfır puan (0) | Neden |
|---|---|---|---|
| Eğim (%38,3) | ≤ %10 | ≥ %25 | Panel yerleşimi ve kurulum maliyeti. |
| Güneye bakış (%25,1) | güney veya düz | kuzey | Kuzey yarımkürede güneye bakan yamaç en çok ışığı alır. Doğu ve batı 0,5. |
| Şebekeye (artere) yakınlık (%16,1) | ≤ 1 km | ≥ 10 km | Elektrik hatları çoğunlukla ana yollar boyunca gider. Gerçek iletim hattı verisi yerine yaklaşık bir gösterge. |
| Arazi örtüsü (%10,3) | çıplak, çayır | — | Çalılık 0,9, tarım 0,3. Verimli tarım arazisine panel kurmak istenmez. |
| Taşkın güvenliği (%6,7) | konuttaki gibi | | |
| Faya uzaklık (%3,4) | ≥ 5 km | ≤ 500 m | |

**Kısıtlar** (puanı doğrudan 0 yapar)

| | Konut | Tarım | GES |
|---|:-:|:-:|:-:|
| Su yüzeyi, korunan alan, kıyı şeridi (50 m) | ✔ | ✔ | ✔ |
| Orman | ✔ | ✔ | ✔ |
| Mevcut yapılaşmış alan | | ✔ | ✔ |

Konutta yapılaşmış alan kısıt değildir, aksine iyi puan alır (kentsel dönüşüm, boşluk doldurma).

### Bilinen sınırlar

- **Veri 30 m çözünürlüklüdür.** Tek bir bina parselini değil, çevresinin genel karakterini yansıtır.
- **OSM gönüllü verisidir.** Okul, market gibi tesisler eksikse o yer "uzak" görünebilir.
- **Eğim bir yüzey modelinden (DSM) geliyor.** Kentte ve ormanda bina ve ağaç yükseklikleri eğimi olduğundan fazla gösterebilir.
- **Modelde olmayanlar:** imar planı, mülkiyet, zemin etüdü, AFAD deprem tehlike haritası ve gerçek elektrik hatları.
- **Ücretsiz sunucu uyur:** Bir süre kullanılmayınca kapanır. İlk açılış ~30 sn sürer, ağırlık değişikliğinden sonraki ilk harita birkaç saniye alabilir.

## Testler

```bash
uv run pytest
```

96 test. Kapsadıkları:

- üyelik fonksiyonları, AHP tutarlılığı, kısıtlar,
- referans noktaların puanları (Çayırova 92, Gölcük 77), özel ağırlıklar,
- Monte Carlo kararlılığı (Çayırova kararlı, Gölcük kısmen kararlı, kısıtlı yer için hesap yok),
- CSV ve PDF raporu (PDF iki sayfa mı),
- anlık hesaplanan uygunluk ve kararlılık haritalarının repodaki hazır PNG'lerle piksel piksel aynı olması,
- doğrulama ölçüleri (AUC uç durumları, yakalama, sıklık oranı) ve repodaki doğrulama sonucunun yapısı,
- alan bulma: sıralama, en küçük alan, ilçe filtresi, ince şeritlerin temizlenmesi, Web Mercator'da doğru alan hesabı,
- ağırlık öğrenme: lojistik regresyonun yapay veride doğru yönleri bulması, mekânsal katlar, öğrenilen ağırlıkların
  yapısı, sıfır ağırlıklı kriterde kararlılık, öğrenilen ağırlıkla Gölcük puanının yükselmesi,
- çok il: TM dilimi seçimi, `iller.toml`'un tutarlılığı, her ilin web paketinin tam olması, sorgunun il adını
  kullanması, WorldCover paftaları, ızgara dışındaki fayların mesafeye girmesi,
- Sakarya: referans noktaların puanları (Adapazarı ovası, faya 0,4 km'deki Arifiye), doğrulama sonucunun yapısı,
- Trabzon: TM39, Yomra ve Maçka referansları, doğrulamanın yapısı,
- ile özgü ayarlar: ayarsız illerin varsayılan modeli kullanması, Trabzon'un eşikleri ve heyelan kriteri, düz yerde
  heyelan cezası olmaması, yanlış eşik adında hata,
- İzmir: TM27, Torbalı referansı, doğrulamanın yapısı (GES örneği, fayın ters çalışması),
- Antalya: Aksu ve Kumluca referansları (seranın sınıfı), fayın doğru yönde olması, büyük ilde web ızgarası,
- Balıkesir: TM27, Gönen ve Ayvalık referansları (fay kaybı), fayın ters çalışması,
- Williamsburg: UTM dilimi, Batı Yarıküre pafta adı, üç sınırın birleşimi, fay kriterinin olmaması, orman kısıtının
  kapalı olması, korunan alan, doğrulamanın yapısı.

Testler repodaki web veri paketiyle çalışır, her push'ta GitHub Actions'ta otomatik koşar.

## Aşama 7'de neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Web veri paketi | 13 katman yuvarlanıp sıkıştırıldı (77 MB → 21,8 MB). Notebook çalıştırmadan uygulama açılıyor | [docs/07_web.md](docs/07_web.md) |
| Web arayüzü | Streamlit + folium: harita, nokta ve parsel sorgusu, açıklamalı rapor | `web/app.py` |
| Yayına alma | Streamlit Community Cloud, GitHub'a her push'ta otomatik güncellenir | [arazi-degerleme.streamlit.app](https://arazi-degerleme.streamlit.app/) |
| Ağırlık kaydırıcıları | Kullanıcı önem puanı verir, AHP ağırlıkları ve harita anında yeniden hesaplanır | `mcda.onemlerden_agirliklar` |
| Kararlılık | Monte Carlo (Dirichlet) ile her yerin ve her pikselin ağırlıklara duyarlılığı | `mcda.kararlilik_orani`, `sorgu.kararlilik` |
| Karşılaştırma | Üç yere kadar yan yana puan, kriter ve fark analizi | `web/app.py` |
| Rapor indirme | matplotlib ile iki sayfalık PDF, CSV, metin | `src/arazi/pdf_rapor.py` |
| Testler ve CI | 45 pytest testi, GitHub Actions | `tests/`, `.github/workflows/test.yml` |
| Demo GIF | Playwright ile otomatik kayıt | `docs/img/demo.gif` |

Yolda çözülen sorunlar (sahte benekler, kaybolan çizim, sıfırlanan harita görünümü, bulutta eski modül ve önbellek)
[docs/07_web.md](docs/07_web.md)'de anlatılıyor.

## Aşama 8'de neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Bağımsız doğrulama verisi | GHSL yapılaşma verisi (2000 ve 2020) indirildi, 30 m model ızgarasına taşındı | `scripts/dogrulama.py` |
| Doğrulama ölçüleri | AUC (Mann–Whitney), ROC eğrisi, yakalama, sınıf sıklık oranı, kriter bazında AUC | `src/arazi/dogrulama.py` |
| Üç senaryonun doğrulanması | Konut: 2000–2020 yapılaşması. Tarım: bugünkü tarım arazisi. GES: OSM güneş santralleri | `web/iller/kocaeli/katmanlar/dogrulama.json` |
| Bulgu | Model yapılaşmayı iyi sıralıyor (AUC 0,80), ama gerçek yapılaşma fay hattına yakın (fay AUC 0,23) | [docs/08](docs/08_dogrulama_ve_yer_secimi.md) |
| En uygun alanları bulma | Eşik + morfolojik açma + bağlantılı bileşenler + poligonlaştırma, il genelinde ~0,1 sn | `src/arazi/yer_bul.py` |
| Web arayüzü | 🔎 Alan bul ve ✅ Doğrulama sekmeleri, bulunan alanlar haritada numaralı | `web/app.py` |
| Testler | 14 yeni test (toplam 59) | `tests/test_dogrulama.py`, `tests/test_yer_bul.py` |

## Aşama 9'da neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Ağırlık öğrenme | Pozitif sınırlı lojistik regresyon (L-BFGS-B): ağırlıklar ≥ 0, model biçimi (WLC) korunuyor | `dogrulama.lojistik_ogren` |
| Mekânsal çapraz doğrulama | 5 km'lik kareler, 5 kat. Rastgele piksel bölmenin şişirdiği başarı önlendi | `dogrulama.mekansal_katlar` |
| Konut | Veri AUC 0,81 → 0,96, ama fayı görmezden geliyor (%23 → %0,3). Gölcük kıyısı 77 → 100 | [docs/09](docs/09_veri_agirliklari_ve_toprak.md) |
| Tarım | Veri yalnızca +0,01. Eğim ve yol önemli, taşkın ve pazar etkisiz | `web/iller/kocaeli/veri_agirliklari.json` |
| Toprak verisi | SoilGrids (pH, kil, organik karbon, taş, 0–30 cm), `/vsicurl/` ile sadece Kocaeli indirildi | `scripts/toprak.py` |
| Toprak deneyi | Kriter etkisiz (ders kitabı eşikleri) ya da ters (il aralığı): **modele eklenmedi** | ✅ Doğrulama sekmesi |
| Web arayüzü | Ağırlık kaynağı seçimi (Uzman / Veriden öğrenilen), 🧠 ve 🧪 bölümleri | `web/app.py` |
| Testler | 6 yeni test (toplam 65) | `tests/` |

## Aşama 10'da neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| İl tanımları | Ad, OSM adı, bölge, TUREF/TM dilimi tek dosyada. Dilim ilin boylamından hesaplanıp denetleniyor | `src/arazi/iller.toml`, `iller.py` |
| Klasörler | `data/<il>/`, `data/ortak/` (DEM, fay, GHSL iller arasında paylaşılıyor), `web/iller/<il>/` | [docs/10](docs/10_coklu_il.md) |
| Tek komutla veri hazırlama | Notebook 00–04'ün il bağımsız hali: sınır, vektör, DEM, mesafe, risk, web paketi, doğrulama | `scripts/il_hazirla.py`, `src/arazi/hazirlik.py` |
| Genelleştirme | WorldCover paftaları ve GHSL karoları kutudan hesaplanıyor. Denize kıyısı olmayan il, hedefsiz mesafe, il dışındaki faylar | `hazirlik.py`, `scripts/dogrulama.py` |
| Yeniden üretim | Kocaeli baştan üretildi: 16 katmandan 14'ü piksel piksel aynı, sürüş süresi aynı yol ağıyla aynı, fay mesafesi bilerek farklı (85 pikselde ≤4 puan) | [docs/10](docs/10_coklu_il.md) |
| Model ve sorgu | `katman_yolu`, `nokta_sorgula`, `alan_sorgula`, öğrenilen ağırlıklar `il=` alıyor | `mcda.py`, `sorgu.py` |
| Web arayüzü | İl seçimi, bütün önbellekler ile anahtarlı, harita ilin sınırına göre açılıyor, doğrulama yorumları veriden | `web/app.py` |
| Testler | 7 yeni test (toplam 72) | `tests/test_iller.py` |

## Aşama 11'de neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Sakarya | `iller.toml`'a eklendi, `il_hazirla.py sakarya --dogrulama` ile ~12 dakikada hazırlandı, kod değişikliği gerekmedi | `web/iller/sakarya/` |
| Doğrulama | Konut AUC 0,83, fay etkisiz (0,50). Kocaeli'de yapılaşma fay hattına yığılmıştı | [docs/11](docs/11_sakarya.md) |
| Öğrenilen ağırlıklar | İki ilde de veri fayı yok sayıyor. Tarımda iller zıt: Kocaeli yola, Sakarya merkeze yakın | [docs/11](docs/11_sakarya.md) |
| Düzeltmeler | Olay yoksa senaryo doğrulanmıyor (Sakarya'da OSM'de GES yok), `NaN` yerine `null`, fay yorumu üç durumlu | `scripts/dogrulama.py`, `web/app.py` |
| Testler | 3 yeni test (toplam 75) | `tests/test_iller.py` |

## Aşama 12'de neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Trabzon | İlk Karadeniz ili, TM39 (EPSG:5257). ~20 dakikada hazırlandı, kod değişikliği gerekmedi, yeni GHSL karosu kendiliğinden indi | `web/iller/trabzon/` |
| Eğim | Medyan eğim %47 (Kocaeli %16). Kısıtsız alanda konut için ≥60 puan alan yer %16 (Kocaeli %78) | [docs/12](docs/12_trabzon.md) |
| Fındık | WorldCover fındık ve çay bahçelerini ağaç örtüsü sayıyor: tarım arazisi ilin %0,1'i. Tarımda orman kısıtı fındıklıkları da kısıtlıyor | [docs/12](docs/12_trabzon.md) |
| Risk | Fay uzak (≥14 km). Asıl risk heyelan ve sel, modelde heyelan yok | [docs/12](docs/12_trabzon.md) |
| Testler | 3 yeni test (toplam 78) | `tests/test_iller.py` |

## Aşama 13'te neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Altyapı | `iller.toml`'da `[<il>.model]`: eşikler, ek kriterler. `senaryolar(il)`, `katmanlar(il)`. Ayarı olmayan il varsayılan modeli kullanır | `src/arazi/mcda.py` |
| Eğim | Trabzon'da konut %10–40 (Marmara %5–25), tarım %15–50 (%8–25). Yapılaşmış alanın eğim dağılımından | [docs/13](docs/13_karadeniz_ayarlari.md) |
| İzmir | Ege | 0,82 | En büyük il (11.969 km²). Yapılaşma graben ovalarında, faya yakın (fay AUC 0,40). İlk gerçek GES sınaması: 0,63, zayıf. [docs/14](docs/14_izmir.md) |
| Antalya | Akdeniz | 0,94 | En büyük il (20.514 km²). Fay ilk kez doğru yönde (0,59). Seralar uydu verisinde "yapı" görünüyordu, OSM'yle düzeltildi. [docs/15](docs/15_antalya.md), [docs/16](docs/16_sera.md) |
| Williamsburg | Virginia, ABD | 0,83 | Türkiye dışında ilk alan (Historic Triangle). Diri fay yok, orman kısıtı kapalı (ormanlar özel mülk), Chesapeake 30 m kıyı tamponu. Taşkın kriteri FEMA taşkın haritasından (AUC 0,71 → 0,83). [docs/18](docs/18_williamsburg.md), [docs/19](docs/19_fema.md) |
| Balıkesir | Marmara | 0,84 | İki denize kıyı, tarım arazisi en yüksek (%20). Fay ters (0,39): il ve ilçe merkezleri faya 2–3 km. [docs/17](docs/17_balikesir.md) |
| Ağaç tarımı | 800 m altındaki ağaç örtüsü fındık/çay sayılıyor (kod 41, ilin %34'ü). Tarımda kısıtlı alan %73 → %39 | `src/arazi/hazirlik.py` |
| Eğim sınırı | Konutta %60'tan dik yer kısıtlı (yapıların %99'u %58'den düz). WLC telafi edici: dik yamaç diğer kriterlerle orta puan alıyordu | [docs/13](docs/13_karadeniz_ayarlari.md) |
| İzmir | Ege | 0,82 | En büyük il (11.969 km²). Yapılaşma graben ovalarında, faya yakın (fay AUC 0,40). İlk gerçek GES sınaması: 0,63, zayıf. [docs/14](docs/14_izmir.md) |
| Antalya | Akdeniz | 0,94 | En büyük il (20.514 km²). Fay ilk kez doğru yönde (0,59). Seralar uydu verisinde "yapı" görünüyordu, OSM'yle düzeltildi. [docs/15](docs/15_antalya.md), [docs/16](docs/16_sera.md) |
| Williamsburg | Virginia, ABD | 0,83 | Türkiye dışında ilk alan (Historic Triangle). Diri fay yok, orman kısıtı kapalı (ormanlar özel mülk), Chesapeake 30 m kıyı tamponu. Taşkın kriteri FEMA taşkın haritasından (AUC 0,71 → 0,83). [docs/18](docs/18_williamsburg.md), [docs/19](docs/19_fema.md) |
| Balıkesir | Marmara | 0,84 | İki denize kıyı, tarım arazisi en yüksek (%20). Fay ters (0,39): il ve ilçe merkezleri faya 2–3 km. [docs/17](docs/17_balikesir.md) |
| Heyelan | NASA LHASA (1 km) konutta önem 7 ile. Düz yerde etkisiz: 1 km'lik hücre yamacı düz kıyıya taşıyordu | [docs/13](docs/13_karadeniz_ayarlari.md) |
| İzmir | Ege | 0,82 | En büyük il (11.969 km²). Yapılaşma graben ovalarında, faya yakın (fay AUC 0,40). İlk gerçek GES sınaması: 0,63, zayıf. [docs/14](docs/14_izmir.md) |
| Antalya | Akdeniz | 0,94 | En büyük il (20.514 km²). Fay ilk kez doğru yönde (0,59). Seralar uydu verisinde "yapı" görünüyordu, OSM'yle düzeltildi. [docs/15](docs/15_antalya.md), [docs/16](docs/16_sera.md) |
| Williamsburg | Virginia, ABD | 0,83 | Türkiye dışında ilk alan (Historic Triangle). Diri fay yok, orman kısıtı kapalı (ormanlar özel mülk), Chesapeake 30 m kıyı tamponu. Taşkın kriteri FEMA taşkın haritasından (AUC 0,71 → 0,83). [docs/18](docs/18_williamsburg.md), [docs/19](docs/19_fema.md) |
| Balıkesir | Marmara | 0,84 | İki denize kıyı, tarım arazisi en yüksek (%20). Fay ters (0,39): il ve ilçe merkezleri faya 2–3 km. [docs/17](docs/17_balikesir.md) |
| Doğrulama | Tarım AUC 0,92 → 0,55: Hedefte artık fındık var, model onu çayırdan ayıramıyor (daha dürüst sonuç) | [docs/13](docs/13_karadeniz_ayarlari.md) |
| İzmir | Ege | 0,82 | En büyük il (11.969 km²). Yapılaşma graben ovalarında, faya yakın (fay AUC 0,40). İlk gerçek GES sınaması: 0,63, zayıf. [docs/14](docs/14_izmir.md) |
| Antalya | Akdeniz | 0,94 | En büyük il (20.514 km²). Fay ilk kez doğru yönde (0,59). Seralar uydu verisinde "yapı" görünüyordu, OSM'yle düzeltildi. [docs/15](docs/15_antalya.md), [docs/16](docs/16_sera.md) |
| Williamsburg | Virginia, ABD | 0,83 | Türkiye dışında ilk alan (Historic Triangle). Diri fay yok, orman kısıtı kapalı (ormanlar özel mülk), Chesapeake 30 m kıyı tamponu. Taşkın kriteri FEMA taşkın haritasından (AUC 0,71 → 0,83). [docs/18](docs/18_williamsburg.md), [docs/19](docs/19_fema.md) |
| Balıkesir | Marmara | 0,84 | İki denize kıyı, tarım arazisi en yüksek (%20). Fay ters (0,39): il ve ilçe merkezleri faya 2–3 km. [docs/17](docs/17_balikesir.md) |
| Testler | 2 yeni test (toplam 80) | `tests/test_iller.py` |

## Aşama 14'te neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| İzmir | İlk Ege ili, TM27 (EPSG:5253), 11.969 km². ~25 dakikada hazırlandı, web paketi 96 MB. Model ayarı gerekmedi | `web/iller/izmir/` |
| Arazi örtüsü | Tarla doğru görünüyor (OSM tarlalarının %81'i tarım), zeytinlik ve meyve bahçeleri yine "ağaç" (%63) | [docs/14](docs/14_izmir.md) |
| Doğrulama | Konut 0,82, tarım 0,86. Fay ve taşkın ters: yapılaşma graben ovalarında | [docs/14](docs/14_izmir.md) |
| GES | OSM'de 783 santral: ilk gerçek sınama. AUC 0,63, önceki illerin 0,83–0,89'u küçük örnekten | [docs/14](docs/14_izmir.md) |
| Trafo merkezi | Tek başına arterden iyi (0,67 / 0,60), ama modeli yalnızca 0,63 → 0,65 iyileştiriyor. Eklenmedi | [docs/14](docs/14_izmir.md) |
| Düzeltme | GES sorgusunda Overpass 413: sadeleştirilmiş il sınırı | `scripts/dogrulama.py` |
| Testler | 2 yeni test, web paketi testi İzmir için de çalışıyor (toplam 83) | `tests/test_iller.py` |

## Aşama 15'te neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Antalya | İlk Akdeniz ili, 20.514 km², ~50 dakikada hazırlandı, web paketi 135 MB. Model ayarı gerekmedi | `web/iller/antalya/` |
| Seralar | WorldCover ve GHSL seraları "yapı" sayıyor: WorldCover yapı alanının ≥%21'i, "yeni yapılaşma"nın ≥%14'ü sera. Tarımda kısıtlı, konutta çok uygun | [docs/15](docs/15_antalya.md) |
| Doğrulama | Konut 0,94 (seralarla şişkin olabilir), tarım 0,91, GES 0,80. Fay ilk kez doğru yönde (0,59): faylar dağda, yapılaşma kıyı ovasında | [docs/15](docs/15_antalya.md) |
| Web ızgarası | Büyük illerde en çok 4 milyon piksel (İzmir 121 m, Antalya 135 m). İzmir'in bellekteki katmanları 470 → ~200 MB. Küçük iller değişmedi | `src/arazi/webharita.py` |
| Testler | 3 yeni test (toplam 87) | `tests/test_iller.py` |

## Aşama 16'da neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Örtü altı tarım | OSM'deki 76.665 sera poligonunun içi yeni sınıf (42, 157 km²). Tarımda tam puan, artık "yapı" diye kısıtlı değil | `src/arazi/hazirlik.py` |
| Doğrulama | Seralar yeni yapılaşma hedefinden çıkarıldı (−%14). Konut AUC 0,943 → 0,942: "şişkin" tahmini yanlıştı | [docs/16](docs/16_sera.md) |
| Sınır | Yalnızca OSM'de çizilmiş seralar düzeliyor. Sera konutta ve GES'te hâlâ yüksek puanlı | [docs/16](docs/16_sera.md) |

## Aşama 17'de neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Balıkesir | Üçüncü Marmara ili, TM27, 14.571 km², iki denize kıyı. ~20 dakikada hazırlandı, web paketi 98 MB. Kod değişikliği ve model ayarı gerekmedi | `web/iller/balikesir/` |
| Doğrulama | Konut 0,84, tarım 0,80, GES 0,60 (38 santral) | [docs/17](docs/17_balikesir.md) |
| Fay | Yeni yapılaşmanın %53'ü faya 5 km'den yakın (alanın %32'si). Altı ilin karşılaştırması: fay yalnızca Antalya'da doğru yönde | [docs/17](docs/17_balikesir.md) |
| Testler | 2 yeni test (toplam 90) | `tests/test_iller.py` |

## Aşama 18'de neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Çalışma alanı | Historic Triangle: Williamsburg, James City County, York County (814 km², UTM 18K). OSM'de üç sınırın birleşimi | `src/arazi/iller.toml` |
| Genelleştirme | Batı Yarıküre pafta adları, UTM dilimi, ülke alanı, birden fazla sınır, suya taşan ilçe, boş fay katmanı | `src/arazi/hazirlik.py`, `iller.py` |
| Yasal kısıtlar | Fay kriteri yok. Orman kısıtı kapalı (Türkiye'de Orman Kanunu, ABD'de orman özel mülk: konutta kısıtlı alan %87 → %30). Kıyı tamponu 30 m, nehirler dahil | [docs/18](docs/18_williamsburg.md) |
| Doğrulama | Konut 0,71 (en düşük: alanın %79'u düz, model ayırt edemiyor), tarım 0,44 (ters: "çayır" burada banliyö çimi), taşkın kriteri yanlış ölçü | [docs/18](docs/18_williamsburg.md) |
| Testler | 3 yeni test (toplam 94) | `tests/test_iller.py` |

## Aşama 19'da neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Veri | FEMA taşkın bölgeleri (100 yıllık, kıyı dalga, 500 yıllık), Esri'nin barındırdığı kopyadan, önbellekli | `src/arazi/hazirlik.py` |
| Kriter | `model.taskin = "fema"`: taşkın kriteri HAND yerine FEMA bölgesini puanlar (dışında 1, 500 yıllık 0,5, 100 yıllık ve VE 0) | `src/arazi/mcda.py`, `iller.toml` |
| Doğrulama | Konut 0,71 → 0,83, taşkın kriteri 0,37 → 0,54, öğrenilen taşkın ağırlığı %0 → %12, GES 0,56 → 0,63. Merchants Square 77 → 96 | [docs/19](docs/19_fema.md) |
| Testler | 1 yeni test (toplam 95) | `tests/test_iller.py` |

## Aşama 20'de neler yapıldı?

| Adım | Ne yapıldı | Ayrıntı |
|---|---|---|
| Kısıt | Colonial Williamsburg tarihi bölgesi (0,75 km²) kısıt oldu: OSM'de korunan alan değil müze olarak etiketli, il ayarı `tarihi_alanlar` ile OSM kimliğinden ekleniyor. Kısıt kodu 4, raporda "tarihi koruma bölgesi" | [docs/20](docs/20_tarihi_bolge.md) |
| Düzeltme | "Colonial Williamsburg" referans noktası aslında bölgenin batısındaki Merchants Square'e düşüyordu | [docs/20](docs/20_tarihi_bolge.md) |
| Testler | 1 yeni test (toplam 96) | `tests/test_iller.py` |

Her aşama önce **QGIS'te elle**, sonra **Python'da kodla** yapılır. Notlar `docs/`, kodlar `notebooks/` altındadır.

## Kurulum

[uv](https://docs.astral.sh/uv/) gerekir.

```bash
uv sync
uv run jupyter lab
```

## Klasör yapısı

```
data/<il>/raw/        il sınırı (git'e girmez)
data/<il>/processed/  30 m'lik model katmanları (git'e girmez)
data/ortak/           iller arası paylaşılan ham veri: DEM paftaları, fay veritabanı, GHSL karoları
notebooks/            aşama aşama analiz notebook'ları (Kocaeli)
src/arazi/            model, sorgu, veri hazırlama (hazirlik.py), il tanımları (iller.toml)
docs/                 aşama notları ve öğrenilenler
outputs/maps/         sonuç haritaları (seçilen PNG'ler repoya girer)
web/app.py            Streamlit uygulaması
web/iller/<il>/       ilin küçültülmüş veri paketi, harita katmanları, doğrulama sonucu, öğrenilen ağırlıklar
scripts/              il hazırlama, web paketi, doğrulama + ağırlık öğrenme, toprak verisi
tests/                pytest testleri (GitHub Actions'ta her push'ta çalışır)
```

## Veri kaynakları

| Veri | Kaynak | Lisans |
|---|---|---|
| Yollar, POI, su yolları, idari sınırlar | OpenStreetMap | ODbL |
| Sayısal yükseklik modeli | Copernicus GLO-30 DEM | Copernicus lisansı |
| Arazi örtüsü | ESA WorldCover 2021 | CC BY 4.0 |
| Diri faylar | GEM Global Active Faults | CC BY-SA 4.0 |
| Yapılaşma 2000 ve 2020 (doğrulama) | GHSL GHS-BUILT-S R2023A, AB Ortak Araştırma Merkezi | CC BY 4.0 |
| Toprak özellikleri (deney) | SoilGrids 2.0, ISRIC | CC BY 4.0 |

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

## Lisans

Kod [MIT](LICENSE) lisansıyla dağıtılır. Üçüncü taraf veri, görsel ve kütüphaneler kendi lisanslarına tabidir.
