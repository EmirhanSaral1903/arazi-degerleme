"""Modeli bağımsız gerçek verilerle doğrular, sonucu web arayüzü ve README için kaydeder.

    uv run python scripts/dogrulama.py

Girdi (bir kez indirilir, repoya girmez, bkz. docs/08_dogrulama.md):
    data/raw/ghsl/e2000/GHS_BUILT_S_E2000_..._R5_C21.tif   GHSL yapılaşmış alan, 2000
    data/raw/ghsl/e2020/GHS_BUILT_S_E2020_..._R5_C21.tif   GHSL yapılaşmış alan, 2020
    data/processed/*.tif                                    Aşama 2–4 katmanları (30 m)
    OSM güneş santralleri (Overpass, önbellekli)

Çıktı:
    web/katmanlar/dogrulama.json   web arayüzündeki "Doğrulama" sekmesi
    docs/img/dogrulama.png         README grafiği
"""
import json
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import Resampling, reproject

from arazi.config import RAW_DIR, ROOT
from arazi.dogrulama import auc, kisitsiz_puan, ozet
from arazi.mcda import KATMANLAR, SENARYOLAR, katman_yolu
from arazi.raster import oku

GHSL = RAW_DIR / "ghsl"
CIKTI = ROOT / "web" / "katmanlar" / "dogrulama.json"
GRAFIK = ROOT / "docs" / "img" / "dogrulama.png"

# GHSL değeri: 100 m'lik hücrede yapı taban alanı (m², en çok 10.000)
BOS_ESIK = 500        # < %5 yapı: boş arazi
YENI_ESIK = 2000      # 2020'de ≥ %20 yapı ve 20 yılda en az bu kadar artış: yeni yapılaşma
DOGAL = ("egim", "fay", "taskin")   # 2000'de de aynı olan kriterler (yol, okul, market sonradan gelmiş olabilir)


def ghsl_oku(yil: int, profil: dict) -> np.ndarray:
    dosya = next((GHSL / f"e{yil}").glob("*.tif"))
    hedef = np.full((profil["height"], profil["width"]), np.nan, dtype="float32")
    with rasterio.open(dosya) as src:
        reproject(rasterio.band(src, 1), hedef, src_nodata=src.nodata, dst_nodata=np.nan,
                  dst_transform=profil["transform"], dst_crs=profil["crs"], resampling=Resampling.nearest)
    return hedef


def kriter_auclari(senaryo, L, gecerli, hedef, haric=()):
    from arazi.mcda import kriter_puanlari
    norm = kriter_puanlari(senaryo, L)
    return {k.ad: auc(norm[k.ad][gecerli], hedef) for k in senaryo.kriterler if k.ad not in haric}


def konut(L, profil):
    """2000'de boş olup 2020'ye kadar yapılaşan yerler, hâlâ boş kalan yerlere göre daha yüksek puan almış mı?"""
    s = SENARYOLAR["konut"]
    b2000, b2020 = ghsl_oku(2000, profil), ghsl_oku(2020, profil)
    # Yasal kısıtlar (su, korunan alan, kıyı) zaten yapılaşamaz; orman kısıtı bugünkü arazi örtüsünden geldiği için kullanılmıyor
    aday = ~np.isnan(L["egim"]) & (L["kisit"] == 0) & (b2000 < BOS_ESIK) & ~np.isnan(b2020)
    yeni = (b2020 >= YENI_ESIK) & (b2020 - b2000 >= YENI_ESIK)
    bos = b2020 < BOS_ESIK
    gecerli = aday & (yeni | bos)              # arada kalanlar (az yapılaşmış) belirsiz, dışarıda
    hedef = yeni[gecerli]
    model = kisitsiz_puan(s, L, haric=("arazi",))[gecerli]
    dogal = kisitsiz_puan(s, L, sadece=DOGAL)[gecerli]
    return {
        "baslik": s.baslik,
        "soru": "2000'de boş olup 2020'ye kadar yapılaşan yerler modelden daha yüksek puan almış mı?",
        "hedef_adi": "yeni yapılaşma",
        "kaynak": "GHSL GHS-BUILT-S R2023A (AB Ortak Araştırma Merkezi), 2000 ve 2020, 100 m",
        "hedef_tanimi": f"2000'de hücrenin <%{BOS_ESIK / 100:.0f}'i, 2020'de ≥%{YENI_ESIK / 100:.0f}'si yapı",
        "karsit_tanimi": f"2020'de hâlâ <%{BOS_ESIK / 100:.0f} yapı",
        "model_notu": "Arazi örtüsü kriteri çıkarıldı (bugünkü yapılaşmayı içerdiği için cevabı kopyalardı).",
        "n_hedef": int(hedef.sum()), "n_karsit": int((~hedef).sum()),
        **ozet(model, hedef),
        "auc_dogal": auc(dogal, hedef),
        # Model faya yakın yeri cezalandırıyor. Gerçekte yapılaşma nerede oldu?
        "fay_5km": {"alan_payi": float((L["fay"][gecerli] < 5000).mean()),
                    "hedef_payi": float((L["fay"][gecerli][hedef] < 5000).mean())},
        "kriter_auc": kriter_auclari(s, L, gecerli, hedef, haric=("arazi",)),
    }


