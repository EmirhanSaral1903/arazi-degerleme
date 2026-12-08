"""Model (mcda.py): üyelik fonksiyonları, AHP ve puanlama. Veri gerektirmez."""
import numpy as np
import pytest

from arazi.mcda import (SENARYOLAR, ahp, artan, azalan, guneye_bakis, ikili_matris, onemlerden_agirliklar,
                        sinif_adi, sinif_puani, uygunluk)


# --- Üyelik fonksiyonları -------------------------------------------------------------
def test_azalan_sinirlar_ve_ara_deger():
    x = np.array([0, 5, 15, 25, 40])
    assert azalan(x, 5, 25).tolist() == [1, 1, 0.5, 0, 0]


def test_artan_sinirlar_ve_ara_deger():
    x = np.array([0, 1000, 8000, 15000, 30000])
    assert artan(x, 1000, 15000).tolist() == [0, 0, 0.5, 1, 1]


def test_uyelik_her_zaman_0_1_araliginda():
    x = np.random.default_rng(0).uniform(-1e5, 1e5, 10_000)
    for y in (azalan(x, 100, 2000), artan(x, 1000, 15000)):
        assert y.min() >= 0 and y.max() <= 1


def test_sinif_puani_bilinmeyen_sinif_varsayilan_alir():
    x = np.array([10, 40, 99])
    assert sinif_puani(x, {40: 1.0, 10: 0.2}).tolist() == pytest.approx([0.2, 1.0, 0.0])


def test_guneye_bakis():
    assert guneye_bakis(np.array([180.0, 0.0, 90.0, np.nan])).tolist() == pytest.approx([1, 0, 0.5, 1])


# --- AHP ------------------------------------------------------------------------------
def test_ikili_matris_karsilikli_ve_kosegen_bir():
    m = ikili_matris([9, 5, 3, 1])
    assert np.allclose(np.diag(m), 1)
    assert np.allclose(m * m.T, 1)          # a_ji = 1 / a_ij
    assert m.max() <= 9


def test_ahp_tutarli_matriste_cr_sifir():
    w_gercek = np.array([0.5, 0.3, 0.2])
    m = w_gercek[:, None] / w_gercek[None, :]  # tam tutarlı matris
    w, cr = ahp(m)
    assert w == pytest.approx(w_gercek)
    assert cr == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize("ad", list(SENARYOLAR))
def test_senaryo_agirliklari_gecerli(ad):
    s = SENARYOLAR[ad]
    assert sum(s.agirliklar.values()) == pytest.approx(1)
    assert s.tutarlilik < 0.10                             # Saaty eşiği
    # Önemi yüksek olan kriterin ağırlığı da yüksek olmalı
    sirali = sorted(s.kriterler, key=lambda k: -k.onem)
    for a, b in zip(sirali, sirali[1:]):
        assert s.agirliklar[a.ad] >= s.agirliklar[b.ad] - 1e-12


def test_onemlerden_agirliklar_varsayilani_degistirmez():
    s = SENARYOLAR["konut"]
    once = dict(s.agirliklar)
    w_bos, cr_bos = onemlerden_agirliklar(s, {})
    assert w_bos == pytest.approx(once) and cr_bos == pytest.approx(s.tutarlilik)
    w, _ = onemlerden_agirliklar(s, {"fay": 1})
    assert w["fay"] < once["fay"]           # önem düştü → ağırlık düştü
    assert sum(w.values()) == pytest.approx(1)
    assert s.agirliklar == once             # senaryo nesnesi değişmedi


# --- Puanlama --------------------------------------------------------------------------
def _ornek_katmanlar(**degisen):
    """Konut için 'mükemmel' 4 piksellik oyuncak veri."""
    L = dict(egim=0.0, baki=180.0, yol=50.0, arter=500.0, egitim=100.0, market=100.0, merkez=1000.0,
             hastane=2.0, fay=20000.0, akarsu=5000.0, hand=30.0, arazi=50.0, kisit=0.0)
    L.update(degisen)
    return {k: np.full(4, v, dtype="float32") for k, v in L.items()}


