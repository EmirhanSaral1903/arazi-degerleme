"""Arazi Uygunluk Analizi – web arayüzü (Aşama 7; birden fazla il: Aşama 10).

Yerelde çalıştırma:
    uv sync --extra web
    uv run --extra web streamlit run web/app.py

Haritaya tıklayınca o noktanın, poligon çizince o parselin uygunluk raporu çıkar.
Arka planda Aşama 5-6'daki modelin aynısı (src/arazi/mcda.py, sorgu.py) çalışır.
Veri: web/iller/<il>/ (küçültülmüş paket, bkz. scripts/web_veri.py). Kenar çubuğundaki il seçimi paketi değiştirir.
"""
import base64
import json
import os
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
os.environ["ARAZI_KAYNAK"] = "web"   # model katmanları web/iller/<il>/veri'den okunur
sys.path.insert(0, str(ROOT / "src"))  # bulutta paket kurulmadan 'arazi' modülünü bulabilmek için

# Streamlit Cloud yeni commit'i çekince sadece app.py'yi yeniden çalıştırır. src/arazi altındaki modüller
# süreçte eski halleriyle kalır (yeni fonksiyonlar "ImportError" verir) ve st.cache_data eski sonuçları/katmanları
# vermeye devam eder. Model veya katman dosyaları değiştiyse modülleri bir kez at ve önbellekleri temizle.
_arazi_surum = max(f.stat().st_mtime for f in [*(ROOT / "src" / "arazi").glob("*.py"), *(ROOT / "src" / "arazi").glob("*.toml"),
                                                *(WEB / "iller").glob("*/katmanlar/*"), *(WEB / "iller").glob("*/*.json")])
_onbellegi_temizle = getattr(sys, "_arazi_surum", None) not in (None, _arazi_surum)
if getattr(sys, "_arazi_surum", None) != _arazi_surum:
    for _ad in [m for m in sys.modules if m == "arazi" or m.startswith("arazi.")]:
        del sys.modules[_ad]
    sys._arazi_surum = _arazi_surum

import folium  # noqa: E402
import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
import streamlit as st  # noqa: E402
from folium.plugins import Draw  # noqa: E402
from shapely import wkt as _wkt  # noqa: E402
from shapely.geometry import mapping, shape  # noqa: E402
from streamlit_folium import st_folium  # noqa: E402

from PIL import Image  # noqa: E402

from arazi.config import web_dizini  # noqa: E402
from arazi.iller import il_bilgisi, iller  # noqa: E402
from arazi.mcda import (VERI_ANAHTARI, esik_farklari, kararlilik_haritasi, katman_yolu, katmanlar,  # noqa: E402
                        onemlerden_agirliklar, senaryolar, uygunluk, veri_agirliklari)
from arazi.pdf_rapor import pdf_rapor  # noqa: E402
from arazi.raster import oku  # noqa: E402
from arazi.sorgu import (KapsamDisi, alan_sorgula, csv_tablosu, kararlilik, kriter_tablosu,  # noqa: E402
                         nokta_sorgula, rapor)
from arazi.webharita import png_bayt, renklendir, web_izgarasi, webe_tasi  # noqa: E402
from arazi.yer_bul import uygun_alanlari_bul  # noqa: E402

GITHUB = "https://github.com/EmirhanSaral1903/arazi-degerleme"
HARF_HTML = ('<div style="background:#7b3294;color:white;font-weight:bold;border-radius:50%;width:24px;height:24px;'
             'line-height:20px;text-align:center;border:2px solid white;box-shadow:0 0 3px #000">{}</div>')
HARFLER = "ABC"
BUL_RENK = "#e66101"
SIRA_HTML = (f'<div style="background:{BUL_RENK};color:white;font-weight:bold;border-radius:4px;width:22px;height:22px;'
             'line-height:18px;text-align:center;border:2px solid white;box-shadow:0 0 3px #000">{}</div>')
SINIF_RENK = {"Çok uygun": "#1a9850", "Uygun": "#91cf60", "Orta": "#fee08b", "Düşük": "#fc8d59",
              "Uygun değil": "#d73027", "Kısıtlı": "#969696"}

st.set_page_config(page_title="Arazi Uygunluk Analizi", page_icon="🗺️", layout="wide")
if _onbellegi_temizle:
    st.cache_data.clear()
    st.cache_resource.clear()


# --------------------------------------------------------------------------------------
# Veri (önbellekli)
# --------------------------------------------------------------------------------------
@st.cache_data
def katman_bilgisi(il: str) -> dict:
    return json.loads((web_dizini(il) / "katmanlar" / "katmanlar.json").read_text(encoding="utf-8"))


@st.cache_data
def png_data_url(il: str, dosya: str) -> str:
    veri = (web_dizini(il) / "katmanlar" / dosya).read_bytes()
    return "data:image/png;base64," + base64.b64encode(veri).decode()


@st.cache_resource
def ilceler_gdf(il: str, crs: str) -> gpd.GeoDataFrame:
    return gpd.read_file(web_dizini(il) / "veri" / "vektor.gpkg", layer="ilceler").to_crs(crs)


@st.cache_data
def ilce_geojson(il: str) -> str:
    return ilceler_gdf(il, "EPSG:4326")[["ilce", "geometry"]].to_json()


@st.cache_resource(show_spinner="Harita katmanları yükleniyor (ilk seferde ~10 sn)...", max_entries=3)
def web_katmanlari(il: str) -> dict:
    """13 katmanın web ızgarasındaki (EPSG:3857, 80 m) hali. Özel ağırlıklı harita bunlardan anlık hesaplanır."""
    return {ad: webe_tasi(*oku(katman_yolu(ad, il))) for ad in katmanlar(il)}


def _agirlik(il: str, senaryo: str, onemler_json: str) -> dict:
    return onemlerden_agirliklar(senaryolar(il)[senaryo], json.loads(onemler_json), il)[0]


@st.cache_data(max_entries=20, show_spinner="Harita yeni ağırlıklarla hesaplanıyor...")
def ozel_png_data_url(il: str, senaryo: str, onemler_json: str) -> str:
    puan = uygunluk(senaryolar(il)[senaryo], web_katmanlari(il), _agirlik(il, senaryo, onemler_json))
    return "data:image/png;base64," + base64.b64encode(png_bayt(puan)).decode()


@st.cache_data(max_entries=20, show_spinner="Kararlılık haritası yeni ağırlıklarla hesaplanıyor (200 deneme)...")
def ozel_kararlilik_data_url(il: str, senaryo: str, onemler_json: str) -> str:
    oran = kararlilik_haritasi(senaryolar(il)[senaryo], web_katmanlari(il), _agirlik(il, senaryo, onemler_json))
    return "data:image/png;base64," + base64.b64encode(png_bayt(oran, kararlilik=True)).decode()


@st.cache_resource
def web_donusumu(il: str):
    """Web ızgarasının (EPSG:3857, 80 m) dönüşümü ve boyutu."""
    with rasterio.open(katman_yolu("egim", il)) as src:
        return web_izgarasi(src.profile)


@st.cache_data(max_entries=10, show_spinner=False)
def harita_rgba(il: str, senaryo: str, onemler_json: str) -> np.ndarray:
    """Uygunluk katmanı RGBA dizisi: varsayılan ağırlıkta hazır PNG, özel ağırlıkta anlık hesap."""
    if not json.loads(onemler_json):
        return np.array(Image.open(web_dizini(il) / "katmanlar" / f"uygunluk_{senaryo}.png"))
    return renklendir(uygunluk(senaryolar(il)[senaryo], web_katmanlari(il), _agirlik(il, senaryo, onemler_json)))


@st.cache_data(max_entries=20, show_spinner="PDF hazırlanıyor...")
def pdf_bayt(il: str, secim: tuple, ozel_json: str) -> bytes:
    sonuc = hesapla(secim, ozel_json, il)
    ozel = json.loads(ozel_json)
    rgba = {ad: harita_rgba(il, ad, json.dumps(ozel.get(ad, {}), sort_keys=True)) for ad in senaryolar(il)}
    tr, _, _ = web_donusumu(il)
    return pdf_rapor(sonuc, secim, rgba, tr, ilceler_gdf(il, "EPSG:3857"), [ozel_etiket(a, ozel) for a in ozel])