def tarim(L, profil):
    """Bugünkü tarım arazileri, aynı kısıtlardan geçen diğer açık arazilere (çayır, çalılık, çıplak) göre daha yüksek puanlı mı?"""
    s = SENARYOLAR["tarim"]
    gecerli = ~np.isnan(L["egim"]) & (L["kisit"] == 0) & np.isin(L["arazi"], [20, 30, 40, 60])
    hedef = (L["arazi"] == 40)[gecerli]
    model = kisitsiz_puan(s, L, haric=("arazi",))[gecerli]
    return {
        "baslik": s.baslik,
        "soru": "Bugün tarım yapılan yerler, diğer açık arazilere göre modelden daha yüksek puan alıyor mu?",
        "hedef_adi": "tarım arazisi",
        "kaynak": "ESA WorldCover 2021, 10 m (modelin arazi örtüsü katmanı)",
        "hedef_tanimi": "WorldCover tarım arazisi",
        "karsit_tanimi": "çayır/mera, çalılık ve çıplak arazi",
        "model_notu": "Arazi örtüsü kriteri çıkarıldı. Hedef bugünkü durum olduğu için bu bir tahmin değil, "
                      "tutarlılık sınamasıdır: model çiftçilerin seçtiği yerlerin mantığını yeniden üretiyor mu?",
        "n_hedef": int(hedef.sum()), "n_karsit": int((~hedef).sum()),
        **ozet(model, hedef),
        "kriter_auc": kriter_auclari(s, L, gecerli, hedef, haric=("arazi",)),
    }


def ges(L, profil):
    """OSM'deki arazi tipi güneş santralleri (çatı panelleri hariç) yüksek puanlı yerlerde mi?"""
    import osmnx as ox
    from arazi.osm import osm_ayarla
    osm_ayarla()
    s = SENARYOLAR["ges"]
    sinir = gpd.read_file(RAW_DIR / "kocaeli_sinir.gpkg", layer="il_sinir_osm").to_crs(4326).union_all()
    f = ox.features_from_polygon(sinir, {"power": ["plant", "generator"]})
    gunes = (f.get("plant:source") == "solar") | (f.get("generator:source") == "solar")
    f = f[gunes & f.geom_type.isin(["Polygon", "MultiPolygon"])].to_crs(profil["crs"])
    maske = rasterize([(g, 1) for g in f.geometry], out_shape=(profil["height"], profil["width"]),
                      transform=profil["transform"], all_touched=False).astype(bool)
    gecerli = ~np.isnan(L["egim"]) & (L["kisit"] == 0)
    # Çatı GES'leri yapı üstünde: arazi seçimi değil, ayrıca değerlendirmeye alınmaz
    arazi_tipi = maske & (L["arazi"] != 50)
    gecerli &= ~(maske & (L["arazi"] == 50))
    hedef = arazi_tipi[gecerli]
    model = kisitsiz_puan(s, L, haric=("arazi",))[gecerli]
    return {
        "baslik": s.baslik,
        "soru": "Mevcut arazi tipi güneş santralleri modelin yüksek puan verdiği yerlerde mi?",
        "hedef_adi": "GES pikseli",
        "kaynak": "OpenStreetMap, power=plant/generator, kaynak=güneş",
        "hedef_tanimi": "OSM güneş santrali poligonu (yapı üstündeki çatı GES'leri hariç)",
        "karsit_tanimi": "kısıtsız diğer bütün pikseller",
        "model_notu": f"Arazi örtüsü kriteri çıkarıldı. Örnek çok küçük ({int(arazi_tipi.sum())} piksel ≈ "
                      f"{arazi_tipi.sum() * 900 / 1e4:.0f} ha, {len(f)} poligon): sonuç kesin değil, yön gösterir.",
        "n_hedef": int(hedef.sum()), "n_karsit": int((~hedef).sum()),
        **ozet(model, hedef),
        "kriter_auc": kriter_auclari(s, L, gecerli, hedef, haric=("arazi",)),
    }


