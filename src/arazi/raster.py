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

REFERANS = PROCESSED_DIR / "dem.tif"


def kaydet(dosya: Path, dizi: np.ndarray, transform, crs, nodata=np.nan) -> None:
    """Tek bantlı float32 GeoTIFF olarak kaydet (sıkıştırılmış, NaN = nodata)."""
    profil = {
        "driver": "GTiff", "height": dizi.shape[0], "width": dizi.shape[1], "count": 1,
        "dtype": "float32", "crs": crs, "transform": transform, "nodata": nodata,
        "compress": "deflate", "predictor": 3, "tiled": True,
    }
    with rasterio.open(dosya, "w", **profil) as dst:
        dst.write(dizi.astype("float32"), 1)


def oku(dosya: Path) -> tuple[np.ndarray, dict]:
    """Rasterı NaN'lı float dizi ve profil olarak oku."""
    with rasterio.open(dosya) as src:
        return src.read(1, masked=True).filled(np.nan).astype("float32"), src.profile
