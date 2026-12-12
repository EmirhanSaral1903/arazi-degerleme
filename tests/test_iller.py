"""Çok il altyapısı: il tanımları, klasörler, ile bağlı sorgu ve veri hazırlama yardımcıları."""
import json

import numpy as np
import pytest
from rasterio.transform import from_origin
from shapely.geometry import LineString

from arazi.config import web_dizini
from arazi.hazirlik import UZAK, _mesafe, wc_paftalari
from arazi.iller import il_bilgisi, iller, tm_dilimi, utm_dilimi
from arazi.mcda import SENARYOLAR, katman_yolu, katmanlar, senaryolar, senaryolari_kur, veri_agirliklari


def test_tm_dilimi():
    assert tm_dilimi(29.9) == "EPSG:5254"      # Kocaeli → TM30
    assert tm_dilimi(30.4) == "EPSG:5254"      # Sakarya → TM30
    assert tm_dilimi(39.7) == "EPSG:5257"      # Trabzon → TM39
    assert tm_dilimi(27.1) == "EPSG:5253"      # İzmir → TM27
    assert tm_dilimi(43.5) == "EPSG:5258"      # Van → TM42


def test_iller_toml_tutarli():
    for kod, il in iller().items():
        assert kod == il.kod and kod.isascii() and kod.islower()
        if il.ulke == "Türkiye":
            assert il.crs in {f"EPSG:{k}" for k in range(5253, 5259)}
            assert il.bolge in {"Marmara", "Ege", "Akdeniz", "İç Anadolu", "Karadeniz", "Doğu Anadolu", "Güneydoğu Anadolu"}
        else:
            assert il.crs.startswith(("EPSG:326", "EPSG:327"))   # WGS84 / UTM
    with pytest.raises(KeyError, match="tanımlı değil"):
        il_bilgisi("atlantis")


@pytest.mark.parametrize("kod", [k for k in iller() if (web_dizini(k) / "katmanlar" / "katmanlar.json").exists()])
def test_web_paketi_tam(kod):
    """Web paketi hazır her ilde modelin katmanları (13 + ile özgü), ilçe sınırları ve 3 senaryonun haritaları var."""
    veri, katman = web_dizini(kod) / "veri", web_dizini(kod) / "katmanlar"
    assert all((veri / dosya).exists() for dosya in katmanlar(kod).values())
    assert (veri / "vektor.gpkg").exists()
    bilgi = json.loads((katman / "katmanlar.json").read_text(encoding="utf-8"))
    assert set(bilgi) == set(senaryolar(kod))
    for b in bilgi.values():
        assert (katman / b["dosya"]).exists() and (katman / b["kararlilik_dosya"]).exists()
    for ad, w in veri_agirliklari(kod).items():          # varsa öğrenilen ağırlıklar
        assert set(w) == {k.ad for k in senaryolar(kod)[ad].kriterler} and sum(w.values()) == pytest.approx(1)


def test_sorgu_il_adini_kullanir():
    from arazi.sorgu import KapsamDisi, nokta_sorgula, rapor
    s = nokta_sorgula(40.8448, 29.4080, il="kocaeli")
    assert s.il == "kocaeli" and s.il_adi == "Kocaeli" and "/ Kocaeli" in rapor(s)
    with pytest.raises(KapsamDisi, match="Kocaeli"):
        nokta_sorgula(41.0, 39.7, il="kocaeli")          # Trabzon, Kocaeli ızgarasının dışında


def test_worldcover_paftalari():
    assert wc_paftalari((29.3, 40.5, 30.4, 41.25)) == ["N39E027", "N39E030"]   # Kocaeli (notebook 04 ile aynı)
    assert wc_paftalari((38.6, 40.5, 40.4, 41.1)) == ["N39E036", "N39E039"]    # Trabzon


