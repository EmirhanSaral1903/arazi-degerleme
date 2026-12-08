"""En uygun alanları bulma (yer_bul.py): oyuncak raster ve repodaki gerçek veri."""
import numpy as np
import pytest
from rasterio.transform import from_origin

from arazi.yer_bul import piksel_alanlari, uygun_alanlari_bul

# 100 m'lik metrik ızgara (TM30): 1 piksel = 1 ha
TR = from_origin(400_000, 4_520_000, 100, 100)
CRS = "EPSG:5254"


def _harita():
    puan = np.full((40, 40), 50, dtype="float32")
    puan[2:12, 2:12] = 85          # A: 100 ha, ortalama 85
    puan[20:24, 20:24] = 98        # B: 16 ha, ortalama 98
    puan[30:32, 30:32] = 99        # C: 4 ha, çok yüksek ama küçük
    puan[35, 0:30] = 90            # 1 piksel genişliğinde şerit (yol kenarı gibi): alan sayılmamalı
    puan[0, 39] = np.nan
    return puan


def test_siralama_ve_min_alan():
    alanlar = uygun_alanlari_bul(_harita(), TR, CRS, esik=80, min_ha=10)
    assert [round(a.alan_ha) for a in alanlar] == [16, 100]          # C 10 ha'dan küçük, şerit temizlendi
    assert [a.sira for a in alanlar] == [1, 2]
    assert alanlar[0].ort_puan == pytest.approx(98) and alanlar[0].en_az_puan == 98


def test_buyukluge_gore_ve_n():
    alanlar = uygun_alanlari_bul(_harita(), TR, CRS, esik=80, min_ha=1, n=2, sirala="alan")
    assert [round(a.alan_ha) for a in alanlar] == [100, 16]


def test_esik_ve_bolge():
    assert [round(a.alan_ha) for a in uygun_alanlari_bul(_harita(), TR, CRS, esik=90, min_ha=1)] == [16]   # C 2 piksel dar
    assert [round(a.alan_ha) for a in
            uygun_alanlari_bul(_harita(), TR, CRS, esik=90, min_ha=1, temizle=False)] == [4, 16, 30]
    bolge = np.zeros((40, 40), dtype=bool)
    bolge[:20, :20] = True
    assert [round(a.alan_ha) for a in uygun_alanlari_bul(_harita(), TR, CRS, esik=80, min_ha=1, bolge=bolge)] == [100]
    assert uygun_alanlari_bul(_harita(), TR, CRS, esik=99.5, min_ha=1) == []


def test_temizlemesiz_serit_bulunur():
    alanlar = uygun_alanlari_bul(_harita(), TR, CRS, esik=89, min_ha=20, temizle=False)
    assert [round(a.alan_ha) for a in alanlar] == [30]                # şerit: 30 piksel


def test_geometri_ve_ilce():
    kod = np.zeros((40, 40), dtype="uint8")
    kod[:, 15:] = 2
    alanlar = uygun_alanlari_bul(_harita(), TR, CRS, esik=80, min_ha=10, ilce_kodlari=kod, ilce_adlari=["X", "Y"])
    b, a = alanlar
    assert (b.ilce, a.ilce) == ("Y", None)                            # A'nın ilçesi 0 (ilçe yok)
    assert a.geometri.geom_type == "Polygon" and a.geometri.contains(a.geometri.point_on_surface())
    assert 40.7 < a.enlem < 40.9 and 28.8 < a.boylam < 29.0           # TM30 → WGS84 dönüşümü
    assert "POLYGON" in a.wkt


def test_web_mercator_piksel_alani():
    tr = from_origin(0, 0, 100, 100)                                  # ekvator: ölçek 1
    assert piksel_alanlari(tr, 1, "EPSG:3857")[0, 0] == pytest.approx(10_000, rel=1e-4)
    y = 4_990_000                                                     # ~40,9° K: yerde cos² küçülme
    tr = from_origin(0, y, 100, 100)
    lat = np.degrees(np.arctan(np.sinh((y - 50) / 6378137.0)))
    assert piksel_alanlari(tr, 1, "EPSG:3857")[0, 0] == pytest.approx(10_000 * np.cos(np.radians(lat)) ** 2)
    assert piksel_alanlari(TR, 3, CRS).ravel().tolist() == [10_000] * 3


def test_gercek_veride_konut_alanlari():
    from arazi.mcda import KATMANLAR, SENARYOLAR, katman_yolu, uygunluk
    from arazi.raster import oku
    from arazi.webharita import web_izgarasi, webe_tasi
    _, profil = oku(katman_yolu("egim"))
    tr, _, _ = web_izgarasi(profil)
    L = {ad: webe_tasi(*oku(katman_yolu(ad))) for ad in KATMANLAR}
    alanlar = uygun_alanlari_bul(uygunluk(SENARYOLAR["konut"], L), tr, "EPSG:3857", esik=80, min_ha=10, n=5)
    assert len(alanlar) == 5
    assert all(a.alan_ha >= 10 and a.ort_puan >= 80 and a.en_az_puan >= 80 for a in alanlar)
    assert [a.ort_puan for a in alanlar] == sorted([a.ort_puan for a in alanlar], reverse=True)
    for a in alanlar:                                                 # Kocaeli içinde
        assert 40.5 < a.enlem < 41.25 and 29.3 < a.boylam < 30.4
