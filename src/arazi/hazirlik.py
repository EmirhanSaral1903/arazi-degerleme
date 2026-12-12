"""Bir il için model katmanlarını sıfırdan üretir: 00–04 notebook'larının il bağımsız hali.

Notebook'lar Kocaeli üzerinden yöntemi adım adım anlatır. Burada aynı adımlar, ara grafik ve tablolar olmadan,
`iller.toml`'daki herhangi bir il için çalışır:

    sinir     OSM il sınırı ve kara alanı (kıyı çizgisiyle denizden ayrılmış)         data/<il>/raw/sinir.gpkg
    vektor    ilçeler, ana yollar, hizmetler, akarsular, yerleşimler (OSM)           data/<il>/processed/vektor.gpkg
    dem       Copernicus DEM 30 m → referans ızgara, eğim, bakı                      dem.tif, egim.tif, baki.tif
    mesafe    yollara, hizmetlere, merkezlere uzaklık; hastaneye sürüş süresi        mesafe_*.tif, sure_hastane.tif
    risk      arazi örtüsü (WorldCover), diri faylar (GEM), HAND, kıyı, korunan alan, kısıt   arazi_ortusu.tif, ...
              ilde açıksa (iller.toml [<il>.model]): ağaç tarımı, örtü altı tarım, heyelan          heyelan.tif

Komut satırı: scripts/il_hazirla.py
"""
import math
import warnings

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.features import geometry_mask, rasterize
from rasterio.merge import merge
from affine import Affine
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from rasterio.windows import Window, from_bounds
from scipy import ndimage

from arazi.config import CRS_GEO, ORTAK_DIR, ROOT, ham_dizini, islenmis_dizini, metrik_crs
from arazi.iller import il_bilgisi, onerilen_crs
from arazi.raster import kaydet, oku

PIKSEL = 30                       # m
YOL_SINIFLARI = ["motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link"]
HIZMETLER = {"amenity": ["school", "kindergarten", "university", "hospital", "clinic", "pharmacy"],
             "shop": ["supermarket"]}
KATEGORI = {"school": "egitim", "kindergarten": "egitim", "university": "egitim",
            "hospital": "saglik", "clinic": "saglik", "pharmacy": "saglik", "supermarket": "market"}
ERISIM_HIZI = 20 / 3.6            # m/sn: pikselden en yakın yol düğümüne (Aşama 3)
FAY_PAYI = 20_000                 # m: il dışındaki faylar da sayılsın diye ızgara bu kadar genişletilip mesafe ölçülür
UZAK = 100_000.0                  # m: hiç hedef yoksa (ör. denize kıyısı olmayan ilde kıyı) mesafe değeri
WC_URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{}_Map.tif"
FAY_URL = ("https://raw.githubusercontent.com/GEMScienceTools/gem-global-active-faults/"
           "master/geojson/gem_active_faults_harmonized.geojson")
# FEMA Ulusal Taşkın Tehlike Katmanı (NFHL). FEMA'nın kendi sunucuları (hazards.fema.gov) ABD dışından gelen
# bağlantıları kesiyor. Esri'nin barındırdığı kopya (USA Flood Hazard Areas, yıllık güncel) erişilebilir
FEMA_URL = ("https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/"
            "USA_Flood_Hazard_Reduced_Set_gdb/FeatureServer/0/query")
LHASA_URL = "https://gpm.nasa.gov/sites/default/files/downloads/global-landslide-susceptibility-map-2-27-23.tif"
ADIMLAR = ("sinir", "vektor", "dem", "mesafe", "risk")


def _osm():
    import osmnx as ox
    from arazi.osm import osm_ayarla
    osm_ayarla()
    ox.settings.cache_folder = str(ROOT / "cache")   # notebook'ların önbelleği: notebooks/cache
    warnings.filterwarnings("ignore", category=FutureWarning)
    return ox


def _sinir_dosyasi(il):
    return ham_dizini(il) / "sinir.gpkg"


def _vektor_dosyasi(il):
    return islenmis_dizini(il) / "vektor.gpkg"


def _kara(il, crs=None) -> gpd.GeoDataFrame:
    return gpd.read_file(_sinir_dosyasi(il), layer="il_kara").to_crs(crs or metrik_crs(il))


def _sorgu_alani(kara: gpd.GeoDataFrame, tampon=1000, sadelestir=200):
    return kara.buffer(tampon).simplify(sadelestir).to_crs(CRS_GEO).iloc[0]


