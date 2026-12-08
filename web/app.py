"""Kocaeli Arazi Uygunluk Analizi – web arayüzü (Aşama 7).

Yerelde çalıştırma:
    uv sync --extra web
    uv run --extra web streamlit run web/app.py

Haritaya tıklayınca o noktanın, poligon çizince o parselin uygunluk raporu çıkar.
Arka planda Aşama 5-6'daki modelin aynısı (src/arazi/mcda.py, sorgu.py) çalışır.
Veri: web/veri (küçültülmüş paket, bkz. scripts/web_veri.py).
"""
import base64
import json
import os
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
os.environ.setdefault("ARAZI_VERI_DIR", str(WEB / "veri"))
sys.path.insert(0, str(ROOT / "src"))  # bulutta paket kurulmadan 'arazi' modülünü bulabilmek için

# Streamlit Cloud yeni commit'i çekince sadece app.py'yi yeniden çalıştırır. src/arazi altındaki modüller
# süreçte eski halleriyle kalır (yeni fonksiyonlar "ImportError" verir) ve st.cache_data eski sonuçları/katmanları
# vermeye devam eder. Model veya katman dosyaları değiştiyse modülleri bir kez at ve önbellekleri temizle.
_arazi_surum = max(f.stat().st_mtime for f in [*(ROOT / "src" / "arazi").glob("*.py"), *(WEB / "katmanlar").iterdir()])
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

from arazi.mcda import (KATMANLAR, SENARYOLAR, kararlilik_haritasi, katman_yolu, onemlerden_agirliklar,  # noqa: E402
                        uygunluk)
from arazi.pdf_rapor import pdf_rapor  # noqa: E402
from arazi.raster import oku  # noqa: E402
from arazi.sorgu import (KapsamDisi, alan_sorgula, csv_tablosu, kararlilik, kriter_tablosu,  # noqa: E402
                         nokta_sorgula, rapor)
from arazi.webharita import png_bayt, renklendir, web_izgarasi, webe_tasi  # noqa: E402

GITHUB = "https://github.com/EmirhanSaral1903/arazi-degerleme"
MERKEZ = (40.85, 29.85)
HARF_HTML = ('<div style="background:#7b3294;color:white;font-weight:bold;border-radius:50%;width:24px;height:24px;'
             'line-height:20px;text-align:center;border:2px solid white;box-shadow:0 0 3px #000">{}</div>')
HARFLER = "ABC"
SINIF_RENK = {"Çok uygun": "#1a9850", "Uygun": "#91cf60", "Orta": "#fee08b", "Düşük": "#fc8d59",
              "Uygun değil": "#d73027", "Kısıtlı": "#969696"}

st.set_page_config(page_title="Kocaeli Arazi Uygunluk Analizi", page_icon="🗺️", layout="wide")
if _onbellegi_temizle:
    st.cache_data.clear()
    st.cache_resource.clear()


# --------------------------------------------------------------------------------------
# Veri (önbellekli)
# --------------------------------------------------------------------------------------
@st.cache_data
def katman_bilgisi() -> dict:
    return json.loads((WEB / "katmanlar" / "katmanlar.json").read_text(encoding="utf-8"))


@st.cache_data
def png_data_url(dosya: str) -> str:
    veri = (WEB / "katmanlar" / dosya).read_bytes()
    return "data:image/png;base64," + base64.b64encode(veri).decode()


@st.cache_data
def ilce_geojson() -> str:
    ilceler = gpd.read_file(WEB / "veri" / "kocaeli_vektor.gpkg", layer="ilceler").to_crs("EPSG:4326")
    return ilceler[["ilce", "geometry"]].to_json()


@st.cache_resource(show_spinner="Harita katmanları yükleniyor (ilk seferde ~10 sn)...")
def web_katmanlari() -> dict:
    """13 katmanın web ızgarasındaki (EPSG:3857, 80 m) hali. Özel ağırlıklı harita bunlardan anlık hesaplanır."""
    return {ad: webe_tasi(*oku(katman_yolu(ad))) for ad in KATMANLAR}


@st.cache_data(max_entries=20, show_spinner="Harita yeni ağırlıklarla hesaplanıyor...")
def ozel_png_data_url(senaryo: str, onemler_json: str) -> str:
    agirliklar, _ = onemlerden_agirliklar(SENARYOLAR[senaryo], json.loads(onemler_json))
    puan = uygunluk(SENARYOLAR[senaryo], web_katmanlari(), agirliklar)
    return "data:image/png;base64," + base64.b64encode(png_bayt(puan)).decode()