@st.cache_resource
def ilce_izgarasi(il: str):
    """Web ızgarasında ilçe kodları (0 = il dışı, i = adlar[i - 1]). Alan bulmada ilçe filtresi ve etiketi için."""
    from rasterio.features import rasterize
    tr, w, h = web_donusumu(il)
    ilceler = ilceler_gdf(il, "EPSG:3857")
    kod = rasterize([(g, i + 1) for i, g in enumerate(ilceler.geometry)], out_shape=(h, w), transform=tr, dtype="uint8")
    return tr, kod, list(ilceler["ilce"])


@st.cache_data(max_entries=6, show_spinner="Puan haritası hesaplanıyor...")
def puan_izgarasi(il: str, senaryo: str, onemler_json: str) -> np.ndarray:
    return uygunluk(senaryolar(il)[senaryo], web_katmanlari(il), _agirlik(il, senaryo, onemler_json))


@st.cache_data(max_entries=30, show_spinner="En uygun alanlar aranıyor...")
def alan_bul(il: str, senaryo: str, onemler_json: str, ilce: str | None, esik: int, min_ha: float, n: int,
             sirala: str) -> list:
    tr, kod, adlar = ilce_izgarasi(il)
    bolge = None if ilce is None else kod == adlar.index(ilce) + 1
    return [dict(sira=a.sira, wkt=a.wkt, alan_ha=a.alan_ha, ort_puan=a.ort_puan, en_az_puan=a.en_az_puan,
                 ilce=a.ilce, enlem=a.enlem, boylam=a.boylam)
            for a in uygun_alanlari_bul(puan_izgarasi(il, senaryo, onemler_json), tr, "EPSG:3857", esik=esik,
                                        min_ha=min_ha, n=n, bolge=bolge, ilce_kodlari=kod, ilce_adlari=adlar,
                                        sirala=sirala)]


@st.cache_data
def dogrulama_bilgisi(il: str) -> dict:
    dosya = web_dizini(il) / "katmanlar" / "dogrulama.json"
    return json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}


def _agirliklar(ozel_json: str, il: str) -> dict:
    """{senaryo: {kriter: önem}} JSON'u → {senaryo: {kriter: ağırlık}}."""
    return {ad: onemlerden_agirliklar(senaryolar(il)[ad], o, il)[0] for ad, o in json.loads(ozel_json).items()}


@st.cache_data(show_spinner=False)
def nokta(il: str, enlem: float, boylam: float, ozel_json: str = "{}"):
    return nokta_sorgula(enlem, boylam, _agirliklar(ozel_json, il), il=il)


@st.cache_data(show_spinner=False)
def alan(il: str, wkt: str, ozel_json: str = "{}"):
    return alan_sorgula(wkt, agirliklar=_agirliklar(ozel_json, il), il=il)


def hesapla(secim: tuple, ozel_json: str, il: str | None = None):
    il = il or IL
    return nokta(il, *secim[1], ozel_json) if secim[0] == "nokta" else alan(il, secim[1], ozel_json)


def secim_adi(secim: tuple, sonuc) -> str:
    if secim[0] == "nokta":
        return f"📍 {sonuc.ilce or '—'} ({secim[1][0]:.4f}, {secim[1][1]:.4f})"
    return f"⬟ {sonuc.ilce or '—'} parseli ({sonuc.alan_m2 / 1e4:,.1f} ha)"


def _merkez(bilgi: dict) -> tuple[float, float]:
    (s, w), (n, e) = next(iter(bilgi.values()))["sinirlar"]
    return (s + n) / 2, (w + e) / 2


def mevcut_iller() -> list[str]:
    """Web paketi hazır olan iller (iller.toml sırasıyla)."""
    return [kod for kod in iller() if (web_dizini(kod) / "katmanlar" / "katmanlar.json").exists()]


def il_degisti():
    """Seçimler, karşılaştırma, bulunan alanlar ve ağırlıklar ile özgü: il değişince sıfırla."""
    for anahtar in ("secili", "bulunan", "son_tik", "son_cizim", "pdf_icin"):
        st.session_state.pop(anahtar, None)
    st.session_state["karsilastirma"] = []
    st.session_state["onemler"] = {}
    for anahtar in [a for a in st.session_state if a.startswith(("kaynak_", "onem_"))]:
        del st.session_state[anahtar]


UZMAN, VERI = "Uzman (AHP)", "Veriden öğrenilen"


def ozel_etiket(senaryo: str, onemler: dict) -> str:
    return senaryolar(st.session_state.get("il"))[senaryo].baslik + (" (veriden öğrenilen)" if onemler[senaryo].get(VERI_ANAHTARI) else "")


def varsayilana_don(senaryo: str):
    st.session_state["onemler"].pop(senaryo, None)
    for k in senaryolar(st.session_state.get("il"))[senaryo].kriterler:   # silmek yetmiyor, form içindeki kaydırıcı eski değerini gösteriyor
        st.session_state[f"onem_{senaryo}_{k.ad}"] = k.onem
    st.session_state[f"kaynak_{senaryo}"] = UZMAN


def kaynak_degisti(senaryo: str):
    if st.session_state[f"kaynak_{senaryo}"] == VERI:
        st.session_state["onemler"][senaryo] = {VERI_ANAHTARI: 1}
    else:
        varsayilana_don(senaryo)


def veri_agirligini_kullan(senaryo: str):
    st.session_state["onemler"][senaryo] = {VERI_ANAHTARI: 1}
    st.session_state[f"kaynak_{senaryo}"] = VERI


# --------------------------------------------------------------------------------------
# Kenar çubuğu
# --------------------------------------------------------------------------------------
st.sidebar.title("🗺️ Arazi Uygunluk")
_iller = mevcut_iller()
IL = st.sidebar.selectbox("İl", _iller, key="il", on_change=il_degisti,
                          format_func=lambda k: f"{il_bilgisi(k).ad} ({il_bilgisi(k).bolge}"
                                                f"{'' if il_bilgisi(k).ulke == 'Türkiye' else ', ' + il_bilgisi(k).ulke})",
                          help="Model her ilde aynı kriterler ve uzman ağırlıklarıyla başlar. Bazı illerde coğrafyaya "
                               "göre ayarlar var (ör. Karadeniz'de eğim eşikleri, fındık bahçeleri, heyelan).")
IL_BILGI = il_bilgisi(IL)
st.sidebar.caption(f"{len(_iller)} il · açık veri · CBS öğrenme projesi")
_ayarlar = []
_ESIK_ADLARI = {"konut.egim": "Konutta eğim", "tarim.egim": "Tarımda eğim", "ges.egim": "GES'te eğim"}
for _k, (_eski, _yeni) in esik_farklari(IL).items():
    _birim = "%" if _k.endswith("egim") else ""
    _ayarlar.append(f"{_ESIK_ADLARI.get(_k, _k)}: {_birim}{_yeni[0]} ve altı tam puan, {_birim}{_yeni[1]} ve üstü sıfır "
                    f"(varsayılan {_birim}{_eski[0]} / {_birim}{_eski[1]})")
if IL_BILGI.model.get("agac_tarimi_en_yuksek"):
    _ayarlar.append(f"{IL_BILGI.model['agac_tarimi_en_yuksek']} m altındaki ağaç örtüsü orman değil, ağaç tarımı "
                    "(fındık, çay) sayılır")
for _s, _t in IL_BILGI.model.get("egim_siniri", {}).items():
    _ayarlar.append(f"{senaryolar(IL)[_s].baslik}: eğimi %{_t} üstündeki yer kısıtlı")
if IL_BILGI.model.get("orman_kisiti") is False:
    _ayarlar.append("Ağaç örtüsü kısıt değil: orman özel mülk, banliyöler ağaç altında (Türkiye'de Orman Kanunu)")
if IL_BILGI.model.get("taskin") == "fema":
    _ayarlar.append("Taşkın güvenliği FEMA taşkın haritasından (100 ve 500 yıllık bölgeler)")
if IL_BILGI.model.get("fay") is False:
    _ayarlar.append("Faya uzaklık kriteri yok: çevrede diri fay yok")
if IL_BILGI.model.get("kiyi_kurali"):
    _ayarlar.append(f"Kıyı kısıtı: {IL_BILGI.model['kiyi_kurali']}")