def _bos_degil(gdf: gpd.GeoDataFrame, ad: str, il: str) -> gpd.GeoDataFrame:
    if gdf.empty:
        print(f"  ⚠ {il}: '{ad}' katmanı boş")
    return gdf


# --------------------------------------------------------------------------------------
# 1. İl sınırı ve kara alanı (notebook 00)
# --------------------------------------------------------------------------------------
def sinir(il: str):
    from arazi.osm import kara_alani
    ox = _osm()
    bilgi = il_bilgisi(il)
    adlar = [bilgi.osm] if isinstance(bilgi.osm, str) else list(bilgi.osm)
    parcalar = ox.geocode_to_gdf(adlar)[["display_name", "geometry"]]   # birden fazlaysa (ör. Historic Triangle) birleşim
    sinir_gdf = gpd.GeoDataFrame({"display_name": [" + ".join(parcalar["display_name"])]},
                                 geometry=[parcalar.union_all()], crs=CRS_GEO)
    kara = gpd.GeoDataFrame({"ad": [f"{bilgi.ad} (kara)"]}, geometry=[kara_alani(sinir_gdf.geometry.iloc[0])],
                            crs=CRS_GEO)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")              # coğrafi CRS'te ağırlık merkezi uyarısı: dilim seçimi için yeterli
        orta = kara.union_all().centroid
        oneri = onerilen_crs(orta.x, orta.y, bilgi.ulke)
    if oneri != bilgi.crs:
        print(f"  ⚠ {il}: iller.toml'da {bilgi.crs} var, ilin ortası {oneri} dilimine daha yakın")
    dosya = _sinir_dosyasi(il)
    dosya.parent.mkdir(parents=True, exist_ok=True)
    dosya.unlink(missing_ok=True)
    sinir_gdf.to_file(dosya, layer="il_sinir_osm", driver="GPKG")   # karasuları dahil, resmi idari sınır
    kara.to_file(dosya, layer="il_kara", driver="GPKG")             # analizde kullanılan kara alanı
    print(f"  kara alanı {kara.to_crs(bilgi.crs).area.iloc[0] / 1e6:,.0f} km²")


# --------------------------------------------------------------------------------------
# 2. OSM vektör katmanları (notebook 01)
# --------------------------------------------------------------------------------------
def vektor(il: str):
    ox = _osm()
    crs = metrik_crs(il)
    kara = _kara(il)
    kara_geom = kara.geometry.iloc[0]
    sorgu = _sorgu_alani(kara)

    def indir(etiketler):
        return ox.features_from_polygon(sorgu, etiketler).to_crs(crs)

    ham = indir({"boundary": "administrative", "admin_level": "6"})
    ilceler = ham[(ham["admin_level"] == "6") & (ham["boundary"] == "administrative")
                  & ham.geom_type.isin(["Polygon", "MultiPolygon"])]
    # Komşu illerin ilçelerini at. Temsil noktası karada değilse alanın en az %30'u kara olsun yeter: York County
    # (Williamsburg) yarı yarıya su, temsil noktası nehre düşüyordu
    icinde = ilceler.representative_point().within(kara_geom)
    ilceler = ilceler[icinde | (ilceler.intersection(kara_geom).area > 0.3 * ilceler.area)]
    ilceler = ilceler[["name", "geometry"]].rename(columns={"name": "ilce"}).reset_index(drop=True)
    ilceler["alan_km2"] = ilceler.area / 1e6

    yollar = indir({"highway": YOL_SINIFLARI})
    yollar = yollar[yollar.geom_type == "LineString"][["highway", "name", "ref", "geometry"]]
    yollar = gpd.clip(yollar, kara)
    yollar = yollar[yollar.geom_type.isin(["LineString", "MultiLineString"])]
    yollar = yollar.explode(index_parts=False).reset_index(drop=True)
    yollar["uzunluk_km"] = yollar.length / 1000
    yollar["sinif"] = yollar["highway"].str.replace("_link", "")

    ham = indir(HIZMETLER)
    hizmetler = ham.reindex(columns=["amenity", "shop", "name", "geometry"]).copy()
    hizmetler["tur"] = hizmetler["amenity"].fillna(hizmetler["shop"])
    hizmetler["geometry"] = hizmetler.representative_point()
    hizmetler = hizmetler[hizmetler.within(kara_geom)]
    hizmetler = hizmetler[["tur", "name", "geometry"]].reset_index(drop=True)
    hizmetler["kategori"] = hizmetler["tur"].map(KATEGORI)
    hizmetler = gpd.sjoin(hizmetler, ilceler[["ilce", "geometry"]], how="left", predicate="within")
    hizmetler = hizmetler.drop(columns="index_right")

    su = indir({"waterway": ["river", "stream", "canal"]})
    su = su[su.geom_type == "LineString"][["waterway", "name", "geometry"]]
    su = gpd.clip(su, kara).explode(index_parts=False).reset_index(drop=True)
    su = su[su.geom_type == "LineString"]
    su["uzunluk_km"] = su.length / 1000

    yer = indir({"place": ["city", "town", "suburb", "village"]})
    yer = yer[yer.geom_type == "Point"][["place", "name", "geometry"]]
    yer = yer[yer.within(kara_geom)].reset_index(drop=True)

    dosya = _vektor_dosyasi(il)
    dosya.parent.mkdir(parents=True, exist_ok=True)
    dosya.unlink(missing_ok=True)
    katmanlar = {"ilceler": ilceler, "yollar": yollar, "hizmetler": hizmetler, "akarsular": su,
                 "yerlesimler": yer, "kara": kara}
    for ad, gdf in katmanlar.items():
        _bos_degil(gdf, ad, il).to_file(dosya, layer=ad, driver="GPKG")
    sayim = hizmetler["kategori"].value_counts().to_dict()
    print(f"  {len(ilceler)} ilçe, {yollar['uzunluk_km'].sum():,.0f} km yol, hizmet {sayim}, "
          f"{su['uzunluk_km'].sum():,.0f} km akarsu, {len(yer)} yerleşim")


