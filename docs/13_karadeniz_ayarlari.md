# Aşama 13 – İle özgü model ayarları (Karadeniz)

Aşama 12'de Trabzon, Marmara için kurulmuş modelin üç yerde uymadığını gösterdi: eğim eşikleri, fındık bahçelerinin
"orman" görünmesi ve heyelanın modelde olmaması ([docs/12](12_trabzon.md)). Bu aşamada model **il bazında
ayarlanabilir** hale geldi. Trabzon için üç ayar açıldı. Ayarı olmayan Kocaeli ve Sakarya aynı modeli (aynı nesneyi)
kullanmaya devam ediyor: Verileri yeniden üretilmedi, anlık hesaplanan Kocaeli haritalarının repodaki PNG'lerle
piksel piksel aynı olduğu testlerde sınanıyor.

## Ayarlar nerede?

`src/arazi/iller.toml`, ilin bölümünün altında:

```toml
[trabzon.model]
agac_tarimi_en_yuksek = 800  # bu yüksekliğin altındaki ağaç örtüsü "ağaç tarımı" (fındık, çay)
heyelan = true               # konutta heyelan duyarlılığı kriteri
egim_siniri = { konut = 60 }  # konutta %60'tan dik yer kısıtlı (Aşama 13b)
esikler = { "konut.egim" = [10, 40], "tarim.egim" = [15, 50] }   # Marmara: konut [5, 25], tarım [8, 25]
```

- `arazi.mcda.senaryolar(il)` ilin senaryolarını kurar. `[<il>.model]` yoksa varsayılan model (`SENARYOLAR`) döner,
  aynı nesne. AHP ağırlıkları kriter listesi değişince yeniden hesaplanıyor.
