"""Nokta ve alan sorgusu: bir koordinat veya parsel için uygunluk raporu.

Aşama 5'teki modelin (arazi.mcda) aynısını kullanır. Haritadaki puan ile sorgudaki puan birebir aynıdır.

Komut satırından:
    uv run python -m arazi.sorgu 40.7654 29.9408                     # nokta (enlem boylam)
    uv run python -m arazi.sorgu --wkt "POLYGON ((29.93 40.76, ...))"  # alan (WGS84, boylam enlem sırası)
    uv run python -m arazi.sorgu --il sakarya 40.78 30.40            # başka bir il
"""
import argparse
from dataclasses import dataclass, field
from functools import lru_cache

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.mask import mask as raster_mask
from pyproj import Transformer
import shapely
from shapely import wkt as shapely_wkt
from shapely.geometry import Point, mapping

from arazi.config import IL, metrik_crs, veri_dizini
from arazi.iller import il_bilgisi
from arazi.mcda import (SINIF_ADLARI, SINIF_SINIRLARI, Senaryo, katman_yolu, katmanlar,
                        senaryolar, kriter_puanlari, puan_ornekleri, sinif_adi, sinif_kodu, uygunluk)

ARAZI_ADLARI = {10: "orman", 20: "çalılık", 30: "çayır/mera", 40: "tarım arazisi", 50: "yapılaşmış alan",
                60: "çıplak arazi", 80: "su yüzeyi", 90: "sulak alan",
                41: "ağaç tarımı (fındık, çay)", 42: "örtü altı tarım (sera)"}
KISIT_ADLARI = {1: "su yüzeyi", 2: "korunan alan (tabiat parkı vb.)", 3: "kıyı şeridi (Kıyı Kanunu, 50 m)",
               4: "tarihi koruma bölgesi"}
# İlin kendi kıyı kuralı varsa (iller.toml: kiyi_kurali) 3'ün adı o olur. Sorgu ile bağlı, bkz. _senaryo_degerlendir
FEMA_ADLARI = {0: "FEMA taşkın bölgesi dışında", 1: "FEMA 500 yıllık taşkın bölgesi (%0,2/yıl)",
               2: "FEMA 100 yıllık taşkın bölgesi (%1/yıl)", 3: "FEMA kıyı dalga bölgesi (VE)"}
HEYELAN_ADLARI = {1: "çok düşük", 2: "düşük", 3: "orta", 4: "yüksek", 5: "çok yüksek"}   # NASA LHASA
YONLER = ["kuzey", "kuzeydoğu", "doğu", "güneydoğu", "güney", "güneybatı", "batı", "kuzeybatı"]


# --------------------------------------------------------------------------------------
# Veri okuma
# --------------------------------------------------------------------------------------
@lru_cache(maxsize=8)
def _ilceler(il: str) -> gpd.GeoDataFrame:
    return gpd.read_file(veri_dizini(il) / "vektor.gpkg", layer="ilceler")


@lru_cache(maxsize=8)
def _donusturucu(kaynak: str, hedef: str) -> Transformer:
    return Transformer.from_crs(kaynak, hedef, always_xy=True)


def _ilce_bul(geom_tm30, il: str) -> str | None:
    ilceler = _ilceler(il)
    hit = ilceler[ilceler.intersects(geom_tm30)]
    if hit.empty:
        return None
    if len(hit) == 1:
        return hit["ilce"].iloc[0]
    # alan birden fazla ilçeye taşıyorsa en büyük kesişimi al
    return hit.assign(k=hit.intersection(geom_tm30).area).sort_values("k")["ilce"].iloc[-1]


def _nokta_oku(x: float, y: float, il: str) -> dict:
    """Bütün katmanlardan tek pikselin değeri (1 elemanlı diziler)."""
    L = {}
    for ad in katmanlar(il):
        with rasterio.open(katman_yolu(ad, il)) as src:
            deger = next(src.sample([(x, y)], masked=True))
            L[ad] = np.array([np.nan if np.ma.is_masked(deger[0]) else float(deger[0])], dtype="float32")
    return L


def _alan_oku(geom_tm30, il: str) -> dict:
    """Bütün katmanlardan poligonun kapsadığı pencere (poligon dışı NaN)."""
    L = {}
    for ad in katmanlar(il):
        with rasterio.open(katman_yolu(ad, il)) as src:
            veri, _ = raster_mask(src, [mapping(geom_tm30)], crop=True, filled=False, all_touched=True)
            L[ad] = veri[0].astype("float32").filled(np.nan)
    return L