# --------------------------------------------------------------------------------------
# 3. DEM, referans ızgara, eğim, bakı (notebook 02)
# --------------------------------------------------------------------------------------
def dem(il: str):
    from arazi.dem import egim_baki, indir
    crs = metrik_crs(il)
    kara = _kara(il)
    kutu = kara.to_crs(CRS_GEO).total_bounds
    paftalar = indir(kutu, ORTAK_DIR / "dem")
    kaynaklar = [rasterio.open(p) for p in paftalar]
    pay = 0.01
    mozaik, mozaik_tr = merge(kaynaklar, bounds=(kutu[0] - pay, kutu[1] - pay, kutu[2] + pay, kutu[3] + pay))
    kaynak_crs = kaynaklar[0].crs
    for k in kaynaklar:
        k.close()

    kb = kara.buffer(150).total_bounds   # kenar pikselleri için 150 m pay
    sol = np.floor(kb[0] / PIKSEL) * PIKSEL
    ust = np.ceil(kb[3] / PIKSEL) * PIKSEL
    genislik = int(np.ceil((kb[2] - sol) / PIKSEL))
    yukseklik = int(np.ceil((ust - kb[1]) / PIKSEL))
    tr = from_origin(sol, ust, PIKSEL, PIKSEL)
    z = np.full((yukseklik, genislik), np.nan, dtype="float32")
    reproject(source=mozaik[0], destination=z, src_transform=mozaik_tr, src_crs=kaynak_crs,
              dst_transform=tr, dst_crs=crs, resampling=Resampling.bilinear, dst_nodata=np.nan)

    kara_maske = geometry_mask(kara.geometry, out_shape=z.shape, transform=tr, invert=True)
    egim, baki = egim_baki(z, PIKSEL)
    hedef = islenmis_dizini(il)
    hedef.mkdir(parents=True, exist_ok=True)
    kaydet(hedef / "dem.tif", np.where(kara_maske, z, np.nan), tr, crs)
    kaydet(hedef / "egim.tif", np.where(kara_maske, np.tan(np.radians(egim)) * 100, np.nan), tr, crs)   # yüzde
    kaydet(hedef / "baki.tif", np.where(kara_maske, baki, np.nan), tr, crs)
    print(f"  ızgara {genislik} × {yukseklik} (genişlik × yükseklik, {PIKSEL} m), {kara_maske.sum():,} kara pikseli")


# --------------------------------------------------------------------------------------
# 4. Mesafeler ve hastaneye sürüş süresi (notebook 03)
# --------------------------------------------------------------------------------------
def _izgara(il):
    z, profil = oku(islenmis_dizini(il) / "dem.tif")
    return z, profil["transform"], ~np.isnan(z)