if IL_BILGI.model.get("tarihi_alanlar"):
    _ayarlar.append("Tarihi koruma bölgesi kısıtlı (OSM'de korunan alan olarak etiketli değil, elle eklendi)")
if IL_BILGI.model.get("sera"):
    _ayarlar.append("Seralar (OSM) yapı değil, örtü altı tarım sayılır. Uydu verisi onları yapılaşmış alan sanıyor")
if IL_BILGI.model.get("heyelan"):
    _ayarlar.append("Konutta heyelan duyarlılığı kriteri var (NASA, 1 km)")
if _ayarlar:
    with st.sidebar.expander(f"🏔️ {IL_BILGI.ad} için model ayarları"):
        st.markdown("\n".join(f"- {a}" for a in _ayarlar))

bilgi = katman_bilgisi(IL)
senaryo = st.sidebar.radio("Haritada gösterilen senaryo", list(bilgi), format_func=lambda k: bilgi[k]["baslik"])
mod = st.sidebar.radio("Seçim modu", ["Nokta", "Parsel"], horizontal=True,
                       help="Nokta: haritaya tıkla. Parsel: sol üstteki ⬟ / ▭ araçlarıyla alan çiz.")
harita_turu = st.sidebar.radio(
    "Harita katmanı", ["Uygunluk puanı", "Kararlılık"], horizontal=True,
    help="Kararlılık: Ağırlıklar ±%10–20 rastgele değiştirildiğinde (200 deneme) pikselin sınıfının "
         "aynı kalma oranı. Koyu mor alanlarda sonuç ağırlık seçimine duyarlı.")
saydamlik = st.sidebar.slider("Katman saydamlığı", 0.0, 1.0, 0.75, 0.05)

# --- Ağırlıklar: "Faya daha az önem versem ne olurdu?" ---
ONEMLER = st.session_state.setdefault("onemler", {})   # {senaryo: {kriter: önem 1–9}}, sadece değiştirilenler
sen = senaryolar(IL)[senaryo]
varsayilan = {k.ad: k.onem for k in sen.kriterler}
veri_secili = bool(ONEMLER.get(senaryo, {}).get(VERI_ANAHTARI))
with st.sidebar.expander(f"⚖️ Ağırlıkları değiştir ({sen.baslik})", expanded=senaryo in ONEMLER):
    if senaryo in veri_agirliklari(IL):
        # Durumun asıl kaynağı ONEMLER. Senaryo değişince Streamlit görünmeyen radyonun durumunu siler, geri yükle
        st.session_state.setdefault(f"kaynak_{senaryo}", VERI if veri_secili else UZMAN)
        st.radio("Ağırlık kaynağı", [UZMAN, VERI], key=f"kaynak_{senaryo}", on_change=kaynak_degisti,
                 args=(senaryo,), horizontal=True,
                 help="Uzman: önem puanlarından AHP ile. Veriden öğrenilen: 2000–2020'de gerçekte nerenin "
                      "yapılaştığından (tarımda bugün nerede tarım yapıldığından) lojistik regresyonla. "
                      "Ayrıntı: ✅ Doğrulama sekmesi.")
    else:
        st.caption("Bu senaryo ve il için veriden öğrenilmiş ağırlık yok (doğrulama yapılmadı ya da örnek çok küçük).")
    if veri_secili:
        st.caption("Ağırlıklar veriden öğrenildi: Model gerçekte *olanı* tarif ediyor. Kaydırıcılar bu modda "
                   "kapalı. Kendi önem puanlarını vermek için *Uzman (AHP)*'ye dön.")
    else:
        with st.form(f"agirlik_{senaryo}", border=False):
            st.caption("Her kriterin önemini 1–9 arası ayarla. Ağırlıklar AHP ile yeniden hesaplanır, "
                       "harita ve rapor güncellenir.")
            for k in sen.kriterler:   # senaryo değişince Streamlit görünmeyen kaydırıcıların durumunu siler, geri yükle
                st.session_state.setdefault(f"onem_{senaryo}_{k.ad}", ONEMLER.get(senaryo, {}).get(k.ad, k.onem))
            secim = {k.ad: st.slider(k.etiket, 1, 9, key=f"onem_{senaryo}_{k.ad}") for k in sen.kriterler}
            if st.form_submit_button("Uygula", type="primary", use_container_width=True):
                if secim == varsayilan:
                    ONEMLER.pop(senaryo, None)
                else:
                    ONEMLER[senaryo] = secim
        st.button("Varsayılana dön", on_click=varsayilana_don, args=(senaryo,),
                  disabled=senaryo not in ONEMLER, use_container_width=True)
    aktif_w, aktif_cr = onemlerden_agirliklar(sen, ONEMLER.get(senaryo, {}), IL)
    st.dataframe(pd.DataFrame({
        "Kriter": [k.etiket for k in sen.kriterler],
        "Ağırlık %": [round(aktif_w[k.ad] * 100, 1) for k in sen.kriterler],
        "Uzman (AHP) %": [round(sen.agirliklar[k.ad] * 100, 1) for k in sen.kriterler],
    }), hide_index=True, use_container_width=True)
    if aktif_cr is None:
        st.caption("Veriden öğrenilen ağırlıklarda AHP kullanılmadığı için tutarlılık oranı (CR) yok.")
    elif aktif_cr < 0.1:
        st.caption(f"Tutarlılık oranı CR = {aktif_cr:.3f} (< 0,10, kabul edilebilir)")
    else:
        st.warning(f"CR = {aktif_cr:.3f} ≥ 0,10: Önem puanları arasındaki farklar çok büyük, "
                   "karşılaştırmalar tutarsızlaşıyor.")
OZEL_JSON = json.dumps(ONEMLER, sort_keys=True)

st.sidebar.markdown("**Renkler**")
if harita_turu == "Uygunluk puanı":
    st.sidebar.markdown(
        "".join(f'<span style="background:{renk};padding:2px 8px;margin:2px;border-radius:3px;'
                f'display:inline-block;font-size:0.8em;color:#222">{ad}</span>'
                for ad, renk in SINIF_RENK.items() if ad != "Uygun değil"),
        unsafe_allow_html=True,
    )
else:
    st.sidebar.markdown(
        '<div style="height:12px;border-radius:3px;background:linear-gradient(to right,'
        '#440154,#3b528b,#21918c,#5ec962,#fde725)"></div>'
        '<div style="display:flex;justify-content:space-between;font-size:0.75em">'
        '<span>≤ %30 kararsız</span><span>%65</span><span>%100 kararlı</span></div>'
        '<span style="background:#969696;padding:1px 8px;border-radius:3px;font-size:0.75em;color:#222">'
        'Kısıtlı</span>', unsafe_allow_html=True)
    st.sidebar.caption("Sarı: Ağırlıklar biraz değişse de sınıf aynı kalıyor. Koyu mor: sınıf sınırında, "
                       "sonuç ağırlık seçimine bağlı.")

st.sidebar.divider()
st.sidebar.markdown("**Koordinatla sorgula**")
with st.sidebar.form("koordinat"):
    c1, c2 = st.columns(2)
    _ornek = IL_BILGI.ornek or _merkez(bilgi)
    enlem_in = c1.number_input("Enlem", value=_ornek[0], format="%.4f", step=0.001, key=f"enlem_{IL}")
    boylam_in = c2.number_input("Boylam", value=_ornek[1], format="%.4f", step=0.001, key=f"boylam_{IL}")
    koordinat_gonder = st.form_submit_button("Sorgula", use_container_width=True)

st.sidebar.divider()
st.sidebar.markdown(
    f"""
**Nasıl kullanılır?**
- **Nokta** modunda haritaya **tıkla** → nokta raporu
- **Parsel** modunda sol üstteki ⬟ / ▭ araçlarıyla **alan çiz** → parsel raporu

**Model:** eğim, faya uzaklık, taşkın, yol, hastane (yol ağı), okul/market, merkez, arazi örtüsü.
Ağırlıklar AHP ile belirlendi.

⚠️ Bu bir **uygunluk modelidir, piyasa değeri değildir.** İmar durumu ve zemin etüdü yerine geçmez.

[Kaynak kod ve yöntem (GitHub)]({GITHUB})
"""
)