@st.cache_data(max_entries=20, show_spinner="Kararlılık haritası yeni ağırlıklarla hesaplanıyor (200 deneme)...")
def ozel_kararlilik_data_url(senaryo: str, onemler_json: str) -> str:
    agirliklar, _ = onemlerden_agirliklar(SENARYOLAR[senaryo], json.loads(onemler_json))
    oran = kararlilik_haritasi(SENARYOLAR[senaryo], web_katmanlari(), agirliklar)
    return "data:image/png;base64," + base64.b64encode(png_bayt(oran, kararlilik=True)).decode()


@st.cache_resource
def pdf_altlik():
    """PDF'teki küçük haritalar için web ızgarası dönüşümü ve ilçe sınırları (EPSG:3857)."""
    with rasterio.open(katman_yolu("egim")) as src:
        tr, _, _ = web_izgarasi(src.profile)
    ilceler = gpd.read_file(WEB / "veri" / "kocaeli_vektor.gpkg", layer="ilceler").to_crs("EPSG:3857")
    return tr, ilceler


@st.cache_data(max_entries=10, show_spinner=False)
def harita_rgba(senaryo: str, onemler_json: str) -> np.ndarray:
    """Uygunluk katmanı RGBA dizisi: varsayılan ağırlıkta hazır PNG, özel ağırlıkta anlık hesap."""
    onemler = json.loads(onemler_json)
    if not onemler:
        return np.array(Image.open(WEB / "katmanlar" / f"uygunluk_{senaryo}.png"))
    agirliklar, _ = onemlerden_agirliklar(SENARYOLAR[senaryo], onemler)
    return renklendir(uygunluk(SENARYOLAR[senaryo], web_katmanlari(), agirliklar))


@st.cache_data(max_entries=20, show_spinner="PDF hazırlanıyor...")
def pdf_bayt(secim: tuple, ozel_json: str) -> bytes:
    sonuc = hesapla(secim, ozel_json)
    ozel = json.loads(ozel_json)
    rgba = {ad: harita_rgba(ad, json.dumps(ozel.get(ad, {}), sort_keys=True)) for ad in SENARYOLAR}
    tr, ilceler = pdf_altlik()
    return pdf_rapor(sonuc, secim, rgba, tr, ilceler, [SENARYOLAR[a].baslik for a in ozel])


def _agirliklar(ozel_json: str) -> dict:
    """{senaryo: {kriter: önem}} JSON'u → {senaryo: {kriter: ağırlık}}."""
    return {ad: onemlerden_agirliklar(SENARYOLAR[ad], o)[0] for ad, o in json.loads(ozel_json).items()}


@st.cache_data(show_spinner=False)
def nokta(enlem: float, boylam: float, ozel_json: str = "{}"):
    return nokta_sorgula(enlem, boylam, _agirliklar(ozel_json))


@st.cache_data(show_spinner=False)
def alan(wkt: str, ozel_json: str = "{}"):
    return alan_sorgula(wkt, agirliklar=_agirliklar(ozel_json))


def hesapla(secim: tuple, ozel_json: str):
    return nokta(*secim[1], ozel_json) if secim[0] == "nokta" else alan(secim[1], ozel_json)


def secim_adi(secim: tuple, sonuc) -> str:
    if secim[0] == "nokta":
        return f"📍 {sonuc.ilce or '—'} ({secim[1][0]:.4f}, {secim[1][1]:.4f})"
    return f"⬟ {sonuc.ilce or '—'} parseli ({sonuc.alan_m2 / 1e4:,.1f} ha)"


def varsayilana_don(senaryo: str):
    st.session_state["onemler"].pop(senaryo, None)
    for k in SENARYOLAR[senaryo].kriterler:   # silmek yetmiyor, form içindeki kaydırıcı eski değerini gösteriyor
        st.session_state[f"onem_{senaryo}_{k.ad}"] = k.onem


# --------------------------------------------------------------------------------------
# Kenar çubuğu
# --------------------------------------------------------------------------------------
st.sidebar.title("🗺️ Arazi Uygunluk")
st.sidebar.caption("Kocaeli · açık veri · CBS öğrenme projesi")

