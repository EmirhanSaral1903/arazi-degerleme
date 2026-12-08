"""Nokta/parsel sorgusunun indirilebilir PDF raporu (Aşama 7).

Ek bağımlılık yok: Sayfalar matplotlib ile çizilip PdfPages ile tek PDF'e yazılır.
DejaVu Sans (matplotlib ile gelir) Türkçe karakterleri destekler.

    1. sayfa: konum, üç senaryonun puanı, sınıfı ve kararlılığı, öneri, üç küçük harita
    2. sayfa: her senaryo için katkı/kayıp grafiği, güçlü ve zayıf yönler
"""
import io
import textwrap
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from pyproj import Transformer  # noqa: E402
from shapely import wkt as shapely_wkt  # noqa: E402
from shapely.geometry import Point  # noqa: E402
from shapely.ops import transform as shapely_transform  # noqa: E402

from arazi.sorgu import Sonuc, kararlilik  # noqa: E402

A4 = (8.27, 11.69)
SINIF_RENK = {"Çok uygun": "#1a9850", "Uygun": "#91cf60", "Orta": "#fee08b", "Düşük": "#fc8d59",
              "Uygun değil": "#d73027", "Kısıtlı": "#969696"}
_WGS84_WEB = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
NOT = ("Bu rapor açık verilerle (OSM, Copernicus DEM, ESA WorldCover, GEM faylar) yapılmış bir uygunluk modelidir, "
       "piyasa değeri değildir. İmar durumu, mülkiyet ve zemin etüdü yerine geçmez.")


def _geometri_web(secim):
    """('nokta', (enlem, boylam)) veya ('alan', wkt) → EPSG:3857 geometri."""
    tur, deger = secim
    if tur == "nokta":
        return Point(*_WGS84_WEB.transform(deger[1], deger[0]))
    return shapely_transform(lambda x, y, z=None: _WGS84_WEB.transform(x, y), shapely_wkt.loads(deger))


def _harita_ciz(ax, rgba, tr, geom, ilceler_web, baslik):
    """Seçimin çevresinden bir kesit: uygunluk katmanı + ilçe sınırları + seçim."""
    minx, miny, maxx, maxy = geom.buffer(1).bounds
    yaricap = max(2500, (maxx - minx) * 0.9, (maxy - miny) * 0.9)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    x0, x1, y0, y1 = cx - yaricap, cx + yaricap, cy - yaricap, cy + yaricap
    # piksel penceresi (tr: web ızgarasının affine dönüşümü; tr.e negatif)
    c0, c1 = int((x0 - tr.c) / tr.a), int(np.ceil((x1 - tr.c) / tr.a))
    r0, r1 = int((y1 - tr.f) / tr.e), int(np.ceil((y0 - tr.f) / tr.e))
    h, w = rgba.shape[:2]
    c0, c1, r0, r1 = max(c0, 0), min(c1, w), max(r0, 0), min(r1, h)
    ax.set_facecolor("#dfe9f2")   # deniz/veri dışı
    if c1 > c0 and r1 > r0:
        kapsam = (tr.c + c0 * tr.a, tr.c + c1 * tr.a, tr.f + r1 * tr.e, tr.f + r0 * tr.e)
        ax.imshow(rgba[r0:r1, c0:c1], extent=kapsam, interpolation="nearest", zorder=1)
    ilceler_web.boundary.plot(ax=ax, color="#333", linewidth=0.6, zorder=2)
    if geom.geom_type == "Point":
        ax.plot(geom.x, geom.y, marker="o", markersize=9, markerfacecolor="#2166ac", markeredgecolor="white",
                markeredgewidth=1.5, zorder=3)
    else:
        for parca in getattr(geom, "geoms", [geom]):
            ax.plot(*parca.exterior.xy, color="#2166ac", linewidth=2, zorder=3)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")   # geopandas CRS'ten otomatik "Easting/Northing" yazıyor
    ax.set_title(baslik, fontsize=10)
    # ölçek çubuğu (1 km; Web Mercator'da ~40,8° enlemde 1 km ≈ 1,32 birim/m)
    olcek = 1000 / np.cos(np.radians(40.8))
    ax.plot([x0 + yaricap * 0.1, x0 + yaricap * 0.1 + olcek], [y0 + yaricap * 0.1] * 2, color="black", lw=2, zorder=4)
    ax.text(x0 + yaricap * 0.1 + olcek / 2, y0 + yaricap * 0.14, "1 km", ha="center", fontsize=7, zorder=4)