# --------------------------------------------------------------------------------------
# Harita
# --------------------------------------------------------------------------------------
st.title(f"{IL_BILGI.ad} Arazi Uygunluk Analizi")
st.caption("Haritaya tıkla veya bir parsel çiz. Konut, tarım ve güneş enerjisi için uygunluk puanı ve nedenleri.")

sol, sag = st.columns([3, 2], gap="medium")

with sol:
    m = folium.Map(location=_merkez(bilgi), zoom_start=10, tiles=None, control_scale=True)
    m.fit_bounds(bilgi[senaryo]["sinirlar"])
    # Altlıklar: ilki varsayılan. Diğerleri show=False ile katman menüsünden seçilebilir
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        attr="Esri, HERE, Garmin, © OpenStreetMap contributors", name="Sade gri harita", show=False,
    ).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery", name="Uydu görüntüsü", show=False,
    ).add_to(m)
    folium.GeoJson(
        ilce_geojson(IL), name="İlçe sınırları",
        style_function=lambda _: {"color": "#333", "weight": 1, "fillOpacity": 0},
        tooltip=folium.GeoJsonTooltip(fields=["ilce"], labels=False),
    ).add_to(m)
    if mod == "Parsel":
        Draw(draw_options={"polyline": False, "circle": False, "circlemarker": False, "marker": False,
                           "polygon": True, "rectangle": True},
             edit_options={"edit": False}).add_to(m)

    # Değişen katmanlar (uygunluk katmanı, seçili nokta/parsel) ana haritaya değil, "dinamik" gruplara eklenir.
    # Ana haritanın HTML'i değişirse st_folium haritayı sıfırdan çizer ve kullanıcının yakınlaştırdığı görünüm kaybolur.
    ozel = json.dumps(ONEMLER.get(senaryo, {}), sort_keys=True)
    if harita_turu == "Kararlılık":
        katman = (ozel_kararlilik_data_url(IL, senaryo, ozel) if senaryo in ONEMLER
                  else png_data_url(IL, bilgi[senaryo]["kararlilik_dosya"]))
    else:   # varsayılan ağırlıklarda hazır PNG, özel ağırlıkta anlık hesap
        katman = (ozel_png_data_url(IL, senaryo, ozel) if senaryo in ONEMLER
                  else png_data_url(IL, bilgi[senaryo]["dosya"]))
    uygunluk_grubu = folium.FeatureGroup(name=f"{harita_turu}: {bilgi[senaryo]['baslik']}")
    folium.raster_layers.ImageOverlay(image=katman, bounds=bilgi[senaryo]["sinirlar"],
                                      opacity=saydamlik).add_to(uygunluk_grubu)
    secim_grubu = folium.FeatureGroup(name="Seçim")
    secili = st.session_state.get("secili")
    if secili and secili[0] == "alan":
        folium.GeoJson(mapping(_wkt.loads(secili[1])),
                       style_function=lambda _: {"color": "#2166ac", "weight": 3, "fillOpacity": 0.1}).add_to(secim_grubu)
    elif secili and secili[0] == "nokta":
        folium.Marker(secili[1], icon=folium.Icon(color="blue", icon="info-sign")).add_to(secim_grubu)
    for oge in st.session_state.get("karsilastirma", []):   # karşılaştırmadaki yerler harf etiketiyle
        harf = folium.DivIcon(html=HARF_HTML.format(oge["etiket"]), icon_size=(24, 24), icon_anchor=(12, 12))
        if oge["secim"][0] == "nokta":
            konum = oge["secim"][1]
        else:
            g = _wkt.loads(oge["secim"][1])
            folium.GeoJson(mapping(g), style_function=lambda _: {"color": "#7b3294", "weight": 2, "dashArray": "5 5",
                                                                  "fillOpacity": 0}).add_to(secim_grubu)
            konum = (g.centroid.y, g.centroid.x)
        folium.Marker(konum, icon=harf, tooltip=f"Karşılaştırma {oge['etiket']}").add_to(secim_grubu)
    bulunan = st.session_state.get("bulunan")
    if bulunan:   # "Alan bul" sonuçları turuncu, sıra numarasıyla
        for a in bulunan["alanlar"]:
            folium.GeoJson(mapping(_wkt.loads(a["wkt"])),
                           style_function=lambda _: {"color": BUL_RENK, "weight": 2.5, "fillColor": BUL_RENK,
                                                     "fillOpacity": 0.15}).add_to(secim_grubu)
            folium.Marker((a["enlem"], a["boylam"]), tooltip=f"{a['sira']}. {a['ilce']} · {a['alan_ha']:.0f} ha · "
                          f"ort. {a['ort_puan']:.0f} puan",
                          icon=folium.DivIcon(html=SIRA_HTML.format(a["sira"]), icon_size=(22, 22),
                                              icon_anchor=(11, 11))).add_to(secim_grubu)

    # Her mod yalnızca kendi olayını dinler. Yoksa çizim sırasındaki her köşe tıklaması
    # "nokta tıklaması" olarak sunucuya gidip sayfayı yeniden çalıştırıyor ve yarım çizim kayboluyordu.
    cikti = st_folium(m, key=f"harita_{IL}_{mod}", height=620, use_container_width=True,
                      feature_group_to_add=[uygunluk_grubu, secim_grubu],
                      layer_control=folium.LayerControl(collapsed=True), pixelated=True,  # raster pikselleri bulanıklaşmasın
                      returned_objects=["last_active_drawing"] if mod == "Parsel" else ["last_clicked"])

# --------------------------------------------------------------------------------------
# Seçimi belirle: koordinat formu > yeni çizim (Parsel modu) > yeni tıklama (Nokta modu)
# --------------------------------------------------------------------------------------
if koordinat_gonder:
    st.session_state["secili"] = ("nokta", (enlem_in, boylam_in))
elif cikti:
    cizim = cikti.get("last_active_drawing")
    tik = cikti.get("last_clicked")
    if cizim and cizim.get("geometry", {}).get("type") == "Polygon":
        wkt = shape(cizim["geometry"]).wkt
        if st.session_state.get("son_cizim") != wkt:
            st.session_state["son_cizim"] = wkt
            st.session_state["secili"] = ("alan", wkt)
            st.rerun()
    elif tik:
        konum = (round(tik["lat"], 5), round(tik["lng"], 5))
        if st.session_state.get("son_tik") != konum:
            st.session_state["son_tik"] = konum
            st.session_state["secili"] = ("nokta", konum)
            st.rerun()

# --------------------------------------------------------------------------------------
# Sağ sütun: Rapor ve Karşılaştırma sekmeleri
# --------------------------------------------------------------------------------------
KARSILASTIRMA = st.session_state.setdefault("karsilastirma", [])   # [{"etiket": "A", "secim": (...)}]
_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ ", "cgiosuCGIOSU_")


def karsilastirmaya_ekle(secim: tuple):
    if any(o["secim"] == secim for o in KARSILASTIRMA):
        return
    if len(KARSILASTIRMA) >= len(HARFLER):
        KARSILASTIRMA.pop(0)   # en eskisini çıkar
    kullanilan = {o["etiket"] for o in KARSILASTIRMA}
    KARSILASTIRMA.append({"etiket": next(h for h in HARFLER if h not in kullanilan), "secim": secim})


def karsilastirmadan_cikar(etiket: str):
    KARSILASTIRMA[:] = [o for o in KARSILASTIRMA if o["etiket"] != etiket]


def sinif_etiketi(sinif: str) -> str:
    return (f'<span style="background:{SINIF_RENK.get(sinif, "#ccc")};padding:1px 8px;'
            f'border-radius:3px;font-size:0.85em;color:#222">{sinif}</span>')


