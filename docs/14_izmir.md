# Aşama 14 – İzmir

İlk Ege ili, TM27 dilimindeki (EPSG:5253) ilk il ve şimdiye kadarki en büyük il. Model ayarı yok: Marmara için kurulan
varsayılan model olduğu gibi kullanıldı (Aşama 13'teki gibi ile özgü ayar gerekip gerekmediğini görmek için).

```bash
uv run python scripts/il_hazirla.py izmir --dogrulama
```

~25 dakika: vektör 5 dk, DEM 9 dk (9 pafta), mesafe 4 dk, risk 2 dk, doğrulama 4 dk. Bir düzeltme gerekti (aşağıda).

## Veri

| | Kocaeli | Trabzon | **İzmir** |
|---|---|---|---|
| Kara alanı | 3.431 km² | 4.669 km² | **11.969 km²** |
| İlçe | 12 | 18 | 30 |
| Izgara (30 m, genişlik × yükseklik) | 2913 × 2549 | 3911 × 2182 | 6614 × 5821 |
| Medyan eğim | %16 | %47 | %18 |
| Yapılaşmış alanda eğim p50 / p90 | %7 / %19 | %13 / %33 | %5 / %18 |
| Hastane / medyan sürüş | 45 / 20 dk | 20 / 23 dk | 98 / 20 dk |
| En yakın diri fay (medyan) | 16 km | 45 km | **6 km** |
| Faya ≤ 2 km alan | 155 km² | 0 | **1.910 km²** |
| WorldCover: ağaç / tarım / çayır | %61 / %9 / %20 | %72 / %0,1 / %26 | %48 / %16 / %23 |
| Web paketi | 28 MB | 43 MB | **96 MB** |

- **Eğim Marmara'ya benziyor:** Yapılaşmış alanın eğimi Kocaeli'yle neredeyse aynı. Trabzon'daki gibi eşik ayarı
  gerekmedi.
- **Fay her yerde:** İzmir graben havzalarında (Gediz, Küçük Menderes, Bakırçay) kurulu. Havzaları sınırlayan faylar
  ovaların kenarından geçiyor. İlin %39'u faya 5 km'den yakın.
- **Boyut:** Web paketi 96 MB, en büyük dosya 15 MB (bakı). GitHub'ın 100 MB'lık dosya sınırının çok altında.
  Uygulama özel ağırlıklı haritalar için katmanları web ızgarasında bellekte tutuyor: 80 m'de 9 milyon piksel,
  ~470 MB (Kocaeli 96 MB). Aşama 15'te büyük illerde ızgara kabalaştırıldı (İzmir 121 m, ~200 MB), bkz.
  [docs/15](15_antalya.md).

## Arazi örtüsü: tarla doğru, bahçe yine "ağaç"

Trabzon'daki fındık sorunu ([docs/12](12_trabzon.md)) İzmir'de de var mı? OSM'deki tarım poligonlarının içindeki
WorldCover sınıfları:

| OSM | Poligon | Alan | Ağaç | Çayır | Tarım |
|---|---|---|---|---|---|
| Tarla (farmland) | 1.163 | 25.500 ha | %7 | %10 | **%81** |
| Meyve bahçesi (orchard, çoğu zeytin) | 930 | 2.200 ha | **%63** | %20 | %13 |
| Bağ (vineyard) | 84 | 150 ha | %9 | %31 | %26 |

Tarla tarımı uydu verisinde doğru görünüyor: Tarım arazisi ilin %16'sı. Zeytinlik ve meyve bahçeleri ise Trabzon'daki
fındık gibi ağaç örtüsü sayılıyor, yani tarım senaryosunda orman kısıtına giriyor. Ama Trabzon'daki yükseklik kuralı
burada işe yaramaz: Bahçelerin medyan yüksekliği 30 m, ormanlarla aynı ovalara ve yamaçlara dağılmış. Zeytinliği
ormandan ayırmak için gerçek bir bahçe haritası gerekiyor. Şimdilik ayar yapılmadı.

## Referans noktalar

| Yer | Konut | Tarım | GES | Not |
|---|---|---|---|---|
| Torbalı ovası (38,165 K, 27,360 D) | **90** | Kısıtlı (yapı) | Kısıtlı (yapı) | eğim %2, faya 9 km |
| Bergama (39,12 K, 27,18 D) | 76 | Kısıtlı (yapı) | Kısıtlı (yapı) | dereye 280 m, dereden 5 m yüksekte |
| Karaburun kıyısı (38,64 K, 26,52 D) | 70 | 99 | 77 | düz tarla, faya 3,3 km |

## Doğrulama

| | Kocaeli | Sakarya | Trabzon | **İzmir** |
|---|---|---|---|---|
| Konut AUC | 0,80 | 0,83 | 0,96 | **0,82** |
| Yeni yapılaşma | 1.608 ha | 918 ha | 207 ha | **2.390 ha** |
| Doğal kriterlerle AUC | 0,60 | 0,73 | 0,87 | 0,71 |
| Fay tek başına | 0,23 | 0,50 | 0,50 | **0,40** (ters) |
| Taşkın tek başına | 0,40 | 0,38 | 0,56 | **0,40** (ters) |
| Faya ≤ 5 km: alandaki / yeni yapılaşmadaki pay | %9 / %35 | %30 / %24 | – | %39 / %56 |
| Tarım AUC | 0,64 | 0,69 | 0,55 | **0,86** |
| GES AUC (olay) | 0,89 (66 px) | – | 0,83 (46 px) | **0,63 (4.851 px)** |

### Fay ters çalışıyor, taşkın her yerde ters

Kocaeli'deki durum İzmir'de de var: Yapılaşma faya yakın yerlerde büyümüş (yeni yapılaşmanın %56'sı faya 5 km'den
yakın, alanın %39'u). Sebep aynı: Yerleşime uygun düz ovalar fayların açtığı graben havzaları. Taşkın da ters: Yeni
yapılaşma dere kenarındaki alçak ovalarda (Gediz ve Küçük Menderes ovaları). Bu İzmir'e özgü değil: Taşkın kriteri
Kocaeli (0,40) ve Sakarya'da (0,38) da tersti, yalnızca Trabzon'da hafifçe doğru yönde (0,56). Model ikisini de cezalandırıyor, geçmiş
yapılaşma ikisini de görmezden gelmiş. Bu modelin hatası değil, "nereye yapılmalı" ile "nereye yapıldı" arasındaki
fark. Veriden öğrenilen ağırlıklar ikisine de ~0 veriyor (fay %0, taşkın %3), en çok hastaneye süreye (%33),
eğime (%27) ve okul/markete (%25).

### GES: ilk gerçek sınama ve zayıf sonuç

Önceki illerde GES doğrulaması 46–66 piksellikti, yalnızca yön gösteriyordu. İzmir'de OSM'de 783 güneş santrali
poligonu var (~450 ha). Sonuç: AUC **0,63**. Hiçbir kriter tek başına iyi ayırmıyor (eğim 0,54, güneye bakış 0,62,
artere yakınlık 0,61).

Model "düz, güneye bakan, yola yakın açık arazi" arıyor. Gerçek santraller başka bir mantıkla yer seçmiş görünüyor:
arazi fiyatı, trafo merkezine yakınlık (modelde yok, yalnızca yol var), lisans ve kamulaştırma. Önceki illerdeki
yüksek AUC'ler (0,83–0,89) çok küçük örnekten geliyordu. İzmir sonucu daha güvenilir ve modelin GES senaryosunun
zayıf olduğunu gösteriyor.

### Trafo merkezi denemesi: küçük kazanç, eklenmedi

Santraller şebekeye yoldan değil trafo merkezinden bağlanıyor. OSM'de İzmir ve 20 km çevresinde 245 trafo merkezi
var (102'si 154 kV, 15'i 400 kV, yarısının gerilimi yazılmamış). Hiçbiri bir GES poligonunun içinde değil, yani
santralin kendi trafosu sonucu kopyalamıyor.

| | AUC |
|---|---|
| Artere (otoyol, devlet yolu) yakınlık, tek başına | 0,60 |
| Trafo merkezine yakınlık, tek başına (bütün trafolar) | 0,67 |
| Trafo merkezine yakınlık, yalnızca iletim (≥154 kV) | 0,65 |
| GES modeli, bugünkü hali | 0,628 |
| GES modeli, arter yerine trafo (1–10 km) | 0,640 |
| GES modeli, arter + trafo (2–15 km) | **0,649** |

Santrallerin medyan trafo uzaklığı 5,6 km, diğer arazinin 7,4 km. Trafo arterden daha iyi bir gösterge, ama modeli
yalnızca 0,02 iyileştiriyor. Dört ilin verisine yeni bir katman eklemeye değmedi.

Santrallerin asıl ortak özelliği **arazi örtüsü**: GES piksellerinin %65'i çayır, %15'i çıplak arazi. Eğimleri
diğer arazininkine yakın (medyan %15, diğerleri %18). Arazi örtüsü kriteri doğrulamada çıkarılıyor, çünkü WorldCover
2021 santrallerin kurulduğu sonraki hali gösteriyor olabilir. Yani modelin sınanabilen kısmı (eğim, bakı, şebeke)
santrallerin yerini zayıf açıklıyor. Gerisi muhtemelen modelde olmayan etkenler: arazi fiyatı, mülkiyet, lisans,
şebeke kapasitesi.

## Düzeltme

- **Overpass 413:** Doğrulamadaki GES sorgusu il sınırını tam ayrıntısıyla gönderiyordu. İzmir'in girintili kıyısında
  istek çok büyüdü ("413 Request Entity Too Large"). Veri hazırlamada (Aşama 10) aynı sorun için kullanılan
  sadeleştirilmiş sınır (1 km tampon, 200 m sadeleştirme) burada da kullanılıyor.

## Testler

`tests/test_iller.py`'ye 2 test (web paketinin tamlık testi İzmir için kendiliğinden çalışıyor, toplam 83): TM27 ve Torbalı referansı, doğrulamanın yapısı (GES örneğinin
büyüklüğü, fayın ters çalışması).

## Sıradaki

- **GES:** Trafo merkezi denendi, küçük kazanç (yukarıda). Santrallerin kurulmadan önceki arazi örtüsü (ör.
  WorldCover yerine 2015 öncesi bir arazi örtüsü haritası) arazi kriterini dürüstçe sınamayı sağlar.
- **Zeytinlik:** Ağaç örtüsünden ayırmak için bir bahçe haritası.
- **Yeni iller:** Antalya eklendi, bkz. [docs/15](15_antalya.md).
