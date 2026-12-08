"""En uygun alanları bul: "Bu nokta ne kadar uygun?" sorusunun tersi, "Nereye yapmalıyım?"

Puan haritasında eşiğin üstündeki pikseller bitişik gruplara (bölgelere) ayrılır. Çok küçük ve ince parçalar elenir,
kalan bölgeler ortalama puana (veya alana) göre sıralanır ve ilk n tanesi poligon olarak döner.

    alanlar = uygun_alanlari_bul(puan, transform, "EPSG:3857", esik=80, min_ha=10)

Gerçek yer seçimi analizleri de böyle çalışır: Tek tek iyi pikseller değil, yeterince büyük ve toplu bir alan aranır.
"""
from dataclasses import dataclass

import numpy as np
import shapely
from pyproj import Transformer
from rasterio.features import shapes
from rasterio.transform import Affine
from scipy import ndimage

YARICAP = 6378137.0   # Web Mercator küresi (m)


@dataclass
class UygunAlan:
    sira: int
    geometri: shapely.Geometry     # EPSG:4326
    alan_ha: float
    ort_puan: float
    en_az_puan: float              # bölgedeki en düşük piksel puanı (eşikten küçük olamaz)
    ilce: str | None
    enlem: float                   # bölgenin içinde kalan temsil noktası
    boylam: float

    @property
    def wkt(self) -> str:
        return shapely.to_wkt(self.geometri, rounding_precision=6)


def piksel_alanlari(tr: Affine, yukseklik: int, crs: str) -> np.ndarray:
    """Her satırın piksel alanı (m², yükseklik × 1). Web Mercator'da yerdeki boy cos(enlem) kadar küçülür."""
    alan = abs(tr.a * tr.e)
    if str(crs).upper() not in ("EPSG:3857", "EPSG:900913"):
        return np.full((yukseklik, 1), alan)
    y = tr.f + (np.arange(yukseklik) + 0.5) * tr.e
    enlem = np.arctan(np.sinh(y / YARICAP))
    return (alan * np.cos(enlem) ** 2)[:, None]


def uygun_alanlari_bul(puan: np.ndarray, tr: Affine, crs: str, esik: float = 80, min_ha: float = 10,
                       n: int = 5, bolge: np.ndarray | None = None, ilce_kodlari: np.ndarray | None = None,
                       ilce_adlari: list | None = None, sirala: str = "puan", temizle: bool = True) -> list[UygunAlan]:
    """Puanı ≥ esik olan, en az min_ha büyüklüğündeki bitişik bölgelerden en iyi n tanesi.

    bolge:        True olan pikseller dışında arama yapılmaz (ör. seçilen ilçe).
    ilce_kodlari: 0 = ilçe yok, i = ilce_adlari[i - 1]. Bölgenin çoğunun düştüğü ilçe yazılır.
    sirala:       "puan" (ortalama puan, eşitlikte alan) veya "alan".
    temizle:      3 pikselden dar çıkıntı ve şeritleri at (morfolojik açma). Yol kenarı gibi 1–2 piksel genişlikteki
                  uzun şeritler "büyük alan" sayılmasın diye. Bölgeler 4-komşulukla ayrılır (köşegen dokunan ayrı alan).
    """
    maske = np.nan_to_num(puan, nan=-1) >= esik
    if bolge is not None:
        maske &= bolge
    if temizle:
        # 3×3 kare şablon: 3 pikselden (web ızgarasında ~180 m) dar her şeyi atar, dikdörtgenlerin köşesini kırpmaz
        maske = ndimage.binary_opening(maske, structure=np.ones((3, 3), bool))
    etiket, sayi = ndimage.label(maske)
    if sayi == 0:
        return []

    alan_m2 = np.broadcast_to(piksel_alanlari(tr, puan.shape[0], crs), puan.shape)
    e = etiket.ravel()
    alanlar = np.bincount(e, weights=alan_m2.ravel(), minlength=sayi + 1)
    toplam = np.bincount(e, weights=(np.nan_to_num(puan) * alan_m2).ravel(), minlength=sayi + 1)
    ortalama = np.divide(toplam, alanlar, out=np.zeros_like(toplam), where=alanlar > 0)
    adaylar = np.flatnonzero(alanlar >= min_ha * 1e4)
    adaylar = adaylar[adaylar > 0]
    if sirala == "alan":
        adaylar = adaylar[np.lexsort((-ortalama[adaylar], -alanlar[adaylar]))]
    else:
        adaylar = adaylar[np.lexsort((-alanlar[adaylar], -ortalama[adaylar]))]
    adaylar = adaylar[:n]

    donustur = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform
    kutular = ndimage.find_objects(etiket)
    sonuc = []
    for sira, k in enumerate(adaylar, 1):
        dilim = kutular[k - 1]
        parca = etiket[dilim] == k
        alt_tr = tr @ Affine.translation(dilim[1].start, dilim[0].start)
        geom = shapely.union_all([shapely.geometry.shape(g) for g, _ in
                                  shapes(parca.astype("uint8"), mask=parca, transform=alt_tr)])
        geom = shapely.transform(geom, lambda xy: np.column_stack(donustur(xy[:, 0], xy[:, 1])))
        ilce = None
        if ilce_kodlari is not None and ilce_adlari:
            kodlar = np.bincount(ilce_kodlari[dilim][parca].astype(int).ravel())
            kodlar[0] = 0
            if kodlar.any():
                ilce = ilce_adlari[int(kodlar.argmax()) - 1]
        nokta = geom.point_on_surface()
        sonuc.append(UygunAlan(sira=sira, geometri=geom, alan_ha=float(alanlar[k] / 1e4), ort_puan=float(ortalama[k]),
                               en_az_puan=float(np.nanmin(puan[dilim][parca])), ilce=ilce,
                               enlem=nokta.y, boylam=nokta.x))
    return sonuc