def _mesafe(geometriler, shape, tr, kara, pay_piksel: int = 0) -> np.ndarray:
    """Geometrilere her pikselden Öklid mesafe (m). Kara dışı NaN.
    pay_piksel > 0 ise ızgara her yönde genişletilir: ızgaranın hemen dışındaki nesneler de sayılır."""
    geometriler = [g for g in geometriler if g is not None and not g.is_empty]
    if not geometriler:
        sonuc = np.full(shape, UZAK, dtype="float32")
    else:
        p = pay_piksel
        tr_genis = tr @ Affine.translation(-p, -p)
        hedef = rasterize(((g, 1) for g in geometriler), out_shape=(shape[0] + 2 * p, shape[1] + 2 * p),
                          transform=tr_genis, fill=0, dtype="uint8")
        if not hedef.any():
            sonuc = np.full(shape, UZAK, dtype="float32")
        else:
            sonuc = ndimage.distance_transform_edt(hedef == 0, sampling=tr.a)
            sonuc = sonuc[p:p + shape[0], p:p + shape[1]].astype("float32")
    sonuc[~kara] = np.nan
    return sonuc


def mesafe(il: str):
    ox = _osm()
    import networkx as nx
    from scipy.spatial import cKDTree
    crs = metrik_crs(il)
    z, tr, kara = _izgara(il)
    v = _vektor_dosyasi(il)
    yollar = gpd.read_file(v, layer="yollar")
    hizmetler = gpd.read_file(v, layer="hizmetler")
    yerlesimler = gpd.read_file(v, layer="yerlesimler")
    kara_gdf = gpd.read_file(v, layer="kara")

    def m(gdf):
        return _mesafe(gdf.geometry, z.shape, tr, kara)

    merkezler = yerlesimler[yerlesimler["place"].isin(["city", "town"])]
    mesafeler = {
        "yol": m(yollar),
        "arter": m(yollar[yollar["sinif"].isin(["motorway", "trunk", "primary"])]),
        "egitim": m(hizmetler[hizmetler["kategori"] == "egitim"]),
        "saglik": m(hizmetler[hizmetler["kategori"] == "saglik"]),
        "market": m(hizmetler[hizmetler["kategori"] == "market"]),
        "merkez": m(merkezler),
    }

    # Hastaneye yol ağı üzerinden sürüş süresi
    graf_dosyasi = islenmis_dizini(il) / "yol_agi.graphml"
    if graf_dosyasi.exists():
        G = ox.load_graphml(graf_dosyasi)
    else:
        sorgu = kara_gdf.buffer(3000).simplify(300).to_crs(CRS_GEO).iloc[0]   # sınır ötesi yolları da al
        G = ox.graph_from_polygon(sorgu, network_type="drive")
        G = ox.add_edge_speeds(G)
        G = ox.add_edge_travel_times(G)
        ox.save_graphml(G, graf_dosyasi)
    G = ox.project_graph(G, to_crs=crs)
    dugumler, _ = ox.graph_to_gdfs(G)
    hastaneler = hizmetler[hizmetler["tur"] == "hospital"]
    if hastaneler.empty:
        raise RuntimeError(f"{il}: OSM'de hastane yok, sürüş süresi hesaplanamıyor")
    kaynak = set(ox.distance.nearest_nodes(G, hastaneler.geometry.x, hastaneler.geometry.y))
    sure_sn = nx.multi_source_dijkstra_path_length(G.reverse(copy=False), kaynak, weight="travel_time")
    dugumler["hastane_dk"] = dugumler.index.map(sure_sn).astype(float) / 60
    ulasilan = dugumler[np.isfinite(dugumler["hastane_dk"])]
    agac = cKDTree(np.c_[ulasilan.geometry.x, ulasilan.geometry.y])
    satir, sutun = np.nonzero(kara)
    x = tr.c + (sutun + 0.5) * tr.a
    y = tr.f + (satir + 0.5) * tr.e
    erisim_m, en_yakin = agac.query(np.c_[x, y])
    sure = np.full(z.shape, np.nan, dtype="float32")
    sure[satir, sutun] = ulasilan["hastane_dk"].to_numpy()[en_yakin] + erisim_m / ERISIM_HIZI / 60

    hedef = islenmis_dizini(il)
    for ad, dizi in mesafeler.items():
        kaydet(hedef / f"mesafe_{ad}.tif", dizi, tr, crs)
    kaydet(hedef / "sure_hastane.tif", sure, tr, crs)
    print(f"  {len(hastaneler)} hastane, {len(dugumler):,} yol düğümü, medyan sürüş "
          f"{np.nanmedian(sure):.0f} dk")


