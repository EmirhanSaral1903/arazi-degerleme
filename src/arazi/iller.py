"""Çalışma alanı olarak tanımlı iller (src/arazi/iller.toml).

    from arazi.iller import il_bilgisi
    il_bilgisi("kocaeli").crs   # 'EPSG:5254'
"""
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:   # Python < 3.11 (ör. bulut sunucusunda eski sürüm seçilmişse)
    import tomli as tomllib

ILLER_DOSYASI = Path(__file__).with_name("iller.toml")

# TUREF / TM (3°'lik Gauss-Krüger dilimleri): merkez meridyen → EPSG kodu
TM_DILIMLERI = {27: "EPSG:5253", 30: "EPSG:5254", 33: "EPSG:5255", 36: "EPSG:5256", 39: "EPSG:5257", 42: "EPSG:5258"}


@dataclass(frozen=True)
class Il:
    kod: str      # dosya ve klasör adı (küçük harf, ASCII): "kocaeli"
    ad: str       # "Kocaeli"
    osm: str | tuple[str, ...]   # "Kocaeli, Türkiye". Birden fazlaysa çalışma alanı hepsinin birleşimi
    bolge: str    # "Marmara"
    crs: str      # "EPSG:5254"
    ulke: str = "Türkiye"
    ornek: tuple[float, float] | None = None   # arayüzdeki koordinat formunun ilk değeri (enlem, boylam)
    model: dict = field(default_factory=dict, compare=False)   # ile özgü model ayarları ([<il>.model], bkz. iller.toml)


@cache
def iller() -> dict[str, Il]:
    tablo = tomllib.loads(ILLER_DOSYASI.read_text(encoding="utf-8"))
    def duzenle(alanlar):
        alanlar = dict(alanlar)
        for anahtar in ("ornek", "osm"):
            if isinstance(alanlar.get(anahtar), list):
                alanlar[anahtar] = tuple(alanlar[anahtar])
        return alanlar
    return {kod: Il(kod=kod, **duzenle(alanlar)) for kod, alanlar in tablo.items()}


def il_bilgisi(kod: str) -> Il:
    try:
        return iller()[kod]
    except KeyError:
        raise KeyError(f"'{kod}' iller.toml'da tanımlı değil. Tanımlı iller: {', '.join(iller())}") from None


def utm_dilimi(boylam: float, enlem: float) -> str:
    """WGS84 / UTM dilimi (6°): Türkiye dışındaki çalışma alanları için. Ör. Williamsburg (−76,7°, 37,3°) → 32618."""
    dilim = int((boylam + 180) // 6) + 1
    return f"EPSG:{(32600 if enlem >= 0 else 32700) + dilim}"


def onerilen_crs(boylam: float, enlem: float, ulke: str = "Türkiye") -> str:
    return tm_dilimi(boylam) if ulke == "Türkiye" else utm_dilimi(boylam, enlem)


def tm_dilimi(boylam: float) -> str:
    """Boylama en yakın merkez meridyenli TUREF/TM diliminin EPSG kodu. Ör. Trabzon (39,7°D) → TM39."""
    meridyen = min(TM_DILIMLERI, key=lambda m: abs(m - boylam))
    return TM_DILIMLERI[meridyen]