def test_mesafe_izgara_disindaki_hedefi_gorur():
    tr = from_origin(0, 1000, 10, 10)                  # 100 × 100 piksel, 10 m
    kara = np.ones((100, 100), bool)
    disarida = [LineString([(-50, 0), (-50, 1000)])]   # ızgaranın 50 m solunda
    assert np.all(_mesafe(disarida, (100, 100), tr, kara) == UZAK)        # pay yoksa görünmez
    m = _mesafe(disarida, (100, 100), tr, kara, pay_piksel=10)
    assert m[0, 0] == pytest.approx(55, abs=10) and m[0, -1] == pytest.approx(1045, abs=10)


def test_mesafe_hedef_yoksa_uzak_ve_kara_disi_nan():
    tr = from_origin(0, 100, 10, 10)
    kara = np.ones((10, 10), bool)
    kara[0, 0] = False
    m = _mesafe([], (10, 10), tr, kara)
    assert np.isnan(m[0, 0]) and np.all(m[kara] == UZAK)


# --- İle özgü model ayarları ------------------------------------------------------------
def test_ayarsiz_il_varsayilan_modeli_kullanir():
    assert senaryolar("kocaeli") is SENARYOLAR and senaryolar("sakarya") is SENARYOLAR
    assert set(katmanlar("kocaeli")) == set(katmanlar("sakarya")) and "heyelan" not in katmanlar("kocaeli")


def test_trabzon_model_ayarlari():
    s = senaryolar("trabzon")
    assert "heyelan" in katmanlar("trabzon")
    assert [k.ad for k in s["konut"].kriterler][:4] == ["egim", "fay", "taskin", "heyelan"]
    assert s["konut"].tutarlilik < 0.1 and sum(s["konut"].agirliklar.values()) == pytest.approx(1)
    L = {"egim": np.array([20.0])}
    assert s["konut"].kriterler[0].fonksiyon(L)[0] == pytest.approx(2 / 3)       # [10, 40]: %20 → 0,67
    assert SENARYOLAR["konut"].kriterler[0].fonksiyon(L)[0] == pytest.approx(0.25)  # [5, 25]:  %20 → 0,25
    assert [k.ad for k in s["tarim"].kriterler] == [k.ad for k in SENARYOLAR["tarim"].kriterler]   # yalnız eşik
    assert s["konut"].egim_siniri == 60 and s["tarim"].egim_siniri is None and SENARYOLAR["konut"].egim_siniri is None
    with pytest.raises(KeyError, match="Bilinmeyen eşik"):
        senaryolari_kur({"konut.egimm": [1, 2]})


# --- Sakarya -----------------------------------------------------------------------------
def test_sakarya_referans_noktalar():
    from arazi.sorgu import nokta_sorgula
    ova = nokta_sorgula(40.80, 30.42, il="sakarya")          # Adapazarı ovası, kent merkezinin kuzeyi
    assert ova.ilce == "Adapazarı" and ova.il_adi == "Sakarya"
    assert ova.senaryolar["konut"].puan == pytest.approx(89, abs=1)
    assert ova.senaryolar["tarim"].puan == pytest.approx(100, abs=1)
    fay = nokta_sorgula(40.72, 30.36, il="sakarya")          # Arifiye, Kuzey Anadolu Fayı'na ~0,4 km
    k = fay.senaryolar["konut"]
    assert next(x for x in k.kriterler if x.ad == "fay").kayip > 20 and k.puan < ova.senaryolar["konut"].puan


def test_sakarya_dogrulama():
    r = json.loads((web_dizini("sakarya") / "katmanlar" / "dogrulama.json").read_text(encoding="utf-8"))
    assert set(r) == {"konut", "tarim"}                        # GES: OSM'de arazi tipi santral yok
    assert r["konut"]["auc"] > 0.75
    assert 0.45 < r["konut"]["kriter_auc"]["fay"] < 0.55       # Kocaeli'nin aksine fay etkisiz (Kocaeli 0,23)


