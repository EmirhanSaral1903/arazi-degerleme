"""Copernicus GLO-30 sayısal yükseklik modeli (DEM) indirme ve yardımcıları.

Kaynak: Copernicus DEM, AWS Open Data (https://registry.opendata.aws/copernicus-dem/).
Veri 1°x1°'lik paftalar halinde, Cloud Optimized GeoTIFF (COG) olarak yayınlanıyor.
"""
import math
from pathlib import Path

import numpy as np
import requests

BUCKET_URL = "https://copernicus-dem-30m.s3.amazonaws.com"


def pafta_adi(enlem: int, boylam: int) -> str:
    """Sol alt köşesi (enlem, boylam) olan paftanın adı. Örn: N40, E029."""
    ns = "N" if enlem >= 0 else "S"
    ew = "E" if boylam >= 0 else "W"
    return f"Copernicus_DSM_COG_10_{ns}{abs(enlem):02d}_00_{ew}{abs(boylam):03d}_00_DEM"


def paftalar(bounds) -> list[str]:
    """(minx, miny, maxx, maxy) derece kutusunu kapsayan pafta adları."""
    minx, miny, maxx, maxy = bounds
    return [
        pafta_adi(enlem, boylam)
        for enlem in range(math.floor(miny), math.ceil(maxy))
        for boylam in range(math.floor(minx), math.ceil(maxx))
    ]


def indir(bounds, hedef_klasor: Path) -> list[Path]:
    """Kutuyu kapsayan paftaları indirir. Zaten inmiş olanları atlar."""
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    dosyalar = []
    for ad in paftalar(bounds):
        dosya = hedef_klasor / f"{ad}.tif"
        if not dosya.exists():
            url = f"{BUCKET_URL}/{ad}/{ad}.tif"
            with requests.get(url, stream=True, timeout=120) as r:
                if r.status_code == 404:  # tamamen denizde kalan paftalar yayınlanmıyor
                    print(f"  yok (deniz?): {ad}")
                    continue
                r.raise_for_status()
                gecici = dosya.with_suffix(".part")
                with open(gecici, "wb") as f:
                    for parca in r.iter_content(chunk_size=1 << 20):
                        f.write(parca)
                gecici.rename(dosya)
            print(f"  indirildi: {dosya.name} ({dosya.stat().st_size / 1e6:.1f} MB)")
        dosyalar.append(dosya)
    return dosyalar


def egim_baki(dem: np.ndarray, piksel: float) -> tuple[np.ndarray, np.ndarray]:
    """Horn (1981) yöntemiyle eğim (derece) ve bakı (derece, kuzeyden saat yönünde).

    Her piksel için 3x3 komşuluktaki 8 pikselden x ve y yönündeki yükseklik değişimi
    (dz/dx, dz/dy) hesaplanır. Bu, GDAL'in `gdaldem slope` komutunun varsayılan yöntemidir.

        a b c
        d e f      dz/dx = ((c + 2f + i) - (a + 2d + g)) / (8 * piksel)
        g h i      dz/dy = ((g + 2h + i) - (a + 2b + c)) / (8 * piksel)

    Kenar pikselleri ve NaN komşusu olan pikseller NaN olur.
    """
    p = np.pad(dem, 1, mode="constant", constant_values=np.nan)
    a, b, c = p[:-2, :-2], p[:-2, 1:-1], p[:-2, 2:]
    d, f = p[1:-1, :-2], p[1:-1, 2:]
    g, h, i = p[2:, :-2], p[2:, 1:-1], p[2:, 2:]

    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * piksel)
    dzdy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * piksel)  # satırlar güneye doğru artar

    egim = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    # Bakı: yamacın baktığı yön (aşağı doğru eğim yönü). 0 = kuzey, 90 = doğu
    baki = (np.degrees(np.arctan2(-dzdx, dzdy)) + 360) % 360
    baki[egim < 0.5] = np.nan  # düz alanların bakısı tanımsız
    return egim, baki


def tepe_golgesi(egim: np.ndarray, baki: np.ndarray, azimut=315.0, yukseklik=45.0) -> np.ndarray:
    """Hillshade: güneş kuzeybatıdan (315°) 45° yükseklikten vuruyormuş gibi gölgelendirme (0-1)."""
    e, b = np.radians(egim), np.radians(np.nan_to_num(baki, nan=0.0))
    z, az = np.radians(90 - yukseklik), np.radians(azimut)
    return np.clip(np.cos(z) * np.cos(e) + np.sin(z) * np.sin(e) * np.cos(az - b), 0, 1)
