# Aşama 11 – Sakarya

Aşama 10'daki altyapıyla eklenen ilk il. Komut:

```bash
uv run python scripts/il_hazirla.py sakarya --dogrulama
```

Toplam ~12 dakika: OSM vektörleri 4 dk, yol ağı ve sürüş süreleri 4 dk, doğrulama 3 dk. Kod değişikliği gerekmedi.
Yalnızca doğrulamada iki küçük düzeltme yapıldı (aşağıda).

## Veri

| | Kocaeli | Sakarya |
|---|---|---|
| Kara alanı | 3.431 km² | 4.804 km² |
| İlçe | 12 | 16 |
| Izgara (30 m) | 2913 × 2549 | 2942 × 3283 |
| Ana yol | 4.329 km | 4.578 km |
| OSM'de okul / sağlık / market | 478 / 486 / 334 | 228 / 375 / 272 |
| Hastane | 45 | 34 |
| Hastaneye medyan sürüş | 20 dk | 16 dk |
| Faya ≤ 2 km alan | 155 km² | **621 km²** |
| Kısıtlı alan (su, korunan, kıyı) | 79 km² | 95 km² |
| Web paketi | 21,8 MB | 29,3 MB |

- **Fay:** Kuzey Anadolu Fayı Sapanca Gölü'nden Akyazı'ya ilin ortasından geçiyor (1999 depreminde Adapazarı da ağır
  hasar gördü). Faya 2 km'den yakın alan Kocaeli'nin dört katı.
- **OSM'de okul az:** Sakarya'da kayıtlı eğitim tesisi Kocaeli'nin yarısından az. Nüfus farkı (1,1 milyon / 2,1 milyon)
  bunu kısmen açıklıyor, ama kırsalda okulların bir kısmı OSM'de eksik olabilir. Etkisi: okul ve markete yakınlık kriteri
  kırsalda olduğundan kötü görünebilir.
- **GES:** OSM'de Sakarya'da arazi tipi güneş santrali yok. GES senaryosu hesaplanıyor ama doğrulanamıyor.

## Referans noktalar

| Yer | Konut | Tarım | GES | Not |
|---|---|---|---|---|
| Adapazarı ovası (40,80 K, 30,42 D) | 89 | 100 | 93 | Düz, yola 70 m, faya 9,6 km |
| Arifiye (40,72 K, 30,36 D) | 76 | 97 | 89 | Faya 0,4 km: konut puanının 23'ünü faydan kaybediyor |

## Doğrulama: Kocaeli ile karşılaştırma

| | Kocaeli | Sakarya |
|---|---|---|
| **Konut AUC** (2000–2020 yapılaşması) | 0,80 | **0,83** |
| En iyi %20'lik alanın yakaladığı | %56 | %64 |
| Yeni yapılaşma (ha) | 1.608 | 918 |
| Sadece doğal kriterlerle AUC (eğim, fay, taşkın) | 0,60 | 0,73 |
| **Faya uzaklık tek başına AUC** | **0,23** (ters) | **0,50** (etkisiz) |
| Faya ≤ 5 km bandın boş arazideki / yeni yapılaşmadaki payı | %9 / %35 | %30 / %24 |
| Tarım AUC | 0,64 | 0,69 |

**En önemli fark fayda.** Kocaeli'de 2000–2020 yapılaşması fay hattına yığılmıştı: Sanayi ve ulaşım koridoru fayla aynı
yerde (körfez kıyısı). Sakarya'da yapılaşma faya ne yaklaşmış ne uzaklaşmış: Fay bandı arazinin %30'u, yeni yapılaşmanın
%24'ü. Bu yüzden Sakarya'da doğal kriterler de yapılaşmayı daha iyi açıklıyor (0,73).

Uygulamadaki yorumlar Kocaeli sonucuna göre sabit yazılmıştı ("faya uzaklık ters çalışıyor"). Aşama 10'da veriye
bağlanmıştı, ama iki durum vardı: ters ya da doğru. Sakarya'da AUC 0,50 çıkınca "doğru yönde" yazdı. Artık üç durum var:
0,45'in altı ters, 0,45–0,55 etkisiz, üstü doğru yönde.

### Veriden öğrenilen ağırlıklar (%)

| Kriter | Uzman | Kocaeli verisi | Sakarya verisi |
|---|---|---|---|
| **Konut** (CV AUC: uzman → veri) | | 0,81 → 0,96 | 0,83 → 0,95 |
| Eğim | 32,9 | 22,4 | 17,3 |
| Faya uzaklık | 22,7 | 0,3 | 3,6 |
| Taşkın güvenliği | 15,2 | 5,9 | 0 |
| Yola erişim | 9,9 | 19,4 | 14,8 |
| Hastaneye süre | 6,2 | 30,2 | 20,2 |
| Okul ve markete yakınlık | 6,2 | 13,4 | **41,3** |
| Merkeze yakınlık | 4,0 | 5,7 | 0 |
| **Tarım** (CV AUC: uzman → veri) | | 0,64 → 0,65 | 0,68 → 0,72 |
| Eğim | 29,9 | 26,6 | 28,6 |
| Yola erişim | 10,8 | 19,8 | **0** |
| Pazara (merkeze) yakınlık | 6,7 | 0 | **28,1** |
| Faya uzaklık | 3,2 | 11,1 | 0,7 |

- İki ilde de veri fayı neredeyse yok sayıyor ve hizmetlere erişime (hastane, okul/market) en çok ağırlığı veriyor.
  Hangi hizmetin öne çıktığı ilden ile değişiyor. Bu, öğrenilen ağırlıkların "evrensel doğru ağırlık" değil, o ilin
  geçmişteki yapılaşmasının özeti olduğunu gösteriyor.
- Tarımda iki il zıt: Kocaeli'de tarım yola yakın, merkezden bağımsız. Sakarya'da tersine merkeze (Adapazarı ovası)
  yakın, yoldan bağımsız. Sakarya'nın tarımı kent merkezini çevreleyen ovada.

## Düzeltmeler

- **Olay yoksa doğrulama yok:** GES'te 0 olay pikseli vardı, AUC `NaN` oldu ve JSON'a `NaN` yazıldı (JSON standardında
  yok). Artık 30 pikselden (~3 ha) az olay varsa senaryo doğrulanmıyor, arayüz bunu not düşüyor.
- **Boş sınıf:** Alanda hiç pikseli olmayan sınıfın sıklık oranı `NaN` yerine `null`. Kocaeli'nin `dogrulama.json`'unda da
  bir tane vardı, düzeltildi.

## Testler

`tests/test_iller.py`'ye 2 test (toplam 75): Adapazarı ovası ve Arifiye referans puanları, Sakarya doğrulamasının yapısı
(GES yok, fay AUC'si 0,45–0,55). Web paketinin tamlık testi Sakarya için de kendiliğinden çalışıyor.

## Sıradaki

- **Trabzon** (Karadeniz, TM39): Dik yamaçlar, dar kıyı şeridi, heyelan. Eğim eşikleri ve tarım (fındık, çay) Marmara
  varsayımlarıyla uyuşmayabilir.
- **Aktarılabilirlik:** Kocaeli'de öğrenilen ağırlıklar Sakarya'yı ne kadar iyi tahmin ediyor?
