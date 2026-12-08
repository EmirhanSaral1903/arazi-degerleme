# Aşama 9 – Veriden öğrenilen ağırlıklar ve toprak deneyi

## Amaç

Aşama 8'de doğrulama modeli ölçmeyi sağladı. Bu aşamada o ölçümü modeli geliştirmek için kullanıyoruz:

1. **Uzman mı, veri mi?** AHP ağırlıkları yerine ağırlıkları gerçekte olandan öğrenmek ve ikisini karşılaştırmak.
2. **Toprak deneyi:** Doğrulamada en zayıf senaryo tarım (AUC 0,64). Eksik sanılan toprak verisini eklemek ve
   iyileştirip iyileştirmediğini ölçmek.

Hepsini `scripts/dogrulama.py` üretir. Toprak katmanlarını önce `scripts/toprak.py` indirir.

## 1. Veriden öğrenilen ağırlıklar

### Yöntem

- **Hedef:** Aşama 8'deki ile aynı. Konutta 2000–2020'de yapılaşan yerler (GHSL), tarımda bugünkü tarım arazisi.
- **Model:** Lojistik regresyon, `P(olay) = σ(b0 + Σ βk · xk)`. `xk` kriter puanları (0–1), yani modelin kendi
  normalizasyonu. Böylece öğrenilen β'lar doğrudan kriter ağırlığıyla karşılaştırılabiliyor.
- **Ağırlıklar ≥ 0:** L-BFGS-B ile `βk ≥ 0` sınırı. σ tekdüze arttığı için `Σ βk xk` ile sıralamak lojistik olasılıkla
  sıralamakla aynı. Yani `wk = βk / Σβ`, modelin biçimini (pozitif ağırlıklı toplam, WLC) bozmadan veriye en iyi uyan
  ağırlıklar. Ters çalışan kriter 0 ağırlık alır. Web arayüzünde doğrudan kullanılabilmeleri bundan.
- **Kısıtsız model:** Aynı regresyon sınırsız. Negatif katsayı, kriterin gerçekte ters çalıştığını gösterir.
- **Arazi örtüsü öğrenilmedi:** Hedefle aynı veriden geliyor (WorldCover). Ağırlığı uzman değerinde sabit tutuldu,
  öğrenilen ağırlıklar geri kalan payı paylaşıyor.
- **Örnek:** Bütün olay pikselleri + 250.000 rastgele karşıt piksel. Karşıt sınıfı seyreltmek yalnızca sabiti (b0)
  değiştirir, katsayıları değiştirmez (vaka-kontrol örneklemesi).
- **Mekânsal çapraz doğrulama:** İl 5 km'lik karelere (167 × 167 piksel) bölünüp kareler 5 gruba dağıtıldı. Ağırlıklar
  4 grupta öğrenildi, hiç görmediği 5. grupta sınandı (5 kez). Rastgele piksel bölmek komşu pikselleri hem eğitime hem
  teste koyar. Komşular birbirine çok benzediği için başarı olduğundan iyi görünür.

### Sonuçlar

| Senaryo | Uzman (AHP) AUC | Veriden öğrenilen AUC | Fark |
|---|---|---|---|
| Konut | 0,81 | **0,96** | +0,15 |
| Tarım | 0,65 | 0,66 | +0,01 |

(Çapraz doğrulamanın 5 test grubunun ortalaması. Aşama 8'deki tek sayılık AUC'den biraz farklı olabilir.)

**Konut ağırlıkları (%):**

| Kriter | Uzman | Veri | Kısıtsız katsayı |
|---|---|---|---|
| Eğim | 32,9 | 22,4 | +3,23 |
| Faya uzaklık | 22,7 | **0,3** | **+0,03** |
| Taşkın güvenliği | 15,2 | 5,9 | +0,85 |
| Yola erişim | 9,9 | 19,4 | +2,81 |
| Hastaneye süre | 6,2 | **30,2** | +4,37 |
| Okul ve markete yakınlık | 6,2 | 13,4 | +1,93 |
| Merkeze yakınlık | 4,0 | 5,7 | +0,82 |
| Arazi örtüsü | 2,8 | 2,8 (sabit) | — |