def rapor_sekmesi(secili):
    if not secili:
        st.info("👈 Başlamak için haritada bir noktaya tıkla ya da bir parsel çiz.")
        return
    try:
        with st.spinner("Hesaplanıyor..."):
            sonuc = hesapla(secili, OZEL_JSON)
    except KapsamDisi as e:
        st.warning(f"{e} Lütfen il sınırları içinde, karada bir yer seç.")
        return

    if sonuc.tur == "nokta":
        st.subheader(f"📍 {sonuc.ilce or '—'}")
        st.caption(f"{secili[1][0]:.5f}, {secili[1][1]:.5f}")
    else:
        st.subheader(f"⬟ Parsel · {sonuc.ilce or '—'}")
        st.caption(f"Alan: {sonuc.alan_m2 / 1e4:,.1f} ha")
    if ONEMLER:
        st.info("⚖️ Özel ağırlıklar kullanılıyor: " + ", ".join(ozel_etiket(a, ONEMLER) for a in ONEMLER))

    kararliliklar = {ad: kararlilik(s) for ad, s in sonuc.senaryolar.items()}
    for kol, (ad, s) in zip(st.columns(3), sonuc.senaryolar.items()):
        kol.metric(s.baslik, f"{s.puan:.0f}")
        k = kararliliklar[ad]
        kol.markdown(sinif_etiketi(s.sinif) + ("" if k is None else
                     f'<br><span style="font-size:0.8em" title="Ağırlıklar ±%10–20 değiştiğinde sınıfın aynı kalma oranı">'
                     f'🎯 %{k.oran * 100:.0f} {k.yorum}</span>'), unsafe_allow_html=True)

    adaylar = [s for s in sonuc.senaryolar.values() if s.sinif != "Kısıtlı"]
    if adaylar:
        en_iyi = max(adaylar, key=lambda s: s.puan)
        st.success(f"**Öneri:** Bu arazi en çok **{en_iyi.baslik.lower()}** kullanımına uygun "
                   f"({en_iyi.puan:.0f} puan, {en_iyi.sinif.lower()}).")
    else:
        st.error("Bu arazi üç senaryo için de kısıtlı.")

    zaten = any(o["secim"] == secili for o in KARSILASTIRMA)
    st.button("✔ Karşılaştırmada" if zaten else "📌 Karşılaştırmaya ekle", on_click=karsilastirmaya_ekle,
              args=(secili,), disabled=zaten, use_container_width=True,
              help="En fazla üç yeri (nokta veya parsel) 'Karşılaştırma' sekmesinde yan yana gör.")

    for ad, s in sonuc.senaryolar.items():
        with st.expander(f"{s.baslik}: {s.puan:.0f} puan", expanded=(ad == senaryo)):
            if s.kisit_nedeni:
                st.warning(f"Kısıt: {s.kisit_nedeni}")
            guclu = sorted([k for k in s.kriterler if k.puan >= 0.7], key=lambda k: -k.katki)[:3]
            zayif = sorted([k for k in s.kriterler if k.puan <= 0.5], key=lambda k: -k.kayip)[:3]
            for k in guclu:
                st.markdown(f"✅ **{k.etiket}:** {k.ham}")
            for k in zayif:
                st.markdown(f"⚠️ **{k.etiket}:** {k.ham} *(−{k.kayip:.0f} puan)*")
            k = kararliliklar[ad]
            if k:
                dagilim = ", ".join(f"%{v:.0f}'inde {a.lower()}" for a, v in
                                    sorted(k.dagilim.items(), key=lambda x: -x[1]) if v >= 1)
                st.markdown(f"🎯 **Kararlılık: %{k.oran * 100:.0f} ({k.yorum}).** Ağırlıklar ±%10–20 rastgele "
                            f"değiştirildiğinde (500 deneme) puan **{k.p05:.0f}–{k.p95:.0f}** aralığında kalıyor, "
                            f"denemelerin {dagilim} çıkıyor.")
            tablo = kriter_tablosu(sonuc, ad)
            st.bar_chart(tablo[["katkı", "kayıp"]], horizontal=True, color=["#31a354", "#fdd0a2"], height=260)
            st.dataframe(tablo, use_container_width=True)
            if s.sinif_dagilimi:
                st.caption("Alan dağılımı: " + ", ".join(f"{k} %{v:.0f}" for k, v in s.sinif_dagilimi.items() if v >= 1))

    with st.expander("Düz metin rapor"):
        metin = rapor(sonuc)
        st.code(metin, language=None)

    # --- İndir ---
    st.markdown("**📥 Raporu indir**")
    ad_kok = "arazi_raporu_" + (sonuc.ilce or IL).translate(_ASCII).lower()
    k1, k2, k3 = st.columns(3)
    anahtar = (secili, OZEL_JSON)
    if st.session_state.get("pdf_icin") == anahtar:
        k1.download_button("⬇️ PDF", pdf_bayt(IL, secili, OZEL_JSON), f"{ad_kok}.pdf", "application/pdf",
                           use_container_width=True, type="primary")
    elif k1.button("📄 PDF hazırla", use_container_width=True,
                   help="İki sayfalık rapor: puanlar, kararlılık, küçük haritalar ve kriter dökümü."):
        st.session_state["pdf_icin"] = anahtar
        st.rerun()
    k2.download_button("⬇️ CSV", csv_tablosu(sonuc).to_csv(sep=";", decimal=",", index=False).encode("utf-8-sig"),
                       f"{ad_kok}.csv", "text/csv", use_container_width=True,
                       help="Üç senaryonun bütün kriterleri. Excel'de doğrudan açılır (; ayraçlı).")
    k3.download_button("⬇️ Metin", metin.encode("utf-8"), f"{ad_kok}.txt", "text/plain", use_container_width=True)


def karsilastirma_sekmesi():
    if not KARSILASTIRMA:
        st.info("Rapor sekmesindeki **📌 Karşılaştırmaya ekle** düğmesiyle en fazla üç yer (nokta veya parsel) ekle. "
                "Haritada mor harflerle (A, B, C) görünürler.")
        return
    sonuclar = {}
    for o in KARSILASTIRMA:
        sonuc = hesapla(o["secim"], OZEL_JSON)
        sonuclar[o["etiket"]] = sonuc
        c1, c2 = st.columns([6, 1])
        c1.markdown(f"**{o['etiket']}** · {secim_adi(o['secim'], sonuc)}")
        c2.button("✕", key=f"cikar_{o['etiket']}", on_click=karsilastirmadan_cikar, args=(o["etiket"],),
                  help="Karşılaştırmadan çıkar")
    if len(sonuclar) < 2:
        st.info("Karşılaştırma için en az bir yer daha ekle.")
        return
    if ONEMLER:
        st.caption("⚖️ Özel ağırlıklar kullanılıyor: " + ", ".join(ozel_etiket(a, ONEMLER) for a in ONEMLER))

    # Puan özeti: satır senaryo, sütun yer
    st.markdown("##### Puanlar")
    hucre, renk = {}, {}
    for et, sonuc in sonuclar.items():
        for s in sonuc.senaryolar.values():
            k = kararlilik(s)
            hucre.setdefault(et, {})[s.baslik] = f"{s.puan:.0f} · {s.sinif}" + ("" if k is None else f" (🎯%{k.oran * 100:.0f})")
            renk.setdefault(et, {})[s.baslik] = f"background-color: {SINIF_RENK.get(s.sinif, '#fff')}; color: #222"
    ozet = pd.DataFrame(hucre)
    st.dataframe(ozet.style.apply(lambda sutun: [renk[sutun.name][i] for i in sutun.index]), use_container_width=True)
    for s_ad, s in senaryolar(IL).items():
        puanlar = {et: sonuc.senaryolar[s_ad].puan for et, sonuc in sonuclar.items()
                   if sonuc.senaryolar[s_ad].sinif != "Kısıtlı"}
        if puanlar:
            en_iyi = max(puanlar, key=puanlar.get)
            st.markdown(f"- **{s.baslik}** için en uygun: **{en_iyi}** ({puanlar[en_iyi]:.0f} puan)")
        else:
            st.markdown(f"- **{s.baslik}**: hepsi kısıtlı")

    # Kriter karşılaştırması
    st.markdown("##### Kriterler")
    ad = st.selectbox("Senaryo", list(senaryolar(IL)), index=list(senaryolar(IL)).index(senaryo),
                      format_func=lambda a: senaryolar(IL)[a].baslik, key="kars_senaryo")
    kriter_puan = pd.DataFrame({et: {k.etiket: k.puan for k in sonuc.senaryolar[ad].kriterler}
                                for et, sonuc in sonuclar.items()})
    st.caption("Kriter puanı (0 = en kötü, 1 = ideal)")
    st.bar_chart(kriter_puan, horizontal=True, stack=False, height=60 + 45 * len(kriter_puan))
    st.dataframe(pd.DataFrame({et: {k.etiket: k.ham for k in sonuc.senaryolar[ad].kriterler}
                               for et, sonuc in sonuclar.items()}), use_container_width=True)

    # Puan farkını en çok açıklayan kriterler
    katki = pd.DataFrame({et: {k.etiket: k.katki for k in sonuc.senaryolar[ad].kriterler}
                          for et, sonuc in sonuclar.items()})
    ham = pd.DataFrame({et: {k.etiket: k.ham for k in sonuc.senaryolar[ad].kriterler} for et, sonuc in sonuclar.items()})
    fark = (katki.max(axis=1) - katki.min(axis=1)).sort_values(ascending=False)
    satirlar = []
    for kriter, f in fark.head(3).items():
        if f < 3:   # küçük farklar yuvarlamadan ibaret, listelemeye değmez
            break
        iyi, kotu = katki.loc[kriter].idxmax(), katki.loc[kriter].idxmin()
        satirlar.append(f"- **{kriter}:** {iyi} bu kriterden {katki.loc[kriter, iyi]:.0f}, {kotu} "
                        f"{katki.loc[kriter, kotu]:.0f} puan alıyor → **{f:.0f} puan fark** "
                        f"({iyi}: {ham.loc[kriter, iyi]}; {kotu}: {ham.loc[kriter, kotu]})")
    if satirlar:
        st.markdown("**Farkı en çok yaratan kriterler** (puana katkı farkı):\n" + "\n".join(satirlar))
    for et, sonuc in sonuclar.items():
        s = sonuc.senaryolar[ad]
        if s.kisit_nedeni and s.sinif == "Kısıtlı":
            st.caption(f"{et} bu senaryoda kısıtlı ({s.kisit_nedeni}): Kriterleri ne olursa olsun puanı 0.")

    st.button("Karşılaştırmayı temizle", on_click=KARSILASTIRMA.clear, use_container_width=True)


