# Aşama 20: Williamsburg – tarihi bölge kısıtı

Aşama 18'de Colonial Williamsburg'un tarihi bölgesi konuta, tarıma ve güneş santraline açık görünüyordu. Korunan
alanlar OSM'nin `boundary=protected_area`, `boundary=national_park` ve `leisure=nature_reserve` etiketlerinden geliyor.
Jamestown ve Yorktown (Colonial National Historical Park) bu yüzden kısıtlıydı, Colonial Williamsburg değildi.

## OSM'de nasıl duruyor?

Bölge OSM'de var ama korunan alan olarak değil, müze olarak etiketli:

| | |
|---|---|
| OSM nesnesi | way 48916483, "Williamsburg Historic District" |
| Etiket | `tourism=museum`, işletmeci The Colonial Williamsburg Foundation |
| Alan | 0,75 km² |

Bölge gerçekte yaşayan bir müze. Vakfın mülkü ve şehrin tarihi koruma imarı altında, yeni yapılaşmaya kapalı.
Alanın tamamında başka tarihi bölge poligonu aradım (`historic=district`, `heritage=*`). Çıkanlar ya alanın dışında
(nehrin karşısında Surry) ya da tek tek arkeolojik kazı yerleri (birkaç yüz m²). Etiketi değiştirmek yerine (OSM'deki
etiket "müze" olarak doğru) il ayarına OSM kimliği eklendi.

## Ayar

`iller.toml`:

```toml
[williamsburg.model]
tarihi_alanlar = ["W48916483"]
```

`hazirlik.risk` bu kimlikleri Nominatim'den poligon olarak alır ve kısıt katmanına **4** koduyla yazar (1 su,
2 korunan alan, 3 kıyı). Bütün senaryolarda kısıt sıfırdan büyükse yer kısıtlı sayıldığı için başka değişiklik
gerekmedi. Sorgu ve raporda neden "tarihi koruma bölgesi" olarak görünür. Poligon `vektor.gpkg`'nin
`korunan_alanlar` katmanına `protection_title = "tarihi bölge"` ile eklenir.

## Referans noktalar düzeltmesi

Simge yapıları OSM'den aradım ve poligonla karşılaştırdım:

| Yer | Bölge içinde mi? |
|---|---|
| Governor's Palace | Evet |
| Bruton Parish Kilisesi | Evet |
| Raleigh Tavern | Evet |
| Capitol | Evet |
| Magazine | Evet |
| Merchants Square (çarşı) | Hayır |
| Wren Building (William & Mary Koleji) | Hayır |

Aşama 18'den beri "Colonial Williamsburg" diye kullandığım nokta (37,2707 K, 76,7075 B) aslında tarihi bölgenin
batısındaki Merchants Square'e düşüyordu: Bölgeye bitişik, 1930'larda kurulmuş bir çarşı. Burası kısıt dışında kalıyor
(konut 96) ve bu doğru. Belgelerde ve testlerde adı düzeltildi. Uygulamanın varsayılan noktası da aynı yerde kaldı.

| Nokta | Konut | Tarım | GES |
|---|---|---|---|
| Governor's Palace | kısıtlı | kısıtlı | kısıtlı |
| Capitol | kısıtlı | kısıtlı | kısıtlı |
| Merchants Square | 96 | 54 | 90 |
| Wren Building | 94 | 54 | 65 |

## Doğrulama

Değişmedi (konut 0,826, tarım 0,43, GES 0,63). 0,75 km² alanın 814 km²'lik bölgede etkisi yok. Bu kısıt istatistiği
değil, bir yer sorgulandığında doğru cevabı vermeyi sağlıyor.

## Testler

`tests/test_iller.py`'ye 1 test (toplam 96): Governor's Palace ve Capitol bütün senaryolarda "tarihi koruma bölgesi"
nedeniyle kısıtlı, Wren Building kısıtsız.
