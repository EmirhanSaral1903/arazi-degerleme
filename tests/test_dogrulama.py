"""Doğrulama ölçüleri (dogrulama.py) ve repodaki hazır doğrulama sonucu."""
import json
from pathlib import Path

import numpy as np
import pytest

from arazi.dogrulama import auc, kisitsiz_puan, roc_egrisi, sinif_sikligi, yakalama
from arazi.mcda import SENARYOLAR

DOGRULAMA_JSON = Path(__file__).resolve().parents[1] / "web" / "iller" / "kocaeli" / "katmanlar" / "dogrulama.json"


def test_auc_uc_durumlar():
    hedef = np.array([0, 0, 1, 1], dtype=bool)
    assert auc([1, 2, 3, 4], hedef) == 1.0          # kusursuz sıralama
    assert auc([4, 3, 2, 1], hedef) == 0.0          # tam ters
    assert auc([5, 5, 5, 5], hedef) == 0.5          # hepsi eşit: yazı tura
    assert np.isnan(auc([1, 2], [True, True]))      # karşıt sınıf yok


def test_auc_rastgele_puan_yariya_yakin():
    rng = np.random.default_rng(1)
    assert auc(rng.random(20_000), rng.random(20_000) < 0.1) == pytest.approx(0.5, abs=0.02)


def test_roc_egrisi_koseleri():
    fpr, tpr = roc_egrisi([1, 2, 3, 4], [0, 0, 1, 1])
    assert (fpr[0], tpr[0]) == (0, 0) and (fpr[-1], tpr[-1]) == (1, 1)
    assert all(np.diff(fpr) >= 0) and all(np.diff(tpr) >= 0)


def test_yakalama():
    puan = np.arange(10)                            # en yüksek puanlı 2 piksel (8, 9) hedef
    hedef = puan >= 8
    y = {r["alan"]: r["hedef"] for r in yakalama(puan, hedef, oranlar=(0.1, 0.2, 0.5))}
    assert y == {0.1: 0.5, 0.2: 1.0, 0.5: 1.0}


def test_sinif_sikligi():
    puan = np.array([10, 30, 50, 70, 90, 90])
    hedef = np.array([0, 0, 0, 0, 1, 1], dtype=bool)
    s = {r["sinif"]: r for r in sinif_sikligi(puan, hedef)}
    assert sum(r["alan_payi"] for r in s.values()) == pytest.approx(1)
    assert s["Çok uygun"]["hedef_payi"] == 1 and s["Çok uygun"]["oran"] == pytest.approx(3)


def test_kisitsiz_puan_kriter_cikarir_ve_yeniden_olcekler():
    s = SENARYOLAR["konut"]
    L = dict(egim=0.0, baki=180.0, yol=50.0, arter=500.0, egitim=100.0, market=100.0, merkez=1000.0,
             hastane=2.0, fay=20000.0, akarsu=5000.0, hand=30.0, arazi=10.0, kisit=1.0)   # orman, su: kısıtlı
    L = {k: np.full(3, v, dtype="float32") for k, v in L.items()}
    assert kisitsiz_puan(s, L, haric=("arazi",)) == pytest.approx(100)   # kısıt yok sayılır, arazi (orman=0) çıkarılır
    assert kisitsiz_puan(s, L) == pytest.approx(100 * (1 - s.agirliklar["arazi"]))
    assert kisitsiz_puan(s, L, sadece=("egim", "fay")) == pytest.approx(100)


def test_hazir_dogrulama_sonucu():
    """scripts/dogrulama.py çıktısı repoda ve beklenen yapıda. Model değişip betik yeniden çalıştırılmazsa
    sayılar eskir; burada sadece makul aralıkta olduklarını kontrol ediyoruz."""
    r = json.loads(DOGRULAMA_JSON.read_text(encoding="utf-8"))
    assert set(r) == set(SENARYOLAR)
    for s in r.values():
        assert 0.5 < s["auc"] <= 1
        assert len(s["roc"]["fpr"]) == len(s["roc"]["tpr"])
        assert sum(c["alan_payi"] for c in s["siniflar"]) == pytest.approx(1, abs=1e-6)
    assert r["konut"]["auc"] > 0.7
    assert r["konut"]["kriter_auc"]["fay"] < 0.5       # bulgunun kendisi: yapılaşma fay hattı boyunca


# --- Veriden ağırlık öğrenme ------------------------------------------------------------
def _yapay_veri(n=40_000, tohum=0):
    """Olay olasılığı 1. kriterle artan, 2. kriterle azalan, 3. kriterden bağımsız."""
    rng = np.random.default_rng(tohum)
    X = rng.random((n, 3))
    z = -2 + 4 * X[:, 0] - 2 * X[:, 1]
    return X, rng.random(n) < 1 / (1 + np.exp(-z))


def test_lojistik_ogren_yonleri_bulur():
    from arazi.dogrulama import lojistik_ogren
    X, y = _yapay_veri()
    _, serbest = lojistik_ogren(X, y, pozitif=False)
    assert serbest[0] == pytest.approx(4, abs=0.3) and serbest[1] == pytest.approx(-2, abs=0.3)
    assert abs(serbest[2]) < 0.3
    _, pozitif = lojistik_ogren(X, y)
    assert (pozitif >= 0).all() and pozitif[1] < 0.05 and pozitif[0] > 2   # ters kriter 0'a iner


def test_mekansal_katlar_blok_blok():
    from arazi.dogrulama import mekansal_katlar
    satir, sutun = np.meshgrid(np.arange(100), np.arange(100), indexing="ij")
    kat = mekansal_katlar(satir.ravel(), sutun.ravel(), blok=10, k=5).reshape(100, 100)
    assert set(np.unique(kat)) <= set(range(5)) and len(np.unique(kat)) > 1
    for i in range(0, 100, 10):                    # aynı karedeki pikseller aynı katta
        for j in range(0, 100, 10):
            assert len(np.unique(kat[i:i + 10, j:j + 10])) == 1


def test_hazir_ogrenme_ve_toprak_deneyi():
    r = json.loads(DOGRULAMA_JSON.read_text(encoding="utf-8"))
    for ad in ("konut", "tarim"):
        o = r[ad]["ogrenme"]
        assert sum(o["agirlik_veri"].values()) == pytest.approx(1)
        assert set(o["agirlik_veri"]) == {k.ad for k in SENARYOLAR[ad].kriterler}
        assert len(o["cv"]["veri"]) == len(o["cv"]["uzman"]) == o["kat"]
    o = r["konut"]["ogrenme"]
    assert np.mean(o["cv"]["veri"]) > np.mean(o["cv"]["uzman"])
    assert o["agirlik_veri"]["fay"] < 0.05           # veri fayı görmezden geliyor
    t = r["tarim"]["toprak_deneyi"]
    assert abs(t["surumler"]["mutlak"]["model_auc"] - t["model_auc_topraksiz"]) < 0.01   # etkisiz
    assert t["surumler"]["goreli"]["model_auc"] < t["model_auc_topraksiz"]                # kötüleştiriyor