bilgi = katman_bilgisi()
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
sen = SENARYOLAR[senaryo]
varsayilan = {k.ad: k.onem for k in sen.kriterler}
with st.sidebar.expander(f"⚖️ Ağırlıkları değiştir ({sen.baslik})", expanded=senaryo in ONEMLER):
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
    aktif_w, aktif_cr = onemlerden_agirliklar(sen, ONEMLER.get(senaryo, {}))
    st.dataframe(pd.DataFrame({
        "Kriter": [k.etiket for k in sen.kriterler],
        "Ağırlık %": [round(aktif_w[k.ad] * 100, 1) for k in sen.kriterler],
        "Varsayılan %": [round(sen.agirliklar[k.ad] * 100, 1) for k in sen.kriterler],
    }), hide_index=True, use_container_width=True)
    if aktif_cr < 0.1:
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
    enlem_in = c1.number_input("Enlem", value=40.8448, format="%.4f", step=0.001)
    boylam_in = c2.number_input("Boylam", value=29.4080, format="%.4f", step=0.001)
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
st.title("Kocaeli Arazi Uygunluk Analizi")
st.caption("Haritaya tıkla veya bir parsel çiz. Konut, tarım ve güneş enerjisi için uygunluk puanı ve nedenleri.")

sol, sag = st.columns([3, 2], gap="medium")

with sol:
    m = folium.Map(location=MERKEZ, zoom_start=10, tiles=None, control_scale=True)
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
        ilce_geojson(), name="İlçe sınırları",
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
        katman = (ozel_kararlilik_data_url(senaryo, ozel) if senaryo in ONEMLER
                  else png_data_url(bilgi[senaryo]["kararlilik_dosya"]))
    else:   # varsayılan ağırlıklarda hazır PNG, özel ağırlıkta anlık hesap
        katman = ozel_png_data_url(senaryo, ozel) if senaryo in ONEMLER else png_data_url(bilgi[senaryo]["dosya"])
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

    # Her mod yalnızca kendi olayını dinler. Yoksa çizim sırasındaki her köşe tıklaması
    # "nokta tıklaması" olarak sunucuya gidip sayfayı yeniden çalıştırıyor ve yarım çizim kayboluyordu.
    cikti = st_folium(m, key=f"harita_{mod}", height=620, use_container_width=True,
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
        st.info("⚖️ Özel ağırlıklar kullanılıyor: " + ", ".join(SENARYOLAR[a].baslik for a in ONEMLER))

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
    ad_kok = "arazi_raporu_" + (sonuc.ilce or "kocaeli").translate(_ASCII).lower()
    k1, k2, k3 = st.columns(3)
    anahtar = (secili, OZEL_JSON)
    if st.session_state.get("pdf_icin") == anahtar:
        k1.download_button("⬇️ PDF", pdf_bayt(secili, OZEL_JSON), f"{ad_kok}.pdf", "application/pdf",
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
        st.caption("⚖️ Özel ağırlıklar kullanılıyor: " + ", ".join(SENARYOLAR[a].baslik for a in ONEMLER))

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
    for s_ad, s in SENARYOLAR.items():
        puanlar = {et: sonuc.senaryolar[s_ad].puan for et, sonuc in sonuclar.items()
                   if sonuc.senaryolar[s_ad].sinif != "Kısıtlı"}
        if puanlar:
            en_iyi = max(puanlar, key=puanlar.get)
            st.markdown(f"- **{s.baslik}** için en uygun: **{en_iyi}** ({puanlar[en_iyi]:.0f} puan)")
        else:
            st.markdown(f"- **{s.baslik}**: hepsi kısıtlı")

    # Kriter karşılaştırması
    st.markdown("##### Kriterler")
    ad = st.selectbox("Senaryo", list(SENARYOLAR), index=list(SENARYOLAR).index(senaryo),
                      format_func=lambda a: SENARYOLAR[a].baslik, key="kars_senaryo")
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


with sag:
    sekme_rapor, sekme_kars = st.tabs(["📋 Rapor", f"🔀 Karşılaştırma ({len(KARSILASTIRMA)})"])
    with sekme_rapor:
        rapor_sekmesi(st.session_state.get("secili"))
    with sekme_kars:
        karsilastirma_sekmesi()
