"""Uygunluk puanlarını web haritasında göstermek için yardımcılar (Aşama 7).

Tarayıcı GeoTIFF gösteremez. Puanlar Web Mercator (EPSG:3857) ızgarasına taşınıp renkli, saydam PNG'ye çevrilir
ve folium ImageOverlay ile sınırlarına oturtulur.

Hem scripts/web_veri.py (hazır PNG'ler) hem web/app.py (kullanıcı ağırlıklarıyla anlık harita) bunu kullanır.
"""
import io
import math

import matplotlib
import numpy as np
from PIL import Image
from rasterio.transform import array_bounds
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds

WEB_CRS = "EPSG:3857"
WEB_PIKSEL = 80  # m (EPSG:3857; Kocaeli enleminde yerde ~60 m). Görüntü için yeterli, PNG boyutunu küçük tutar
WEB_EN_COK = 4_000_000   # piksel: büyük illerde ızgara bu sayıya inecek kadar kabalaşır (bkz. web_izgarasi)
_RENK = matplotlib.colormaps["RdYlGn"]


def web_izgarasi(profil: dict):
    """Kaynak raster profilinden Web Mercator ızgarası: (transform, genişlik, yükseklik).

    Piksel WEB_PIKSEL, ama ızgara WEB_EN_COK pikseli geçerse kabalaştırılır. Uygulama özel ağırlıklı harita için
    bütün katmanları bu ızgarada bellekte tutuyor: İzmir 80 m'de 9 milyon piksel × 13 katman ≈ 470 MB'tı (Kocaeli
    96 MB). Büyük illerde ~120 m'ye çıkar. Kocaeli, Sakarya ve Trabzon sınırın altında, değişmez.
    """
    sinirlar = array_bounds(profil["height"], profil["width"], profil["transform"])  # (batı, güney, doğu, kuzey)
    tr, w, h = calculate_default_transform(profil["crs"], WEB_CRS, profil["width"], profil["height"],
                                           *sinirlar, resolution=WEB_PIKSEL)
    if w * h <= WEB_EN_COK:
        return tr, w, h
    piksel = math.ceil(WEB_PIKSEL * math.sqrt(w * h / WEB_EN_COK))   # tam sayı: ızgara her seferinde aynı çıksın
    return calculate_default_transform(profil["crs"], WEB_CRS, profil["width"], profil["height"],
                                       *sinirlar, resolution=piksel)


def webe_tasi(dizi: np.ndarray, profil: dict) -> np.ndarray:
    """Bir katmanı web ızgarasına taşı.

    nearest: "average" kısıtlı (0) ve yüksek puanlı pikselleri karıştırıp sahte düşük puanlı benekler üretiyordu.
    nearest her katmanda aynı kaynak pikseli seçtiği için "önce taşı sonra puanla" ile "önce puanla sonra taşı" aynı sonucu verir.
    """
    tr, w, h = web_izgarasi(profil)
    hedef = np.full((h, w), np.nan, dtype="float32")
    reproject(dizi.astype("float32"), hedef, src_transform=profil["transform"], src_crs=profil["crs"],
              dst_transform=tr, dst_crs=WEB_CRS, resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
    return hedef


def enlem_boylam_sinirlari(profil: dict) -> list:
    """folium için [[güney, batı], [kuzey, doğu]]."""
    tr, w, h = web_izgarasi(profil)
    bati, guney, dogu, kuzey = transform_bounds(WEB_CRS, "EPSG:4326", tr.c, tr.f + h * tr.e, tr.c + w * tr.a, tr.f)
    return [[guney, bati], [kuzey, dogu]]


def renklendir(puan: np.ndarray) -> np.ndarray:
    """0–100 puan → RGBA. Kısıtlı (0) yarı saydam gri, veri yok tamamen saydam."""
    rgba = (_RENK(np.clip((np.nan_to_num(puan) - 20) / 80, 0, 1)) * 255).astype("uint8")
    rgba[..., 3] = 200
    rgba[puan < 1] = (150, 150, 150, 110)
    rgba[np.isnan(puan)] = (0, 0, 0, 0)
    return rgba


_KARARLILIK_RENK = matplotlib.colormaps["viridis"]
KARARLILIK_ALT = 0.3   # bu oran ve altı en koyu renk


def renklendir_kararlilik(oran: np.ndarray) -> np.ndarray:
    """Kararlılık oranı (0–1) → RGBA. Koyu mor = kararsız, sarı = kararlı. Kısıtlı (−1) gri, veri yok saydam."""
    rgba = (_KARARLILIK_RENK(np.clip((np.nan_to_num(oran) - KARARLILIK_ALT) / (1 - KARARLILIK_ALT), 0, 1)) * 255
            ).astype("uint8")
    rgba[..., 3] = 200
    rgba[oran < 0] = (150, 150, 150, 110)
    rgba[np.isnan(oran)] = (0, 0, 0, 0)
    return rgba


def png_bayt(puan: np.ndarray, optimize: bool = False, kararlilik: bool = False) -> bytes:
    rgba = renklendir_kararlilik(puan) if kararlilik else renklendir(puan)
    tampon = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(tampon, format="PNG", optimize=optimize)
    return tampon.getvalue()