def alan_sec(wkt: str):
    st.session_state["secili"] = ("alan", wkt)


def bulunanlari_temizle():
    st.session_state.pop("bulunan", None)


def alan_bul_sekmesi():
    st.markdown(f"**{senaryolar(IL)[senaryo].baslik}** için puanı yüksek, yeterince büyük ve toplu alanları bulur. "
                "Senaryoyu kenar çubuğundan değiştir.")
    ilceler = ilce_izgarasi(IL)[2]
    with st.form("alan_bul"):
        c1, c2 = st.columns(2)
        ilce = c1.selectbox("Nerede?", ["Tüm il", *sorted(ilceler, key=lambda a: a.translate(_ASCII))])
        sirala = c2.radio("Sıralama", ["Ortalama puan", "Büyüklük"], horizontal=True,
                          help="Ortalama puan: en iyi alanlar (genelde küçük ve çok yüksek puanlı). "
                               "Büyüklük: eşiği geçen en geniş alanlar.")
        esik = st.slider("En düşük puan", 60, 95, 80, 5,
                         help="Alanın her pikseli bu puanın üstünde olmalı. 80 = 'çok uygun' sınıfı.")
        c1, c2 = st.columns(2)
        min_ha = c1.number_input("En küçük alan (ha)", 1, 500, 10,
                                 help="1 hektar = 10.000 m² (yaklaşık bir buçuk futbol sahası)")
        n = c2.number_input("Kaç alan?", 1, 10, 5)
        if st.form_submit_button("🔎 Bul", type="primary", use_container_width=True):
            ozel = json.dumps(ONEMLER.get(senaryo, {}), sort_keys=True)
            st.session_state["bulunan"] = {
                "senaryo": senaryo, "ilce": ilce, "esik": esik, "min_ha": min_ha,
                "ozel": ("veriden öğrenilen ağırlıklarla" if veri_secili else "özel ağırlıklarla") if senaryo in ONEMLER else "",
                "alanlar": alan_bul(IL, senaryo, ozel, None if ilce == "Tüm il" else ilce, esik, float(min_ha), int(n),
                                    "alan" if sirala == "Büyüklük" else "puan")}
            st.rerun()   # haritadaki turuncu alanlar hemen görünsün

    b = st.session_state.get("bulunan")
    if not b:
        st.caption("Sonuçlar haritada turuncu, sıra numarasıyla çizilir. Bir alanın 📋 düğmesi o alanın parsel "
                   "raporunu açar.")
        return
    baslik = senaryolar(IL)[b["senaryo"]].baslik
    if not b["alanlar"]:
        st.warning(f"{b['ilce']} içinde {baslik} puanı her yerinde ≥ {b['esik']} olan, en az {b['min_ha']} ha'lık toplu "
                   "bir alan yok. Eşiği düşür veya en küçük alanı küçült.")
        return
    st.markdown(f"##### {b['ilce']}: {baslik} için en uygun {len(b['alanlar'])} alan"
                + (f" ({b['ozel']})" if b["ozel"] else ""))
    st.caption(f"Her pikseli ≥ {b['esik']} puan, en az {b['min_ha']} ha. Puanlar ~60 m'lik web ızgarasından; "
               "📋 ile açılan parsel raporu 30 m çözünürlükte hesaplanır, birkaç puan farklı olabilir.")
    for a in b["alanlar"]:
        c1, c2, c3 = st.columns([6, 1, 1])
        c1.markdown(f'<span style="background:{BUL_RENK};color:white;border-radius:3px;padding:0 6px;font-weight:bold">'
                    f'{a["sira"]}</span> **{a["ilce"] or "—"}** · {a["alan_ha"]:,.0f} ha · ortalama '
                    f'**{a["ort_puan"]:.0f}** puan <span style="color:gray;font-size:0.85em">'
                    f'({a["enlem"]:.4f}, {a["boylam"]:.4f})</span>', unsafe_allow_html=True)
        c2.button("📋", key=f"bul_rapor_{a['sira']}", on_click=alan_sec, args=(a["wkt"],),
                  help="Bu alanın parsel raporu (Rapor sekmesinde)")
        secim = ("alan", a["wkt"])
        c3.button("📌", key=f"bul_kars_{a['sira']}", on_click=karsilastirmaya_ekle, args=(secim,),
                  disabled=any(o["secim"] == secim for o in KARSILASTIRMA), help="Karşılaştırmaya ekle")
    st.button("Sonuçları temizle", on_click=bulunanlari_temizle, use_container_width=True)


def _auc_yorum(deger: float) -> str:
    deger = round(deger, 2)
    return ("çok iyi" if deger >= 0.9 else "iyi" if deger >= 0.8 else "kabul edilebilir" if deger >= 0.7
            else "orta" if deger >= 0.6 else "zayıf")


def _yuzde(x: float) -> str:
    return f"%{x * 100:.0f}"


def _virgul(x: float, basamak: int = 2) -> str:
    return f"{x:.{basamak}f}".replace(".", ",")


