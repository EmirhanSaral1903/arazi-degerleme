# Aşama 8 – Modelin doğrulanması ve en uygun alanları bulma

## Amaç

1. **Doğrulama:** Ağırlıklar uzman görüşü (AHP). Model gerçekte olan bir şeyi tahmin edebiliyor mu?
   Modele girmemiş bağımsız veriyle ölçmek.
2. **Yer seçimi:** "Bu nokta ne kadar uygun?" sorusunu tersine çevirmek: "Nereye yapmalıyım?"
   Puanı yüksek, yeterince büyük ve toplu alanları otomatik bulmak.

## 1. Doğrulama

### Fikir

Aşama 5'teki doğrulama modeli **bugünkü** yapılaşmış alanla karşılaştırıyordu. Bu bir tutarlılık sınamasıdır, tahmin
değil: Yol, okul ve market zaten yerleşimin olduğu yerde. Daha güçlü bir sınama **zamansal** olandır:

> 2000'de boş olan yerlerden hangileri 2020'ye kadar yapılaştı? Model bu yerlere, boş kalan yerlerden daha yüksek
> puan veriyor mu?

Bunun için iki dönemi olan, bağımsız ve tutarlı bir yapılaşma verisi gerekiyor:
**GHSL GHS-BUILT-S R2023A** (AB Ortak Araştırma Merkezi). 100 m'lik her hücredeki yapı taban alanı (m²), 1975–2030
arası 5 yılda bir. Kocaeli tek bir karoya (R5_C21) düşüyor.

### Veriyi indirme

```bash
mkdir -p data/raw/ghsl && cd data/raw/ghsl
B=https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A
for E in 2000 2020; do
  N=GHS_BUILT_S_E${E}_GLOBE_R2023A_54009_100_V1_0_R5_C21
  curl -O $B/GHS_BUILT_S_E${E}_GLOBE_R2023A_54009_100/V1-0/tiles/$N.zip && unzip -o $N.zip -d e$E
done
cd ../../..
uv run python scripts/dogrulama.py
```

Karo numarası: Mollweide (ESRI:54009) koordinatından `sütun = (x + 18.041.000) // 1.000.000 + 1`,
`satır = (9.000.000 − y) // 1.000.000 + 1`. Kocaeli'nin iki köşesi de R5_C21'e düşüyor.

Betik GHSL'yi 30 m'lik model ızgarasına (TM30) taşır, ölçüleri hesaplar ve
`web/katmanlar/dogrulama.json` (web arayüzündeki ✅ Doğrulama sekmesi) ile `docs/img/dogrulama.png`'yi yazar.
Ham veri repoya girmez, JSON girer. Böylece web arayüzü ve testler GHSL'siz çalışır.

### Tanımlar

| | Konut | Tarım | GES |
|---|---|---|---|
| **Olay (hedef)** | 2000'de hücrenin <%5'i, 2020'de ≥%20'si yapı (ve en az 20 puan artış) | WorldCover tarım arazisi | OSM güneş santrali poligonu |
| **Karşıt** | 2020'de hâlâ <%5 yapı | Çayır/mera, çalılık, çıplak arazi | Kısıtsız diğer bütün pikseller |
| **Dışarıda** | Su, korunan alan, kıyı şeridi. 2000'de zaten yapılı yerler. %5–20 arası belirsizler | Orman, yapı, su | Yapı üstündeki çatı GES'leri |
| **Model** | Arazi örtüsü kriteri çıkarıldı, kalan ağırlıklar toplamı 1 olacak şekilde ölçeklendi. Kısıt uygulanmadı | aynı | aynı |

**Arazi örtüsü neden çıkarıldı?** WorldCover 2021'deki "yapılaşmış alan" sınıfı, 2000–2020 arasında yapılaşan yerleri
zaten içeriyor. Model bu kriterle "bugün yapı olan yer konuta uygundur" diyerek cevabı kopyalardı. Konuttaki orman kısıtı
da aynı nedenle (bugünkü arazi örtüsünden geliyor) kullanılmadı.

### Ölçüler

