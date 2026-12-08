# Aşama 15 – Antalya

İlk Akdeniz ili ve şimdiye kadarki en büyük il (20.514 km², Kocaeli'nin 6 katı). Model ayarı yok, varsayılan model.

```bash
uv run python scripts/il_hazirla.py antalya --dogrulama
```

~50 dakika: sınır 7 dk, vektör 5 dk, DEM 13 dk (8 pafta), mesafe 6 dk, risk 5 dk, web paketi ve doğrulama ~15 dk.
İlk denemede Overpass yansısı (`maps.mail.ru`) birkaç dakika erişilemedi, ikinci denemede geçti.

## Veri

| | Kocaeli | İzmir | **Antalya** |
|---|---|---|---|
| Kara alanı | 3.431 km² | 11.969 km² | **20.514 km²** |
| İlçe | 12 | 30 | 19 |
| Izgara (30 m, genişlik × yükseklik) | 2913 × 2549 | 6614 × 5821 | 10073 × 4987 |
| Medyan eğim | %16 | %18 | %28 |
| Yapılaşmış alanda eğim p50 / p90 | %7 / %19 | %5 / %18 | %3 / %12 |
| Hastane / medyan sürüş | 45 / 20 dk | 98 / 20 dk | 72 / **33 dk** |
| Kısıtlı alan (su, korunan, kıyı) | 79 km² | 279 km² | **2.578 km²** |
| WorldCover: ağaç / tarım / çayır / yapı | %61 / %9 / %20 / – | %48 / %16 / %23 / %4,5 | %50 / %8 / %29 / %2,6 |
| Web paketi | 28 MB | 96 MB | **135 MB** (en büyük dosya 27 MB) |

- **İki ayrı il:** Toroslar'ın dik ve ormanlık yamaçları (medyan eğim %28) ile kıyıdaki düz ovalar (Antalya, Aksu,
  Serik, Manavgat, Kumluca, Finike). Yapılaşma neredeyse tamamen ovalarda: Yapılaşmış alanın medyan eğimi %3.
- **Korunan alan çok:** Milli parklar (Köprülü Kanyon, Olimpos-Beydağları, Termessos ...) ilin %12'si.
- **Sürüş süresi:** Medyan 33 dk, şimdiye kadarki en uzun. Dağlık iç kesimde hastane az.

## Bulgu: Seralar "yapılaşmış alan" görünüyor

Antalya Türkiye'nin örtü altı tarımının merkezi (Kumluca, Finike, Demre, Serik, Aksu). OSM'de 613 sera alanı ve
76.064 sera binası kayıtlı. İçlerindeki WorldCover sınıfları:

| OSM | Alan | Ağaç | Çayır | Tarım | **Yapı** |
|---|---|---|---|---|---|
| Sera binası (building=greenhouse) | 12.495 ha | %14 | %7 | %4 | **%73** |
| Sera alanı (landuse=greenhouse_horticulture) | 3.880 ha | %11 | %8 | %6 | **%74** |
| Tarla (farmland) | 6.402 ha | %7 | %13 | **%75** | %2 |
| Meyve bahçesi (orchard, narenciye) | 7.334 ha | **%77** | %8 | %10 | %2 |

Sera plastik ya da cam bir örtü: Uydudan bakınca çatı gibi görünüyor. WorldCover'ın "yapılaşmış alan" sınıfının en
az **%21'i** aslında sera (OSM eksik olabileceği için alt sınır).

Etkileri:

1. **Tarım:** Seralar "mevcut yapı" diye tarımda kısıtlı. İlin en yoğun tarımı tarım senaryosunun dışında.
2. **Konut:** Seralar konutta "yapılaşmış alan" puanı (en yüksek) alıyor. Kumluca'daki bir sera alanı konut için
   98 puan (çok uygun).
3. **Doğrulama:** GHSL de seraları yapı sayıyor: Seraların %76'sında GHSL 2020 yapı oranı "yeni yapılaşma" eşiğinin
   üstünde. Konut doğrulamasında "2000–2020 yeni yapılaşma" diye sayılan alanın en az **%14'ü sera**. Konut AUC'si
   (0,94) kısmen sera genişlemesini ölçüyor. Seralar düz kıyı ovalarında, modelin sevdiği yerlerde. Yani AUC muhtemelen
   biraz şişkin.

Narenciye bahçeleri de Trabzon'daki fındık ve İzmir'deki zeytin gibi "ağaç" (%77). Tarla doğru görünüyor (%75).

**Olası düzeltme:** Aşama 13'teki ağaç tarımı gibi il ayarı: OSM sera poligonlarının içindeki WorldCover yapı
pikselleri yeni bir sınıfa ("örtü altı tarım") çevrilir. Tarımda yüksek puan, konutta orta puan alır. Doğrulamada
sera pikselleri yeni yapılaşma hedefinden çıkarılır. Bu bir model kararı, henüz yapılmadı.

## Referans noktalar