# --- Trabzon -----------------------------------------------------------------------------
def test_trabzon_tm39_ve_referans_noktalar():
    from arazi.sorgu import nokta_sorgula
    assert il_bilgisi("trabzon").crs == "EPSG:5257"            # TM39: Marmara illerinden farklı dilim
    kiyi = nokta_sorgula(40.955, 39.860, il="trabzon")         # Yomra kıyısı: düz, yapılaşmış
    assert kiyi.ilce == "Yomra" and kiyi.senaryolar["konut"].puan == pytest.approx(95, abs=1)
    # LHASA bu hücrede "çok yüksek" (1 km'lik hücre arkadaki yamacı da kapsıyor), ama düz yerde heyelan cezası yok
    h = next(x for x in kiyi.senaryolar["konut"].kriterler if x.ad == "heyelan")
    assert h.puan == pytest.approx(1) and "düz yerde etkisiz" in h.ham
    vadi = nokta_sorgula(40.815, 39.612, il="trabzon")         # Maçka vadisi: %57 eğim, alçakta ağaç örtüsü
    assert "ağaç tarımı" in next(x.ham for x in vadi.senaryolar["tarim"].kriterler if x.ad == "arazi")
    assert vadi.senaryolar["tarim"].sinif != "Kısıtlı"         # fındık bahçesi artık orman kısıtına girmiyor
    egim = next(x for x in vadi.senaryolar["konut"].kriterler if x.ad == "egim")
    assert egim.puan == 0 and egim.kayip > 25                  # [10, 40] eşiğinde bile dik
    dik = nokta_sorgula(40.8131, 39.6104, il="trabzon")       # aynı vadide %71 eğim: konut için mutlak sınır %60
    assert dik.senaryolar["konut"].sinif == "Kısıtlı" and "çok dik" in dik.senaryolar["konut"].kisit_nedeni
    assert dik.senaryolar["tarim"].sinif != "Kısıtlı"          # sınır yalnızca konutta


def test_trabzon_dogrulama():
    r = json.loads((web_dizini("trabzon") / "katmanlar" / "dogrulama.json").read_text(encoding="utf-8"))
    assert set(r) == {"konut", "tarim", "ges"}
    assert r["konut"]["auc"] > 0.9                             # yapılaşma dar, düz kıyı şeridinde
    # Aşama 12'de hedef WorldCover tarım arazisiydi (7.669 piksel, ilin %0,1'i). Ağaç tarımı (41) eklenince
    # fındık bahçeleri de hedefte: hedef ~230 kat büyüdü, AUC 0,92'den ~0,55'e düştü (asıl zor soru artık içeride)
    assert r["tarim"]["n_hedef"] > 1_000_000 and r["tarim"]["auc"] < 0.7
    assert 0.55 < r["konut"]["kriter_auc"]["heyelan"] < 0.7


# --- İzmir -------------------------------------------------------------------------------
def test_izmir_tm27_ve_referans_nokta():
    from arazi.sorgu import nokta_sorgula
    assert il_bilgisi("izmir").crs == "EPSG:5253" and il_bilgisi("izmir").bolge == "Ege"
    assert senaryolar("izmir") is SENARYOLAR                   # ayar yok: varsayılan model
    ova = nokta_sorgula(38.165, 27.36, il="izmir")       # Torbalı ovası (27,36 D): düz, yapılaşmış
    assert ova.ilce == "Torbalı" and ova.senaryolar["konut"].puan == pytest.approx(90, abs=1)


def test_izmir_dogrulama():
    r = json.loads((web_dizini("izmir") / "katmanlar" / "dogrulama.json").read_text(encoding="utf-8"))
    assert set(r) == {"konut", "tarim", "ges"}
    assert r["ges"]["n_hedef"] > 1000                           # ilk kez yeterli GES örneği (OSM'de 783 santral)
    assert r["konut"]["kriter_auc"]["fay"] < 0.45               # Kocaeli gibi: yapılaşma graben ovalarında, faya yakın
    assert r["konut"]["fay_5km"]["hedef_payi"] > r["konut"]["fay_5km"]["alan_payi"]


