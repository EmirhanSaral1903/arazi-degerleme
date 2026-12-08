"""SoilGrids 2.0'dan (ISRIC) Kocaeli için toprak katmanları: 30 m model ızgarasına taşınmış, 0–30 cm ortalaması.

    uv run python scripts/toprak.py

SoilGrids dünya geneli 250 m'lik, makine öğrenmesiyle tahmin edilmiş toprak özellikleri haritasıdır (CC BY 4.0).
Dosyalar bulutta Cloud Optimized GeoTIFF / VRT olarak durur. GDAL'ın /vsicurl/ sürücüsü sadece Kocaeli'nin
düştüğü parçaları indirir (bütün dünyayı değil).

Bu katmanlar tarım modeline kriter olarak denendi ama eklenmedi: Kocaeli'de 250 m'lik SoilGrids toprakları
neredeyse tekdüze gösteriyor ve tarım arazisini ayırt etmiyor (bkz. docs/08_dogrulama_ve_yer_secimi.md, "Toprak deneyi").
Deneyi scripts/dogrulama.py yeniden üretir.

Çıktı (data/kocaeli/processed/, repoya girmez):
    toprak_ph.tif    pH (su ile)
    toprak_kil.tif   kil, %
    toprak_soc.tif   organik karbon, g/kg
    toprak_tas.tif   taş ve çakıl (kaba parça), hacimce %
"""
import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject
from scipy import ndimage

from arazi.config import islenmis_dizini
from arazi.raster import oku

KAYNAK = "/vsicurl/https://files.isric.org/soilgrids/latest/data/{ozellik}/{ozellik}_{derinlik}_mean.vrt"
HEDEF = islenmis_dizini("kocaeli")   # deney yalnızca Kocaeli için yapıldı

# 0–30 cm: üç katmanın kalınlığa göre ağırlıklı ortalaması (bitki köklerinin çoğu burada)
DERINLIKLER = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15}
# SoilGrids birimi → bizim birim (bölen)
OZELLIKLER = {
    "ph": ("phh2o", 10),      # pH×10 → pH
    "kil": ("clay", 10),      # g/kg → %
    "soc": ("soc", 10),       # dg/kg → g/kg
    "tas": ("cfvo", 10),      # cm³/dm³ → %
}


def indir(ozellik: str, derinlik: str, profil: dict) -> np.ndarray:
    hedef = np.full((profil["height"], profil["width"]), np.nan, dtype="float32")
    with rasterio.Env(GDAL_HTTP_TIMEOUT=120, GDAL_HTTP_MAX_RETRY=5, GDAL_HTTP_RETRY_DELAY=3,
                      GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(KAYNAK.format(ozellik=ozellik, derinlik=derinlik)) as src:
            reproject(rasterio.band(src, 1), hedef, src_nodata=src.nodata, dst_nodata=np.nan,
                      dst_transform=profil["transform"], dst_crs=profil["crs"], resampling=Resampling.bilinear)
    return hedef


def bosluklari_doldur(dizi: np.ndarray, gecerli: np.ndarray) -> np.ndarray:
    """SoilGrids kent merkezlerinde ve su kenarında boş. Model alanındaki boşlukları en yakın dolu pikselle doldur."""
    bos = np.isnan(dizi)
    if not (bos & gecerli).any():
        return dizi
    _, (i, j) = ndimage.distance_transform_edt(bos, return_indices=True)
    dolu = dizi[i, j]
    return np.where(gecerli, dolu, np.nan).astype("float32")


def main():
    egim, profil = oku(HEDEF / "egim.tif")
    gecerli = ~np.isnan(egim)
    toplam = sum(DERINLIKLER.values())
    for ad, (ozellik, bolen) in OZELLIKLER.items():
        ortalama = np.zeros_like(egim)
        for derinlik, kalinlik in DERINLIKLER.items():
            print(f"{ozellik} {derinlik} indiriliyor...", flush=True)
            ortalama += indir(ozellik, derinlik, profil) * kalinlik / toplam
        sonuc = bosluklari_doldur(ortalama / bolen, gecerli)
        bos_oran = np.isnan(ortalama[gecerli]).mean()
        cikti = profil | {"dtype": "float32", "nodata": np.nan, "compress": "deflate", "predictor": 3}
        with rasterio.open(HEDEF / f"toprak_{ad}.tif", "w", **cikti) as dst:
            dst.write(sonuc, 1)
        d = sonuc[gecerli]
        print(f"  toprak_{ad}.tif  medyan {np.median(d):.1f}  %5–95: {np.percentile(d, 5):.1f}–{np.percentile(d, 95):.1f}"
              f"  doldurulan boşluk %{bos_oran * 100:.1f}")


if __name__ == "__main__":
    main()