def grafik(sonuc: dict):
    fig, eksen = plt.subplots(1, 3, figsize=(15, 4.6))
    renk = {"konut": "#d62728", "tarim": "#2ca02c", "ges": "#ff7f0e"}
    ax = eksen[0]
    for ad, r in sonuc.items():
        ax.plot(r["roc"]["fpr"], r["roc"]["tpr"], color=renk[ad], lw=2, label=f"{r['baslik']}  AUC {r['auc']:.2f}".replace(".", ","))
    ax.plot([0, 1], [0, 1], "k--", lw=1, label="Rastgele  AUC 0,50")
    ax.set(xlabel="Yanlış alarm oranı", ylabel="Yakalanan olay oranı", title="ROC eğrisi", xlim=(0, 1), ylim=(0, 1))
    ax.legend(loc="lower right", fontsize=9)

    ax = eksen[1]
    for ad, r in sonuc.items():
        x = [0] + [y["alan"] * 100 for y in r["yakalama"]]
        ax.plot(x, [0] + [y["hedef"] * 100 for y in r["yakalama"]], "o-", color=renk[ad], label=r["baslik"])
    ax.plot([0, 50], [0, 50], "k--", lw=1, label="Rastgele")
    ax.set(xlabel="Modelin en iyi bulduğu alan (%)", ylabel="İçerdiği olay (%)", title="Yakalama", xlim=(0, 50), ylim=(0, 100))
    ax.legend(fontsize=9)

    ax = eksen[2]
    r = sonuc["konut"]
    adlar = [c["sinif"] for c in r["siniflar"]]
    x = np.arange(len(adlar))
    ax.bar(x - 0.2, [c["alan_payi"] * 100 for c in r["siniflar"]], 0.4, label="Alandaki payı", color="#bbbbbb")
    ax.bar(x + 0.2, [c["hedef_payi"] * 100 for c in r["siniflar"]], 0.4, label="Yeni yapılaşmadaki payı", color=renk["konut"])
    ax.set_xticks(x, adlar, rotation=15)
    ax.set(ylabel="%", title="Konut: 2000–2020 yapılaşması hangi sınıfa düştü?")
    ax.legend(fontsize=9)
    fig.tight_layout()
    GRAFIK.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(GRAFIK, dpi=110)


def main():
    L = {ad: oku(katman_yolu(ad))[0] for ad in KATMANLAR}
    _, profil = oku(katman_yolu("egim"))
    sonuc = {}
    for ad, f in [("konut", konut), ("tarim", tarim), ("ges", ges)]:
        sonuc[ad] = f(L, profil)
        r = sonuc[ad]
        print(f"{ad}: AUC {r['auc']:.3f}  hedef {r['n_hedef']:,}  karşıt {r['n_karsit']:,}  "
              f"yakalama %20 → %{r['yakalama'][2]['hedef'] * 100:.0f}", r.get("auc_dogal", ""))
        print("   ", {k: round(v, 2) for k, v in r["kriter_auc"].items()})
        print("   ", [(c["sinif"], round(c["oran"], 2)) for c in r["siniflar"]])
    CIKTI.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    grafik(sonuc)
    print("Kaydedildi:", CIKTI.relative_to(ROOT), GRAFIK.relative_to(ROOT))


if __name__ == "__main__":
    main()
