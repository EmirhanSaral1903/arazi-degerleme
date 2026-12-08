"""Bir il için web uygulamasının küçültülmüş veri paketini ve harita katmanlarını üretir.

    web/iller/<il>/veri/       sorgunun kullandığı 13 katman (yuvarlanmış, sıkıştırılmış) + ilçe sınırları
    web/iller/<il>/katmanlar/  haritada gösterilen uygunluk katmanları (EPSG:3857, renkli PNG) + sınır bilgisi

Önce data/<il>/processed dolu olmalı (scripts/il_hazirla.py).

    uv run python scripts/web_veri.py kocaeli
"""
import argparse
import json

import geopandas as gpd
import numpy as np
import rasterio

from arazi.config import islenmis_dizini, web_dizini
from arazi.mcda import kararlilik_haritasi, katmanlar, senaryolar, uygunluk
from arazi.raster import oku
from arazi.webharita import enlem_boylam_sinirlari, png_bayt, webe_tasi

# katman: yuvarlama adımı. Kategorik katmanlar (arazi, kisit) olduğu gibi kalır
HASSASIYET = {
    "egim": 0.5,      # %
    "baki": 1.0,      # derece
    "hand": 0.5,      # m
    "hastane": 0.1,   # dakika
    "heyelan": 0.05,  # LHASA sınıfı (1–5, yeniden örneklenmiş)
    "yol": 10, "arter": 10, "egitim": 10, "market": 10, "merkez": 10, "fay": 10, "akarsu": 10,  # m
}


def veri_paketi(il: str):
    kaynak, hedef = islenmis_dizini(il), web_dizini(il) / "veri"
    hedef.mkdir(parents=True, exist_ok=True)
    toplam = 0
    for ad, dosya in katmanlar(il).items():
        with rasterio.open(kaynak / dosya) as src:
            profil = src.profile
            veri = src.read(1)
        if ad in HASSASIYET:
            adim = HASSASIYET[ad]
            veri = (np.round(veri / adim) * adim).astype(veri.dtype)  # yuvarlama sıkıştırmayı çok iyileştirir
        profil.update(compress="zstd", zstd_level=19, tiled=True, blockxsize=256, blockysize=256)
        with rasterio.open(hedef / dosya, "w", **profil) as dst:
            dst.write(veri, 1)
        toplam += (hedef / dosya).stat().st_size
        print(f"{dosya:22s} {(hedef / dosya).stat().st_size / 1e6:6.1f} MB")

    # Sorgu modülü ilçe adı için sadece 'ilceler' katmanını kullanıyor
    ilceler = gpd.read_file(kaynak / "vektor.gpkg", layer="ilceler")
    ilceler["geometry"] = ilceler.simplify(20)
    gpkg = hedef / "vektor.gpkg"
    gpkg.unlink(missing_ok=True)
    ilceler.to_file(gpkg, layer="ilceler", driver="GPKG")
    toplam += gpkg.stat().st_size
    print(f"{'vektor.gpkg':22s} {gpkg.stat().st_size / 1e6:6.1f} MB\n{'TOPLAM':22s} {toplam / 1e6:6.1f} MB")


def harita_katmanlari(il: str):
    """Uygunluk puanlarını web paketinden (harita ve sorgu aynı veriden gelsin) hesaplayıp
    EPSG:3857'de renkli, saydam PNG olarak kaydet."""
    paket, hedef = web_dizini(il) / "veri", web_dizini(il) / "katmanlar"
    hedef.mkdir(parents=True, exist_ok=True)
    L = {ad: oku(paket / dosya)[0] for ad, dosya in katmanlar(il).items()}
    _, profil = oku(paket / katmanlar(il)["egim"])
    L_web = {ad: webe_tasi(dizi, profil) for ad, dizi in L.items()}
    bilgi = {}
    for ad, senaryo in senaryolar(il).items():
        puan = webe_tasi(uygunluk(senaryo, L), profil)
        dosya = hedef / f"uygunluk_{ad}.png"
        dosya.write_bytes(png_bayt(puan, optimize=True))
        print(f"{dosya.name:22s} {puan.shape[1]}×{puan.shape[0]}  {dosya.stat().st_size / 1e6:.1f} MB")

        # Kararlılık (Monte Carlo) web ızgarasında hesaplanır: 30 m'de 200 deneme gereksiz yavaş,
        # ve nearest örnekleme sayesinde web ızgarasındaki her piksel 30 m'lik bir pikselin aynısı
        oran = kararlilik_haritasi(senaryo, L_web)
        k_dosya = hedef / f"kararlilik_{ad}.png"
        k_dosya.write_bytes(png_bayt(oran, optimize=True, kararlilik=True))
        serbest = oran[oran >= 0]
        print(f"{k_dosya.name:22s} kararlı (≥%90) %{np.mean(serbest >= 0.9) * 100:.0f}, "
              f"kararsız (<%60) %{np.mean(serbest < 0.6) * 100:.0f}  {k_dosya.stat().st_size / 1e6:.1f} MB")
        bilgi[ad] = {"baslik": senaryo.baslik, "dosya": dosya.name, "kararlilik_dosya": k_dosya.name,
                     "sinirlar": enlem_boylam_sinirlari(profil)}
    (hedef / "katmanlar.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")


def main(il: str):
    veri_paketi(il)
    harita_katmanlari(il)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("il", help="il kodu (src/arazi/iller.toml)")
    main(ap.parse_args().il)
