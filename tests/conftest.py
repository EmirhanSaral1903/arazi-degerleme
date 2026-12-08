"""Testler repodaki küçültülmüş web veri paketini (web/iller/<il>/veri) kullanır.

Böylece notebook çalıştırmadan, GitHub Actions'ta da çalışırlar.
Ortam değişkeni arazi modülleri import edilmeden ÖNCE ayarlanmalı, conftest bunu garanti eder.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["ARAZI_KAYNAK"] = "web"
os.environ["ARAZI_IL"] = "kocaeli"   # il verilmeyen testler Kocaeli üzerinde