- **AUC:** Rastgele seçilen bir olay pikselinin rastgele seçilen bir karşıt pikselden yüksek puan alma olasılığı.
  0,5 yazı tura, 1 kusursuz. Yaygın yorum: 0,7 kabul edilebilir, 0,8 iyi, 0,9 çok iyi. Mann–Whitney U'dan hesaplanır
  (`dogrulama.auc`), 3,4 milyon pikselde bir saniyenin altında.
- **Yakalama:** Modelin en yüksek puan verdiği %X'lik alan, olayların yüzde kaçını içeriyor? Rastgele seçimde %X.
- **Sıklık oranı:** Sınıfın olaylardaki payı / alandaki payı. 1'den büyükse olaylar o sınıfta yoğun.
- **Kriter AUC'si:** Her kriter tek başına. 0,5'in altı, kriterin gerçekte **ters** çalıştığını gösterir.

### Sonuçlar

![Doğrulama](img/dogrulama.png)

| Senaryo | AUC | En iyi %20'lik alanın yakaladığı | Olay sayısı |
|---|---|---|---|
| **Konut** (2000–2020 yapılaşması) | **0,80** iyi | %56 | 17.869 piksel (1.608 ha) |
| **Tarım** (bugünkü tarım arazisi) | 0,64 orta | %26 | 353.059 piksel |
| **GES** (OSM güneş santralleri) | 0,89 | %86 | 66 piksel (~6 ha) |

**Konut:**

- 2000–2020'de yapılaşan arazinin **%91'i** modelin *uygun* veya *çok uygun* dediği yerlerde. Bu iki sınıf boş arazinin %50'si.
  *Çok uygun* sınıfında yapılaşma alan payının **3,9 katı** yoğun.
- **Faya uzaklık ters çalışıyor** (tek başına AUC **0,23**). Faya 5 km'den yakın bant boş arazinin %9'u, ama yeni
  yapılaşmanın %35'i orada. Kocaeli 1999 depreminden sonra da sanayi ve ulaşım koridoru boyunca, fay hattının hemen yanında
  büyümüş. Bu modelin hatası değil: Model *olması gerekeni* söylüyor, gerçek *olanı* gösteriyor. Aradaki fark, 1999'dan
  sonraki 20 yılda riskin yer seçimine yeterince yansımadığını gösteriyor.
- En güçlü kriterler: hastaneye süre (0,93), okul ve markete yakınlık (0,92), merkeze yakınlık (0,91), eğim (0,82).
- **Zamansal sızıntı:** Yol, okul, market, hastane katmanları OSM'nin **bugünkü** halinden. Bir kısmı yapılaşmadan *sonra*
  gelmiş olabilir (önce konut, sonra market). Bu, AUC'yi biraz iyimser yapar. Sızıntısız kriterlerle (eğim, fay, taşkın)
  AUC 0,60, ama bunun düşük olmasının asıl nedeni yukarıdaki ters çalışan fay kriteri.

**Tarım:** AUC 0,64. Tek başına anlamlı ayıran kriter eğim (0,65). Yol, pazar ve fay neredeyse yazı tura (~0,5).
Çiftçinin yer seçimini model kriterleri dışındaki şeyler (toprak, su, miras, mülkiyet) belirliyor. Hedef bugünkü durum
olduğu için bu bir tahmin değil, tutarlılık sınaması. Toprak verisi Aşama 9'da denendi ve işe yaramadı ([docs/09](09_veri_agirliklari_ve_toprak.md)).

**GES:** AUC 0,89, ama örnek çok küçük: OSM'de Kocaeli'de 27 güneş paneli poligonu var, çoğu fabrika çatısında.
Arazi tipi olanlar yalnızca ~6 ha. Sonuç kesin değil, yön gösterir.

### Sınırlar

- GHSL uydu görüntüsünden üretilmiş bir model çıktısı, hatasız değil. 100 m'lik hücreler 30 m'ye *nearest* ile taşındı.
- "Yapılaşma" konut, sanayi ve altyapıyı birlikte içerir. Konut modeli sanayiyi tahmin etmeye çalışmıyor.
- Doğrulama varsayılan ağırlıklarla yapıldı. Web arayüzünde ağırlık değiştirmek doğrulama sonucunu değiştirmez.