# --------------------------------------------------------------------------------------
# 5. Arazi örtüsü, risk ve kısıtlar (notebook 04)
# --------------------------------------------------------------------------------------
def wc_paftalari(kutu) -> list[str]:
    """WorldCover 3°×3°'lik paftaları: adı sol alt köşe, ör. N39E027, Batı Yarıküre'de N36W078."""
    w, s, e, n = kutu
    return [f"{'N' if enlem >= 0 else 'S'}{abs(enlem):02d}{'E' if boylam >= 0 else 'W'}{abs(boylam):03d}"
            for enlem in range(math.floor(s / 3) * 3, math.ceil(n / 3) * 3, 3)
            for boylam in range(math.floor(w / 3) * 3, math.ceil(e / 3) * 3, 3)]


def arazi_ortusu(kutu, shape, tr, crs) -> np.ndarray:
    arazi = np.zeros(shape, dtype="uint8")
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        for pafta in wc_paftalari(kutu):
            with rasterio.open("/vsicurl/" + WC_URL.format(pafta)) as src:
                pencere = from_bounds(kutu[0] - 0.01, kutu[1] - 0.01, kutu[2] + 0.01, kutu[3] + 0.01, src.transform)
                pencere = pencere.round_offsets().round_lengths().intersection(Window(0, 0, src.width, src.height))
                veri = src.read(1, window=pencere)
                parca = np.zeros(shape, dtype="uint8")
                reproject(veri, parca, src_transform=src.window_transform(pencere), src_crs=src.crs,
                          dst_transform=tr, dst_crs=crs, resampling=Resampling.mode, src_nodata=0, dst_nodata=0)
                arazi = np.where(arazi == 0, parca, arazi)
    return arazi


def faylar(kutu, crs) -> gpd.GeoDataFrame:
    dosya = ORTAK_DIR / "faylar" / "gem_active_faults.geojson"
    if not dosya.exists():
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_bytes(requests.get(FAY_URL, timeout=120).content)
    f = gpd.read_file(dosya, bbox=tuple(np.asarray(kutu) + np.array([-0.5, -0.5, 0.5, 0.5]))).to_crs(crs)
    if f.empty:                                  # çevrede diri fay yok (ör. ABD doğu kıyısı)
        return gpd.GeoDataFrame(columns=["slip_type", "kayma_mm_yil", "geometry"], geometry="geometry", crs=crs)
    f["kayma_mm_yil"] = pd.to_numeric(f["net_slip_rate"].str.strip("()").str.split(",").str[0], errors="coerce")
    return f


def agac_tarimi(arazi: np.ndarray, z: np.ndarray, en_yuksek: float) -> np.ndarray:
    """en_yuksek metrenin altındaki ağaç örtüsü (10) → ağaç tarımı (41).

    Karadeniz'de fındık ve çay bahçeleri WorldCover'da ağaç örtüsü görünüyor. Trabzon'da OSM'deki tarım alanlarında
    kalan ağaç örtüsünün %95'i 800 m'nin altında, bütün ağaç örtüsünün ise yarısı. Kaba bir ayrım: Alçaktaki
    gerçek ormanlar da ağaç tarımı sayılıyor (bkz. docs/13).
    """
    arazi = arazi.copy()
    arazi[(arazi == 10) & (z < en_yuksek)] = 41
    return arazi


def seralar(kara_gdf: gpd.GeoDataFrame, crs) -> gpd.GeoDataFrame:
    """OSM sera alanları ve sera binaları (landuse=greenhouse_horticulture, building=greenhouse)."""
    ox = _osm()
    from osmnx._errors import InsufficientResponseError
    try:
        f = ox.features_from_polygon(_sorgu_alani(kara_gdf), {"landuse": "greenhouse_horticulture",
                                                              "building": "greenhouse"}).to_crs(crs)
    except InsufficientResponseError:
        return gpd.GeoDataFrame(geometry=[], crs=crs)
    return f[f.geom_type.isin(["Polygon", "MultiPolygon"])][["geometry"]].reset_index(drop=True)


