# Aşama 19: Williamsburg – FEMA taşkın haritası

Aşama 18'de Williamsburg'un taşkın kriteri yanlış bir ölçü kullanıyordu: HAND (en yakın dereden yükseklik). Kıyı
ovasında HAND neredeyse her yerde birkaç metre. Kriter hem tarihi merkezden hem kıyıdan puan kesiyor, yapılaşmayı
ayırt etmiyordu (kriter AUC'si 0,37, yani ters). Bu aşamada HAND'in yerine **FEMA taşkın haritası** (Flood Insurance
Rate Map, NFHL) kullanıldı.

## Neden FEMA?

ABD'de taşkın sigortası ve imar kararları FEMA'nın taşkın bölgelerine göre verilir:

| Bölge | Anlamı | Puan |
|---|---|---|
| Dışında | Taşkın bölgesi değil (X, minimal risk) | 1,0 |
| 500 yıllık | Yılda %0,2 olasılık (X, gölgeli) | 0,5 |
| 100 yıllık | Yılda %1 olasılık, "özel taşkın tehlike alanı" (A, AE, AO, AH) | 0 |
| Kıyı dalga (VE) | 100 yıllık ve 1 m'den yüksek dalga | 0 |

Bu bölgeler dere taşkınını, fırtına kabarmasını ve dalgayı birlikte modelliyor. HAND yalnız dereden yüksekliği
ölçüyordu. 100 yıllık bölgede sigorta zorunlu ve yapılaşma kısıtlı. Yeni yapılaşmanın bu bölgelerden kaçınması
beklenir. Doğrulama da bunu gösteriyor.

## Veri

- **Kaynak:** FEMA'nın kendi sunucuları (hazards.fema.gov, msc.fema.gov) ABD dışından gelen bağlantıları kesiyor
  (TLS sıfırlama). Bu yüzden Esri'nin barındırdığı kopya kullanıldı: "USA Flood Hazard Areas" (ArcGIS Living Atlas,
  `USA_Flood_Hazard_Reduced_Set_gdb`). Veri FEMA'nın (kamu malı), barındırma Esri'nin (Esri lisansı).
- **İndirme:** ArcGIS REST sorgusu, alanın sınır kutusu, sayfa başına 500 poligon (sunucu sınırı 750). Yalnızca
  taşkın bölgeleri istenir: `SFHA_TF = 'T'` (100 yıllık) ya da `FLD_ZONE = 'X' AND ZONE_SUBTY LIKE '0.2%'` (500 yıllık).
  Alt tür metni iki biçimde geçiyor ("0.2 Percent Annual Chance ..." ve "0.2pct ..."). İlk denemede `'%0.2 PCT%'`
  ile hiç eşleşme çıkmadı.
- **Önbellek:** Esri katmanı "Retiring" olarak işaretli. İndirilen poligonlar `data/ortak/fema/williamsburg.gpkg`'de
  saklanıyor, sonraki çalıştırmalar sunucuya gitmiyor. Poligonlar işlenmiş verinin `vektor.gpkg`'sine `fema_taskin` katmanı
  olarak, rasteri `taskin_fema.tif` olarak yazılıyor. Web paketine yalnız raster giriyor.
- **Okuma:** GDAL'ın GeoJSON sürücüsü ArcGIS yanıtındaki sayfalama alanını adres sanıp hata veriyor. Yanıt
  `GeoDataFrame.from_features` ile okunuyor.

4.065 poligon. Su dışındaki karanın %12,5'i 100 yıllık, %0,3'ü kıyı dalga, %1,5'i 500 yıllık bölgede. Taşkın
bölgeleri James ve York nehirlerinin kıyısında, bataklıklarda ve derelerin ağızlarında. Tarihi merkez, New Town ve
Toano dışarıda.

## Ayar

`iller.toml`'da `[williamsburg.model]` altına `taskin = "fema"`. Bu ayar varsa taşkın kriteri HAND yerine `fema`
katmanını okur (`mcda.fema_guvenligi`), ek katman yalnız o il için yüklenir (`EK_KOSUL`). Türk illeri değişmedi.

## Sonuç

| | Önce (HAND) | Sonra (FEMA) |
|---|---|---|
| Konut AUC | 0,71 | **0,83** |
| Konut AUC, yalnız doğal kriterler | 0,55 | 0,70 |
| Taşkın kriterinin tek başına AUC'si | 0,37 (ters) | 0,54 |
| Veriden öğrenilen taşkın ağırlığı | %0 | %12 |
| Konut yakalama (alanın en iyi %20'si) | %49 | %69 |
| Tarım AUC | 0,44 | 0,43 |
| GES AUC | 0,56 | 0,63 |

Konut AUC'si 0,71'den 0,83'e çıktı ve Türk illerinin aralığına (0,80–0,96) girdi. Taşkın kriterinin tek başına
AUC'si 0,54: Alanın %86'sı taşkın bölgesi dışında, kriter yalnız küçük bir kesimi ayırıyor. Ama ayırdığı yer doğru
(yeni yapılaşma taşkın bölgesinden kaçıyor). Asıl kazanç HAND'in yanlış cezasının kalkması: Eskiden yüksek puan
alması gereken düz ve kuru yerler de ceza alıyordu.

Veriden öğrenilen ağırlıklar (CV AUC uzman 0,82, veri 0,86): okul/market %34, eğim %27, hastane %16, **taşkın %12**,
yol %6, arazi %4, merkez %2.

Tarım değişmedi: Sorun taşkın değil, "çayır" sınıfının banliyö çimi olması (docs/18).

### Referans noktalar (konut)

| Yer | Önce | Sonra | FEMA |
|---|---|---|---|
| Merchants Square (tarihi bölgenin batı ucu) | 77 | **96** | Dışında |
| Yorktown (kıyı) | 66 | 64 | Kıyı dalga bölgesi (VE) |
| New Town | 85 | 85 | Dışında |
| Toano | 90 | 90 | Dışında |

Merchants Square, HAND'e göre "dereye yakın ve alçak" sayılıp 19 puan kaybediyordu. Gerçekte 100 yıllık taşkın
bölgesinin dışında. Yorktown'ın kıyı şeridi ise gerçekten dalga bölgesinde, puanı biraz düştü.

## Testler

`tests/test_iller.py`'ye 1 test, 1 test güncellendi (toplam 95): FEMA katmanının yalnız Williamsburg'da yüklenmesi,
puan tablosu, taşkın kriterinin `fema` katmanını kullanması, Merchants Square (96, taşkın dışında) ve Yorktown
(VE). Doğrulama testi yeni AUC aralığına (0,78–0,88) ve taşkın kriterinin doğru yönde olmasına göre güncellendi.

## Sıradaki

- **Deniz seviyesi yükselmesi:** NOAA'nın 1–3 ft senaryoları. FEMA bugünkü riski gösteriyor, 50 yıllık bir yapı için
  gelecekteki kıyı çizgisi de önemli.
- ~~**Colonial Williamsburg tarihi bölgesi**~~: Aşama 20'de kısıt oldu ([docs/20](20_tarihi_bolge.md)).
- **NLCD arazi örtüsü:** Tarım doğrulamasındaki çayır/çim karışıklığı.
