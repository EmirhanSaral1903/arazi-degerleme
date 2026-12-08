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
# süreçte eski halleriyle kalır ve yeni fonksiyonlar "ImportError" verir. Dosyalar değiştiyse eskileri bir kez at.
_arazi_surum = max(f.stat().st_mtime for f in (ROOT / "src" / "arazi").glob("*.py"))
if getattr(sys, "_arazi_surum", None) != _arazi_surum:
    for _ad in [m for m in sys.modules if m == "arazi" or m.startswith("arazi.")]:
        del sys.modules[_ad]
    sys._arazi_surum = _arazi_surum

import folium  # noqa: E402
import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from folium.plugins import Draw  # noqa: E402
from shapely import wkt as _wkt  # noqa: E402
from shapely.geometry import mapping, shape  # noqa: E402
from streamlit_folium import st_folium  # noqa: E402

from arazi.mcda import KATMANLAR, SENARYOLAR, katman_yolu, onemlerden_agirliklar, uygunluk  # noqa: E402
from arazi.raster import oku  # noqa: E402
from arazi.sorgu import KapsamDisi, alan_sorgula, kriter_tablosu, nokta_sorgula, rapor  # noqa: E402
from arazi.webharita import png_bayt, webe_tasi  # noqa: E402

GITHUB = "https://github.com/EmirhanSaral1903/arazi-degerleme"
MERKEZ = (40.85, 29.85)
SINIF_RENK = {"Çok uygun": "#1a9850", "Uygun": "#91cf60", "Orta": "#fee08b", "Düşük": "#fc8d59",
              "Uygun değil": "#d73027", "Kısıtlı": "#969696"}

st.set_page_config(page_title="Kocaeli Arazi Uygunluk Analizi", page_icon="🗺️", layout="wide")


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


def _agirliklar(ozel_json: str) -> dict:
    """{senaryo: {kriter: önem}} JSON'u → {senaryo: {kriter: ağırlık}}."""
    return {ad: onemlerden_agirliklar(SENARYOLAR[ad], o)[0] for ad, o in json.loads(ozel_json).items()}


@st.cache_data(show_spinner=False)
def nokta(enlem: float, boylam: float, ozel_json: str = "{}"):
    return nokta_sorgula(enlem, boylam, _agirliklar(ozel_json))


@st.cache_data(show_spinner=False)
def alan(wkt: str, ozel_json: str = "{}"):
    return alan_sorgula(wkt, agirliklar=_agirliklar(ozel_json))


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
st.sidebar.markdown(
    "".join(f'<span style="background:{renk};padding:2px 8px;margin:2px;border-radius:3px;'
            f'display:inline-block;font-size:0.8em;color:#222">{ad}</span>'
            for ad, renk in SINIF_RENK.items() if ad != "Uygun değil"),
    unsafe_allow_html=True,
)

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
    if senaryo in ONEMLER:
        katman = ozel_png_data_url(senaryo, json.dumps(ONEMLER[senaryo], sort_keys=True))
    else:
        katman = png_data_url(bilgi[senaryo]["dosya"])   # varsayılan ağırlıklar: hazır PNG
    uygunluk_grubu = folium.FeatureGroup(name=f"Uygunluk: {bilgi[senaryo]['baslik']}")
    folium.raster_layers.ImageOverlay(image=katman, bounds=bilgi[senaryo]["sinirlar"],
                                      opacity=saydamlik).add_to(uygunluk_grubu)
    secim_grubu = folium.FeatureGroup(name="Seçim")
    secili = st.session_state.get("secili")
    if secili and secili[0] == "alan":
        folium.GeoJson(mapping(_wkt.loads(secili[1])),
                       style_function=lambda _: {"color": "#2166ac", "weight": 3, "fillOpacity": 0.1}).add_to(secim_grubu)
    elif secili and secili[0] == "nokta":
        folium.Marker(secili[1], icon=folium.Icon(color="blue", icon="info-sign")).add_to(secim_grubu)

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
# Rapor
# --------------------------------------------------------------------------------------
with sag:
    secili = st.session_state.get("secili")
    if not secili:
        st.info("👈 Başlamak için haritada bir noktaya tıkla ya da bir parsel çiz.")
        st.stop()

    try:
        with st.spinner("Hesaplanıyor..."):
            sonuc = nokta(*secili[1], OZEL_JSON) if secili[0] == "nokta" else alan(secili[1], OZEL_JSON)
    except KapsamDisi as e:
        st.warning(f"{e} Lütfen il sınırları içinde, karada bir yer seç.")
        st.stop()

    if sonuc.tur == "nokta":
        st.subheader(f"📍 {sonuc.ilce or '—'}")
        st.caption(f"{secili[1][0]:.5f}, {secili[1][1]:.5f}")
    else:
        st.subheader(f"⬟ Parsel · {sonuc.ilce or '—'}")
        st.caption(f"Alan: {sonuc.alan_m2 / 1e4:,.1f} ha")

    if ONEMLER:
        st.info("⚖️ Özel ağırlıklar kullanılıyor: " + ", ".join(SENARYOLAR[a].baslik for a in ONEMLER))

    kolonlar = st.columns(3)
    for kol, s in zip(kolonlar, sonuc.senaryolar.values()):
        kol.metric(s.baslik, f"{s.puan:.0f}")
        kol.markdown(f'<span style="background:{SINIF_RENK.get(s.sinif, "#ccc")};padding:1px 8px;'
                     f'border-radius:3px;font-size:0.85em;color:#222">{s.sinif}</span>',
                     unsafe_allow_html=True)

    adaylar = [s for s in sonuc.senaryolar.values() if s.sinif != "Kısıtlı"]
    if adaylar:
        en_iyi = max(adaylar, key=lambda s: s.puan)
        st.success(f"**Öneri:** Bu arazi en çok **{en_iyi.baslik.lower()}** kullanımına uygun "
                   f"({en_iyi.puan:.0f} puan, {en_iyi.sinif.lower()}).")
    else:
        st.error("Bu arazi üç senaryo için de kısıtlı.")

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
            tablo = kriter_tablosu(sonuc, ad)
            st.bar_chart(tablo[["katkı", "kayıp"]], horizontal=True, color=["#31a354", "#fdd0a2"], height=260)
            st.dataframe(tablo, use_container_width=True)
            if s.sinif_dagilimi:
                st.caption("Alan dağılımı: " + ", ".join(f"{k} %{v:.0f}" for k, v in s.sinif_dagilimi.items() if v >= 1))

    with st.expander("Düz metin rapor"):
        st.code(rapor(sonuc), language=None)