def _binlik(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


def uzman_mi_veri_mi(ad: str, r: dict):
    """Doğrulama sekmesi: veriden öğrenilen ağırlıklar uzman (AHP) ağırlıklarıyla karşılaştırılıyor."""
    import altair as alt
    o = r["ogrenme"]
    etiket = {k.ad: k.etiket for k in senaryolar(IL)[ad].kriterler}
    st.divider()
    st.markdown("#### 🧠 Uzman mı, veri mi?")
    st.markdown(f"Ağırlıkları uzman görüşü yerine **veriden** öğrensek ne olur? Yukarıdaki {r['hedef_adi']} verisine "
                "lojistik regresyon uyduruldu. Ağırlıklar ≥ 0 tutuldu, böylece model biçimi (ağırlıklı toplam) "
                "aynı kalıyor ve ağırlıklar doğrudan kullanılabiliyor.")
    uzman, veri = np.mean(o["cv"]["uzman"]), np.mean(o["cv"]["veri"])
    c1, c2 = st.columns(2)
    c1.metric("Uzman (AHP) AUC", _virgul(uzman), _auc_yorum(uzman), delta_color="off")
    c2.metric("Veriden öğrenilen AUC", _virgul(veri), f"{_virgul(veri - uzman)} fark", delta_color="normal")
    st.caption(f"**Mekânsal çapraz doğrulama:** İl {o['blok_km']:.0f} km'lik karelere bölündü, kareler {o['kat']} gruba "
               "dağıtıldı. Ağırlıklar 4 grupta öğrenilip **hiç görmediği** 5. grupta sınandı (5 kez). Rastgele piksel "
               "bölmek komşu pikselleri hem eğitime hem teste koyar ve başarıyı şişirir.")

    satirlar = []
    for k, w in o["agirlik_veri"].items():
        satirlar += [{"Kriter": etiket[k], "Kaynak": UZMAN, "Ağırlık %": o["agirlik_uzman"][k] * 100},
                     {"Kriter": etiket[k], "Kaynak": VERI, "Ağırlık %": w * 100}]
    st.altair_chart(alt.Chart(pd.DataFrame(satirlar)).mark_bar().encode(
        y=alt.Y("Kriter", sort=[etiket[k] for k in o["agirlik_uzman"]], title=None),
        yOffset=alt.YOffset("Kaynak", sort=None), x=alt.X("Ağırlık %"),
        color=alt.Color("Kaynak", sort=None, scale=alt.Scale(range=["#7f7f7f", "#1f77b4"]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["Kriter", "Kaynak", alt.Tooltip("Ağırlık %", format=".1f")],
    ).properties(height=55 * len(o["agirlik_veri"])), use_container_width=True)
    sabit = ", ".join(etiket[k] for k in o["sabit_tutulan"])
    st.caption(f"{sabit} öğrenilmedi (hedefle aynı veriden geliyor), uzman değerinde sabit tutuldu.")

    serbest = o["katsayi_serbest"]
    st.markdown("**Kısıtsız model (ağırlık eksi olabilir):** " + ", ".join(
        f"{etiket[k]} {'＋' if b > 0.1 else '−' if b < -0.1 else '≈0'}" for k, b in
        sorted(serbest.items(), key=lambda x: -x[1])))
    wv = {k: w for k, w in o["agirlik_veri"].items() if k not in o["sabit_tutulan"]}
    onemli = [etiket[k] for k in sorted(wv, key=wv.get, reverse=True)[:2]]
    etkisiz = [etiket[k] for k, w in wv.items() if w < 0.01]
    fark = veri - uzman
    if ad == "konut":
        satirlar = [f"- Veri AUC'yi **{_virgul(fark)}** {'artırıyor' if fark >= 0 else 'düşürüyor'}. Verinin en çok önem "
                    f"verdiği kriterler: {' ve '.join(onemli).lower()}. Yol, hastane ve okul/market OSM'nin bugünkü hali; "
                    "hizmetler yapılaşmanın *ardından* gelmiş olabilir. Yani veri ağırlıkları kısmen sonucu nedeni gibi "
                    "okuyabilir."]
        if "fay" in o["agirlik_veri"] and o["agirlik_veri"]["fay"] < 0.05:
            satirlar.append(
                f"- **Fay:** Veri fayı **görmezden geliyor**: uzman %{o['agirlik_uzman']['fay'] * 100:.0f}, veri "
                f"%{_virgul(o['agirlik_veri']['fay'] * 100, 1)} (tek başına AUC {_virgul(r['kriter_auc']['fay'])}, "
                f"diğer kriterler sabitken katsayı {_virgul(serbest['fay'])}). Yapılaşma fayı hesaba katmamış.")
        satirlar.append("- **Hangisi doğru?** İkisi farklı soruları cevaplıyor. Veri ağırlıkları *bugüne kadar nereye "
                        "yapılaşıldı* sorusunu, uzman ağırlıkları *nereye yapılaşılmalı* sorusunu. Deprem bölgesinde "
                        "ikincisi daha önemli.")
        st.markdown("\n".join(satirlar))
    else:
        st.markdown(f"- Veri AUC'yi **{_virgul(fark)}** {'artırıyor' if fark >= 0 else 'düşürüyor'}"
                    + (": Tarımda yer seçimini modeldeki kriterler zayıf açıklıyor" if abs(fark) < 0.03 else "")
                    + f". En önemli kriterler {' ve '.join(onemli).lower()}"
                    + (f", etkisiz çıkanlar {', '.join(etkisiz).lower()}." if etkisiz else "."))
    st.button("⚖️ Bu ağırlıkları haritada kullan", on_click=veri_agirligini_kullan, args=(ad,),
              disabled=bool(ONEMLER.get(ad, {}).get(VERI_ANAHTARI)), key=f"veri_kullan_{ad}",
              help="Kenar çubuğundaki 'Ağırlık kaynağı'nı 'Veriden öğrenilen' yapar. Harita, rapor, kararlılık ve alan "
                   "bulma bu ağırlıklarla hesaplanır.")


def toprak_deneyi(d: dict):
    st.divider()
    st.markdown("#### 🧪 Toprak deneyi: Toprak verisi tarım modelini iyileştirir mi?")
    st.markdown("Tarım modelinin en büyük eksiği toprak sanılıyordu. **SoilGrids** (ISRIC, 250 m) verisinden pH, kil, "
                "organik karbon ve taşlılık (0–30 cm) indirildi, *toprak kalitesi* kriteri olarak (önem 6) denendi.")
    tablo = pd.DataFrame({b["etiket"]: {"Tarım arazisi (medyan)": b["tarim"], "Diğer açık arazi (medyan)": b["diger"],
                                        "İlin %90'ı": f"{b['p05']:.1f}–{b['p95']:.1f}"}
                          for b in d["bilesenler"].values()}).T
    st.dataframe(tablo, use_container_width=True)
    m, g = d["surumler"]["mutlak"], d["surumler"]["goreli"]
    st.markdown(
        f"| Sürüm | Toprak puanı (ilin %90'ı) | Toprak tek başına AUC | Tarım modeli AUC |\n|---|---|---|---|\n"
        f"| Toprak yok (bugünkü model) | — | — | **{_virgul(d['model_auc_topraksiz'], 3)}** |\n"
        f"| Ders kitabı eşikleri | {_virgul(m['p05'])}–{_virgul(m['p95'])} | {_virgul(m['toprak_auc'])} | "
        f"{_virgul(m['model_auc'], 3)} |\n"
        f"| İlin aralığına göre eşikler | {_virgul(g['p05'])}–{_virgul(g['p95'])} | {_virgul(g['toprak_auc'])} | "
        f"{_virgul(g['model_auc'], 3)} |")
    st.markdown(
        "**Sonuç: Toprak modele eklenmedi.**\n"
        "- SoilGrids, ilin açık arazilerini tarım için **neredeyse tekdüze uygun** gösteriyor. Ders kitabı "
        "eşikleriyle her yer tam puana yakın, kriter hiçbir şeyi ayırmıyor.\n"
        "- Eşikleri ilin aralığına sıkıştırınca kriter, tarımsal olarak anlamsız farkları (pH 7,2 ile 7,1) büyütüyor "
        "ve **ters** çalışıyor.\n"
        "- Tarım arazisinde organik karbonun **düşük** olması bekleniyor: sürüm organik karbonu azaltır. Bu özellik "
        "tarımın nedeni değil sonucu. Ayrıca SoilGrids'in kendisi arazi örtüsünü girdi olarak kullanıyor.\n"
        "- Ölç → iyileştir → tekrar ölç döngüsü burada kötü bir değişikliği engelledi. Daha ayrıntılı (ör. 1/25.000 "
        "ölçekli) bir toprak haritası olmadan toprak kriteri anlamlı değil.")


def dogrulama_sekmesi():
    import altair as alt
    bilgi_d = dogrulama_bilgisi(IL)
    if not bilgi_d:
        st.info(f"{IL_BILGI.ad} için doğrulama sonucu yok. `uv run python scripts/dogrulama.py {IL}` ile üretilir.")
        return
    st.markdown("Ağırlıklar uzman görüşü. Sonucun gerçekle ne kadar örtüştüğünü görmek için model, "
                "**modele girmemiş gerçek verilerle** karşılaştırıldı.")
    eksik = [senaryolar(IL)[a].baslik for a in senaryolar(IL) if a not in bilgi_d]
    if eksik:
        st.caption(f"{', '.join(eksik)}: bu ilde doğrulama için yeterli örnek yok (ör. OSM'de kayıtlı santral "
                   "yok ya da çok az).")
    ad = st.radio("Senaryo", list(bilgi_d), index=list(bilgi_d).index(senaryo) if senaryo in bilgi_d else 0,
                  format_func=lambda a: bilgi_d[a]["baslik"], horizontal=True, key="dogrulama_senaryo")
    r = bilgi_d[ad]
    st.markdown(f"**Soru:** {r['soru']}")
    y20 = next(y for y in r["yakalama"] if abs(y["alan"] - 0.2) < 1e-9)
    c1, c2 = st.columns(2)
    c1.metric("AUC", _virgul(r["auc"]), _auc_yorum(r["auc"]), delta_color="off",
              help="Rastgele bir 'olan' pikselin rastgele bir 'olmayan' pikselden yüksek puan alma olasılığı. "
                   "0,5 yazı tura, 1 kusursuz. 0,7 kabul edilebilir, 0,8 iyi, 0,9 çok iyi.")
    c2.metric("En iyi %20'lik alanın yakaladığı", _yuzde(y20["hedef"]), "rastgele seçimde %20", delta_color="off",
              help=f"Modelin en yüksek puan verdiği %20'lik alan, {r['hedef_adi']} piksellerinin yüzde kaçını içeriyor?")

    if ad == "konut":
        sn, f = r["siniflar"], r.get("fay_5km")
        fay_auc = r["kriter_auc"].get("fay")
        st.markdown(
            f"- 2000–2020'de yapılaşan **{_binlik(r['n_hedef'] * 900 / 1e4)} ha** arazide modelin *uygun* veya "
            f"*çok uygun* dediği yerlerin payı **{_yuzde(sn[3]['hedef_payi'] + sn[4]['hedef_payi'])}**. Bu iki sınıf "
            f"boş arazinin yalnızca {_yuzde(sn[3]['alan_payi'] + sn[4]['alan_payi'])} kadarını kaplıyor.\n"
            f"- **Çok uygun** sınıfında yapılaşma, alan payına göre **{_virgul(sn[4]['oran'], 1)} kat** yoğun.\n"
            + (f"- ⚠️ **Faya uzaklık ters çalışıyor** (tek başına AUC {_virgul(r['kriter_auc']['fay'])}). Faya 5 km'den "
               f"yakın bant boş arazinin {_yuzde(f['alan_payi'])} kadarı, ama yeni yapılaşmanın "
               f"**{_yuzde(f['hedef_payi'])}** kadarı orada. Model *olması gerekeni* söylüyor (fay hattından uzak dur). "
               f"{IL_BILGI.ad} ise fay hattının hemen yanında büyümüş. Bu modelin hatası değil, modelin gösterdiği bir "
               "risk.\n" if fay_auc is not None and fay_auc < 0.45 else
               f"- **Faya uzaklık yapılaşmayı ayırt etmiyor** (tek başına AUC {_virgul(r['kriter_auc']['fay'])}, yazı "
               f"tura). Faya 5 km'den yakın bant boş arazinin {_yuzde(f['alan_payi'])} kadarı, yeni yapılaşmanın "
               f"{_yuzde(f['hedef_payi'])} kadarı: Yapılaşma fay hattına ne yığılmış ne de ondan kaçınmış. Model ise "
               "faydan uzak durmayı söylüyor.\n" if fay_auc is not None and fay_auc < 0.55 else
               f"- Faya uzaklık doğru yönde çalışıyor (tek başına AUC {_virgul(r['kriter_auc']['fay'])}): Faya 5 km'den "
               f"yakın bant boş arazinin {_yuzde(f['alan_payi'])} kadarı, yeni yapılaşmanın {_yuzde(f['hedef_payi'])} "
               "kadarı.\n" if fay_auc is not None else
               "- Bu çalışma alanında fay kriteri yok (çevrede diri fay yok).\n")
            + f"- Sadece doğal kriterlerle ({'eğim, fay, taşkın' if fay_auc is not None else 'eğim, taşkın'}) AUC **{_virgul(r['auc_dogal'])}**. Yol, okul, market gibi "
            "kriterler OSM'nin bugünkü halinden; bir kısmı yapılaşmadan *sonra* gelmiş olabilir. Bu yüzden toplam AUC "
            "biraz iyimser.")
    st.caption(f"**Hedef:** {r['hedef_tanimi']} ({_binlik(r['n_hedef'])} piksel) · **Karşıt:** {r['karsit_tanimi']} "
               f"({_binlik(r['n_karsit'])} piksel) · **Kaynak:** {r['kaynak']}. {r['model_notu']}")

    roc = pd.DataFrame({"Yanlış alarm oranı": r["roc"]["fpr"], "Yakalanan oran": r["roc"]["tpr"]})
    cizgi = alt.Chart(roc).mark_line(color="#d62728", strokeWidth=2.5).encode(
        x=alt.X("Yanlış alarm oranı", scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("Yakalanan oran", scale=alt.Scale(domain=[0, 1])))
    kosegen = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(
        color="gray", strokeDash=[5, 5]).encode(x="x", y="y")
    st.markdown("###### ROC eğrisi")
    st.altair_chart((cizgi + kosegen).properties(height=260), use_container_width=True)
    st.caption("Eşik düştükçe model daha çok yer gösterir: hem gerçek olayları (dikey) hem boş alarmı (yatay) artırır. "
               "Eğri sol üst köşeye ne kadar yakınsa model o kadar iyi. Kesikli çizgi: rastgele tahmin.")

    st.markdown(f"###### Sınıflara göre: alandaki pay ve {r['hedef_adi']} payı")
    hedef_etiket = f"{r['hedef_adi'].capitalize()} payı"
    sinif = pd.DataFrame([{"Sınıf": c["sinif"], "Seri": seri, "%": c[alan] * 100}
                          for c in r["siniflar"]
                          for seri, alan in (("Alandaki payı", "alan_payi"), (hedef_etiket, "hedef_payi"))])
    sira = [c["sinif"] for c in r["siniflar"]]
    st.altair_chart(alt.Chart(sinif).mark_bar().encode(
        x=alt.X("Sınıf", sort=sira, title=None, axis=alt.Axis(labelAngle=0)), xOffset=alt.XOffset("Seri", sort=None),
        y=alt.Y("%", title="%"),
        color=alt.Color("Seri", sort=None, scale=alt.Scale(range=["#bbbbbb", "#d62728"]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["Sınıf", "Seri", alt.Tooltip("%", format=".1f")]).properties(height=240), use_container_width=True)

    st.markdown("###### Her kriter tek başına (AUC)")
    etiket = {k.ad: k.etiket for k in senaryolar(IL)[ad].kriterler}
    kriter = pd.DataFrame([{"Kriter": etiket[k], "AUC": v, "Yön": "ters" if v < 0.5 else "doğru"}
                           for k, v in r["kriter_auc"].items()])
    cubuk = alt.Chart(kriter).mark_bar().encode(
        y=alt.Y("Kriter", sort="-x", title=None), x=alt.X("AUC", scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("Yön", scale=alt.Scale(domain=["doğru", "ters"], range=["#31a354", "#d62728"]), legend=None),
        tooltip=["Kriter", alt.Tooltip("AUC", format=".2f")])
    yari = alt.Chart(pd.DataFrame({"x": [0.5]})).mark_rule(color="gray", strokeDash=[4, 4]).encode(x="x")
    st.altair_chart((cubuk + yari).properties(height=40 + 28 * len(kriter)), use_container_width=True)
    st.caption("Kesikli çizgi 0,5 = yazı tura. Altında kalan (kırmızı) kriter gerçekte tersine çalışıyor: "
               "Model o kriterde iyi dediği yeri gerçek seçmemiş.")
    if "ogrenme" in r:
        uzman_mi_veri_mi(ad, r)
    if "toprak_deneyi" in r:
        toprak_deneyi(r["toprak_deneyi"])


with sag:
    sekme_rapor, sekme_kars, sekme_bul, sekme_dog = st.tabs(
        ["📋 Rapor", f"🔀 Karşılaştırma ({len(KARSILASTIRMA)})", "🔎 Alan bul", "✅ Doğrulama"])
    with sekme_rapor:
        rapor_sekmesi(st.session_state.get("secili"))
    with sekme_kars:
        karsilastirma_sekmesi()
    with sekme_bul:
        alan_bul_sekmesi()
    with sekme_dog:
        dogrulama_sekmesi()
