"""Bir ili tek komutla hazırlar: ham veriyi indirir, model katmanlarını ve web paketini üretir.

    uv run python scripts/il_hazirla.py sakarya                 # bütün adımlar (yapılmış olanlar atlanır)
    uv run python scripts/il_hazirla.py sakarya --yeniden risk   # bir adımı (ve sonrakileri) yeniden yap
    uv run python scripts/il_hazirla.py sakarya --dogrulama      # sonunda doğrulama + veriden ağırlık öğrenme

İl önce src/arazi/iller.toml'a eklenmiş olmalı. Adımlar ve çıktıları: src/arazi/hazirlik.py.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

from arazi import hazirlik
from arazi.config import ham_dizini, islenmis_dizini
from arazi.iller import il_bilgisi

BETIKLER = Path(__file__).resolve().parent

# Adım tamamlanmış sayılır: son çıktısı var
CIKTI = {
    "sinir": lambda il: ham_dizini(il) / "sinir.gpkg",
    "vektor": lambda il: islenmis_dizini(il) / "vektor.gpkg",
    "dem": lambda il: islenmis_dizini(il) / "baki.tif",
    "mesafe": lambda il: islenmis_dizini(il) / "sure_hastane.tif",
    "risk": lambda il: islenmis_dizini(il) / "mesafe_kiyi.tif",
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("il", help="il kodu (src/arazi/iller.toml)")
    ap.add_argument("--yeniden", choices=hazirlik.ADIMLAR, help="bu adımdan itibaren her şeyi yeniden üret")
    ap.add_argument("--web-yok", action="store_true", help="web paketini üretme")
    ap.add_argument("--dogrulama", action="store_true", help="GHSL ile doğrulama ve ağırlık öğrenme (scripts/dogrulama.py)")
    a = ap.parse_args()
    bilgi = il_bilgisi(a.il)
    print(f"== {bilgi.ad} ({bilgi.bolge}, {bilgi.crs}) ==")

    yeniden = False
    for adim in hazirlik.ADIMLAR:
        yeniden |= adim == a.yeniden
        if CIKTI[adim](a.il).exists() and not yeniden:
            print(f"[{adim}] var, atlandı")
            continue
        print(f"[{adim}] ...")
        t = time.time()
        getattr(hazirlik, adim)(a.il)
        print(f"[{adim}] bitti ({time.time() - t:.0f} sn)")
        yeniden = True   # bir adım yeniden yapıldıysa sonrakiler de eski veriye dayanıyor olabilir

    komutlar = []
    if not a.web_yok:
        komutlar.append([BETIKLER / "web_veri.py", a.il])
    if a.dogrulama:
        komutlar.append([BETIKLER / "dogrulama.py", a.il])
    for k in komutlar:
        print(f"[{k[0].stem}] ...")
        subprocess.run([sys.executable, *map(str, k)], check=True)


if __name__ == "__main__":
    main()
