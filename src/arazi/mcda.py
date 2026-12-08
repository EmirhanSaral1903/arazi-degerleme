"""Çok kriterli karar analizi (MCDA): normalizasyon, AHP ve senaryolar.

Hem uygunluk haritaları (Aşama 5) hem nokta sorgusu (Aşama 6) bu modülü kullanır.
Böylece haritadaki puan ile sorgudaki puan her zaman aynı modelden gelir.

Akış:
    1. Her kriterin ham değeri (ör. eğim %12) bir **üyelik fonksiyonu** ile 0–1 arasına çevrilir.
    2. Kriter ağırlıkları **AHP** ile ikili karşılaştırma matrisinden hesaplanır.
    3. Puan = Σ ağırlık × normalize değer (**ağırlıklı doğrusal kombinasyon, WLC**), 0–100.
    4. Kısıta giren pikseller 0 alır.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from arazi.config import veri_dizini, web_dizini

# --------------------------------------------------------------------------------------
# Katmanlar: Aşama 2–4'te üretilen rasterlar
# --------------------------------------------------------------------------------------
KATMANLAR = {
    "egim": "egim.tif",                    # %
    "baki": "baki.tif",                    # derece (düz alanlarda NaN)
    "yol": "mesafe_yol.tif",               # m
    "arter": "mesafe_arter.tif",           # m
    "egitim": "mesafe_egitim.tif",         # m
    "market": "mesafe_market.tif",         # m
    "merkez": "mesafe_merkez.tif",         # m
    "hastane": "sure_hastane.tif",         # dakika
    "fay": "mesafe_fay.tif",               # m
    "akarsu": "mesafe_akarsu.tif",         # m
    "hand": "hand.tif",                    # m
    "arazi": "arazi_ortusu.tif",           # WorldCover sınıf kodu
    "kisit": "kisit.tif",                  # 0 serbest, 1 su, 2 korunan, 3 kıyı
}


def katman_yolu(ad: str, il: str | None = None):
    return veri_dizini(il) / KATMANLAR[ad]


# --------------------------------------------------------------------------------------
# Üyelik (normalizasyon) fonksiyonları: ham değer → 0–1
# --------------------------------------------------------------------------------------
def azalan(x, iyi, kotu):
    """x ≤ iyi ise 1, x ≥ kotu ise 0, arası doğrusal. Ör. eğim: az olan iyi."""
    return np.clip((kotu - x) / (kotu - iyi), 0, 1)


def artan(x, kotu, iyi):
    """x ≤ kotu ise 0, x ≥ iyi ise 1, arası doğrusal. Ör. faya mesafe: çok olan iyi."""
    return np.clip((x - kotu) / (iyi - kotu), 0, 1)


def sinif_puani(x, tablo: dict, varsayilan=0.0):
    """Kategorik veri: her sınıf koduna bir puan."""
    sonuc = np.full(np.shape(x), varsayilan, dtype="float32")
    for kod, puan in tablo.items():
        sonuc[x == kod] = puan
    return sonuc


def guneye_bakis(baki):
    """Güney (180°) = 1, doğu/batı = 0,5, kuzey = 0. Düz alan (NaN bakı) = 1 (her yönden güneş alır)."""
    puan = 0.5 * (1 - np.cos(np.radians(baki)))
    return np.where(np.isnan(baki), 1.0, puan)


def taskin_guvenligi(L):
    """Dereden yüksekte (HAND ≥ 10 m) VEYA dereden uzakta (≥ 1 km) olan güvenli sayılır."""
    return np.maximum(artan(L["hand"], 2, 10), artan(L["akarsu"], 200, 1000))


def hizmet_erisimi(L):
    """Okula ve markete yakınlığın ortalaması."""
    return (azalan(L["egitim"], 500, 5000) + azalan(L["market"], 500, 7000)) / 2


# --------------------------------------------------------------------------------------
# Kriter ve senaryo tanımları
# --------------------------------------------------------------------------------------
@dataclass
class Kriter:
    ad: str                                  # kısa ad
    etiket: str                              # rapor ve grafikte görünen ad
    onem: int                                # 1–9 göreli önem (AHP matrisi buradan kurulur)
    fonksiyon: Callable                      # L (katman sözlüğü) → 0–1 dizi
    katmanlar: tuple                         # kullandığı ham katmanlar (rapor için)


@dataclass
class Senaryo:
    ad: str
    baslik: str
    kriterler: list
    kisit: Callable                          # L → True olan pikseller dışlanır
    aciklama: str = ""
    agirliklar: dict = field(default_factory=dict)
    tutarlilik: float = 0.0


ARAZI_KONUT = {50: 1.0, 30: 0.8, 20: 0.7, 60: 0.6, 40: 0.4}
ARAZI_TARIM = {40: 1.0, 30: 0.7, 20: 0.4, 60: 0.2}
ARAZI_GES = {60: 1.0, 30: 1.0, 20: 0.9, 40: 0.3}

SENARYOLAR = {
    "konut": Senaryo(
        ad="konut",
        baslik="Konut",
        aciklama="Yerleşime açılabilecek, güvenli ve hizmetlere erişimi iyi alanlar.",
        kriterler=[
            Kriter("egim", "Eğim", 9, lambda L: azalan(L["egim"], 5, 25), ("egim",)),
            # 15 km: deprem tehlikesi fayla birlikte yavaş azalır. 5 km'de tam puan verince ilin %89'u aynı puanı alıyordu
            Kriter("fay", "Faya uzaklık", 8, lambda L: artan(L["fay"], 1000, 15000), ("fay",)),
            Kriter("taskin", "Taşkın güvenliği", 7, taskin_guvenligi, ("akarsu", "hand")),
            Kriter("yol", "Yola erişim", 6, lambda L: azalan(L["yol"], 100, 2000), ("yol",)),
            Kriter("hastane", "Hastaneye süre", 5, lambda L: azalan(L["hastane"], 5, 30), ("hastane",)),
            Kriter("hizmet", "Okul ve markete yakınlık", 5, hizmet_erisimi, ("egitim", "market")),
            Kriter("merkez", "Merkeze yakınlık", 4, lambda L: azalan(L["merkez"], 2000, 15000), ("merkez",)),
            Kriter("arazi", "Arazi örtüsü", 3, lambda L: sinif_puani(L["arazi"], ARAZI_KONUT), ("arazi",)),
        ],
        kisit=lambda L: (L["kisit"] > 0) | (L["arazi"] == 10),            # + orman
    ),
    "tarim": Senaryo(
        ad="tarim",
        baslik="Tarım",
        aciklama="Mevcut tarım ve mera alanları, düz ve pazara erişimi olan yerler.",
        kriterler=[
            Kriter("arazi", "Arazi örtüsü", 9, lambda L: sinif_puani(L["arazi"], ARAZI_TARIM), ("arazi",)),
            Kriter("egim", "Eğim", 8, lambda L: azalan(L["egim"], 8, 25), ("egim",)),
            Kriter("yol", "Yola erişim", 5, lambda L: azalan(L["yol"], 500, 5000), ("yol",)),
            Kriter("taskin", "Taşkın güvenliği", 4, taskin_guvenligi, ("akarsu", "hand")),
            Kriter("merkez", "Pazara (merkeze) yakınlık", 4, lambda L: azalan(L["merkez"], 5000, 30000), ("merkez",)),
            Kriter("fay", "Faya uzaklık", 2, lambda L: artan(L["fay"], 500, 5000), ("fay",)),
        ],
        kisit=lambda L: (L["kisit"] > 0) | np.isin(L["arazi"], [10, 50]),  # + orman, yapı
    ),
    "ges": Senaryo(
        ad="ges",
        baslik="Güneş enerjisi (GES)",
        aciklama="Güneye bakan, az eğimli, şebekeye (arterlere) yakın açık alanlar.",
        kriterler=[
            Kriter("egim", "Eğim", 9, lambda L: azalan(L["egim"], 10, 25), ("egim",)),
            Kriter("baki", "Güneye bakış", 8, lambda L: guneye_bakis(L["baki"]), ("baki",)),
            Kriter("arter", "Şebekeye (artere) yakınlık", 7, lambda L: azalan(L["arter"], 1000, 10000), ("arter",)),
            Kriter("arazi", "Arazi örtüsü", 6, lambda L: sinif_puani(L["arazi"], ARAZI_GES), ("arazi",)),
            Kriter("taskin", "Taşkın güvenliği", 5, taskin_guvenligi, ("akarsu", "hand")),
            Kriter("fay", "Faya uzaklık", 3, lambda L: artan(L["fay"], 500, 5000), ("fay",)),
        ],
        kisit=lambda L: (L["kisit"] > 0) | np.isin(L["arazi"], [10, 50]),  # + orman, yapı
    ),
}

# --------------------------------------------------------------------------------------
# AHP
# --------------------------------------------------------------------------------------
# Saaty'nin rastgele tutarlılık indeksi (n = matris boyutu)
RI = {1: 0, 2: 0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}


def ikili_matris(onemler) -> np.ndarray:
    """Önem puanlarından Saaty ölçeğinde (1–9) ikili karşılaştırma matrisi.

    i, j'den d puan önemliyse a_ij = d + 1, a_ji = 1 / (d + 1).
    Gerçek bir AHP çalışmasında bu matris uzmanlarla tek tek doldurulur. Burada başlangıç noktası olarak türetiyoruz.
    """
    s = np.asarray(onemler, dtype=float)
    fark = s[:, None] - s[None, :]
    deger = np.minimum(np.abs(fark) + 1, 9)
    return np.where(fark >= 0, deger, 1 / deger)


def ahp(matris: np.ndarray) -> tuple[np.ndarray, float]:
    """İkili karşılaştırma matrisinden ağırlıklar (ana özvektör) ve tutarlılık oranı (CR).

    CR < 0.10 ise karşılaştırmalar kabul edilebilir derecede tutarlıdır.
    """
    n = matris.shape[0]
    ozdegerler, ozvektorler = np.linalg.eig(matris)
    i = np.argmax(ozdegerler.real)
    w = np.abs(ozvektorler[:, i].real)
    w = w / w.sum()
    lambda_max = ozdegerler[i].real
    ci = (lambda_max - n) / (n - 1) if n > 2 else 0.0
    cr = ci / RI[n] if RI[n] else 0.0
    return w, cr


def agirliklari_hesapla(senaryo: Senaryo) -> Senaryo:
    w, cr = ahp(ikili_matris([k.onem for k in senaryo.kriterler]))
    senaryo.agirliklar = {k.ad: float(wi) for k, wi in zip(senaryo.kriterler, w)}
    senaryo.tutarlilik = float(cr)
    return senaryo


for _s in SENARYOLAR.values():
    agirliklari_hesapla(_s)


# Veriden öğrenilen ağırlıklar (scripts/dogrulama.py üretir, ile özgü): {senaryo: {kriter: ağırlık}}
def veri_agirlik_dosyasi(il: str | None = None) -> Path:
    return web_dizini(il) / "veri_agirliklari.json"


def veri_agirliklari(il: str | None = None) -> dict:
    dosya = veri_agirlik_dosyasi(il)
    return json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}


VERI_ANAHTARI = "_veri"   # onemler sözlüğünde bu anahtar varsa AHP yerine öğrenilen ağırlıklar kullanılır


def onemlerden_agirliklar(senaryo: Senaryo, onemler: dict, il: str | None = None) -> tuple[dict, float | None]:
    """Kullanıcının verdiği önem puanlarıyla (1–9) AHP ağırlıkları ve CR. Verilmeyen kriter varsayılan önemini korur.

    onemler = {"_veri": 1} ise ilin veriden öğrenilen ağırlıkları döner (CR yok: AHP kullanılmadı).
    Senaryonun kendisini değiştirmez (web arayüzündeki "ne olurdu?" denemeleri için).
    """
    if onemler.get(VERI_ANAHTARI):
        return dict(veri_agirliklari(il)[senaryo.ad]), None
    w, cr = ahp(ikili_matris([onemler.get(k.ad, k.onem) for k in senaryo.kriterler]))
    return {k.ad: float(wi) for k, wi in zip(senaryo.kriterler, w)}, float(cr)


# --------------------------------------------------------------------------------------
# Puanlama
# --------------------------------------------------------------------------------------
def kriter_puanlari(senaryo: Senaryo, L: dict) -> dict:
    """Her kriterin 0–1 normalize değeri."""
    return {k.ad: np.asarray(k.fonksiyon(L), dtype="float32") for k in senaryo.kriterler}


def uygunluk(senaryo: Senaryo, L: dict, agirliklar: dict | None = None) -> np.ndarray:
    """Ağırlıklı doğrusal kombinasyon (0–100). Kısıtlı pikseller 0, veri dışı NaN."""
    agirliklar = agirliklar or senaryo.agirliklar
    puanlar = kriter_puanlari(senaryo, L)
    toplam = sum(agirliklar[ad] * x for ad, x in puanlar.items()) * 100
    toplam = np.where(senaryo.kisit(L), 0.0, toplam)
    return np.where(np.isnan(L["egim"]), np.nan, toplam).astype("float32")


SINIF_SINIRLARI = [0, 20, 40, 60, 80, 100.01]
SINIF_ADLARI = ["Uygun değil", "Düşük", "Orta", "Uygun", "Çok uygun"]


def sinif_adi(puan: float, kisitli: bool = False) -> str:
    if kisitli:
        return "Kısıtlı"
    for alt, ust, ad in zip(SINIF_SINIRLARI[:-1], SINIF_SINIRLARI[1:], SINIF_ADLARI):
        if alt <= puan < ust:
            return ad
    return "—"


def sinif_kodu(puan):
    """Puan → sınıf sırası (0 uygun değil … 4 çok uygun)."""
    return np.digitize(puan, SINIF_SINIRLARI[1:-1])


# --------------------------------------------------------------------------------------
# Kararlılık (Monte Carlo duyarlılık analizi)
# --------------------------------------------------------------------------------------
# Ağırlıklar öznel. "Ağırlıklar biraz farklı olsaydı bu yerin sınıfı değişir miydi?" sorusunu cevaplamak için
# ağırlıkları kullanılan değerlerin etrafında rastgele bozuyoruz (Dirichlet dağılımı) ve puanı yeniden hesaplıyoruz.
# Yoğunluk 100: ağırlıklar ortalamaları etrafında ~%10–20 oynar (Aşama 5'teki analizle aynı).
KARARLILIK_YOGUNLUK = 100
KARARLILIK_DENEME = 500


def agirlik_ornekleri(w0, n: int = KARARLILIK_DENEME, yogunluk: float = KARARLILIK_YOGUNLUK, tohum: int = 42):
    """(n, kriter) rastgele ağırlık seti. Her satırın toplamı 1, ortalaması w0."""
    # Dirichlet parametresi > 0 olmalı. Veriden öğrenilen ağırlıklarda 0 olan kriter olabiliyor: Çok küçük bir değer
    # verince o kriterin rastgele ağırlığı da ~0 kalır (pratikte modelden çıkmış olur).
    alfa = np.maximum(np.asarray(w0, dtype=float) * yogunluk, 1e-3)
    return np.random.default_rng(tohum).dirichlet(alfa, size=n)


def puan_ornekleri(x, w0, carpan: float = 1.0, **kw) -> np.ndarray:
    """Tek bir yerin kriter puanları (x, 0–1) için n rastgele ağırlıkla puanlar (0–100).

    carpan: alan sorgusunda (1 − kısıtlı oran). Kısıtlı pikseller 0 puanla ortalamaya girdiği için
    alan puanı = carpan × Σ ağırlık × (kısıtsız kısmın kriter ortalaması) × 100.
    """
    return agirlik_ornekleri(w0, **kw) @ np.asarray(x, dtype=float) * 100 * carpan


def kararlilik_orani(X, w0, parca: int = 100_000, **kw) -> np.ndarray:
    """Her piksel için: rastgele ağırlıklarda sınıfının kullanılan ağırlıktaki sınıfla aynı kalma oranı (0–1).

    X: (kriter, piksel) normalize kriter puanları. Bellek için pikseller parça parça işlenir.
    """
    X = np.nan_to_num(np.asarray(X, dtype="float32"))
    W = agirlik_ornekleri(w0, **kw).astype("float32")
    w0 = np.asarray(w0, dtype="float32")
    sonuc = np.empty(X.shape[1], dtype="float32")
    for i in range(0, X.shape[1], parca):
        x = X[:, i:i + parca]
        temel = sinif_kodu(w0 @ x * 100)
        sonuc[i:i + parca] = (sinif_kodu(W @ x * 100) == temel).mean(axis=0)
    return sonuc


def kararlilik_haritasi(senaryo: Senaryo, L: dict, agirliklar: dict | None = None, n: int = 200) -> np.ndarray:
    """Her piksel için kararlılık oranı (0–1). Kısıtlı pikseller −1, veri dışı NaN."""
    agirliklar = agirliklar or senaryo.agirliklar
    norm = kriter_puanlari(senaryo, L)
    gecerli = ~np.isnan(L["egim"])
    kisitli = np.asarray(senaryo.kisit(L)) & gecerli
    serbest = gecerli & ~kisitli
    X = np.stack([norm[k.ad][serbest] for k in senaryo.kriterler])
    w0 = [agirliklar[k.ad] for k in senaryo.kriterler]
    sonuc = np.full(L["egim"].shape, np.nan, dtype="float32")
    sonuc[kisitli] = -1
    sonuc[serbest] = kararlilik_orani(X, w0, n=n, tohum=sum(map(ord, senaryo.ad)))
    return sonuc

