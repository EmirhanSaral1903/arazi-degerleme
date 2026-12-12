# Aşama 18 – Williamsburg (Virginia, ABD)

Türkiye dışındaki ilk çalışma alanı. Model şimdiye kadar yalnızca Türkiye'de sınanmıştı. Başka bir ülkede çalıştırmak,
Trabzon'un Marmara varsayımlarını ortaya çıkarması gibi, hangi varsayımların Türkiye'ye özgü olduğunu gösteriyor.

## Çalışma alanı: Historic Triangle

Williamsburg bağımsız bir şehir ve yalnızca ~23 km². 30 m'lik ızgarada ~25.000 piksel, 2000–2020 yapılaşması birkaç
yüz piksel olurdu: Doğrulama anlamsızlaşır. Çalışma alanı **Historic Triangle**: Williamsburg ve onu çevreleyen
James City County ile York County. Üçü OSM'den ayrı ayrı indirilip birleştiriliyor.

```toml
[williamsburg]
ad = "Williamsburg"
osm = ["Williamsburg, Virginia, USA", "James City County, Virginia, USA", "York County, Virginia, USA"]
bolge = "Virginia"
ulke = "ABD"
crs = "EPSG:32618"           # WGS84 / UTM 18K

[williamsburg.model]
fay = false
orman_kisiti = false
kiyi_tampon = 30
kiyi_kurali = "kıyı tamponu (Chesapeake Bay koruma kuralı, 30 m)"
kiyi_su = true
```

```bash
uv run python scripts/il_hazirla.py williamsburg --dogrulama
```

~15 dakika. GHSL için yeni bir karo (R5_C12) ve yeni bir DEM paftası (N37 W077) kendiliğinden indi.

## Türkiye'ye özgü varsayımlar

| Varsayım | Türkiye'de | Sorun | Çözüm |
|---|---|---|---|
| WorldCover pafta adı | `N39E027` | Batı boylamı (`W`) hiç düşünülmemişti: Yanlış pafta adı üretirdi | `wc_paftalari` yarıküreye göre `N/S`, `E/W` |
| Koordinat sistemi | TUREF/TM dilimi | Dilim kontrolü yalnızca TM'yi tanıyordu | `ulke` alanı. Türkiye dışında WGS84/UTM (`utm_dilimi`) |
| Çalışma alanı | Tek OSM sınırı (il) | Historic Triangle üç yönetim birimi | `osm` bir liste olabilir, sınırlar birleştiriliyor |
| İlçe süzgeci | Temsil noktası kara alanında | York County'nin yarısı York Nehri ve körfez: Temsil noktası suya düştü, ilçe atıldı | Alanın en az %30'u karadaysa da alınıyor |
| Diri fay | Her ilde var | Virginia'da GEM veritabanında fay yok | `fay = false`: kriter bütün senaryolardan çıkıyor. Boş fay katmanı artık hata vermiyor |
| Kıyı kısıtı | Kıyı Kanunu, 50 m, denize | Chesapeake Bay koruma kuralı 100 ft (~30 m), gelgitli nehir kıyılarını da kapsıyor. OSM kıyı çizgisi James ve York nehirlerine girmiyor: Tampon önce yalnızca 2 km² çıktı | `kiyi_tampon = 30`, `kiyi_su = true` (bütün su yüzeylerine), rapordaki adı `kiyi_kurali`. Tampon 14 km² |
| **Orman kısıtı** | Ormanlar devletin, Orman Kanunu yapılaşmayı yasaklıyor | ABD'de ormanların çoğu özel arazi ve banliyöler ağaç altında. WorldCover onları "ağaç örtüsü" sayıyor: Colonial Williamsburg ve New Town "orman". Konutta alanın **%87'si** kısıtlıydı | `orman_kisiti = false`: Ağaç örtüsü kısıt değil, yalnızca arazi kriterinde düşük puan. Konutta kısıtlı alan %30 |
| Bölge adı | 7 coğrafi bölge | | Türkiye dışında serbest. Arayüzde "Williamsburg (Virginia, ABD)" |

Testler, ayar sistemi ve doğrulama başka hiçbir değişiklik gerektirmedi. Türkiye'deki 6 ilin verisi ve sonuçları
değişmedi.

## Veri

| | Kocaeli | **Historic Triangle** |
|---|---|---|
| Alan | 3.431 km² | **814 km²** (~150 km²'si nehir suyu, bkz. aşağıda) |
| Yönetim birimi | 12 ilçe | Williamsburg, James City County, York County |
| Izgara (30 m) | 2913 × 2549 | 1573 × 1415 |
| Medyan eğim | %16 | **%4** (alanın %79'u %10'dan düz) |
| Yapılaşmış alanda eğim p50 / p90 | %7 / %19 | %4 / %10 |
| Hastane / medyan sürüş | 45 / 20 dk | 5 / 11 dk |
| Diri fay | 16 km (medyan) | yok |
| WorldCover: ağaç / su / çayır / yapı / tarım | %61 / – / %20 / – / %9 | %64 / %19 / %8 / %5 / %1,5 |
| Kısıtlı alan (su, korunan, kıyı) | 79 km² | 242 km² |
| Web paketi | 28 MB | 4,6 MB |

- **Nehir suyu kara alanında:** OSM'nin kıyı çizgisi körfezi ayırıyor, ama James ve York nehirleri ilçe sınırları
  içinde kalıyor. WorldCover'da su (alanın %19'u), modelde "su yüzeyi" kısıtı. Puanları etkilemiyor, yalnızca alan
  olduğundan büyük görünüyor.