## 2. En uygun alanları bulma

### Algoritma (`src/arazi/yer_bul.py`)

```
puan ≥ eşik            → ikili maske (ilçe seçildiyse yalnız o ilçe)
morfolojik açma (3×3)  → 3 pikselden dar şerit ve çıkıntılar atılır
bağlantılı bileşenler  → her bitişik grup bir aday alan (4-komşuluk)
alan ≥ en küçük alan   → küçükler elenir
sırala                 → ortalama puan (eşitlikte alan) veya alan
poligonlaştır          → rasterio.features.shapes, WGS84'e dönüştür
```

- **Neden açma?** Yalnızca eşik ve bağlantılı bileşen kullanınca, yol kenarı boyunca 1 piksel genişliğinde kilometrelerce
  uzanan şeritler "büyük alan" çıkıyordu. 3×3 kare şablon dikdörtgenleri olduğu gibi bırakır, 3 pikselden (~180 m) dar
  her şeyi atar. İlk denemede artı (+) biçimli şablon kullanılmıştı, karelerin köşelerini de kırptığı (16 ha → 12 ha)
  testte yakalandı.
- **Alan hesabı:** Web arayüzü 80 m'lik Web Mercator ızgarasını kullanır. Web Mercator'da yerdeki boy `cos(enlem)` kadar
  küçülür, Kocaeli'de 80 m'lik piksel yerde ~60 m. Her satırın piksel alanı `80² × cos²(enlem)` ile ayrı hesaplanır.
  Düz `80 × 80` alınsaydı alanlar ~%75 büyük çıkardı.
- **Hız:** İl genelinde (1,8 milyon piksel) ~0,1 sn. Ağırlık değişince puan haritası yeniden hesaplanır, arama yine anlık.

### Örnek (konut, eşik 80, en az 10 ha)

| Sıralama | 1 | 2 | 3 |
|---|---|---|---|
| **Ortalama puan** | Çayırova, 374 ha, 94 | Çayırova, 16 ha, 92 | Kandıra, 11 ha, 91 |
| **Büyüklük** | Gebze, 991 ha, 90 | Gebze, 879 ha, 88 | Dilovası, 608 ha, 87 |

Açma, büyük alanları birbirine bağlayan 1–2 piksellik "boyunları" da keser. Artı (+) şablonlu ilk denemede Gebze–Darıca arasında
3.204 ha'lık tek bir bölge çıkıyordu. Gerçekte bunlar ayrı alanlardır, açmayla 991 ve 879 ha'lık iki alana ayrıldı.

Bulunan bir alanın 📋 düğmesi o poligonun parsel raporunu açar. Parsel raporu 30 m'lik asıl veriden hesaplanır ve
kısıtlı pikselleri de (puan 0) ortalamaya katar. Bu yüzden bulunan alanın puanından birkaç puan düşük çıkabilir
(Çayırova'daki 374 ha'lık alan: 94 → 90, alanın %4'ü kısıtlı).

## Testler

- `tests/test_dogrulama.py`: AUC uç durumları (kusursuz 1, ters 0, eşit puan 0,5, rastgele ≈ 0,5), yakalama ve sıklık oranı,
  arazi örtüsü çıkarılınca ağırlıkların yeniden ölçeklenmesi, repodaki `dogrulama.json`'un yapısı.
- `tests/test_yer_bul.py`: oyuncak raster ile sıralama, en küçük alan, eşik, ilçe filtresi, şerit temizleme,
  Web Mercator piksel alanı, gerçek veride konut alanları.

## Öğrendiklerim

- Doğrulamada en zor iş ölçü değil, **hedefi** seçmek: Hedef modelin bir girdisiyle bağlantılıysa (bugünkü arazi örtüsü)
  yüksek AUC hiçbir şey kanıtlamaz.
- Düşük bir kriter AUC'si her zaman model hatası değildir. Faya uzaklık, gerçeğin "iyi"den saptığı yeri gösteriyor.
- Web Mercator'da alan ölçmek tuzak: Piksel ekranda kare, yerde değil.