**Tarım ağırlıkları (%):** Arazi örtüsü 42,6 (sabit), eğim 29,9 → 26,6, yol 10,8 → 19,8, faya uzaklık 3,2 → 11,1,
taşkın güvenliği 6,7 → 0, pazara yakınlık 6,7 → 0. Kısıtsız modelde taşkın güvenliği hafif ters (−0,53): Tarım
arazileri dere kenarındaki düz ovalarda.

### Yorum

- **Fay:** Aşama 8'de tek başına ters çalışıyordu (AUC 0,23). Diğer kriterler sabit tutulunca etkisi **~0**
  (katsayı +0,03). Yapılaşma faya yakın olduğu için değil, yollar, hastaneler ve hizmetler fay koridorunda olduğu için
  orada. Veri fayı **görmezden geliyor**: uzman %23, veri %0,3.
- **Somut örnek:** Gölcük kıyısı (faya ~1 km, 1999 depreminin merkez üssünün yakını) uzman ağırlıklarıyla 77, veriden
  öğrenilen ağırlıklarla **100** puan alıyor.
- **Sızıntı:** Verinin en çok önem verdiği kriterler hastaneye süre, yol ve okul/market. Bunlar OSM'nin bugünkü hali,
  hizmetlerin bir kısmı yapılaşmanın *ardından* gelmiş olabilir. Veri ağırlıkları kısmen sonucu nedeni gibi okuyor,
  0,96 bu yüzden iyimser.
- **Hangisi doğru?** İkisi farklı soruları cevaplıyor:
  - Veri ağırlıkları **tanımlayıcı (betimleyici)**: *Bugüne kadar nereye yapılaşıldı?*
  - Uzman ağırlıkları **normatif (kuralcı)**: *Nereye yapılaşılmalı?*

  Deprem bölgesinde planlama ikincisini sormalı. Veri modeli, gerçek eğilimin riski ne kadar görmezden geldiğini ölçmeye
  yarar.
- **Tarım:** Veri yalnızca +0,01 kazandırıyor. Eğim ve yol önemli, taşkın güvenliği ve pazara yakınlık etkisiz (0).
  Tarım yer seçimini modeldeki kriterler zayıf açıklıyor.
- **GES:** Öğrenilmedi. OSM'deki arazi tipi güneş santralleri ~6 ha (66 piksel), lojistik regresyon için çok az.

### Web arayüzünde

*⚖️ Ağırlıkları değiştir → Ağırlık kaynağı: Uzman (AHP) / Veriden öğrenilen.* Harita, rapor, kararlılık, alan bulma ve
PDF seçilen ağırlıklarla hesaplanır. ✅ Doğrulama sekmesindeki **🧠 Uzman mı, veri mi?** bölümü karşılaştırmayı
gösterir, *Bu ağırlıkları haritada kullan* düğmesiyle de seçilebilir.

