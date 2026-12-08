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
