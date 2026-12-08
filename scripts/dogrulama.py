"""Modeli bağımsız gerçek verilerle doğrular, sonucu web arayüzü ve README için kaydeder.

    uv run python scripts/dogrulama.py

Girdi (bir kez indirilir, repoya girmez, bkz. docs/08_dogrulama.md):
    data/raw/ghsl/e2000/GHS_BUILT_S_E2000_..._R5_C21.tif   GHSL yapılaşmış alan, 2000
    data/raw/ghsl/e2020/GHS_BUILT_S_E2020_..._R5_C21.tif   GHSL yapılaşmış alan, 2020
    data/processed/*.tif                                    Aşama 2–4 katmanları (30 m)
    OSM güneş santralleri (Overpass, önbellekli)

Çıktı:
    web/katmanlar/dogrulama.json      web arayüzündeki "Doğrulama" sekmesi (öğrenilen ağırlıkların ayrıntısı dahil)
    src/arazi/veri_agirliklari.json   veriden öğrenilen ağırlıklar (web arayüzünde "Veriden öğrenilen" seçeneği)
    docs/img/dogrulama.png            README grafiği
"""
import json
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import Resampling, reproject

from arazi.config import DATA_DIR, RAW_DIR, ROOT
from arazi.dogrulama import auc, kisitsiz_puan, lojistik_ogren, mekansal_katlar, ozet
from arazi.mcda import (KATMANLAR, SENARYOLAR, VERI_AGIRLIK_DOSYASI, Kriter, Senaryo, agirliklari_hesapla, artan,
                        azalan, katman_yolu, kriter_puanlari)
from arazi.raster import oku

GHSL = RAW_DIR / "ghsl"
CIKTI = ROOT / "web" / "katmanlar" / "dogrulama.json"
GRAFIK = ROOT / "docs" / "img" / "dogrulama.png"

# GHSL değeri: 100 m'lik hücrede yapı taban alanı (m², en çok 10.000)
BOS_ESIK = 500        # < %5 yapı: boş arazi
YENI_ESIK = 2000      # 2020'de ≥ %20 yapı ve 20 yılda en az bu kadar artış: yeni yapılaşma
DOGAL = ("egim", "fay", "taskin")   # 2000'de de aynı olan kriterler (yol, okul, market sonradan gelmiş olabilir)
BLOK = 167            # mekânsal çapraz doğrulama karesi: 167 piksel × 30 m ≈ 5 km
KAT = 5
KARSIT_ORNEK = 250_000


def ghsl_oku(yil: int, profil: dict) -> np.ndarray:
    dosya = next((GHSL / f"e{yil}").glob("*.tif"))
    hedef = np.full((profil["height"], profil["width"]), np.nan, dtype="float32")
    with rasterio.open(dosya) as src:
        reproject(rasterio.band(src, 1), hedef, src_nodata=src.nodata, dst_nodata=np.nan,
                  dst_transform=profil["transform"], dst_crs=profil["crs"], resampling=Resampling.nearest)
    return hedef


def kriter_auclari(senaryo, L, gecerli, hedef, haric=()):
    norm = kriter_puanlari(senaryo, L)
    return {k.ad: auc(norm[k.ad][gecerli], hedef) for k in senaryo.kriterler if k.ad not in haric}


def ogrenme(s, L, gecerli, hedef, haric=("arazi",)) -> dict:
    """Ağırlıkları veriden öğren (pozitif lojistik regresyon) ve uzman ağırlıklarıyla mekânsal çapraz doğrulamada karşılaştır.

    Arazi örtüsü öğrenilmez (hedefle aynı veriden geliyor): Ağırlığı uzman değerinde sabit kalır, öğrenilen ağırlıklar
    geri kalan payı paylaşır.
    """
    norm = kriter_puanlari(s, L)
    adlar = [k.ad for k in s.kriterler if k.ad not in haric]
    satir, sutun = np.nonzero(gecerli)
    rng = np.random.default_rng(0)
    poz, neg = np.flatnonzero(hedef), np.flatnonzero(~hedef)
    i = np.concatenate([poz, rng.choice(neg, min(len(neg), KARSIT_ORNEK), replace=False)])
    X = np.column_stack([norm[a][gecerli][i] for a in adlar]).astype(float)
    y = hedef[i]
    kat = mekansal_katlar(satir[i], sutun[i], BLOK, KAT)
    w_uzman = np.array([s.agirliklar[a] for a in adlar])
    cv = {"uzman": [], "veri": []}
    for f in range(KAT):
        egitim, test = kat != f, kat == f
        _, beta = lojistik_ogren(X[egitim], y[egitim])
        cv["veri"].append(auc(X[test] @ beta, y[test]))
        cv["uzman"].append(auc(X[test] @ w_uzman, y[test]))
    _, beta = lojistik_ogren(X, y)
    _, serbest = lojistik_ogren(X, y, pozitif=False)
    sabit = sum(s.agirliklar[a] for a in haric)
    w_veri = {a: float((1 - sabit) * b / beta.sum()) for a, b in zip(adlar, beta)}
    w_veri |= {a: s.agirliklar[a] for a in haric}
    print(f"   öğrenme: CV AUC uzman {np.mean(cv['uzman']):.3f}, veri {np.mean(cv['veri']):.3f}")
    print("   ", {a: round(w * 100, 1) for a, w in w_veri.items()}, {a: round(b, 2) for a, b in zip(adlar, serbest)})
    return {
        "agirlik_veri": {k.ad: w_veri[k.ad] for k in s.kriterler},
        "agirlik_uzman": dict(s.agirliklar),
        "katsayi_serbest": {a: float(b) for a, b in zip(adlar, serbest)},
        "sabit_tutulan": list(haric),
        "cv": cv, "blok_km": BLOK * 30 / 1000, "kat": KAT,
        "n_ornek": int(len(y)), "n_hedef": int(y.sum()),
    }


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
        "ogrenme": ogrenme(s, L, gecerli, hedef),
    }


