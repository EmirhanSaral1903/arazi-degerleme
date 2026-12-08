"""Nokta ve alan sorgusu (sorgu.py), repodaki web veri paketiyle.

Referans puanlar docs/06_sorgu.md'deki örneklerdir. Veri paketi yuvarlanmış olduğu için ±1 puan tolerans var.
"""
import numpy as np
import pytest

from arazi.mcda import SENARYOLAR, onemlerden_agirliklar
from arazi.sorgu import KapsamDisi, alan_sorgula, kriter_tablosu, nokta_sorgula, rapor

CAYIROVA = (40.8448, 29.4080)   # Gebze–Çayırova platosu, açık arazi
GOLCUK = (40.7170, 29.8200)     # Gölcük kıyısı, faya ~1 km
PARSEL = "POLYGON ((29.44 40.84, 29.46 40.84, 29.46 40.855, 29.44 40.855, 29.44 40.84))"


def test_cayirova_referans_puanlar():
    s = nokta_sorgula(*CAYIROVA)
    assert s.ilce == "Çayırova"
    assert s.senaryolar["konut"].puan == pytest.approx(92, abs=1)
    assert s.senaryolar["tarim"].puan == pytest.approx(87, abs=1)
    assert s.senaryolar["ges"].puan == pytest.approx(86, abs=1)


def test_golcuk_fay_kaybi_ve_kisitlar():
    s = nokta_sorgula(*GOLCUK)
    konut = s.senaryolar["konut"]
    assert konut.puan == pytest.approx(77, abs=1)
    fay = next(k for k in konut.kriterler if k.ad == "fay")
    assert fay.kayip > 20                                   # puanın ~22'sini faydan kaybediyor
    assert s.senaryolar["tarim"].sinif == "Kısıtlı"         # yapılaşmış alan


def test_katki_ve_kayip_toplami_tutarli():
    s = nokta_sorgula(*CAYIROVA)
    for ss in s.senaryolar.values():
        assert sum(k.katki for k in ss.kriterler) == pytest.approx(ss.puan, abs=0.01)
        assert sum(k.katki + k.kayip for k in ss.kriterler) == pytest.approx(100, abs=0.01)


@pytest.mark.parametrize("enlem,boylam", [(40.73, 29.75), (41.30, 29.90), (40.0, 29.0)])
def test_kapsam_disi(enlem, boylam):
    """İzmit Körfezi, Karadeniz ve il dışı."""
    with pytest.raises(KapsamDisi):
        nokta_sorgula(enlem, boylam)


def test_ozel_agirlik_sorguya_yansir():
    w, _ = onemlerden_agirliklar(SENARYOLAR["konut"], {"fay": 1})
    varsayilan = nokta_sorgula(*GOLCUK).senaryolar["konut"].puan
    konut = nokta_sorgula(*GOLCUK, agirliklar={"konut": w}).senaryolar["konut"]
    assert konut.puan > varsayilan + 10
    assert {k.ad: k.agirlik for k in konut.kriterler} == pytest.approx(w)


def test_alan_sorgusu():
    s = alan_sorgula(PARSEL)
    assert s.tur == "alan" and s.ilce == "Gebze"
    assert s.alan_m2 / 1e4 == pytest.approx(281, rel=0.02)   # ~281 ha
    for ss in s.senaryolar.values():
        assert 0 <= ss.puan <= 100
        assert sum(ss.sinif_dagilimi.values()) == pytest.approx(100, abs=0.01)


def test_rapor_ve_tablo():
    s = nokta_sorgula(*CAYIROVA)
    metin = rapor(s)
    assert "Çayırova" in metin and "KONUT" in metin
    tablo = kriter_tablosu(s, "konut")
    assert len(tablo) == len(SENARYOLAR["konut"].kriterler)
    assert np.isclose(tablo["katkı"].sum(), s.senaryolar["konut"].puan, atol=0.5)


def test_kararlilik():
    from arazi.sorgu import kararlilik
    cayirova = nokta_sorgula(*CAYIROVA).senaryolar
    golcuk = nokta_sorgula(*GOLCUK).senaryolar
    k = kararlilik(cayirova["konut"])
    assert k.oran >= 0.95 and k.yorum == "kararlı"
    assert k.p05 <= cayirova["konut"].puan <= k.p95
    k = kararlilik(golcuk["konut"])                  # 77: "uygun" ile "çok uygun" arasında gidip geliyor
    assert 0.5 < k.oran < 0.9
    assert set(k.dagilim) <= {"Uygun", "Çok uygun", "Orta"}
    assert kararlilik(golcuk["tarim"]) is None       # kısıtlı: ağırlıktan bağımsız


def test_csv_tablosu():
    from arazi.sorgu import csv_tablosu
    tablo = csv_tablosu(nokta_sorgula(*CAYIROVA))
    assert len(tablo) == sum(len(s.kriterler) for s in SENARYOLAR.values())
    assert set(tablo["senaryo"]) == {s.baslik for s in SENARYOLAR.values()}


def test_rapor_kararlilik_satiri():
    assert "Kararlılık: %" in rapor(nokta_sorgula(*CAYIROVA))


def test_veri_agirliklariyla_sorgu():
    """Veri fayı görmezden geliyor: Gölcük kıyısı (faya ~1 km) veriden öğrenilen ağırlıkla çok daha yüksek puan alıyor."""
    from arazi.mcda import veri_agirliklari
    from arazi.sorgu import kararlilik
    konut = nokta_sorgula(*GOLCUK, agirliklar=veri_agirliklari("kocaeli")).senaryolar["konut"]
    assert konut.puan > nokta_sorgula(*GOLCUK).senaryolar["konut"].puan + 15
    k = kararlilik(nokta_sorgula(*CAYIROVA, agirliklar=veri_agirliklari("kocaeli")).senaryolar["tarim"])   # 0 ağırlıklı kriterler var
    assert 0 <= k.oran <= 1
