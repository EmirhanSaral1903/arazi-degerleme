# Aşama 12 – Trabzon

İlk Karadeniz ili, Marmara dışındaki ilk il ve TM39 dilimindeki (EPSG:5257) ilk il. Komut:

```bash
uv run python scripts/il_hazirla.py trabzon --dogrulama
```

~20 dakika, kod değişikliği gerekmedi. GHSL için yeni bir karo (R5_C22) kendiliğinden indi. Model çalışıyor, ama bu
aşamanın asıl sonucu şu: **Marmara için seçilmiş eşikler ve WorldCover'ın sınıfları Karadeniz'e iyi uymuyor.**
Aşağıdaki bulgular modeli değiştirmeden, olduğu gibi kaydedildi. Düzeltmeler model kararı gerektiriyor (sonda).

## Veri

| | Kocaeli | Sakarya | **Trabzon** |
|---|---|---|---|
| Kara alanı | 3.431 km² | 4.804 km² | 4.669 km² |
| İlçe | 12 | 16 | 18 |
| Koordinat sistemi | TM30 | TM30 | **TM39** |
| Medyan eğim | %16 | %17 | **%47** |
| Eğimi %10'dan az alan | %29 | %35 | **%3** |
| Akarsu (OSM) | 585 km | 742 km | **7.277 km** |
| Hastane / medyan sürüş | 45 / 20 dk | 34 / 16 dk | 20 / 23 dk |
| En yakın diri fay (medyan) | 16 km | 10 km | **45 km** (en az 14 km) |
| WorldCover: ağaç örtüsü | %61 | %69 | %72 |
| WorldCover: **tarım arazisi** | %9,3 | %15,1 | **%0,1** |
| WorldCover: çayır/mera | %20 | %10 | %26 |
| Web paketi | 21,8 MB | 29,3 MB | 30,3 MB |

## Bulgular

### 1. Fındık ve çay "orman" görünüyor

Trabzon'un tarımı fındık ve çay bahçeleri: yamaçlarda, ağaç ve çalı formunda. WorldCover 10 m'lik uydu görüntüsünde
bunları **ağaç örtüsü** olarak sınıflıyor. Tarım arazisi ilin yalnızca %0,1'i (~470 ha) çıkıyor.

Sonuç: Tarım senaryosunda orman kısıtı fındıklıkları da kısıtlıyor. İlin %73'ü tarım için kısıtlı, kısıtsız alanda bile
60'ın üstünde puan alan yer %17 (Sakarya %91).

Tarım doğrulamasındaki yüksek AUC (0,92) bu yüzden **yanıltıcı**: Hedef WorldCover'ın bulabildiği 7.669 piksellik
(~690 ha) tarım arazisi. Bunlar kıyıdaki ve vadi tabanındaki düz tarlalar, modelin zaten sevdiği yerler. Asıl tarım
(fındık) hedefe hiç girmiyor.

### 2. Eğim eşikleri Marmara'ya göre

Konutta eğim %5'te tam puan, %25'te sıfır. Trabzon'da medyan eğim %47, ilin yalnızca %3'ü %10'dan düz. Kısıtsız alanda
konut için 60'ın üstünde puan alan yer %16 (Kocaeli %78).

| Yer | Konut | Not |
|---|---|---|
| Yomra kıyısı (40,955 K, 39,860 D) | **94** | eğim %4, yapılaşmış |
| Ortahisar, kent merkezi kıyısı | 87 | eğim %13 |
| Tonya, yamaçtaki ilçe merkezi | 82 | eğim %12 |
| Akçaabat kıyısı | 72 | eğim %13 |
| Maçka vadisi | Kısıtlı | eğim %57, orman |

Mühendislik açısından eşikler yanlış değil: Dik yamaçta yapı pahalı ve heyelan riski taşıyor. Ama Karadeniz'de yerleşim
yüzyıllardır yamaçta. Eşikler "nereye yapılmalı" sorusunun cevabı olarak savunulabilir, "il içinde göreli olarak neresi
daha iyi" sorusu için çok sert: İlin çoğu aynı "düşük" sınıfa düşüyor.

### 3. Fay değil heyelan

En yakın diri fay 14 km uzakta, fay kriteri neredeyse her yerde tam puan veriyor (doğru: Trabzon'un deprem tehlikesi
Marmara'dan düşük). Karadeniz'in asıl riskleri **heyelan** ve **sel** (2016 Of, 2019 Araklı seli). Modelde heyelan
kriteri yok. Taşkın kriteri (HAND) var, ama 7.277 km'lik sık dere ağında Marmara'daki eşiklerle neredeyse her vadi
tabanını işaretliyor.

### 4. Doğrulama

| | Kocaeli | Sakarya | Trabzon |
|---|---|---|---|
| **Konut AUC** | 0,80 | 0,83 | **0,96** |
| En iyi %20'lik alanın yakaladığı | %56 | %64 | %99 |
| Yeni yapılaşma | 1.608 ha | 918 ha | 207 ha |
| Doğal kriterlerle AUC | 0,60 | 0,73 | 0,83 |
| Fay tek başına | 0,23 | 0,50 | 0,50 |
| Tarım AUC | 0,64 | 0,69 | 0,92 (yanıltıcı, bkz. 1) |
| GES AUC (olay) | 0,89 (66 px) | – | 0,83 (46 px) |

Konutta AUC çok yüksek, ama bu modelin Trabzon'da daha iyi olduğunu göstermiyor: Yapılaşma dar, düz kıyı şeridinde.
Eğimi az, yola yakın her model o şeridi bulur. Zor soru (yamaçta nereye) çok az olayla temsil ediliyor.

Veriden öğrenilen konut ağırlıkları (CV AUC 0,95 → 0,99): okul/market %36, hastane %18, yol %15, eğim %12, merkez %11,
fay %0. Üç ilde de veri fayı ve taşkını yok sayıyor, hizmetlere erişime ağırlık veriyor.

## Sıradaki: Karadeniz için model kararları

> **Aşama 13'te yapıldı:** Üç karar da il bazında ayar olarak eklendi (eğim eşikleri, 800 m altında ağaç tarımı,
> NASA heyelan haritası). Sonuçlar ve yukarıdaki sayıların nasıl değiştiği: [docs/13](13_karadeniz_ayarlari.md).

Bunlar kodlama değil, değer yargısı. Kullanıcıyla birlikte karar verilmeli:

1. **İle özgü eşikler** (`iller.toml`'da, ör. `[trabzon.esikler]`): Eğim eşiği %25 yerine %40? Göreli eşik (ilin
   eğim dağılımına göre)?
2. **Fındık:** Tarım senaryosunda ağaç örtüsü, belli bir yükseklik (ör. < 800 m) ve eğim altında kısıt değil "olası
   tarım" sayılabilir. Daha iyi: CORINE (Avrupa Çevre Ajansı) arazi örtüsünde "meyve bahçeleri" sınıfı var.
3. **Heyelan:** AFAD heyelan envanteri açık değil. Eğim + bakı + litoloji ile basit bir duyarlılık kriteri, ya da
   NASA'nın küresel heyelan duyarlılık haritası (1 km).

## Testler

`tests/test_iller.py`'ye 2 test (toplam 78): TM39, Yomra ve Maçka referansları, doğrulamanın yapısı ve WorldCover'daki
tarım arazisinin azlığı.