- `arazi.mcda.katmanlar(il)` modelin okuduğu katmanlar: ortak 13 katman ve ilde açılan kriterlerin katmanları
  (Trabzon'da `heyelan.tif`).
- Sorgu, web paketi, doğrulama ve web arayüzü bu iki fonksiyonu kullanıyor. Arayüzde ilin ayarları kenar çubuğunda
  "🏔️ Trabzon için model ayarları" altında listeleniyor.
- Varsayılan eşikler `VARSAYILAN_ESIKLER`'de. Yanlış yazılan eşik adı sessizce yok sayılmıyor, hata veriyor.

## 1. Eğim eşikleri

| | Varsayılan (Marmara) | Trabzon |
|---|---|---|
| Konut: tam puan / sıfır | %5 / %25 | %10 / %40 |
| Tarım: tam puan / sıfır | %8 / %25 | %15 / %50 |
| GES | %10 / %25 | değişmedi |

Gerekçe: Yapılaşmış alanlarda eğimin dağılımı.

| Yapılaşmış alanda eğim | p50 | p75 | p90 |
|---|---|---|---|
| Kocaeli | %7 | %12 | %19 |
| Sakarya | %3 | %8 | %14 |
| Trabzon | %13 | %22 | %33 |

Kocaeli'de yapıların %90'ı %19'dan düz, eşik %25'te sıfır. Trabzon'da aynı oranı yakalamak için sıfır noktası %40.
Eşik "mühendislik doğrusu" değil, il içinde göreli bir ayrım yapabilmek için seçildi. GES değişmedi: Panel
kurulumunda %25 eğim teknik bir sınır, Karadeniz'de de geçerli.

## 2. Ağaç tarımı (fındık, çay)

WorldCover yeni bir sınıf tanımıyor. Veri hazırlamada (`hazirlik.agac_tarimi`) 800 m'nin altındaki ağaç örtüsü
(kod 10) **ağaç tarımı (kod 41)** yapılıyor:

| Senaryo | Ağaç örtüsü (10) | Ağaç tarımı (41) |
|---|---|---|
| Konut | kısıtlı (orman) | kısıtsız, tarım arazisiyle aynı puan (0,4) |
| Tarım | kısıtlı | kısıtsız, 0,9 (tarım arazisi 1,0) |
| GES | kısıtlı | kısıtsız, tarım arazisiyle aynı puan (0,3) |

**Neden 800 m?** OSM'de Trabzon'da 211 tarım alanı (farmland, ~9.200 ha) ve 804 meyve bahçesi (orchard) poligonu
var. İçlerindeki WorldCover piksellerinin %86'sı ağaç örtüsü, %0'ı tarım arazisi. Bu "tarım alanındaki ağaçların"
%95'i 800 m'nin altında. İlin bütün ağaç örtüsünün ise yalnızca %48'i.

| OSM tarım alanının içindeki ağaç örtüsü | Yükseklik p50 / p90 | Eğim p50 / p90 |
|---|---|---|
| İçinde | 459 / 721 m | %34 / %60 |
| Dışında | 865 / 1.691 m | %52 / %75 |

Eğim iyi bir ayırıcı değil (fındık da dik yamaçta), yükseklik iyi. Sonuç: İlin %34'ü ağaç tarımı, %37,5'i orman.

**Sınırları:** Kaba bir kural. Alçaktaki gerçek ormanlar (ör. Maçka vadisinin tabanı) da ağaç tarımı sayılıyor.
Daha iyisi gerçek bir bahçe haritası olurdu: CORINE 2018 Türkiye'yi kapsıyor ve "meyve bahçeleri" sınıfı var, ama
en küçük haritalama birimi 25 ha, yamaçtaki küçük bahçeler için kaba. Kural yalnızca `agac_tarimi_en_yuksek` tanımlı illerde çalışıyor. Diğer illerde 41 hiç geçmiyor.

## 3. Heyelan

Kaynak: NASA'nın **küresel heyelan duyarlılık haritası** (LHASA, Stanley ve Kirschbaum, 2023 sürümü). Çözünürlüğü
~1 km. Sınıfları 1 (çok düşük) ile 5 (çok yüksek) arasında. Eğim, litoloji, fay yoğunluğu, yol kesimi ve orman
kaybından türetilmiş. İlk kullanımda `data/ortak/heyelan/` altına indiriliyor (33 MB, dünya geneli). 30 m ızgaraya
çift doğrusal yeniden örnekleniyor, kıyıda denize taşan hücreler en yakın kara değeriyle dolduruluyor.

| LHASA sınıfı | 3 orta | 4 yüksek | 5 çok yüksek |
|---|---|---|---|
| Kocaeli | %39 | %17 | %10 |
| Trabzon | %43 | %38 | %18 |

Konut senaryosuna **önem 7** ile girdi (taşkınla aynı). Sınıf 2 ve altı tam puan, 5 sıfır. Yeni ağırlıklar: eğim
%29, fay %20, taşkın %13, **heyelan %13**, yol %8, ... (CR 0,019).

**1 km sorunu:** İlk denemede Yomra'nın düz kıyısı (eğim %4) 4,8/5 duyarlılık aldı. Kıyı şeridi, arkasındaki
yamaçla aynı 1 km'lik hücreye düşüyor. Konut puanı 94'ten 83'e indi. Düzeltme: Düz yerde heyelan olmaz. Kriter
`max(LHASA puanı, eğim puanı)`: Eğim %5'in altında tam puan, %15'e kadar geçiş. Yomra yeniden 95. Raporda
"heyelan duyarlılığı çok yüksek (4,8/5, düz yerde etkisiz)" yazıyor.

**Çifte sayım:** LHASA'nın girdilerinden biri eğim, modelde eğim zaten var. Bu yüzden dik yamaç iki kez ceza
alıyor. Kabul edildi, çünkü heyelan eğimden fazlasını taşıyor (litoloji, yol kesimi). Doğrulamada heyelan tek başına
0,61 AUC veriyor. Veriden öğrenme ise %5 ağırlık veriyor: geçmişteki yapılaşma heyelanı biraz gözetmiş.

## Sonuçlar (Trabzon)

| | Aşama 12 | Aşama 13 |
|---|---|---|
| Konut kısıtlı alan | %72 | %49 (eğim sınırı olmadan %38) |
| Konut: kısıtsız alanda ≥60 puan | %16 | %34 |
| Tarım kısıtlı alan | %73 | %39 |
| Tarım: kısıtsız alanda ≥60 puan | %17 | **%77** |
| Konut doğrulama AUC | 0,96 | 0,96 (kısıtlar doğrulamaya girmiyor) |
| Konut, doğal kriterlerle AUC | 0,83 | 0,87 |
| Tarım doğrulama AUC | 0,92 (yanıltıcı) | **0,55** |
| Tarım doğrulamasında hedef | 7.669 piksel (WorldCover tarım) | 1,77 milyon piksel (tarım + ağaç tarımı) |

| Yer | Konut | Tarım | Not |
|---|---|---|---|
| Yomra kıyısı | 95 | Kısıtlı (yapı) | eğim %4, LHASA 4,8 ama düz |
| Tonya ilçe merkezi | 88 | Kısıtlı (yapı) | eğim %11 |
| Maçka vadisi | 60 | 66 | eğim %57, ağaç tarımı. Aşama 12'de iki senaryoda da kısıtlıydı |
| Maçka, aynı vadide yamaç (40,813 K, 39,610 D) | Kısıtlı (çok dik) | 66 | eğim %71 |

### Tarım doğrulaması düştü: bu iyi bir haber

Aşama 12'de tarım AUC'si 0,92'ydi, ama hedef ilin %0,1'i olan düz kıyı tarlalarıydı. Model onları zaten seviyordu.
Şimdi hedefte fındık bahçeleri de var ve AUC 0,55: Model ağaç tarımını çayır ve meradan **neredeyse ayıramıyor**.
Eğim tek başına 0,40 (ters): Fındık, yaylalardaki çayırlardan daha dik yamaçta. Yani modelin "tarım düz yerde
yapılır" varsayımı fındık için yanlış. Merkeze yakınlık 0,89 ama bu kısmen döngüsel: Ağaç tarımı yükseklikten
türetildi, alçak yerler de merkeze yakın.

Bu, 0,92'den daha dürüst bir sonuç: Doğrulama artık asıl zor soruyu soruyor. Fındık için ayrı bir senaryo (eğimi
ceza değil, belki kısmen tercih olarak gören) ileride düşünülebilir.