def pdf_rapor(sonuc: Sonuc, secim, katmanlar_rgba: dict, tr, ilceler_web, ozel_agirlik: list | None = None) -> bytes:
    """sonuc: sorgu sonucu. secim: ('nokta', (enlem, boylam)) veya ('alan', wkt).
    katmanlar_rgba: {senaryo: RGBA dizi (web ızgarası)}. tr: web ızgarasının dönüşümü. ilceler_web: EPSG:3857 GeoDataFrame.
    ozel_agirlik: kullanıcının değiştirdiği senaryoların başlıkları (raporda not düşmek için).
    """
    geom = _geometri_web(secim)
    kar = {ad: kararlilik(s) for ad, s in sonuc.senaryolar.items()}
    tampon = io.BytesIO()
    with PdfPages(tampon) as pdf:
        # ---------------- Sayfa 1: özet ----------------
        fig = plt.figure(figsize=A4)
        fig.text(0.07, 0.95, "Arazi Uygunluk Raporu", fontsize=20, weight="bold")
        if sonuc.tur == "nokta":
            yer = f"{sonuc.ilce or '—'} / {sonuc.il_adi}  ·  nokta {secim[1][0]:.5f}, {secim[1][1]:.5f}"
        else:
            yer = f"{sonuc.ilce or '—'} / {sonuc.il_adi}  ·  parsel, {sonuc.alan_m2 / 1e4:,.1f} ha"
        fig.text(0.07, 0.925, yer, fontsize=11)
        fig.text(0.07, 0.905, f"Tarih: {date.today():%d.%m.%Y}  ·  arazi-degerleme.streamlit.app", fontsize=8, color="#555")
        if ozel_agirlik:
            fig.text(0.07, 0.888, "Not: Şu senaryolarda kullanıcının belirlediği ağırlıklar kullanıldı: "
                     + ", ".join(ozel_agirlik), fontsize=8, color="#b35806")

        # Puan tablosu
        satirlar = []
        renkler = []
        for ad, s in sonuc.senaryolar.items():
            k = kar[ad]
            satirlar.append([s.baslik, f"{s.puan:.0f}", s.sinif,
                             "—" if k is None else f"%{k.oran * 100:.0f} ({k.yorum})",
                             "—" if k is None else f"{k.p05:.0f}–{k.p95:.0f}"])
            renkler.append(["white", "white", SINIF_RENK.get(s.sinif, "white"), "white", "white"])
        ax = fig.add_axes([0.07, 0.73, 0.86, 0.14])
        ax.axis("off")
        tablo = ax.table(cellText=satirlar, cellColours=renkler, loc="upper center", cellLoc="center",
                         colLabels=["Senaryo", "Puan (0–100)", "Sınıf", "Kararlılık", "Puan aralığı*"],
                         colWidths=[0.27, 0.14, 0.17, 0.26, 0.16])
        tablo.auto_set_font_size(False)
        tablo.set_fontsize(10)
        tablo.scale(1, 1.8)
        for (r, _), hucre in tablo.get_celld().items():
            if r == 0:
                hucre.set_text_props(weight="bold")
                hucre.set_facecolor("#eeeeee")

        adaylar = [s for s in sonuc.senaryolar.values() if s.sinif != "Kısıtlı"]
        if adaylar:
            en_iyi = max(adaylar, key=lambda s: s.puan)
            oneri = (f"Öneri: Bu arazi en çok {en_iyi.baslik.upper()} kullanımına uygun "
                     f"({en_iyi.puan:.0f} puan, {en_iyi.sinif.lower()}).")
        else:
            oneri = "Öneri: Arazi üç senaryo için de kısıtlı."
        fig.text(0.07, 0.70, oneri, fontsize=12, weight="bold", color="#1a6630")
        fig.text(0.07, 0.675, "* Kararlılık: Ağırlıklar ±%10–20 rastgele değiştirildiğinde (500 deneme) sınıfın aynı kalma oranı. "
                 "Puan aralığı: denemelerin %5–95'i.", fontsize=7, color="#555", wrap=True)

        # Küçük haritalar
        for i, (ad, s) in enumerate(sonuc.senaryolar.items()):
            ax = fig.add_axes([0.05 + i * 0.31, 0.34, 0.29, 0.30])
            _harita_ciz(ax, katmanlar_rgba[ad], tr, geom, ilceler_web, s.baslik)
        lejant = [plt.Rectangle((0, 0), 1, 1, color=r) for r in SINIF_RENK.values()]
        fig.legend(lejant, [f"{a} ({b})" if b else a for a, b in zip(SINIF_RENK, ["80–100", "60–80", "40–60", "20–40", "0–20", ""])],
                   loc="lower center", bbox_to_anchor=(0.5, 0.29), ncol=6, fontsize=7, frameon=False)

        # Kısıtlar ve alan dağılımı
        y = 0.25
        for s in sonuc.senaryolar.values():
            parcalar = []
            if s.kisit_nedeni:
                parcalar.append(f"kısıt: {s.kisit_nedeni}")
            if s.sinif_dagilimi:
                parcalar.append("alan dağılımı: " + ", ".join(f"{k} %{v:.0f}" for k, v in s.sinif_dagilimi.items() if v >= 1))
            if parcalar:
                fig.text(0.07, y, f"{s.baslik}: " + "; ".join(parcalar), fontsize=8)
                y -= 0.02
        fig.text(0.07, 0.04, NOT, fontsize=7, color="#555", wrap=True)
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- Sayfa 2: kriter dökümü ----------------
        fig = plt.figure(figsize=A4)
        fig.text(0.07, 0.95, "Puan neden böyle? Kriter dökümü", fontsize=16, weight="bold")
        fig.text(0.07, 0.93, "Yeşil: puana katkı (ağırlık × kriter puanı). Turuncu: kayıp (kriter ideal olsaydı kazanılacak puan).",
                 fontsize=8, color="#555")
        for i, (ad, s) in enumerate(sonuc.senaryolar.items()):
            ust = 0.88 - i * 0.29
            ax = fig.add_axes([0.27, ust - 0.17, 0.26, 0.17])
            etiket = [k.etiket for k in s.kriterler][::-1]
            katki = [k.katki for k in s.kriterler][::-1]
            kayip = [k.kayip for k in s.kriterler][::-1]
            ax.barh(etiket, katki, color="#31a354")
            ax.barh(etiket, kayip, left=katki, color="#fdd0a2")
            ax.set_xlim(0, max(k.agirlik for k in s.kriterler) * 100 * 1.05)
            ax.tick_params(labelsize=7)
            ax.set_xlabel("puan", fontsize=7)
            ax.spines[["top", "right"]].set_visible(False)
            fig.text(0.07, ust + 0.02, f"{s.baslik}: {s.puan:.0f} puan ({s.sinif})", fontsize=12, weight="bold")
            notlar = []
            if s.kisit_nedeni:
                notlar.append(f"Kısıt: {s.kisit_nedeni}")
            guclu = sorted([k for k in s.kriterler if k.puan >= 0.7], key=lambda k: -k.katki)[:3]
            zayif = sorted([k for k in s.kriterler if k.puan <= 0.5], key=lambda k: -k.kayip)[:3]
            notlar += [f"(+) {k.etiket}: {k.ham}" for k in guclu]
            notlar += [f"(−) {k.etiket}: {k.ham} (−{k.kayip:.0f} puan)" for k in zayif]
            satirlar = [parca for satir in notlar for parca in textwrap.wrap(satir, 52, subsequent_indent="     ")]
            for j, satir in enumerate(satirlar[:12]):
                fig.text(0.57, ust - 0.005 - j * 0.0165, satir, fontsize=7.5)
        fig.text(0.07, 0.04, NOT, fontsize=7, color="#555", wrap=True)
        pdf.savefig(fig)
        plt.close(fig)
    return tampon.getvalue()
