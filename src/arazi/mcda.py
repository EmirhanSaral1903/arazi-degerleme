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
from functools import cache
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
    "kisit": "kisit.tif",                  # 0 serbest, 1 su, 2 korunan, 3 kıyı, 4 tarihi bölge
}
# Yalnızca bazı illerde açılan kriterlerin katmanları (iller.toml, [<il>.model])
EK_KATMANLAR = {
    "heyelan": "heyelan.tif",              # NASA LHASA duyarlılık sınıfı 1 (çok düşük) – 5 (çok yüksek)
    "fema": "taskin_fema.tif",             # FEMA taşkın bölgesi: 0 dışında, 1 500 yıllık, 2 100 yıllık, 3 kıyı dalga
}
# Ek katman ilde ne zaman açık: iller.toml [<il>.model]
EK_KOSUL = {
    "heyelan": lambda m: bool(m.get("heyelan")),
    "fema": lambda m: m.get("taskin") == "fema",
}


def _model(il: str | None) -> dict:
    from arazi.config import IL
    from arazi.iller import il_bilgisi
    return il_bilgisi(il or IL).model


def katmanlar(il: str | None = None) -> dict:
    """İlin modelinin kullandığı katmanlar: ortak 13 katman + ilde açılan ek kriterlerin katmanları."""
    return KATMANLAR | {ad: EK_KATMANLAR[ad] for ad in EK_KATMANLAR if EK_KOSUL[ad](_model(il))}


def katman_yolu(ad: str, il: str | None = None):
    return veri_dizini(il) / (KATMANLAR | EK_KATMANLAR)[ad]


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


def heyelan_guvenligi(esik=(2, 5)):
    """NASA LHASA sınıfı (1–5) azaldıkça güvenli. Harita 1 km: Düz kıyı şeridi arkasındaki yamaçla aynı hücreye düşüp
    "çok yüksek" görünebiliyor. Düz yerde heyelan olmaz: eğim %5'in altında tam puan, %15'e kadar geçiş."""
    return lambda L: np.maximum(azalan(L["heyelan"], *esik), azalan(L["egim"], 5, 15))


FEMA_PUANI = {0: 1.0, 1: 0.5, 2: 0.0, 3: 0.0}   # dışında, 500 yıllık, 100 yıllık, kıyı dalga (VE)


def fema_guvenligi(L):
    """FEMA taşkın haritasıyla taşkın güvenliği (HAND yerine, iller.toml taskin = "fema")."""
    return sinif_puani(L["fema"], FEMA_PUANI, varsayilan=1.0)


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
    egim_siniri: float | None = None          # % : bundan dik yer kısıtlı (yalnızca ayarı olan illerde)


# WorldCover sınıfları: 10 ağaç, 20 çalı, 30 çayır, 40 tarım, 50 yapı, 60 çıplak, 80 su, 90 sulak alan.
# 41 "ağaç tarımı" WorldCover'da yok: Bazı illerde (Karadeniz) belli yüksekliğin altındaki ağaç örtüsü fındık/çay
# bahçesi sayılıp 41 yapılır (hazirlik.risk, iller.toml agac_tarimi_en_yuksek). 42 "örtü altı tarım": WorldCover'ın
# yapı saydığı seralar, OSM sera poligonlarından (iller.toml sera). İkisi de yalnızca ayarı olan illerde geçer.
ARAZI_KONUT = {50: 1.0, 30: 0.8, 20: 0.7, 60: 0.6, 40: 0.4, 41: 0.4, 42: 0.4}
ARAZI_TARIM = {40: 1.0, 42: 1.0, 41: 0.9, 30: 0.7, 20: 0.4, 60: 0.2}
ARAZI_GES = {60: 1.0, 30: 1.0, 20: 0.9, 40: 0.3, 41: 0.3, 42: 0.3}

