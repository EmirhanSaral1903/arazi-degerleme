"""Çok il altyapısı: il tanımları, klasörler, ile bağlı sorgu ve veri hazırlama yardımcıları."""
import json

import numpy as np
import pytest
from rasterio.transform import from_origin
from shapely.geometry import LineString

from arazi.config import web_dizini
from arazi.hazirlik import UZAK, _mesafe, wc_paftalari
from arazi.iller import il_bilgisi, iller, tm_dilimi
from arazi.mcda import KATMANLAR, SENARYOLAR, veri_agirliklari


def test_tm_dilimi():
    assert tm_dilimi(29.9) == "EPSG:5254"      # Kocaeli → TM30
    assert tm_dilimi(30.4) == "EPSG:5254"      # Sakarya → TM30
    assert tm_dilimi(39.7) == "EPSG:5257"      # Trabzon → TM39
    assert tm_dilimi(27.1) == "EPSG:5253"      # İzmir → TM27
    assert tm_dilimi(43.5) == "EPSG:5258"      # Van → TM42


def test_iller_toml_tutarli():
    for kod, il in iller().items():
        assert kod == il.kod and kod.isascii() and kod.islower()
        assert il.crs in {f"EPSG:{k}" for k in range(5253, 5259)}
        assert il.bolge in {"Marmara", "Ege", "Akdeniz", "İç Anadolu", "Karadeniz", "Doğu Anadolu", "Güneydoğu Anadolu"}
    with pytest.raises(KeyError, match="tanımlı değil"):
        il_bilgisi("atlantis")


@pytest.mark.parametrize("kod", [k for k in iller() if (web_dizini(k) / "katmanlar" / "katmanlar.json").exists()])
def test_web_paketi_tam(kod):
    """Web paketi hazır her ilde 13 katman, ilçe sınırları ve 3 senaryonun harita katmanları var."""
    veri, katman = web_dizini(kod) / "veri", web_dizini(kod) / "katmanlar"
    assert all((veri / dosya).exists() for dosya in KATMANLAR.values())
    assert (veri / "vektor.gpkg").exists()
    bilgi = json.loads((katman / "katmanlar.json").read_text(encoding="utf-8"))
    assert set(bilgi) == set(SENARYOLAR)
    for b in bilgi.values():
        assert (katman / b["dosya"]).exists() and (katman / b["kararlilik_dosya"]).exists()
    for ad, w in veri_agirliklari(kod).items():          # varsa öğrenilen ağırlıklar
        assert set(w) == {k.ad for k in SENARYOLAR[ad].kriterler} and sum(w.values()) == pytest.approx(1)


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
    assert kiyi.ilce == "Yomra" and kiyi.senaryolar["konut"].puan == pytest.approx(94, abs=1)
    vadi = nokta_sorgula(40.815, 39.612, il="trabzon")         # Maçka vadisi: %57 eğim, orman
    assert vadi.senaryolar["konut"].sinif == "Kısıtlı"


def test_trabzon_dogrulama():
    r = json.loads((web_dizini("trabzon") / "katmanlar" / "dogrulama.json").read_text(encoding="utf-8"))
    assert set(r) == {"konut", "tarim", "ges"}
    assert r["konut"]["auc"] > 0.9                             # yapılaşma dar, düz kıyı şeridinde
    assert r["tarim"]["n_hedef"] < 20_000                      # WorldCover'da tarım arazisi ilin ~%0,1'i (fındık = ağaç)