def ortu_alti_tarim(arazi: np.ndarray, sera: gpd.GeoDataFrame, tr) -> np.ndarray:
    """OSM seralarının içindeki pikseller (su hariç) → örtü altı tarım (42).

    WorldCover seraların ~%73'ünü yapılaşmış alan (50) sayıyor: Plastik ve cam örtü uydudan çatı gibi görünüyor
    (Antalya, bkz. docs/16). OSM'de kayıtlı olmayan seralar yapı olarak kalır.
    """
    arazi = arazi.copy()
    if len(sera):
        m = rasterize(((g, 1) for g in sera.geometry), out_shape=arazi.shape, transform=tr, fill=0, dtype="uint8") == 1
        arazi[m & (arazi != 0) & ~np.isin(arazi, [80, 90])] = 42
    return arazi


def fema_bolgeleri(kara_gdf: gpd.GeoDataFrame, il: str) -> gpd.GeoDataFrame:
    """FEMA taşkın bölgeleri (yalnızca tehlikeli olanlar: 100 ve 500 yıllık, kıyı dalga bölgesi).

    Sınıf: 1 = %0,2 yıllık (500 yıllık, X gölgeli), 2 = %1 yıllık (100 yıllık: A, AE, AH, AO), 3 = VE (kıyı, dalga).
    İndirilen poligonlar data/ortak/fema/<il>.gpkg'de saklanır (servis "emekliye ayrılıyor" olarak işaretli).
    """
    dosya = ORTAK_DIR / "fema" / f"{il}.gpkg"
    if not dosya.exists():
        w, s, e, n = kara_gdf.to_crs(CRS_GEO).total_bounds
        parcalar, ofset = [], 0
        while True:
            # 500 yıllık: X bölgesi, alt türü "0.2 Percent Annual Chance ..." ya da "0.2pct ..."
            q = {"where": "SFHA_TF = 'T' OR (FLD_ZONE = 'X' AND ZONE_SUBTY LIKE '0.2%')",
                 "geometry": f"{w},{s},{e},{n}",
                 "geometryType": "esriGeometryEnvelope", "inSR": 4326, "outSR": 4326,
                 "spatialRel": "esriSpatialRelIntersects", "outFields": "FLD_ZONE,ZONE_SUBTY,SFHA_TF",
                 "resultOffset": ofset, "resultRecordCount": 500, "f": "geojson"}
            r = requests.get(FEMA_URL, params=q, timeout=300)
            r.raise_for_status()
            ozellikler = r.json().get("features", [])   # GDAL'ın GeoJSON sürücüsü ArcGIS sayfalamasını URL sanıyor
            if not ozellikler:
                break
            parca = gpd.GeoDataFrame.from_features(ozellikler, crs=CRS_GEO)
            parcalar.append(parca)
            ofset += len(parca)
        f = pd.concat(parcalar, ignore_index=True) if parcalar else gpd.GeoDataFrame(geometry=[], crs=CRS_GEO)
        dosya.parent.mkdir(parents=True, exist_ok=True)
        f.to_file(dosya, driver="GPKG")
    f = gpd.read_file(dosya)
    bolge = f["FLD_ZONE"].fillna("")
    f["sinif"] = np.select([bolge.str.startswith("V"), f["SFHA_TF"] == "T"], [3, 2], default=1)
    return f.to_crs(kara_gdf.crs)[["FLD_ZONE", "ZONE_SUBTY", "sinif", "geometry"]]


def fema_rasteri(f: gpd.GeoDataFrame, shape, tr, kara) -> np.ndarray:
    """Piksel başına en tehlikeli sınıf (0 = taşkın bölgesi dışında). Kara dışı 255."""
    sonuc = np.zeros(shape, dtype="uint8")
    for sinif in (1, 2, 3):   # tehlikelisi sonra yazılır, baskın gelir
        geom = f.geometry[f["sinif"] == sinif]
        if len(geom):
            m = rasterize(((g, 1) for g in geom), out_shape=shape, transform=tr, fill=0, dtype="uint8") == 1
            sonuc[m] = sinif
    return np.where(kara, sonuc, 255).astype("uint8")