# --------------------------------------------------------------------------------------
# Ham değerlerin okunabilir açıklaması
# --------------------------------------------------------------------------------------
def _yon(baki: float) -> str:
    return "düz" if np.isnan(baki) else YONLER[int(((baki + 22.5) % 360) // 45)]


def _baskin_siniflar(kodlar: np.ndarray, adlar: dict, n: int = 2) -> str:
    """Kategorik veride ortalama anlamsızdır (orman 10 + yapı 50 → 30 = 'çayır'!). En sık sınıfları yüzdeyle ver."""
    kodlar = kodlar[~np.isnan(kodlar)].astype(int)
    if kodlar.size == 0:
        return "bilinmiyor"
    if kodlar.size == 1:
        return adlar.get(int(kodlar[0]), "bilinmiyor")
    degerler, sayilar = np.unique(kodlar, return_counts=True)
    sira = np.argsort(-sayilar)[:n]
    return ", ".join(f"{adlar.get(int(degerler[i]), '?')} %{sayilar[i] / kodlar.size * 100:.0f}" for i in sira)


def ham_aciklama(kriter_ad: str, L: dict) -> str:
    v = {k: float(np.nanmean(a)) if np.any(~np.isnan(a)) else np.nan for k, a in L.items()}
    if kriter_ad == "arazi":
        return _baskin_siniflar(L["arazi"].ravel(), ARAZI_ADLARI)
    if kriter_ad == "baki":
        b = L["baki"].ravel()
        yon_kodu = np.where(np.isnan(b), np.nan, ((b + 22.5) % 360) // 45)
        if np.all(np.isnan(yon_kodu)):
            return "düz"
        return _baskin_siniflar(yon_kodu, dict(enumerate(YONLER)), n=1) + " yöne bakıyor"
    if kriter_ad == "taskin" and "fema" in L:
        return _baskin_siniflar(L["fema"].ravel(), FEMA_ADLARI)
    if kriter_ad == "heyelan":   # yalnızca heyelan kriteri açık illerde katmanı var
        duz = ", düz yerde etkisiz" if v["egim"] < 5 else ""   # 1 km'lik harita yamacı düz kıyıya taşıyabiliyor
        return f"heyelan duyarlılığı {HEYELAN_ADLARI.get(round(v['heyelan']), '?')} ({v['heyelan']:.1f}/5{duz})"
    return {
        "egim": f"eğim %{v['egim']:.0f}",
        "fay": f"diri faya {v['fay'] / 1000:.1f} km",
        # HAND sadece dereye yakın yerlerde anlamlı (bkz. Aşama 4: uzakta "en yakın dere" sırtın öbür tarafında olabilir)
        "taskin": (f"dereye {v['akarsu']:.0f} m, dereden {v['hand']:.0f} m yüksekte" if v["akarsu"] < 1000
                   else f"en yakın dere {v['akarsu'] / 1000:.1f} km uzakta"),
        "yol": f"ana yola {v['yol']:.0f} m",
        "arter": f"otoyol/devlet yoluna {v['arter'] / 1000:.1f} km",
        "hastane": f"hastaneye ~{v['hastane']:.0f} dk sürüş",
        "hizmet": f"okula {v['egitim'] / 1000:.1f} km, markete {v['market'] / 1000:.1f} km",
        "merkez": f"il/ilçe merkezine {v['merkez'] / 1000:.1f} km",
    }[kriter_ad]


def _kisit_nedeni(senaryo: Senaryo, L: dict, kiyi: str | None = None) -> str | None:
    if not bool(np.all(senaryo.kisit(L))):
        return None
    kisit, arazi = int(L["kisit"][0]), int(L["arazi"][0]) if not np.isnan(L["arazi"][0]) else 0
    if kisit == 3 and kiyi:
        return kiyi
    if kisit in KISIT_ADLARI:
        return KISIT_ADLARI[kisit]
    if senaryo.egim_siniri is not None and float(np.nanmean(L["egim"])) > senaryo.egim_siniri:
        return f"çok dik (eğim sınırı %{senaryo.egim_siniri:.0f})"
    if arazi == 10:
        return "orman alanı"
    if arazi == 50:
        return "mevcut yapılaşmış alan"
    return "kısıtlı alan"


# --------------------------------------------------------------------------------------
# Sonuç yapıları
# --------------------------------------------------------------------------------------
@dataclass
class KriterSonucu:
    ad: str
    etiket: str
    ham: str
    puan: float          # 0–1
    agirlik: float       # 0–1
    katki: float         # puana katkısı (0–100 ölçeğinde)
    kayip: float         # tam puandan ne kadar kaybettirdiği


@dataclass
class SenaryoSonucu:
    ad: str
    baslik: str
    puan: float
    sinif: str
    kisit_nedeni: str | None
    kriterler: list = field(default_factory=list)
    sinif_dagilimi: dict | None = None   # sadece alan sorgusunda


@dataclass
class Sonuc:
    tur: str                    # "nokta" veya "alan"
    ilce: str | None
    alan_m2: float | None
    senaryolar: dict
    il: str = IL                # il kodu (iller.toml)

    @property
    def il_adi(self) -> str:
        return il_bilgisi(self.il).ad


def _senaryo_degerlendir(senaryo: Senaryo, L: dict, alan: bool, agirliklar: dict | None = None,
                         kiyi: str | None = None) -> SenaryoSonucu:
    agirliklar = agirliklar or senaryo.agirliklar
    gecerli = ~np.isnan(L["egim"])
    kisitli = senaryo.kisit(L) & gecerli
    u = uygunluk(senaryo, L, agirliklar)
    norm = kriter_puanlari(senaryo, L)

    # Alan sorgusunda kriterleri alanın kısıtsız kısmı üzerinden özetle
    # (yoksa orman pikselleri tarım senaryosunda "arazi örtüsü kötü" gibi görünür)
    ozet_maske = gecerli & ~kisitli if alan and np.any(gecerli & ~kisitli) else gecerli
    L_ozet = {ad: np.where(ozet_maske, a, np.nan) for ad, a in L.items()}
    kriterler = []
    for k in senaryo.kriterler:
        p = float(np.nanmean(np.where(ozet_maske, norm[k.ad], np.nan)))
        w = agirliklar[k.ad]
        kriterler.append(KriterSonucu(k.ad, k.etiket, ham_aciklama(k.ad, L_ozet), p, w, w * p * 100, w * (1 - p) * 100))

    if alan:
        oran = kisitli.sum() / max(gecerli.sum(), 1)
        serbest = u[gecerli & ~kisitli]
        dagilim = {"Kısıtlı": oran * 100}
        for alt, ust, ad in zip(SINIF_SINIRLARI[:-1], SINIF_SINIRLARI[1:], SINIF_ADLARI):
            dagilim[ad] = np.sum((serbest >= alt) & (serbest < ust)) / max(gecerli.sum(), 1) * 100
        puan = float(np.nanmean(u[gecerli]))
        neden = f"alanın %{oran * 100:.0f}'i kısıtlı" if oran > 0 else None
        return SenaryoSonucu(senaryo.ad, senaryo.baslik, puan, sinif_adi(puan, oran > 0.5), neden, kriterler, dagilim)

    neden = _kisit_nedeni(senaryo, L, kiyi)
    puan = float(u[0])
    return SenaryoSonucu(senaryo.ad, senaryo.baslik, puan, sinif_adi(puan, neden is not None), neden, kriterler)


@dataclass
class Kararlilik:
    oran: float          # rastgele ağırlıklarda sınıfın aynı kaldığı denemelerin oranı (0–1)
    p05: float           # puanın %5'lik ve %95'lik değerleri: ağırlıklar oynadığında puanın aralığı
    p95: float
    dagilim: dict        # sınıf adı → denemelerin yüzdesi

    @property
    def yorum(self) -> str:
        if self.oran >= 0.9:
            return "kararlı"
        if self.oran >= 0.6:
            return "kısmen kararlı"
        return "kararsız"


def kararlilik(s: SenaryoSonucu, n: int = 500) -> Kararlilik | None:
    """Senaryo sonucunun ağırlıklara duyarlılığı. Kısıtlı sonuçlar için None (kısıt ağırlıktan bağımsız).

    Sorgudaki kriter puanları ve kullanılan ağırlıklar üzerinden hesaplanır, veri yeniden okunmaz.
    """
    if s.sinif == "Kısıtlı":
        return None
    x = [k.puan for k in s.kriterler]
    w0 = [k.agirlik for k in s.kriterler]
    carpan = 1 - s.sinif_dagilimi["Kısıtlı"] / 100 if s.sinif_dagilimi else 1.0
    tohum = sum(map(ord, s.ad))                       # senaryoya özgü ama tekrarlanabilir
    puanlar = puan_ornekleri(x, w0, carpan, n=n, tohum=tohum)
    siniflar = sinif_kodu(puanlar)
    temel = sinif_kodu(s.puan)
    dagilim = {ad: float(np.mean(siniflar == i) * 100) for i, ad in enumerate(SINIF_ADLARI)}
    return Kararlilik(float(np.mean(siniflar == temel)), float(np.percentile(puanlar, 5)),
                      float(np.percentile(puanlar, 95)), {k: v for k, v in dagilim.items() if v > 0})


# --------------------------------------------------------------------------------------
# Genel arayüz
# --------------------------------------------------------------------------------------
def _kiyi(il: str) -> str | None:
    return il_bilgisi(il).model.get("kiyi_kurali")


class KapsamDisi(ValueError):
    """Sorgulanan yer ilin kara alanının dışında."""


def nokta_sorgula(enlem: float, boylam: float, agirliklar: dict | None = None, il: str | None = None) -> Sonuc:
    """agirliklar: isteğe bağlı {senaryo: {kriter: ağırlık}}. Verilmeyen senaryo AHP varsayılanını kullanır.
    il: iller.toml'daki il kodu (varsayılan config.IL)."""
    agirliklar, il = agirliklar or {}, il or IL
    x, y = _donusturucu("EPSG:4326", metrik_crs(il)).transform(boylam, enlem)
    L = _nokta_oku(x, y, il)
    if np.isnan(L["egim"][0]):
        raise KapsamDisi(f"({enlem:.5f}, {boylam:.5f}) {il_bilgisi(il).ad} kara alanının dışında.")
    return Sonuc("nokta", _ilce_bul(Point(x, y), il), None,
                 {ad: _senaryo_degerlendir(s, L, False, agirliklar.get(ad), _kiyi(il)) for ad, s in senaryolar(il).items()},
                 il)


def alan_sorgula(geometri, crs: str = "EPSG:4326", agirliklar: dict | None = None, il: str | None = None) -> Sonuc:
    """Poligon (shapely geometri veya WKT) için alan ortalaması ve sınıf dağılımı. agirliklar, il: bkz. nokta_sorgula."""
    agirliklar, il = agirliklar or {}, il or IL
    if isinstance(geometri, str):
        geometri = shapely_wkt.loads(geometri)
    if crs != metrik_crs(il):
        tr = _donusturucu(crs, metrik_crs(il))
        geometri = shapely.transform(geometri, lambda x, y: tr.transform(x, y), interleaved=False)
    try:
        L = _alan_oku(geometri, il)
    except ValueError:   # poligon rasterla hiç kesişmiyor
        raise KapsamDisi(f"Alan {il_bilgisi(il).ad} kara alanının dışında.") from None
    if not np.any(~np.isnan(L["egim"])):
        raise KapsamDisi(f"Alan {il_bilgisi(il).ad} kara alanının dışında.")
    return Sonuc("alan", _ilce_bul(geometri, il), geometri.area,
                 {ad: _senaryo_degerlendir(s, L, True, agirliklar.get(ad), _kiyi(il)) for ad, s in senaryolar(il).items()},
                 il)


def rapor(sonuc: Sonuc) -> str:
    """İnsan tarafından okunabilir Türkçe rapor."""
    satirlar = []
    baslik = "ARAZİ UYGUNLUK RAPORU"
    yer = f"{sonuc.ilce or 'ilçe bulunamadı'} / {sonuc.il_adi}"
    if sonuc.tur == "alan":
        yer += f"  ·  alan {sonuc.alan_m2 / 1e4:,.1f} ha"
    satirlar += [baslik, "=" * len(baslik), yer, ""]

    # Senaryo özeti
    satirlar.append("Senaryo puanları (0–100):")
    for s in sonuc.senaryolar.values():
        ek = f"  ← {s.kisit_nedeni}" if s.kisit_nedeni else ""
        satirlar.append(f"  {s.baslik:<22s} {s.puan:5.0f}   {s.sinif}{ek}")
    satirlar.append("")

    # En iyi senaryo
    adaylar = [s for s in sonuc.senaryolar.values() if s.sinif not in ("Kısıtlı",)]
    if adaylar:
        en_iyi = max(adaylar, key=lambda s: s.puan)
        satirlar.append(f"Öneri: Bu arazi en çok {en_iyi.baslik.upper()} kullanımına uygun "
                        f"({en_iyi.puan:.0f} puan, {en_iyi.sinif.lower()}).")
    else:
        satirlar.append("Öneri: Arazi üç senaryo için de kısıtlı.")
    satirlar.append("")

    # Her senaryo için güçlü ve zayıf yönler
    for s in sonuc.senaryolar.values():
        satirlar.append(f"── {s.baslik} ──")
        if s.kisit_nedeni and sonuc.tur == "nokta":
            satirlar.append(f"  Kısıtlı: {s.kisit_nedeni}. Kriter puanlarından bağımsız olarak 0 alır.")
        guclu = sorted([k for k in s.kriterler if k.puan >= 0.7], key=lambda k: -k.katki)[:3]
        zayif = sorted([k for k in s.kriterler if k.puan <= 0.5], key=lambda k: -k.kayip)[:3]
        if guclu:
            satirlar.append("  (+) " + "; ".join(f"{k.etiket.lower()}: {k.ham}" for k in guclu))
        if zayif:
            satirlar.append("  (−) " + "; ".join(f"{k.etiket.lower()}: {k.ham} (−{k.kayip:.0f} puan)" for k in zayif))
        if s.sinif_dagilimi:
            dag = ", ".join(f"{ad} %{v:.0f}" for ad, v in s.sinif_dagilimi.items() if v >= 1)
            satirlar.append(f"  Alan dağılımı: {dag}")
        k = kararlilik(s)
        if k:
            satirlar.append(f"  Kararlılık: %{k.oran * 100:.0f} ({k.yorum}). Ağırlıklar ±%10–20 oynadığında "
                            f"puan {k.p05:.0f}–{k.p95:.0f} aralığında.")
        satirlar.append("")

    satirlar.append("Not: Bu rapor açık verilerle yapılmış bir uygunluk modelidir, piyasa değeri değildir. "
                    "İmar durumu, mülkiyet ve zemin etüdü için ilgili kurumlara başvurun.")
    return "\n".join(satirlar)


def kriter_tablosu(sonuc: Sonuc, senaryo: str = "konut"):
    """Bir senaryonun kriter dökümü (pandas DataFrame)."""
    import pandas as pd
    s = sonuc.senaryolar[senaryo]
    return pd.DataFrame([{
        "kriter": k.etiket, "ham değer": k.ham, "normalize": round(k.puan, 2),
        "ağırlık %": round(k.agirlik * 100, 1), "katkı": round(k.katki, 1), "kayıp": round(k.kayip, 1),
    } for k in s.kriterler]).set_index("kriter")


def csv_tablosu(sonuc: Sonuc):
    """Üç senaryonun bütün kriterleri tek tabloda (indirilebilir CSV için)."""
    import pandas as pd
    satirlar = []
    for s in sonuc.senaryolar.values():
        k = kararlilik(s)
        for kr in s.kriterler:
            satirlar.append({
                "senaryo": s.baslik, "senaryo puanı": round(s.puan, 1), "sınıf": s.sinif,
                "kararlılık %": None if k is None else round(k.oran * 100), "kısıt": s.kisit_nedeni or "",
                "kriter": kr.etiket, "ham değer": kr.ham, "kriter puanı (0–1)": round(kr.puan, 3),
                "ağırlık %": round(kr.agirlik * 100, 1), "katkı": round(kr.katki, 2), "kayıp": round(kr.kayip, 2),
            })
    return pd.DataFrame(satirlar)


def main():
    ap = argparse.ArgumentParser(description="Arazi uygunluk sorgusu")
    ap.add_argument("enlem", nargs="?", type=float)
    ap.add_argument("boylam", nargs="?", type=float)
    ap.add_argument("--wkt", help="WGS84 poligon (boylam enlem sırası)")
    ap.add_argument("--il", default=IL, help=f"il kodu (iller.toml), varsayılan {IL}")
    a = ap.parse_args()
    try:
        if a.wkt:
            print(rapor(alan_sorgula(a.wkt, il=a.il)))
        elif a.enlem is not None and a.boylam is not None:
            print(rapor(nokta_sorgula(a.enlem, a.boylam, il=a.il)))
        else:
            ap.error("enlem ve boylam ya da --wkt verin")
    except KapsamDisi as e:
        print(e)


if __name__ == "__main__":
    main()
