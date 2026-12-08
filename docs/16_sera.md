# Aşama 16 – Seralar: örtü altı tarım sınıfı

Aşama 15'te Antalya'da seraların uydu verisinde "yapılaşmış alan" göründüğü bulundu ([docs/15](15_antalya.md)).
Bu aşamada Trabzon'daki ağaç tarımına ([docs/13](13_karadeniz_ayarlari.md)) benzer bir il ayarıyla düzeltildi.

```toml
[antalya.model]
sera = true
```

```bash
uv run python scripts/il_hazirla.py antalya --yeniden risk --dogrulama
```

## Ne yapıldı?

1. **Veri hazırlama** (`hazirlik.seralar`, `hazirlik.ortu_alti_tarim`): OSM'deki sera alanları ve sera binaları
   (`landuse=greenhouse_horticulture`, `building=greenhouse`) indiriliyor. İçlerine düşen pikseller (su hariç) yeni
   bir sınıfa, **örtü altı tarım (kod 42)**, çevriliyor. Poligonlar `vektor.gpkg`'de `seralar` katmanına yazılıyor.
2. **Model:**

   | Senaryo | Yapılaşmış alan (50) | Örtü altı tarım (42) |
   |---|---|---|
   | Konut | kısıtsız, en yüksek puan (1,0) | kısıtsız, tarım arazisiyle aynı (0,4) |
   | Tarım | kısıtlı (mevcut yapı) | kısıtsız, **tam puan (1,0)** |
   | GES | kısıtlı | kısıtsız, tarım arazisiyle aynı (0,3) |

3. **Doğrulama:**
   - Konut: Seralar "2000–2020 yeni yapılaşma" hedefinden de, "boş kalan arazi" karşıtından da çıkarılıyor. GHSL
     onları yapı sayıyor, yani ikisine de ait değiller.
   - Tarım: Seralar hedefe (bugünkü tarım) giriyor.

## Sonuçlar

| | Önce | Sonra |
|---|---|---|
| OSM sera poligonu | – | 76.665 |
| Örtü altı tarım | – | 157 km² |
| WorldCover yapılaşmış alan | 527 km² | 414 km² (−%21) |
| Konut doğrulamasında yeni yapılaşma | 26.208 piksel | 22.436 piksel (seralar çıktı, −%14) |
| **Konut AUC** | 0,943 | **0,942** |
| Doğal kriterlerle AUC | 0,871 | 0,863 |
| Tarım doğrulamasında hedef | 1,80 milyon piksel | 1,97 milyon piksel |
| Tarım AUC | 0,908 | 0,909 |

| Yer | Konut | Tarım | Not |
|---|---|---|---|
| Kumluca, OSM'de kayıtlı sera (36,3692 K, 30,2925 D) | 83 (önce yapı: 98) | **93** (önce kısıtlı) | örtü altı tarım |
| Kumluca, 300 m ötesi (36,37 K, 30,29 D) | 98 | Kısıtlı (yapı) | OSM'de sera yok, hâlâ "yapı" |

### Konut AUC şişkin değilmiş

Aşama 15'te konut AUC'sinin (0,94) seralar yüzünden şişkin olabileceği yazılmıştı. Seralar çıkarılınca AUC
0,943'ten 0,942'ye indi, yani neredeyse hiç değişmedi. Seralar ile gerçek yeni yapılar aynı düz kıyı ovalarında. Model
ikisine benzer puan veriyor, ve birini çıkarmak ayrım gücünü değiştirmiyor. Tahmin yanlıştı. Ölçmeden "şişkin" demek
yerine ölçmek gerekiyordu.

Düzeltmenin asıl etkisi tarım senaryosunda: İlin en yoğun tarımı artık "mevcut yapı" diye kısıtlı değil.

### Sınırlar

- **OSM'ye bağlı:** Yalnızca OSM'de çizilmiş seralar düzeliyor. Kumluca'da 300 m ötedeki sera OSM'de olmadığı için
  hâlâ yapı. WorldCover'da yapı görünen ama gerçekte sera olan alanın ne kadarının OSM'de olduğu bilinmiyor.
- **Konutta 83:** Sera konutta hâlâ yüksek puan alıyor, çünkü arazi örtüsünün konuttaki ağırlığı yalnızca %3. Yeri
  düz, yola ve hizmetlere yakın. Bu yanlış değil: Seralar gerçekten de kent genişlemesinin baskısı altındaki ova
  arazileri. Ama "sera konuta açılmalı" demek bir tarım arazisi koruma kararı. Model bunu ayrıca kısıtlamıyor.
- **GES'te 86:** Aynı sebeple sera GES için de yüksek puanlı. Gerçekte serada GES kurulmaz. Gerekirse 42 GES'te
  kısıt yapılabilir.

## Testler

Antalya testleri güncellendi (toplam 87): OSM'deki serada tarımın "çok uygun" ve arazinin "örtü altı tarım" olması,
OSM'de olmayan seranın hâlâ yapı sayılması, konut doğrulamasında seraların hedeften çıkarılması.