def heyelan(shape, tr, crs, kara) -> np.ndarray:
    """NASA LHASA küresel heyelan duyarlılık haritası (Stanley ve Kirschbaum 2017, 2023 sürümü, ~1 km).

    Sınıflar 1 çok düşük … 5 çok yüksek. Eğim, litoloji, fay yoğunluğu, yol kesimi ve orman kaybından türetilmiş.
    30 m ızgaraya çift doğrusal (bilinear) yeniden örneklenir: 1 km'lik blok sınırlarında ani sıçrama olmasın.
    """
    dosya = ORTAK_DIR / "heyelan" / "nasa_lhasa_duyarlilik.tif"
    if not dosya.exists():
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_bytes(requests.get(LHASA_URL, timeout=600).content)
    sonuc = np.full(shape, np.nan, dtype="float32")
    with rasterio.open(dosya) as src:
        reproject(rasterio.band(src, 1), sonuc, dst_transform=tr, dst_crs=crs, resampling=Resampling.bilinear,
                  src_nodata=src.nodata, dst_nodata=np.nan)
    sonuc = np.where((sonuc >= 1) & kara, sonuc, np.nan)   # 0: su / veri yok
    if np.isnan(sonuc[kara]).any():                      # kıyıda 1 km'lik hücre denize taşmış olabilir: en yakınla doldur
        bos = np.isnan(sonuc)
        _, (si, sj) = ndimage.distance_transform_edt(bos, return_indices=True)
        sonuc = np.where(kara, sonuc[si, sj], np.nan)
    return sonuc.astype("float32")


