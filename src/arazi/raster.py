"""Raster okuma/yazma yardımcıları.

Projedeki bütün rasterlar aynı **referans grid** üzerinde olmalı: aynı CRS (TM30),
aynı piksel boyutu (30 m), aynı köşe noktası ve aynı satır/sütun sayısı.
Ancak o zaman Aşama 5'te katmanları piksel piksel üst üste koyabiliriz (map algebra).
Referans grid, Aşama 2'de üretilen `dem.tif` dosyasıdır.
"""
from pathlib import Path

import numpy as np
import rasterio

from arazi.config import PROCESSED_DIR

REFERANS = PROCESSED_DIR / "dem.tif"   # notebook'lar için (tek il)


def kaydet(dosya: Path, dizi: np.ndarray, transform, crs, nodata=np.nan, dtype="float32") -> None:
    """Tek bantlı, sıkıştırılmış GeoTIFF olarak kaydet.

    Sürekli veri: dtype="float32", nodata=NaN (varsayılan).
    Kategorik veri (sınıf kodları): ör. dtype="uint8", nodata=0.
    """
    profil = {
        "driver": "GTiff", "height": dizi.shape[0], "width": dizi.shape[1], "count": 1,
        "dtype": dtype, "crs": crs, "transform": transform, "nodata": nodata,
        "compress": "deflate", "predictor": 3 if dtype.startswith("float") else 2, "tiled": True,
    }
    with rasterio.open(dosya, "w", **profil) as dst:
        dst.write(dizi.astype(dtype), 1)


def oku(dosya: Path) -> tuple[np.ndarray, dict]:
    """Rasterı NaN'lı float dizi ve profil olarak oku (tam sayı rasterlar da float'a çevrilir)."""
    with rasterio.open(dosya) as src:
        return src.read(1, masked=True).astype("float32").filled(np.nan), src.profile
