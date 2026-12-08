# Aşama 10 – Çok il altyapısı

## Amaç

Aşama 0–9 Kocaeli için yapıldı. Yöntem il bağımsız ama kod değildi: il adı, koordinat sistemi, dosya yolları, WorldCover
paftaları, GHSL karosu ve uygulamadaki metinler Kocaeli'ye göre yazılmıştı. Bu aşamada:

1. İl tanımları tek bir dosyaya toplandı.
2. Notebook 00–04'teki veri hazırlama tek komuta indirildi.
3. Model, sorgu ve web arayüzü il parametresi alır hale geldi.
4. Yeni kodun Kocaeli'yi notebook'larla aynı ürettiği sınandı.

İlk eklenen il Sakarya ([docs/11](11_sakarya.md)), sıradaki Trabzon (Karadeniz). Hedef her bölgeden iller.

## İl tanımları: `src/arazi/iller.toml`

```toml
[kocaeli]
ad = "Kocaeli"
osm = "Kocaeli, Türkiye"        # OSM'deki adı: il sınırı bununla bulunur
bolge = "Marmara"
crs = "EPSG:5254"               # TUREF / TM30
ornek = [40.8448, 29.4080]      # arayüzdeki koordinat formunun ilk değeri (isteğe bağlı)
```

**Koordinat sistemi neden ilde tanımlı?** Aşama 0'da TM30 seçilmişti, çünkü merkez meridyeni (30°D) Kocaeli'nin
ortasından geçiyor ve ölçek hatası ilin her yerinde çok küçük. TUREF/TM 3°'lik dilimlerden oluşur. Her il ortasına en
yakın merkez meridyenin dilimini kullanmalı:

| Merkez meridyen | EPSG | Örnek iller |
|---|---|---|
| 27°D | 5253 | İzmir, Manisa, Balıkesir |
| 30°D | 5254 | Kocaeli, Sakarya, Bursa, Antalya |
| 33°D | 5255 | Ankara, Konya, Sinop |
| 36°D | 5256 | Samsun, Kayseri, Adana |
| 39°D | 5257 | Trabzon, Erzincan, Malatya |
| 42°D | 5258 | Erzurum, Van, Kars |

`arazi.iller.tm_dilimi(boylam)` bunu hesaplar. `il_hazirla.py` ilin sınırını indirince ortasının boylamına bakar,
`iller.toml`'daki dilim uymuyorsa uyarır.

## Klasörler

| | Aşama 9'a kadar | Aşama 10 |
|---|---|---|
| Ham veri | `data/raw/kocaeli_sinir.gpkg`, `data/raw/dem`, `faylar`, `ghsl` | `data/<il>/raw/sinir.gpkg` |
| İller arası ortak ham veri | yok | `data/ortak/dem`, `data/ortak/faylar`, `data/ortak/ghsl` |
| Model katmanları (30 m) | `data/processed/*.tif`, `kocaeli_vektor.gpkg` | `data/<il>/processed/*.tif`, `vektor.gpkg` |
| Web paketi | `web/veri`, `web/katmanlar` | `web/iller/<il>/veri`, `web/iller/<il>/katmanlar` |
| Öğrenilen ağırlıklar | `src/arazi/veri_agirliklari.json` | `web/iller/<il>/veri_agirliklari.json` |

DEM paftaları (1°×1°), fay veritabanı (dünya geneli) ve GHSL karoları (1000 km) birden fazla ili kapsar. `data/ortak`
altında tutulup bir kez indirilir. Sakarya'nın DEM paftalarının yarısı Kocaeli'den zaten inmiş durumda.

`config.veri_dizini(il)` modelin katmanları nereden okuyacağını söyler: `ARAZI_KAYNAK=tam` (varsayılan) ise
`data/<il>/processed`, `web` ise `web/iller/<il>/veri`. Web arayüzü ve testler `web` kullanır.

## Tek komutla veri hazırlama

```bash
uv run python scripts/il_hazirla.py sakarya              # yapılmış adımları atlar
uv run python scripts/il_hazirla.py sakarya --yeniden risk   # bu adımdan itibaren yeniden
uv run python scripts/il_hazirla.py sakarya --dogrulama  # sonunda GHSL doğrulaması ve ağırlık öğrenme
```

| Adım | Notebook | Yaptığı | Çıktı |
|---|---|---|---|
| `sinir` | 00 | OSM il sınırı, kıyı çizgisiyle kara/deniz ayrımı | `raw/sinir.gpkg` |
| `vektor` | 01 | ilçeler, ana yollar, hizmetler, akarsular, yerleşimler | `processed/vektor.gpkg` |
| `dem` | 02 | Copernicus DEM paftaları, 30 m referans ızgara, eğim, bakı | `dem.tif`, `egim.tif`, `baki.tif` |
| `mesafe` | 03 | Öklid mesafeler, yol ağı üzerinden hastaneye sürüş süresi | `mesafe_*.tif`, `sure_hastane.tif` |
| `risk` | 04 | WorldCover, diri faylar, HAND, kıyı şeridi, korunan alanlar, kısıt maskesi | `arazi_ortusu.tif`, `kisit.tif`, ... |
| web paketi | – | `scripts/web_veri.py <il>` | `web/iller/<il>/` |
| doğrulama | – | `scripts/dogrulama.py <il>` (isteğe bağlı) | `dogrulama.json`, `veri_agirliklari.json` |

Kod: `src/arazi/hazirlik.py`. Notebook'lar yöntemi grafik ve tablolarla anlatmaya devam ediyor, `hazirlik.py` aynı
adımları ara çıktı olmadan, herhangi bir il için yapıyor.

### Kocaeli'ye özgü olup genelleştirilenler