# --- Antalya ------------------------------------------------------------------------------
def test_antalya_referans_noktalar():
    from arazi.sorgu import nokta_sorgula
    assert il_bilgisi("antalya").crs == "EPSG:5254" and il_bilgisi("antalya").bolge == "Akdeniz"
    ova = nokta_sorgula(36.93, 30.83, il="antalya")            # Aksu ovası: düz, yapılaşmış
    assert ova.ilce == "Aksu" and ova.senaryolar["konut"].puan == pytest.approx(89, abs=1)
    # Kumluca: WorldCover seraları "yapı" sanıyor. OSM'deki seralar örtü altı tarım (42), tarımda çok uygun (docs/16)
    sera = nokta_sorgula(36.3692, 30.2925, il="antalya")
    t = sera.senaryolar["tarim"]
    assert t.sinif == "Çok uygun" and "örtü altı tarım" in next(k.ham for k in t.kriterler if k.ad == "arazi")
    # OSM'de kayıtlı olmayan sera yapı olarak kalıyor (300 m ötede)
    assert nokta_sorgula(36.37, 30.29, il="antalya").senaryolar["tarim"].kisit_nedeni == "mevcut yapılaşmış alan"


def test_antalya_dogrulama():
    r = json.loads((web_dizini("antalya") / "katmanlar" / "dogrulama.json").read_text(encoding="utf-8"))
    assert set(r) == {"konut", "tarim", "ges"} and r["ges"]["n_hedef"] > 1000
    assert r["konut"]["kriter_auc"]["fay"] > 0.55                # ilk kez doğru yönde: yapılaşma faydan uzakta
    assert r["konut"]["fay_5km"]["hedef_payi"] < r["konut"]["fay_5km"]["alan_payi"]
    assert r["konut"]["n_sera_disarida"] > 20_000               # seralar yeni yapılaşma hedefinden çıkarıldı


def test_buyuk_ilde_web_izgarasi_kabalasir():
    from arazi.raster import oku
    from arazi.webharita import WEB_EN_COK, WEB_PIKSEL, web_izgarasi
    for il in ("kocaeli", "izmir", "antalya"):
        tr, w, h = web_izgarasi(oku(katman_yolu("egim", il))[1])
        assert w * h <= WEB_EN_COK
        assert (tr.a == WEB_PIKSEL) == (il == "kocaeli")        # küçük il 80 m'de kalıyor (hazır PNG'ler değişmedi)


# --- Balıkesir ----------------------------------------------------------------------------
def test_balikesir_referans_noktalar():
    from arazi.sorgu import nokta_sorgula
    assert il_bilgisi("balikesir").crs == "EPSG:5253" and senaryolar("balikesir") is SENARYOLAR
    gonen = nokta_sorgula(40.105, 27.65, il="balikesir")       # düz ilçe merkezi, faya 2,4 km
    k = gonen.senaryolar["konut"]
    assert gonen.ilce == "Gönen" and k.puan == pytest.approx(79, abs=1)
    assert next(x for x in k.kriterler if x.ad == "fay").kayip > 15
    ayvalik = nokta_sorgula(39.32, 26.70, il="balikesir")      # Ege kıyısı, faydan uzak
    assert ayvalik.ilce == "Ayvalık" and ayvalik.senaryolar["konut"].puan > k.puan


def test_balikesir_dogrulama():
    r = json.loads((web_dizini("balikesir") / "katmanlar" / "dogrulama.json").read_text(encoding="utf-8"))
    assert set(r) == {"konut", "tarim", "ges"} and r["konut"]["auc"] > 0.8
    assert r["konut"]["kriter_auc"]["fay"] < 0.45               # Kocaeli ve İzmir gibi: yapılaşma faya yakın ovalarda
    assert r["konut"]["fay_5km"]["hedef_payi"] > r["konut"]["fay_5km"]["alan_payi"]


# --- Williamsburg (Historic Triangle, ABD) -----------------------------------------------
def test_turkiye_disi_yardimcilar():
    assert utm_dilimi(-76.7, 37.3) == "EPSG:32618"             # Virginia → UTM 18K
    assert utm_dilimi(29.9, 40.8) == "EPSG:32635" and utm_dilimi(-70.0, -33.0) == "EPSG:32719"
    assert wc_paftalari((-77.0, 37.1, -76.4, 37.4)) == ["N36W078"]   # Batı Yarıküre pafta adı


