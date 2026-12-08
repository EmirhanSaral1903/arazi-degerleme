"""Modelin doğrulanması: model gerçekte olan bir şeyi ne kadar iyi "tahmin ediyor"?

Ağırlıklar uzman görüşü (AHP). Sonucun doğru olup olmadığını görmek için modeli, modele girmemiş bir gerçek veriyle
karşılaştırıyoruz. Örneğin konutta: 2000–2020 arasında yapılaşan yerler (GHSL) modelden yüksek puan almış mı?

Ölçüler:
    AUC         Rastgele seçilen bir "olan" pikselin rastgele seçilen bir "olmayan" pikselden daha yüksek puan alma
                olasılığı. 0,5 = yazı tura (model işe yaramıyor), 1 = kusursuz sıralama. 0,7 kabul edilebilir,
                0,8 iyi, 0,9 çok iyi sayılır.
    Yakalama    Modelin en iyi bulduğu %X'lik alan, olayların yüzde kaçını içeriyor? Rastgele seçimde %X olur.
    Sıklık oranı Sınıfın olaylardaki payı / alandaki payı. 1'den büyükse olaylar o sınıfta yoğunlaşıyor demektir.

Bu modül veri okumaz, sadece hesap yapar (scripts/dogrulama.py veriyi hazırlar).
"""
import numpy as np
from scipy.stats import rankdata

from arazi.mcda import SINIF_ADLARI, Senaryo, kriter_puanlari, sinif_kodu


def auc(puan, hedef) -> float:
    """ROC eğrisi altındaki alan (Mann–Whitney U ile, eşit puanlar yarım sayılır)."""
    puan, hedef = np.asarray(puan, dtype=float), np.asarray(hedef, dtype=bool)
    n1, n0 = hedef.sum(), (~hedef).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    sira = rankdata(puan)
    return float((sira[hedef].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def roc_egrisi(puan, hedef, n: int = 51) -> tuple[list, list]:
    """Grafik için (yanlış pozitif oranı, doğru pozitif oranı) noktaları, eşik yüksekten düşüğe."""
    puan, hedef = np.asarray(puan, dtype=float), np.asarray(hedef, dtype=bool)
    esikler = np.unique(np.quantile(puan, np.linspace(0, 1, n)))[::-1]
    fpr = [0.0] + [float((puan[~hedef] >= e).mean()) for e in esikler] + [1.0]
    tpr = [0.0] + [float((puan[hedef] >= e).mean()) for e in esikler] + [1.0]
    return fpr, tpr


def yakalama(puan, hedef, oranlar=(0.05, 0.1, 0.2, 0.3, 0.5)) -> list[dict]:
    """Puanı en yüksek alan payı → içerdiği olay payı. Ör. {"alan": 0.1, "hedef": 0.35}."""
    puan, hedef = np.asarray(puan, dtype=float), np.asarray(hedef, dtype=bool)
    sirali = hedef[np.argsort(-puan, kind="stable")]
    birikimli = np.cumsum(sirali) / max(hedef.sum(), 1)
    return [{"alan": q, "hedef": float(birikimli[max(int(round(q * len(sirali))) - 1, 0)])} for q in oranlar]


def sinif_sikligi(puan, hedef) -> list[dict]:
    """Her uygunluk sınıfının alandaki ve olaylardaki payı ile sıklık oranı."""
    puan, hedef = np.asarray(puan, dtype=float), np.asarray(hedef, dtype=bool)
    kod = sinif_kodu(puan)
    sonuc = []
    for i, ad in enumerate(SINIF_ADLARI):
        alan_payi = float((kod == i).mean())
        hedef_payi = float((kod[hedef] == i).mean()) if hedef.any() else 0.0
        sonuc.append({"sinif": ad, "alan_payi": alan_payi, "hedef_payi": hedef_payi,
                      "oran": hedef_payi / alan_payi if alan_payi > 0 else float("nan")})
    return sonuc


def kisitsiz_puan(senaryo: Senaryo, L: dict, haric=(), sadece=None) -> np.ndarray:
    """Kısıt uygulanmadan WLC puanı (0–100), bazı kriterler çıkarılıp kalan ağırlıklar yeniden ölçeklenerek.

    Doğrulamada hedef veriyle doğrudan bağlantılı kriteri (ör. bugünkü arazi örtüsü) modelden çıkarmak için.
    Yoksa model "bugün yapı olan yer konuta uygundur" diyerek kendi cevabını kopyalamış olur.
    """
    kullan = [k.ad for k in senaryo.kriterler if k.ad not in haric and (sadece is None or k.ad in sadece)]
    w = {ad: senaryo.agirliklar[ad] for ad in kullan}
    toplam = sum(w.values())
    norm = kriter_puanlari(senaryo, L)
    return (sum(w[ad] / toplam * norm[ad] for ad in kullan) * 100).astype("float32")


def ozet(puan, hedef, ornek: int = 400_000, tohum: int = 0) -> dict:
    """Bir model puanı için bütün ölçüler. Grafik eğrisi hızlı çizilsin diye ROC rastgele bir alt örnekten."""
    puan, hedef = np.asarray(puan, dtype=float), np.asarray(hedef, dtype=bool)
    i = np.random.default_rng(tohum).permutation(len(puan))[:ornek]
    fpr, tpr = roc_egrisi(puan[i], hedef[i])
    return {"auc": auc(puan, hedef), "roc": {"fpr": fpr, "tpr": tpr},
            "yakalama": yakalama(puan, hedef), "siniflar": sinif_sikligi(puan, hedef)}
