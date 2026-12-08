"""Web haritası yardımcıları ve repodaki hazır katmanların tutarlılığı."""
import io
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from arazi.mcda import KATMANLAR, SENARYOLAR, katman_yolu, uygunluk
from arazi.raster import oku
from arazi.webharita import enlem_boylam_sinirlari, png_bayt, renklendir, webe_tasi

KATMANLAR_DIR = Path(__file__).resolve().parents[1] / "web" / "iller" / "kocaeli" / "katmanlar"


def test_renklendir_ozel_degerler():
    rgba = renklendir(np.array([[np.nan, 0.0, 100.0, 20.0]], dtype="float32"))
    assert rgba[0, 0, 3] == 0                                  # veri yok: saydam
    assert tuple(rgba[0, 1]) == (150, 150, 150, 110)           # kısıtlı: gri
    r, g, _, a = rgba[0, 2]
    assert g > r and a == 200                                  # 100: yeşil
    r, g, _, _ = rgba[0, 3]
    assert r > g                                               # 20: kırmızı


@pytest.fixture(scope="module")
def web_L():
    return {ad: webe_tasi(*oku(katman_yolu(ad))) for ad in KATMANLAR}


def test_sinirlar_json_ile_ayni():
    _, profil = oku(katman_yolu("egim"))
    bilgi = json.loads((KATMANLAR_DIR / "katmanlar.json").read_text(encoding="utf-8"))
    for ad in SENARYOLAR:
        assert np.allclose(bilgi[ad]["sinirlar"], enlem_boylam_sinirlari(profil))


@pytest.mark.parametrize("ad", list(SENARYOLAR))
def test_anlik_harita_hazir_png_ile_ayni(web_L, ad):
    """Web arayüzü özel ağırlıklarda haritayı anlık hesaplıyor. Varsayılan ağırlıkla repodaki PNG'nin aynısı çıkmalı.

    Fark çıkarsa: model değişmiş ama `uv run python scripts/web_veri.py` çalıştırılmamış demektir.
    """
    anlik = np.array(Image.open(io.BytesIO(png_bayt(uygunluk(SENARYOLAR[ad], web_L)))))
    hazir = np.array(Image.open(KATMANLAR_DIR / f"uygunluk_{ad}.png"))
    assert anlik.shape == hazir.shape
    assert (anlik == hazir).all()


@pytest.mark.parametrize("ad", list(SENARYOLAR))
def test_kararlilik_haritasi_hazir_png_ile_ayni(web_L, ad):
    """Özel ağırlıkta kararlılık haritası da anlık hesaplanıyor. Varsayılanla repodaki PNG çıkmalı.

    Tam eşitlik aranmıyor: 200 × kriter matris çarpımı (float32) işletim sistemine göre farklı BLAS ile
    son basamakta farklı yuvarlanabiliyor. Puanı tam sınıf sınırında (ör. 80,0) olan bir pikselde bir deneme
    sınırın öbür tarafına düşüyor ve oran 1/200 kayıyor. Windows'ta üretilen PNG'yi Linux'ta (CI) bu yüzden
    birkaç piksel farkla buluyoruz. Model hatası olsa fark binde birin çok üstünde olurdu.
    """
    from arazi.mcda import kararlilik_haritasi
    anlik = np.array(Image.open(io.BytesIO(png_bayt(kararlilik_haritasi(SENARYOLAR[ad], web_L), kararlilik=True))))
    hazir = np.array(Image.open(KATMANLAR_DIR / f"kararlilik_{ad}.png"))
    assert anlik.shape == hazir.shape
    farkli = np.any(anlik != hazir, axis=-1)
    assert farkli.mean() < 0.001


def test_pdf_rapor(web_L):
    import geopandas as gpd
    from arazi.pdf_rapor import pdf_rapor
    from arazi.sorgu import nokta_sorgula
    from arazi.webharita import web_izgarasi
    _, profil = oku(katman_yolu("egim"))
    tr, _, _ = web_izgarasi(profil)
    rgba = {ad: np.array(Image.open(KATMANLAR_DIR / f"uygunluk_{ad}.png")) for ad in SENARYOLAR}
    ilceler = gpd.read_file(KATMANLAR_DIR.parent / "veri" / "vektor.gpkg", layer="ilceler").to_crs(3857)
    pdf = pdf_rapor(nokta_sorgula(40.7170, 29.8200), ("nokta", (40.7170, 29.8200)), rgba, tr, ilceler)
    assert pdf[:5] == b"%PDF-"
    assert pdf.count(b"/Type /Page") - pdf.count(b"/Type /Pages") == 2   # özet + kriter dökümü
