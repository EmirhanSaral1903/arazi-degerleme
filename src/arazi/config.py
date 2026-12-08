"""Projenin her yerinde kullanılan sabitler ve klasörler.

Proje birden fazla il için çalışır (iller: src/arazi/iller.toml). Her ilin kendi klasörleri var:

    data/<il>/raw/          ham veri (il sınırı)                      repoya girmez
    data/<il>/processed/    30 m'lik model katmanları (tam çözünürlük)  repoya girmez
    data/ortak/             iller arası paylaşılan ham veri (DEM paftaları, fay veritabanı, GHSL karoları)
    web/iller/<il>/veri/    küçültülmüş katman paketi (web arayüzü ve testler)   repoda
    web/iller/<il>/katmanlar/  harita PNG'leri, doğrulama sonucu               repoda

Model hangi paketi okusun?  ARAZI_KAYNAK=tam (varsayılan, data/<il>/processed) veya web (web/iller/<il>/veri).
Notebook'lar tek il içindir (ARAZI_IL, varsayılan kocaeli):
    from arazi.config import RAW_DIR, PROCESSED_DIR, CRS_METRIC
"""
import os
from pathlib import Path

from arazi.iller import il_bilgisi

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
ORTAK_DIR = DATA_DIR / "ortak"
WEB_DIR = ROOT / "web"
OUTPUT_DIR = ROOT / "outputs"
MAPS_DIR = OUTPUT_DIR / "maps"

IL = os.environ.get("ARAZI_IL", "kocaeli")          # il verilmeyen yerlerde kullanılan il
KAYNAK = os.environ.get("ARAZI_KAYNAK", "tam")      # "tam" veya "web"

CRS_GEO = "EPSG:4326"     # WGS84 enlem/boylam -> depolama ve web haritaları için


def ham_dizini(il: str | None = None) -> Path:
    return DATA_DIR / (il or IL) / "raw"


def islenmis_dizini(il: str | None = None) -> Path:
    return DATA_DIR / (il or IL) / "processed"


def web_dizini(il: str | None = None) -> Path:
    return WEB_DIR / "iller" / (il or IL)


def veri_dizini(il: str | None = None) -> Path:
    """Modelin (mcda, sorgu) katmanları okuduğu klasör."""
    return web_dizini(il) / "veri" if KAYNAK == "web" else islenmis_dizini(il)


def metrik_crs(il: str | None = None) -> str:
    return il_bilgisi(il or IL).crs


# Notebook'lar için (tek il)
RAW_DIR = ham_dizini()
PROCESSED_DIR = veri_dizini()
STUDY_AREA = il_bilgisi(IL).osm
CRS_METRIC = metrik_crs()  # Kocaeli: TUREF / TM30, merkez meridyeni 30°D ilin ortasından geçer (bkz. notebooks/00_crs.ipynb)