def risk(il: str):
    ox = _osm()
    from osmnx._errors import InsufficientResponseError
    crs = metrik_crs(il)
    z, tr, kara = _izgara(il)
    v = _vektor_dosyasi(il)
    kara_gdf = gpd.read_file(v, layer="kara")
    akarsular = gpd.read_file(v, layer="akarsular")
    kutu = kara_gdf.to_crs(CRS_GEO).total_bounds

    arazi = arazi_ortusu(kutu, z.shape, tr, crs)
    arazi[~kara] = 0
    model = il_bilgisi(il).model
    if model.get("agac_tarimi_en_yuksek"):
        arazi = agac_tarimi(arazi, z, model["agac_tarimi_en_yuksek"])
    if model.get("sera"):
        sera = seralar(kara_gdf, crs)
        arazi = ortu_alti_tarim(arazi, sera, tr)
        sera.to_file(v, layer="seralar", driver="GPKG")
        print(f"  {len(sera):,} sera poligonu, örtü altı tarım {np.sum(arazi == 42) * tr.a ** 2 / 1e6:,.0f} km²")

    fay = faylar(kutu, crs)
    mesafe_fay = _mesafe(fay.geometry, z.shape, tr, kara, pay_piksel=FAY_PAYI // PIKSEL)

    dere = rasterize(((g, 1) for g in akarsular.geometry), out_shape=z.shape, transform=tr, fill=0, dtype="uint8")
    dere = (dere == 1) & kara
    if dere.any():
        mesafe_akarsu, (si, sj) = ndimage.distance_transform_edt(~dere, sampling=tr.a, return_indices=True)
        mesafe_akarsu = mesafe_akarsu.astype("float32")
        hand = np.clip(z - z[si, sj], 0, None).astype("float32")
    else:
        mesafe_akarsu = np.full(z.shape, UZAK, dtype="float32")
        hand = np.full(z.shape, 100.0, dtype="float32")
    mesafe_akarsu[~kara] = np.nan
    hand[~kara] = np.nan

    il_sinir = gpd.read_file(_sinir_dosyasi(il), layer="il_sinir_osm").to_crs(crs)
    deniz = rasterize(((g, 1) for g in il_sinir.geometry), out_shape=z.shape, transform=tr, fill=0, dtype="uint8")
    deniz = (deniz == 1) & ~kara
    if il_sinir.union_all().difference(kara_gdf.union_all()).area < 1e6:   # denize kıyısı yok
        deniz[:] = False
    if model.get("kiyi_su"):   # kıyı kuralı nehir ve göl kıyısını da kapsıyor (ör. Chesapeake): bütün su yüzeyleri
        deniz |= np.isin(arazi, [80])
    mesafe_kiyi = (ndimage.distance_transform_edt(~deniz, sampling=tr.a).astype("float32") if deniz.any()
                   else np.full(z.shape, UZAK, dtype="float32"))
    mesafe_kiyi[~kara] = np.nan

    try:
        korunan = ox.features_from_polygon(_sorgu_alani(kara_gdf), {"boundary": ["protected_area", "national_park"],
                                                                    "leisure": "nature_reserve"}).to_crs(crs)
        korunan = korunan[korunan.geom_type.isin(["Polygon", "MultiPolygon"])]
        korunan = korunan.reindex(columns=["name", "protection_title", "geometry"])
        korunan = korunan[~korunan["protection_title"].fillna("").str.contains("Özel Çevre Koruma")]
    except InsufficientResponseError:          # ilde OSM'de korunan alan yok
        korunan = gpd.GeoDataFrame(columns=["name", "protection_title", "geometry"], geometry="geometry", crs=crs)
    korunan_r = (rasterize(((g, 1) for g in korunan.geometry), out_shape=z.shape, transform=tr, fill=0,
                           dtype="uint8") == 1) if len(korunan) else np.zeros(z.shape, bool)
    # OSM'de korunan alan olarak etiketlenmemiş tarihi bölgeler (ör. Colonial Williamsburg: tourism=museum)
    tarihi_r = np.zeros(z.shape, bool)
    if model.get("tarihi_alanlar"):
        tarihi = ox.geocode_to_gdf(model["tarihi_alanlar"], by_osmid=True).to_crs(crs)
        tarihi = gpd.GeoDataFrame({"name": tarihi["name"], "protection_title": "tarihi bölge"},
                                  geometry=tarihi.geometry, crs=crs)
        tarihi_r = rasterize(((g, 1) for g in tarihi.geometry), out_shape=z.shape, transform=tr, fill=0,
                             dtype="uint8") == 1
        korunan = pd.concat([korunan, tarihi], ignore_index=True)
        print(f"  tarihi bölge: {', '.join(tarihi['name'])} ({np.sum(tarihi_r & kara) * tr.a ** 2 / 1e6:.2f} km²)")

    kisit = np.zeros(z.shape, dtype="uint8")
    kisit[(mesafe_kiyi <= model.get("kiyi_tampon", 50)) & kara] = 3   # Türkiye: Kıyı Kanunu 50 m
    kisit[korunan_r & kara] = 2
    kisit[tarihi_r & kara] = 4
    kisit[np.isin(arazi, [80, 90])] = 1   # en son yazılan baskın gelir

    hedef = islenmis_dizini(il)
    kaydet(hedef / "arazi_ortusu.tif", arazi, tr, crs, nodata=0, dtype="uint8")
    kaydet(hedef / "kisit.tif", np.where(kara, kisit, 255), tr, crs, nodata=255, dtype="uint8")
    kaydet(hedef / "mesafe_fay.tif", mesafe_fay, tr, crs)
    kaydet(hedef / "mesafe_akarsu.tif", mesafe_akarsu, tr, crs)
    kaydet(hedef / "hand.tif", hand, tr, crs)
    kaydet(hedef / "mesafe_kiyi.tif", mesafe_kiyi, tr, crs)
    if model.get("heyelan"):
        kaydet(hedef / "heyelan.tif", heyelan(z.shape, tr, crs, kara), tr, crs)
    if model.get("taskin") == "fema":
        fema = fema_bolgeleri(kara_gdf, il)
        fema.to_file(v, layer="fema_taskin", driver="GPKG")
        fr = fema_rasteri(fema, z.shape, tr, kara)
        kaydet(hedef / "taskin_fema.tif", fr, tr, crs, nodata=255, dtype="uint8")
        print(f"  FEMA: {len(fema):,} taşkın poligonu, kara alanının "
              + ", ".join(f"%{np.mean(fr[kara] == s) * 100:.1f}'i {ad}" for s, ad in
                          [(2, "100 yıllık"), (3, "kıyı dalga (VE)"), (1, "500 yıllık")]))
    fay[["slip_type", "kayma_mm_yil", "geometry"]].to_file(v, layer="faylar", driver="GPKG")
    korunan.to_file(v, layer="korunan_alanlar", driver="GPKG")
    pk = tr.a ** 2 / 1e6
    print(f"  {len(fay)} fay parçası (faya ≤2 km: {np.sum(mesafe_fay <= 2000) * pk:,.0f} km²), "
          f"kısıtlı {np.sum(kisit > 0) * pk:,.0f} km², kıyı {'var' if deniz.any() else 'yok'}")