def test_uygunluk_mukemmel_arazi_100():
    assert uygunluk(SENARYOLAR["konut"], _ornek_katmanlar()) == pytest.approx(100)


def test_uygunluk_kisit_sifir_veri_yok_nan():
    L = _ornek_katmanlar()
    L["kisit"][0] = 1        # su
    L["arazi"][1] = 10       # orman (konutta kısıt)
    L["egim"][2] = np.nan    # il dışı
    u = uygunluk(SENARYOLAR["konut"], L)
    assert u[0] == 0 and u[1] == 0 and np.isnan(u[2]) and u[3] == pytest.approx(100)


def test_uygunluk_ozel_agirlik():
    L = _ornek_katmanlar(fay=0.0)  # faya sıfır mesafe, diğer her şey mükemmel
    s = SENARYOLAR["konut"]
    varsayilan = uygunluk(s, L)[0]
    assert varsayilan == pytest.approx(100 * (1 - s.agirliklar["fay"]), abs=1e-3)
    w, _ = onemlerden_agirliklar(s, {"fay": 1})
    assert uygunluk(s, L, w)[0] > varsayilan


@pytest.mark.parametrize("puan,ad", [(0, "Uygun değil"), (19.9, "Uygun değil"), (20, "Düşük"), (59.9, "Orta"),
                                     (60, "Uygun"), (80, "Çok uygun"), (100, "Çok uygun")])
def test_sinif_adi(puan, ad):
    assert sinif_adi(puan) == ad


def test_sinif_adi_kisitli():
    assert sinif_adi(95, kisitli=True) == "Kısıtlı"


# --- Kararlılık (Monte Carlo) -----------------------------------------------------------
def test_agirlik_ornekleri_gecerli():
    from arazi.mcda import agirlik_ornekleri
    w0 = list(SENARYOLAR["konut"].agirliklar.values())
    W = agirlik_ornekleri(w0, n=2000)
    assert W.shape == (2000, len(w0))
    assert np.allclose(W.sum(axis=1), 1)
    assert W.mean(axis=0) == pytest.approx(w0, abs=0.01)     # Dirichlet ortalaması = w0


def test_kararlilik_orani_uc_durumlar():
    from arazi.mcda import kararlilik_orani
    w0 = [0.5, 0.5]
    X = np.array([[1.0, 0.7], [1.0, 0.9]])   # 1. piksel: her ağırlıkta 100 → hep aynı sınıf
    oran = kararlilik_orani(X, w0, n=300)    # 2. piksel: 80 sınırında → sınıfı sık sık değişir
    assert oran[0] == 1.0
    assert 0.2 < oran[1] < 0.8


def test_veriden_ogrenilen_agirliklar():
    from arazi.mcda import VERI_ANAHTARI, veri_agirliklari
    assert set(veri_agirliklari("kocaeli")) == {"konut", "tarim"}
    for ad, w in veri_agirliklari("kocaeli").items():
        s = SENARYOLAR[ad]
        assert set(w) == {k.ad for k in s.kriterler} and sum(w.values()) == pytest.approx(1)
        assert w["arazi"] == pytest.approx(s.agirliklar["arazi"])     # öğrenilmedi, uzman değerinde sabit
        w2, cr = onemlerden_agirliklar(s, {VERI_ANAHTARI: 1}, il="kocaeli")
        assert w2 == w and cr is None


def test_sifir_agirlikta_kararlilik_calisir():
    from arazi.mcda import agirlik_ornekleri
    W = agirlik_ornekleri([0.6, 0.4, 0.0], n=500)
    assert not np.isnan(W).any() and np.allclose(W.sum(axis=1), 1) and W[:, 2].max() < 0.02