- **Korunan alanlar:** Colonial National Historical Park (Jamestown ve Yorktown), Chickahominy, York River State Park.
  **Colonial Williamsburg'un tarihi bölgesi OSM'de korunan alan olarak işaretli değil:** Model orayı konuta açık
  görüyordu. Gerçekte yapılaşmaya kapalı. Aşama 20'de kısıt oldu ([docs/20](20_tarihi_bolge.md)).

## Referans noktalar

| Yer | Konut | Tarım | GES | Not |
|---|---|---|---|---|
| New Town (37,269 K, 76,756 B) | **85** | 51 | 90 | ağaç altında banliyö. Orman kısıtıyla "Kısıtlı" çıkıyordu |
| Toano (37,38 K, 76,80 B) | 90 | Kısıtlı (yapı) | Kısıtlı (yapı) | düz, yapılaşmış |
| Merchants Square (37,2707 K, 76,7075 B) | 77 | 48 | 85 | taşkın kriteri −19 puan. Tarihi bölgenin hemen batısı (bölge Aşama 20'de kısıt oldu) |
| Yorktown (37,239 K, 76,510 B) | 66 | Kısıtlı (yapı) | Kısıtlı (yapı) | York Nehri kıyısı, taşkın −19 |
| Jamestown (37,210 K, 76,778 B) | Kısıtlı | Kısıtlı | Kısıtlı | korunan alan (Colonial NHP) |

## Doğrulama

| | Kocaeli | 6 Türk ilinin aralığı | **Historic Triangle** |
|---|---|---|---|
| Konut AUC | 0,80 | 0,80–0,96 | **0,71** |
| Yeni yapılaşma | 1.608 ha | 207–2.390 ha | 416 ha |
| Doğal kriterlerle AUC | 0,60 | 0,60–0,87 | **0,55** (eğim, taşkın) |
| Taşkın tek başına | 0,40 | 0,33–0,56 | 0,37 |
| Tarım AUC | 0,64 | 0,55–0,91 | **0,44** (ters) |
| GES AUC (olay) | 0,89 (66 px) | 0,60–0,89 | 0,56 (836 px) |

### Konut: model ayırt edemiyor

Konut AUC'si (0,71) yedi alanın en düşüğü. Sebep düzlük: Alanın %79'u %10'dan düz, eğim kriteri (en ağır kriter,
%33) her yere aynı puanı veriyor. Fay kriteri yok. Geriye erişim kriterleri kalıyor ve onlar da küçük bir alanda her
yerde iyi: Boş arazinin %86'sı "uygun" ya da "çok uygun". Model "nereye yapılmalı" sorusunda bir ayrım yapamıyor.

Veriden öğrenilen ağırlıklar (CV AUC 0,71 → 0,85): okul/market %38, eğim %31, hastane %18, yol %8, **taşkın %0**.
Eğimin ağırlığı yüksek, ama düz arazide küçük farklar (%2'ye karşı %6) belirleyici: Yapılaşma en düz yerlerde.

### Taşkın: yanlış ölçü

Kıyı ovası düz ve alçak: HAND (dereden yükseklik) neredeyse her yerde birkaç metre. Taşkın kriteri Colonial
Williamsburg'dan ve Yorktown'dan 19 puan kesiyor. Gerçekte buradaki risk dere taşkını değil fırtına kabarması ve
deniz seviyesi yükselmesi. Türkiye'de de taşkın kriteri 6 ilin 5'inde tersti. Burada daha da yanlış bir ölçü.
**FEMA taşkın haritaları** (açık veri, 100 ve 500 yıllık taşkın bölgeleri) çok daha iyi bir kaynak. Aşama 19'da
eklendi: konut AUC'si 0,71 → 0,83 ([docs/19](19_fema.md)). Bu belgedeki sayılar FEMA öncesine ait.

### Tarım ters

Tarım AUC'si 0,44: Model tarlaları çayırdan **daha düşük** puanlıyor. WorldCover'ın "çayır"ı burada mera değil
banliyö çimi, golf sahası ve park: yola ve merkeze yakın. Tarlalar kırsalda (merkez kriteri tek başına 0,25). Türkiye'de
"çayır/mera" ile "tarla" arasındaki ayrım tarımsal, burada kentsel.

## Testler

`tests/test_iller.py`'ye 3 test (web paketinin tamlık testi Williamsburg için de çalışıyor, toplam 94): UTM dilimi
ve Batı Yarıküre pafta adı, üç birimin birleşimi, fay kriterinin olmaması, orman kısıtının kapalı olması (New Town),
Jamestown'ın korunan alan olması, doğrulamanın yapısı.

## Sıradaki

- ~~**FEMA taşkın haritası**~~: Aşama 19'da eklendi ([docs/19](19_fema.md)).
- ~~**Colonial Williamsburg tarihi bölgesi**~~: Aşama 20'de kısıt oldu ([docs/20](20_tarihi_bolge.md)).
- **ABD arazi örtüsü:** NLCD (30 m) "gelişmiş, açık alan" ile gerçek çayırı ayırıyor. Hem tarım doğrulamasını hem
  orman/banliyö karışıklığını düzeltir.
