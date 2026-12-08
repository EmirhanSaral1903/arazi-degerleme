"""Projenin her yerinde kullanılan sabitler.

Notebook'larda yolları ve koordinat sistemlerini elle yazmak yerine buradan al:
    from arazi.config import RAW_DIR, CRS_METRIC
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
# Web uygulaması (Aşama 7) küçültülmüş veri paketini kullanır: ARAZI_VERI_DIR=web/veri
PROCESSED_DIR = Path(os.environ.get("ARAZI_VERI_DIR", DATA_DIR / "processed"))
OUTPUT_DIR = ROOT / "outputs"
MAPS_DIR = OUTPUT_DIR / "maps"

# Çalışma alanı (OSM'deki resmi adı)
STUDY_AREA = "Kocaeli, Türkiye"

# Koordinat sistemleri
CRS_GEO = "EPSG:4326"     # WGS84 enlem/boylam -> depolama ve web haritaları için
CRS_METRIC = "EPSG:5254"  # TUREF / TM30: merkez meridyeni 30°D Kocaeli'nin ortasından geçer (bkz. notebooks/00_crs.ipynb)