# Kriter eşikleri: "senaryo.kriter" → azalan kriterde (iyi, kötü), artan kriterde (kötü, iyi). İl bunları
# iller.toml'da değiştirebilir (ör. Trabzon'da konut eğimi). Burada olmayan kriterlerin (taşkın, hizmet, arazi)
# eşikleri sabit.
VARSAYILAN_ESIKLER = {
    "konut.egim": (5, 25),
    # 15 km: deprem tehlikesi fayla birlikte yavaş azalır. 5 km'de tam puan verince ilin %89'u aynı puanı alıyordu
    "konut.fay": (1000, 15000),
    "konut.yol": (100, 2000),
    "konut.hastane": (5, 30),
    "konut.merkez": (2000, 15000),
    "konut.heyelan": (2, 5),          # LHASA sınıfı: 2 (düşük) ve altı tam puan, 5 (çok yüksek) sıfır
    "tarim.egim": (8, 25),
    "tarim.yol": (500, 5000),
    "tarim.merkez": (5000, 30000),
    "tarim.fay": (500, 5000),
    "ges.egim": (10, 25),
    "ges.arter": (1000, 10000),
    "ges.fay": (500, 5000),
}


def senaryolari_kur(esikler: dict | None = None, heyelan: bool = False, egim_siniri: dict | None = None,
                    fay: bool = True, orman_kisiti: bool = True, taskin: str = "hand") -> dict:
    """Üç senaryoyu verilen eşiklerle kurar ve AHP ağırlıklarını hesaplar.

    esikler: VARSAYILAN_ESIKLER'in üzerine yazılacak değerler. heyelan: konutta heyelan kriteri açılsın mı.
    egim_siniri: {senaryo: %}: bundan dik yer kısıtlı. WLC telafi edicidir: Eğim kriteri sıfır olsa da diğer
    kriterler puanı yukarı çekebilir. Mutlak sınır bunu önler.
    fay: False ise faya uzaklık kriteri hiçbir senaryoda yok (çevrede diri fay olmayan yerler, ör. Virginia).
    taskin: "fema" ise taşkın güvenliği HAND yerine FEMA taşkın bölgelerinden (ABD).
    orman_kisiti: False ise ağaç örtüsü kısıt değil, yalnızca düşük arazi puanı. Türkiye'de ormanlar devletin ve
    Orman Kanunu yapılaşmayı yasaklıyor. ABD'de ormanların çoğu özel arazi, banliyöler ağaç altında.
    """
    e = VARSAYILAN_ESIKLER | {k: tuple(v) for k, v in (esikler or {}).items()}
    bilinmeyen = set(e) - set(VARSAYILAN_ESIKLER)
    if bilinmeyen:
        raise KeyError(f"Bilinmeyen eşik: {', '.join(sorted(bilinmeyen))}. Tanımlılar: {', '.join(VARSAYILAN_ESIKLER)}")

    def az(katman, anahtar):
        iyi, kotu = e[anahtar]
        return lambda L: azalan(L[katman], iyi, kotu)

    def ar(katman, anahtar):
        kotu, iyi = e[anahtar]
        return lambda L: artan(L[katman], kotu, iyi)

    konut = [
        Kriter("egim", "Eğim", 9, az("egim", "konut.egim"), ("egim",)),
        Kriter("fay", "Faya uzaklık", 8, ar("fay", "konut.fay"), ("fay",)),
        Kriter("taskin", "Taşkın güvenliği", 7, taskin_guvenligi, ("akarsu", "hand")),
        Kriter("yol", "Yola erişim", 6, az("yol", "konut.yol"), ("yol",)),
        Kriter("hastane", "Hastaneye süre", 5, az("hastane", "konut.hastane"), ("hastane",)),
        Kriter("hizmet", "Okul ve markete yakınlık", 5, hizmet_erisimi, ("egitim", "market")),
        Kriter("merkez", "Merkeze yakınlık", 4, az("merkez", "konut.merkez"), ("merkez",)),
        Kriter("arazi", "Arazi örtüsü", 3, lambda L: sinif_puani(L["arazi"], ARAZI_KONUT), ("arazi",)),
    ]
    if heyelan:   # taşkınla aynı önemde: ikisi de yerel doğal tehlike
        konut.insert(3, Kriter("heyelan", "Heyelan duyarlılığı", 7, heyelan_guvenligi(e["konut.heyelan"]),
                               ("heyelan", "egim")))
    senaryolar = {
        "konut": Senaryo(
            ad="konut",
            baslik="Konut",
            aciklama="Yerleşime açılabilecek, güvenli ve hizmetlere erişimi iyi alanlar.",
            kriterler=konut,
            kisit=lambda L: (L["kisit"] > 0) | (L["arazi"] == 10),            # + orman
        ),
        "tarim": Senaryo(
            ad="tarim",
            baslik="Tarım",
            aciklama="Mevcut tarım ve mera alanları, düz ve pazara erişimi olan yerler.",
            kriterler=[
                Kriter("arazi", "Arazi örtüsü", 9, lambda L: sinif_puani(L["arazi"], ARAZI_TARIM), ("arazi",)),
                Kriter("egim", "Eğim", 8, az("egim", "tarim.egim"), ("egim",)),
                Kriter("yol", "Yola erişim", 5, az("yol", "tarim.yol"), ("yol",)),
                Kriter("taskin", "Taşkın güvenliği", 4, taskin_guvenligi, ("akarsu", "hand")),
                Kriter("merkez", "Pazara (merkeze) yakınlık", 4, az("merkez", "tarim.merkez"), ("merkez",)),
                Kriter("fay", "Faya uzaklık", 2, ar("fay", "tarim.fay"), ("fay",)),
            ],
            kisit=lambda L: (L["kisit"] > 0) | np.isin(L["arazi"], [10, 50]),  # + orman, yapı
        ),
        "ges": Senaryo(
            ad="ges",
            baslik="Güneş enerjisi (GES)",
            aciklama="Güneye bakan, az eğimli, şebekeye (arterlere) yakın açık alanlar.",
            kriterler=[
                Kriter("egim", "Eğim", 9, az("egim", "ges.egim"), ("egim",)),
                Kriter("baki", "Güneye bakış", 8, lambda L: guneye_bakis(L["baki"]), ("baki",)),
                Kriter("arter", "Şebekeye (artere) yakınlık", 7, az("arter", "ges.arter"), ("arter",)),
                Kriter("arazi", "Arazi örtüsü", 6, lambda L: sinif_puani(L["arazi"], ARAZI_GES), ("arazi",)),
                Kriter("taskin", "Taşkın güvenliği", 5, taskin_guvenligi, ("akarsu", "hand")),
                Kriter("fay", "Faya uzaklık", 3, ar("fay", "ges.fay"), ("fay",)),
            ],
            kisit=lambda L: (L["kisit"] > 0) | np.isin(L["arazi"], [10, 50]),  # + orman, yapı
        ),
    }
    if taskin == "fema":
        for sen in senaryolar.values():
            sen.kriterler = [Kriter("taskin", "Taşkın güvenliği (FEMA)", k.onem, fema_guvenligi, ("fema",))
                             if k.ad == "taskin" else k for k in sen.kriterler]
    if not fay:
        for sen in senaryolar.values():
            sen.kriterler = [k for k in sen.kriterler if k.ad != "fay"]
    for ad, sinir in (egim_siniri or {}).items():
        sen = senaryolar[ad]
        sen.egim_siniri = float(sinir)
        sen.kisit = lambda L, k=sen.kisit, t=float(sinir): k(L) | (L["egim"] > t)
    if not orman_kisiti:
        senaryolar["konut"].kisit = lambda L: L["kisit"] > 0
        for ad in ("tarim", "ges"):
            senaryolar[ad].kisit = lambda L: (L["kisit"] > 0) | (L["arazi"] == 50)   # yalnızca mevcut yapı
    for sen in senaryolar.values():
        agirliklari_hesapla(sen)
    return senaryolar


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