- **WorldCover paftaları:** Notebook'ta elle yazılmıştı (`N39E027`, `N39E030`). Artık ilin kutusundan hesaplanıyor:
  3°×3°'lik paftaların sol alt köşeleri.
- **GHSL karosu:** `R5_C21` elle bulunmuştu. `dogrulama.py` ızgaranın kenarlarını Mollweide'ye (ESRI:54009) çevirip
  karoları buluyor, yoksa indiriyor. İki karoya düşen ilde ikisini birleştiriyor.
- **Denize kıyısı olmayan il:** Kıyı şeridi kısıtı yok, kıyıya mesafe her yerde "uzak" (100 km).
- **Hedefsiz mesafe:** İlde hiç akarsu, korunan alan ya da fay yoksa mesafe dönüşümü tanımsız. Bu durumda değer
  100 km (kriter tam puan) ve uyarı.
- **İl dışındaki faylar:** Notebook'ta faylar ızgaraya rasterlanıp mesafe ölçülüyordu. Izgaranın dışında kalan bir
  fay hiç görülmüyordu. Kocaeli'de önemli değildi, çünkü Kuzey Anadolu Fayı ilin ortasından geçiyor. Sınıra yakın,
  fayı il dışında kalan bir ilde (ör. fayın güneyinden geçtiği Sakarya'nın kuzeyi) mesafe yanlış büyük çıkardı. Izgara
  her yönde 20 km genişletilip mesafe öyle ölçülüyor, sonra kesiliyor.
- **Uygulamadaki metinler:** Doğrulama sekmesindeki yorumlar (ör. "faya uzaklık ters çalışıyor") Kocaeli sonucuna göre
  yazılmıştı. Artık veriden türüyor: ters çalışan kriter, verinin en çok önem verdiği kriterler, etkisiz kriterler.

## Kocaeli'de yeniden üretim sınaması

İki ayrı sınama yapıldı:

1. **Web paketi:** `scripts/web_veri.py kocaeli` yeni klasör düzeninde çalıştırıldı. 13 katman ve 6 harita PNG'si
   repodakilerle **byte byte aynı** çıktı (git hiçbir fark görmedi).
2. **Veri hazırlama:** `hazirlik.py` Kocaeli için boş bir klasöre baştan çalıştırıldı ve notebook'ların ürettiği
   katmanlarla karşılaştırıldı. OSM sorguları notebook'ların önbelleğinden geldi, yani aynı ham veriyle.

| Katman | Sonuç |
|---|---|
| dem, egim, baki, arazi_ortusu, kisit, hand, mesafe_akarsu, mesafe_kiyi, mesafe_yol, mesafe_arter, mesafe_egitim, mesafe_saglik, mesafe_market, mesafe_merkez | **Piksel piksel aynı** (14 katman) |
| sure_hastane | Notebook'un kayıtlı yol ağıyla **aynı**. Yol ağı OSM'den yeniden indirilince piksellerin %72'sinde fark var, en çok 3,4 dk: OSM o günden beri değişmiş (yeni yollar, hız etiketleri) |
| mesafe_fay | Piksellerin %1,5'inde fark, **bilerek**: İl dışındaki faylar artık sayılıyor. Hepsi ilin güney kenarında (enlem 40,52–40,58, Bursa sınırı), en yakın fay il dışındaki İznik çevresi fayları. Mesafe medyanı 19,2 → 16,3 km |

Fay farkının puana etkisi: Konutta faya uzaklık 15 km'de tam puana ulaşıyor, farklı piksellerin çoğu bunun ötesinde.
Puanı değişen yalnızca **85 piksel** (kara alanının %0,002'si), en çok 4,3 puan. Tarım ve GES'te fark yok.

Süre: sınır 11 sn, vektör 34 sn, DEM 12 sn, mesafe 5 dk (yol ağının indirilmesi), risk 26 sn.

Repodaki Kocaeli verisi yeniden üretilmedi: Puanlar, doğrulama sonuçları ve dokümandaki sayılar değişmedi.

## Web arayüzü

- Kenar çubuğunun başında **İl** seçimi. Listede web paketi hazır olan iller var (`web/iller/<il>/katmanlar/katmanlar.json`).
- Bütün önbellekli fonksiyonlar ili parametre olarak alıyor. Streamlit'te modül düzeyinde "aktif il" tutmak tehlikeli:
  Aynı süreçte farklı il seçmiş kullanıcılar aynı değişkeni paylaşırdı.
- İl değişince seçim, karşılaştırma, bulunan alanlar ve özel ağırlıklar sıfırlanıyor. Veriden öğrenilen ağırlıklar
  ile özgü. Karşılaştırmada iki farklı ilin yerini yan yana koymak ileride eklenebilir.
- Harita ilin sınırlarına göre açılıyor (`fit_bounds`).

## Testler

`tests/test_iller.py` (7 test): TM dilimi, `iller.toml`'un tutarlılığı, web paketi hazır her il için katmanların ve
harita dosyalarının tam olması, sorgunun il adını kullanması, WorldCover paftaları, ızgara dışındaki hedefin mesafeye
girmesi, hedefsiz mesafe. Var olan 65 test yeni klasör düzeninde değişmeden geçiyor.

## Öğrendiklerim

- Bir analizi ikinci ile taşımak, ilk ilde görünmeyen varsayımları ortaya çıkarıyor: Elle yazılmış pafta adları, "fay
  ilin içinden geçer" varsayımı, sonuca göre yazılmış metinler.
- Önce yeniden üretim: Yeni kod eski sonucu üretmiyorsa, yeni ildeki farkın yöntemden mi veriden mi geldiği bilinemez.