def test_williamsburg_model_ve_referans_noktalar():
    from arazi.sorgu import nokta_sorgula
    b = il_bilgisi("williamsburg")
    assert b.ulke == "ABD" and b.crs == "EPSG:32618" and len(b.osm) == 3   # üç yönetim biriminin birleşimi
    s = senaryolar("williamsburg")
    assert all("fay" not in {k.ad for k in sen.kriterler} for sen in s.values())    # çevrede diri fay yok
    assert "fay" not in veri_agirliklari("williamsburg")["konut"]
    # Ağaç altındaki banliyö: Türkiye'de orman kısıtına girerdi, burada değil
    yeni = nokta_sorgula(37.2690, -76.7560, il="williamsburg")
    assert yeni.ilce == "James City County" and yeni.senaryolar["konut"].puan == pytest.approx(85, abs=1)
    assert SENARYOLAR["konut"].kisit({"kisit": np.array([0]), "arazi": np.array([10])})[0]
    assert not s["konut"].kisit({"kisit": np.array([0]), "arazi": np.array([10])})[0]
    jamestown = nokta_sorgula(37.2100, -76.7780, il="williamsburg")
    assert jamestown.senaryolar["konut"].kisit_nedeni.startswith("korunan alan")   # Colonial National Historical Park


def test_williamsburg_fema():
    from arazi.mcda import fema_guvenligi
    from arazi.sorgu import nokta_sorgula
    assert "fema" in katmanlar("williamsburg") and "fema" not in katmanlar("kocaeli")
    assert fema_guvenligi({"fema": np.array([0, 1, 2, 3])}).tolist() == [1.0, 0.5, 0.0, 0.0]
    taskin = next(k for k in senaryolar("williamsburg")["konut"].kriterler if k.ad == "taskin")
    assert taskin.katmanlar == ("fema",)
    k = nokta_sorgula(37.2707, -76.7075, il="williamsburg").senaryolar["konut"]   # Merchants Square
    assert next(x for x in k.kriterler if x.ad == "taskin").ham == "FEMA taşkın bölgesi dışında"
    assert k.puan == pytest.approx(96, abs=1)
    y = nokta_sorgula(37.2387, -76.5097, il="williamsburg").senaryolar["konut"]   # Yorktown kıyısı
    assert next(x for x in y.kriterler if x.ad == "taskin").ham == "FEMA kıyı dalga bölgesi (VE)"


def test_williamsburg_tarihi_bolge():
    from arazi.sorgu import nokta_sorgula
    assert il_bilgisi("williamsburg").model["tarihi_alanlar"] == ["W48916483"]
    for enlem, boylam in [(37.2743, -76.7022), (37.2714, -76.6933)]:      # Governor's Palace, Capitol
        s = nokta_sorgula(enlem, boylam, il="williamsburg")
        assert all(sen.kisit_nedeni == "tarihi koruma bölgesi" for sen in s.senaryolar.values())
    kolej = nokta_sorgula(37.2708, -76.7090, il="williamsburg")           # Wren Building: kolej, bölge dışında
    assert kolej.senaryolar["konut"].kisit_nedeni is None


def test_williamsburg_dogrulama():
    r = json.loads((web_dizini("williamsburg") / "katmanlar" / "dogrulama.json").read_text(encoding="utf-8"))
    assert set(r) == {"konut", "tarim", "ges"} and "fay_5km" not in r["konut"]
    assert 0.78 < r["konut"]["auc"] < 0.88                    # FEMA ile 0.71'den yükseldi
    assert r["konut"]["kriter_auc"]["taskin"] > 0.5             # HAND ile ters (0.37) idi
    assert r["tarim"]["auc"] < 0.5                              # ters: tarla kırsalda, çayır (çim) banliyöde