# Toprak deneyi: SoilGrids (scripts/toprak.py) tarım modeline kriter olarak eklenseydi?
TOPRAK = {"ph": "pH", "kil": "kil (%)", "soc": "organik karbon (g/kg)", "tas": "taş (%)"}


def toprak_puani(T, surum: str):
    """İki sürüm. mutlak: ders kitabı eşikleri (pH 6–7,5, kil %15–35, organik karbon ≥ 20 g/kg, taş ≤ %15 ideal).
    goreli: aynı yönler, eşikler Kocaeli'deki gerçek aralığa sıkıştırılmış (pH 6,5–7,0, kil %20–30 ideal ...)."""
    if surum == "mutlak":
        ph = np.minimum(artan(T["ph"], 5.0, 6.0), azalan(T["ph"], 7.5, 8.5))
        kil = np.minimum(artan(T["kil"], 5, 15), azalan(T["kil"], 35, 55))
        soc, tas = artan(T["soc"], 5, 20), azalan(T["tas"], 15, 50)
    else:
        ph = azalan(np.abs(T["ph"] - 6.75), 0.25, 1.0)
        kil = np.minimum(artan(T["kil"], 10, 20), azalan(T["kil"], 30, 40))
        soc, tas = artan(T["soc"], 15, 35), azalan(T["tas"], 5, 25)
    return (ph + kil + soc + tas) / 4


def toprak_deneyi(s, L, gecerli, hedef) -> dict:
    T = {ad: oku(DATA_DIR / "processed" / f"toprak_{ad}.tif")[0] for ad in TOPRAK}
    sonuc = {"bilesenler": {}, "surumler": {}}
    for ad, etiket in TOPRAK.items():
        v = T[ad][gecerli]
        sonuc["bilesenler"][ad] = {"etiket": etiket, "tarim": float(np.median(v[hedef])),
                                   "diger": float(np.median(v[~hedef])), "auc_ham": auc(v, hedef),
                                   "p05": float(np.percentile(v, 5)), "p95": float(np.percentile(v, 95))}
    # Toprak kriteri önem 6 ile eklenmiş tarım senaryosu (AHP ağırlıkları yeniden hesaplanır)
    for surum in ("mutlak", "goreli"):
        puan = toprak_puani(T, surum)
        deneme = agirliklari_hesapla(Senaryo(
            s.ad, s.baslik, [*s.kriterler, Kriter("toprak", "Toprak kalitesi", 6, lambda _L, p=puan: p, ())], s.kisit))
        sonuc["surumler"][surum] = {
            "toprak_auc": auc(puan[gecerli], hedef),
            "model_auc": auc(kisitsiz_puan(deneme, L, haric=("arazi",))[gecerli], hedef),
            "toprak_agirlik": deneme.agirliklar["toprak"],
            "p05": float(np.percentile(puan[gecerli], 5)), "p95": float(np.percentile(puan[gecerli], 95)),
        }
    sonuc["model_auc_topraksiz"] = auc(kisitsiz_puan(s, L, haric=("arazi",))[gecerli], hedef)
    print("   toprak deneyi:", {k: round(v["model_auc"], 3) for k, v in sonuc["surumler"].items()},
          "topraksız", round(sonuc["model_auc_topraksiz"], 3))
    return sonuc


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
        "toprak_deneyi": toprak_deneyi(s, L, gecerli, hedef),
        "kriter_auc": kriter_auclari(s, L, gecerli, hedef, haric=("arazi",)),
        "ogrenme": ogrenme(s, L, gecerli, hedef),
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
    veri = {ad: r["ogrenme"]["agirlik_veri"] for ad, r in sonuc.items() if "ogrenme" in r}
    VERI_AGIRLIK_DOSYASI.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    grafik(sonuc)
    print("Kaydedildi:", CIKTI.relative_to(ROOT), VERI_AGIRLIK_DOSYASI.relative_to(ROOT), GRAFIK.relative_to(ROOT))


if __name__ == "__main__":
    main()