| Yer | Konut | Tarım | GES | Not |
|---|---|---|---|---|
| Aksu ovası (36,93 K, 30,83 D) | **89** | Kısıtlı (yapı) | Kısıtlı (yapı) | eğim %0, faya 17,5 km |
| Kumluca seraları (36,37 K, 30,29 D) | 98 | Kısıtlı ("yapı") | Kısıtlı ("yapı") | sera, WorldCover'da yapı |
| Alanya (36,55 K, 32,00 D) | 72 | Kısıtlı (yapı) | Kısıtlı (yapı) | eğim %15 |
| Elmalı yaylası (36,74 K, 29,93 D) | 51 | 63 | 71 | çayır, faya 3,3 km |

## Doğrulama

| | Kocaeli | Sakarya | Trabzon | İzmir | **Antalya** |
|---|---|---|---|---|---|
| Konut AUC | 0,80 | 0,83 | 0,96 | 0,82 | **0,94** (seralarla şişkin olabilir) |
| Yeni yapılaşma | 1.608 ha | 918 ha | 207 ha | 2.390 ha | 2.360 ha |
| Doğal kriterlerle AUC | 0,60 | 0,73 | 0,87 | 0,71 | 0,87 |
| **Fay tek başına** | 0,23 | 0,50 | 0,50 | 0,40 | **0,59** |
| Faya ≤ 5 km: alandaki / yeni yapılaşmadaki pay | %9 / %35 | %30 / %24 | – | %39 / %56 | %29 / **%15** |
| Taşkın tek başına | 0,40 | 0,38 | 0,56 | 0,40 | 0,34 |
| Tarım AUC | 0,64 | 0,69 | 0,55 | 0,86 | **0,91** |
| GES AUC (olay) | 0,89 (66 px) | – | 0,83 (46 px) | 0,63 (4.851 px) | **0,80 (1.776 px)** |

### Fay ilk kez doğru yönde

Beş ilin ilkinde yapılaşma faydan **uzaklaşmış**: Faya 5 km'den yakın bant arazinin %29'u, yeni yapılaşmanın
yalnızca %15'i. Veriden öğrenilen ağırlıklar faya ilk kez anlamlı ağırlık veriyor (%15, diğer illerde 0–4).
Sebep muhtemelen deprem bilinci değil coğrafya: Antalya'nın diri fayları iç kesimde, dağlarda (Burdur–Fethiye
zonu, Elmalı). Yapılaşma kıyı ovasında. Kocaeli ve İzmir'de ise ovalar fayların açtığı çöküntüler.

Bu, öğrenilen ağırlıkların neden ile özgü olduğunu bir kez daha gösteriyor: "Fay önemli mi?" sorusunun verideki
cevabı, fayın ovayla aynı yerde olup olmamasına bağlı.

### Tarım ve GES

- **Tarım 0,91**, beş ilin en yükseği: Tarla tarımı düz ovalarda, model eğime en çok ağırlığı veriyor (veri: eğim %44).
- **GES 0,80**, 96 santral (~160 ha). İzmir'deki (0,63) kadar zayıf değil. Antalya'da santraller düz alanlarda
  (eğim tek başına 0,79), İzmir'de yamaçlarda da kurulmuş. Güneye bakış tek başına etkisiz (0,51).

## Büyük iller için web ızgarası

Uygulama, kullanıcı ağırlıkları değiştirince haritayı anlık hesaplıyor. Bunun için ilin bütün katmanlarını Web
Mercator ızgarasında (80 m) bellekte tutuyor. Bu küçük illerde 100–125 MB, ama İzmir'de 470 MB'tı. Antalya'da
~600 MB olurdu. Streamlit Community Cloud'un bellek sınırı ~2,7 GB ve uygulama 3 ile kadar önbellekte tutuyor.

Çözüm: `webharita.web_izgarasi` ızgarayı en çok 4 milyon piksel olacak şekilde kabalaştırıyor (`WEB_EN_COK`).

| İl | Piksel | Izgara | Bellek (katmanlar) |
|---|---|---|---|
| Kocaeli, Sakarya, Trabzon | 80 m | değişmedi | 96–125 MB |
| İzmir | 121 m | 2119 × 1863 | ~200 MB (önce 470) |
| Antalya | 135 m | 2816 × 1418 | ~210 MB |

Hazır harita PNG'leri de bu ızgarada üretiliyor. Küçük illerin PNG'leri byte byte aynı kaldı, İzmir'inkiler yeniden
üretildi. Nokta ve parsel sorgusu bundan etkilenmiyor: 30 m'lik dosyalardan okuyor.

## Testler

`tests/test_iller.py`'ye 3 test (web paketinin tamlık testi Antalya için de çalışıyor, toplam 87): Aksu ve Kumluca
referansları (seranın bilinen sorunu dahil), doğrulamanın yapısı (fayın doğru yönde olması), büyük ilde web
ızgarasının kabalaşıp küçük ilde 80 m kalması.

## Sıradaki

- **Sera sınıfı:** OSM sera poligonlarıyla "örtü altı tarım" sınıfı ve doğrulamada seraların hedeften çıkarılması.
- **Yeni iller:** İç Anadolu (ör. Konya, Ankara), Doğu ve Güneydoğu Anadolu.