Teknik: `mcda.onemlerden_agirliklar(senaryo, {"_veri": 1})` öğrenilen ağırlıkları döner
(Aşama 10'dan beri ile özgü: `web/iller/<il>/veri_agirliklari.json`). Bütün önbellekler önem sözlüğünün JSON'uyla anahtarlandığı için başka değişiklik
gerekmedi. Öğrenilen ağırlıklarda 0 olan kriter olabildiği için Monte Carlo kararlılığındaki Dirichlet parametresi
`max(w × 100, 0,001)` yapıldı (Dirichlet parametresi 0 olamaz).

## 2. Toprak deneyi

### Veri

**SoilGrids 2.0** (ISRIC, 250 m, CC BY 4.0). Dünya geneli, makine öğrenmesiyle tahmin edilmiş toprak özellikleri.
`/vsicurl/` ile sadece Kocaeli'nin düştüğü parçalar okunur. 0–5, 5–15 ve 15–30 cm katmanlarının kalınlığa göre
ortalaması, 30 m model ızgarasına `bilinear` ile taşındı. Kent merkezlerindeki boşluklar (%7,5) en yakın dolu pikselle
dolduruldu.

| Özellik | İlin %90'ı | Tarım arazisi (medyan) | Diğer açık arazi (medyan) |
|---|---|---|---|
| pH | 6,2–7,3 | 7,2 | 7,1 |
| Kil (%) | 27–36 | 33,0 | 32,8 |
| Organik karbon (g/kg) | 22–40 | **24,1** | **25,6** |
| Taş (%) | 8–19 | 9,6 | 10,2 |

### Denenen kriter

*Toprak kalitesi* = pH, kil, organik karbon ve taş puanlarının ortalaması, tarımda önem 6 (AHP ağırlığı ~%13). İki
sürüm:

| Sürüm | Eşikler | Toprak puanı (ilin %90'ı) | Toprak tek başına AUC | Tarım modeli AUC |
|---|---|---|---|---|
| Toprak yok (bugünkü model) | — | — | — | **0,642** |
| Ders kitabı | pH 6–7,5, kil %15–35, organik karbon ≥ 20, taş ≤ %15 ideal | 0,98–1,00 | 0,52 | 0,643 |
| Kocaeli aralığına göre | pH 6,5–7,0, kil %20–30, organik karbon ≥ 35, taş ≤ %5 ideal | 0,57–0,82 | **0,40** | 0,631 |

### Sonuç: Toprak modele eklenmedi

- **Ders kitabı eşikleri:** Kocaeli'nin açık arazilerinin neredeyse tamamı tarım için uygun topraklı. Kriter sabit
  bir bonusa dönüşüyor, hiçbir şeyi ayırmıyor (AUC 0,52). Aşama 5'teki fay eşiği sorununun aynısı.
- **Kocaeli aralığına göre eşikler:** Kriter bu sefer ayırt ediyor, ama tarımsal olarak anlamsız farkları büyütüyor
  (pH 7,2 ile 7,1) ve **ters** çalışıyor (AUC 0,40). Modeli kötüleştiriyor.
- **Neden ters?** Tarım arazisinde organik karbonun **düşük** olması bekleniyor: Sürüm toprağı havalandırır, organik
  karbon ayrışır. Bu özellik tarımın *nedeni* değil *sonucu*. Toprak biliminde buna *dinamik* özellik denir (pH,
  organik karbon). Doku ve taşlılık gibi *kalıcı* özellikler ise ilde neredeyse sabit.
- **Döngüsellik:** SoilGrids'in kendisi arazi örtüsünü ve bitki örtüsü indekslerini girdi (açıklayıcı değişken)
  olarak kullanıyor. Tarım arazisinin toprağı kısmen "tarım arazisi olduğu için" öyle tahmin edilmiş.
- **Ölç → iyileştir → tekrar ölç** döngüsü burada kötü bir değişikliği engelledi. Ölçmeden eklenseydi model daha kötü
  olacaktı ve kimse fark etmeyecekti.
- Toprak kriterinin anlamlı olması için daha ayrıntılı bir harita gerekir (ör. 1/25.000 ölçekli arazi kullanım
  kabiliyet sınıfları). Kocaeli için makineyle okunabilir açık bir kaynak bulunamadı.

Not: Eşiklerin ikinci sürümü sonuca bakılmadan, verinin aralığına göre konuldu. Sonuç görüldükten sonra eşik oynanmadı.
Doğrulama hedefine göre eşik ayarlamak, kriteri hedefe uydurmak olurdu.

## Testler

- `tests/test_dogrulama.py`: lojistik regresyonun yapay veride yönleri bulması (artan, azalan, etkisiz), pozitif
  sınırda ters kriterin 0'a inmesi, mekânsal katlarda aynı karenin aynı katta olması, hazır öğrenme ve toprak deneyi
  sonuçları.
- `tests/test_mcda.py`: öğrenilen ağırlık dosyasının yapısı (toplam 1, arazi örtüsü sabit), sıfır ağırlıkta kararlılık.
- `tests/test_sorgu.py`: öğrenilen ağırlıkla Gölcük konut puanının yükselmesi.

## Öğrendiklerim

- Tek değişkenli ve çok değişkenli analiz farklı hikâye anlatabilir. Fay tek başına "ters" görünüyordu, diğer
  kriterler sabitken etkisiz çıktı. Asıl ilişki yollar ve hizmetlerle.
- Mekânsal veride çapraz doğrulama mekânsal yapılmalı. Yoksa komşu pikseller başarıyı şişirir.
- Bir veri setini eklemek her zaman modeli iyileştirmez. Ölçmeden eklenen bir kriter modeli sessizce bozabilir.
- "Daha yüksek AUC" daha iyi model demek değildir. Soru *olanı* tahmin etmekse veri kazanır, *olması gerekeni*
  söylemekse uzman.