# Varsayılan model (ile özgü ayarı olmayan iller: Kocaeli, Sakarya)
SENARYOLAR = senaryolari_kur()


@cache
def senaryolar(il: str | None = None) -> dict:
    """İlin senaryoları: iller.toml'da [<il>.model] eşik ya da ek kriter tanımlıyorsa onlarla, yoksa SENARYOLAR."""
    m = _model(il)
    if not (m.get("esikler") or m.get("heyelan") or m.get("egim_siniri") or m.get("fay") is False
            or m.get("orman_kisiti") is False or m.get("taskin") == "fema"):
        return SENARYOLAR
    return senaryolari_kur(m.get("esikler"), heyelan=bool(m.get("heyelan")), egim_siniri=m.get("egim_siniri"),
                           fay=m.get("fay", True), orman_kisiti=m.get("orman_kisiti", True),
                           taskin=m.get("taskin", "hand"))


def esik_farklari(il: str | None = None) -> dict:
    """İlin varsayılandan farklı eşikleri: {"konut.egim": ((5, 25), (10, 40)), ...} (arayüz ve rapor için)."""
    return {k: (VARSAYILAN_ESIKLER[k], tuple(v)) for k, v in _model(il).get("esikler", {}).items()
            if tuple(v) != VARSAYILAN_ESIKLER[k]}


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