### Maçka: telafi edici modelin sınırı

Maçka vadisinde eğim %57, yeni eşikte bile eğim kriteri sıfır (−29 puan). Konut puanı yine de 60, çünkü diğer
kriterler (fay uzak, yol yakın) telafi ediyor. Aşama 12'de burası orman kısıtıyla kapanıyordu. Ağırlıklı doğrusal
kombinasyon (WLC) telafi edicidir: Bir kriterin sıfır olması yeri dışlamaz.

**Çözüm: mutlak eğim sınırı** (`egim_siniri = { konut = 60 }`). Konutta eğimi %60'tan fazla olan yer kısıtlı.
Sınır yapılaşmış alanın eğiminden seçildi:

| | Yapılaşmış alanda eğim p95 / p99 | Yapıların %60'tan dik olanı | İlin %60'tan dik olanı |
|---|---|---|---|
| Kocaeli | %24 / %36 | %0 | %1,8 |
| Sakarya | %18 / %29 | %0 | %3,8 |
| Trabzon | %41 / %58 | %0,7 | %26,7 |

Trabzon'da yapıların %99'u sınırın altında kalıyor, ilin dörtte biri konuta kapanıyor. Maçka'daki %57'lik nokta
sınırın hemen altında, puanı değişmedi. Aynı vadide %71'lik yamaç artık "Kısıtlı: çok dik (eğim sınırı %60)".
Sınır yalnızca konutta. Tarımda fındık zaten dik yamaçta, GES'te eğim %25'te sıfır.

Kocaeli ve Sakarya'ya eklenmedi: Orada bu eğimde yapı yok, zaten eğim kriteri %25'te sıfır. Eklense harita çok az
değişirdi, ama "ayarı olmayan il varsayılan modeli kullanır" ilkesi bozulmasın diye ile özgü bırakıldı.

## Testler

`tests/test_iller.py`'ye 2 yeni test, 2 test güncellendi (toplam 80): Ayarı olmayan illerin varsayılan modeli
kullanması, Trabzon'un ayarları (kriter sırası, eşiğin etkisi, yanlış eşik adında hata), Yomra'da düz yerde heyelan
cezası olmaması, %71'lik yamacın konutta eğim sınırıyla kısıtlanması, Maçka'nın ağaç tarımı sayılması, yeni tarım doğrulamasının yapısı. Web paketinin tamlık testi artık
ilin kendi katman ve senaryo listesini kullanıyor.

## Sıradaki

- **Fındık senaryosu:** Tarımın "düz yer" varsayımı fındığa uymuyor.
- **Taşkın:** Karadeniz'in sık dere ağında HAND eşikleri neredeyse her vadi tabanını işaretliyor (Aşama 12, bulgu 3).
- **Yeni iller:** İzmir eklendi, bkz. [docs/14](14_izmir.md). Sırada Akdeniz, İç Anadolu.
