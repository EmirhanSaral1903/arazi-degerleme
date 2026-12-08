"""Web uygulaması için küçültülmüş veri paketi ve harita katmanları üretir.

    web/veri/       sorgunun kullandığı 13 katman (yuvarlanmış, sıkıştırılmış) + ilçe sınırları
    web/katmanlar/  haritada gösterilen uygunluk katmanları (EPSG:3857, renkli PNG) + sınır bilgisi

Önce notebook'ları 00–05 çalıştırmış olmak gerekir (data/processed dolu olmalı).

    uv run python scripts/web_veri.py
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KAYNAK = ROOT / "data" / "processed"
HEDEF = ROOT / "web" / "veri"
KATMAN_HEDEF = ROOT / "web" / "katmanlar"

# Bu script'teki bütün arazi.* modülleri web paketini okusun (harita ve sorgu aynı veriden gelsin)
os.environ["ARAZI_VERI_DIR"] = str(HEDEF)

import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402

from arazi.mcda import KATMANLAR, SENARYOLAR, katman_yolu, uygunluk  # noqa: E402
from arazi.raster import oku  # noqa: E402
from arazi.webharita import enlem_boylam_sinirlari, png_bayt, webe_tasi  # noqa: E402

# katman: yuvarlama adımı. Kategorik katmanlar (arazi, kisit) olduğu gibi kalır
HASSASIYET = {
    "egim": 0.5,      # %
    "baki": 1.0,      # derece
    "hand": 0.5,      # m
    "hastane": 0.1,   # dakika
    "yol": 10, "arter": 10, "egitim": 10, "market": 10, "merkez": 10, "fay": 10, "akarsu": 10,  # m
}


def veri_paketi():
    HEDEF.mkdir(parents=True, exist_ok=True)
    toplam = 0
    for ad, dosya in KATMANLAR.items():
        with rasterio.open(KAYNAK / dosya) as src:
            profil = src.profile
            veri = src.read(1)
        if ad in HASSASIYET:
            adim = HASSASIYET[ad]
            veri = (np.round(veri / adim) * adim).astype(veri.dtype)  # yuvarlama sıkıştırmayı çok iyileştirir
        profil.update(compress="zstd", zstd_level=19, tiled=True, blockxsize=256, blockysize=256)
        with rasterio.open(HEDEF / dosya, "w", **profil) as dst:
            dst.write(veri, 1)
        toplam += (HEDEF / dosya).stat().st_size
        print(f"{dosya:22s} {(HEDEF / dosya).stat().st_size / 1e6:6.1f} MB")

    # Sorgu modülü ilçe adı için sadece 'ilceler' katmanını kullanıyor
    ilceler = gpd.read_file(KAYNAK / "kocaeli_vektor.gpkg", layer="ilceler")
    ilceler["geometry"] = ilceler.simplify(20)
    gpkg = HEDEF / "kocaeli_vektor.gpkg"
    gpkg.unlink(missing_ok=True)
    ilceler.to_file(gpkg, layer="ilceler", driver="GPKG")
    toplam += gpkg.stat().st_size
    print(f"{'kocaeli_vektor.gpkg':22s} {gpkg.stat().st_size / 1e6:6.1f} MB\n{'TOPLAM':22s} {toplam / 1e6:6.1f} MB")


def harita_katmanlari():
    """Uygunluk puanlarını web paketinden hesaplayıp EPSG:3857'de renkli, saydam PNG olarak kaydet."""
    KATMAN_HEDEF.mkdir(parents=True, exist_ok=True)
    L = {ad: oku(katman_yolu(ad))[0] for ad in KATMANLAR}
    _, profil = oku(katman_yolu("egim"))
    bilgi = {}
    for ad, senaryo in SENARYOLAR.items():
        hedef = webe_tasi(uygunluk(senaryo, L), profil)
        dosya = KATMAN_HEDEF / f"uygunluk_{ad}.png"
        dosya.write_bytes(png_bayt(hedef, optimize=True))
        bilgi[ad] = {"baslik": senaryo.baslik, "dosya": dosya.name, "sinirlar": enlem_boylam_sinirlari(profil)}
        print(f"{dosya.name:22s} {hedef.shape[1]}×{hedef.shape[0]}  {dosya.stat().st_size / 1e6:.1f} MB")
    (KATMAN_HEDEF / "katmanlar.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    veri_paketi()
    harita_katmanlari()
