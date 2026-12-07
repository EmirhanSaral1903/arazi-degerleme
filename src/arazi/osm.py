"""OpenStreetMap / osmnx ayarları.

Ana Overpass sunucusu (overpass-api.de) sık sık aşırı yüklenip 504 döndürüyor.
Notebook'ların başında `osm_ayarla()` çağırarak alternatif bir yansıya geçiyoruz.
"""
import osmnx as ox

OVERPASS_URL = "https://maps.mail.ru/osm/tools/overpass/api"


def osm_ayarla(overpass_url: str = OVERPASS_URL) -> None:
    ox.settings.overpass_url = overpass_url
    ox.settings.overpass_rate_limit = False  # yansıların çoğunda /status uç noktası yok
    ox.settings.requests_timeout = 180
    ox.settings.max_query_area_size = 50_000 * 1e6  # m²; il ölçeğinde tek sorgu (varsayılan 2.500 km² ile onlarca parçaya bölüyor)
    ox.settings.use_cache = True             # aynı sorgu tekrar indirilmez (./cache klasörü)
    ox.settings.log_console = False


def kara_alani(sinir):
    """İdari sınırdan denizde kalan kısmı (karasuları, körfez) çıkarır.

    OSM'de kıyı şehirlerinin idari sınırı karasularını da kapsar. Burada sınırı
    OSM kıyı çizgileriyle (natural=coastline) parçalara bölüyor ve kara olanları tutuyoruz.

    Kara/deniz ayrımı OSM kuralına dayanır: kıyı çizgisi yönünde ilerlerken
    **kara solda, deniz sağda** kalır.

    Parametre: EPSG:4326'da bir shapely Polygon/MultiPolygon.
    Dönüş: EPSG:4326'da kara poligonu.
    """
    import numpy as np
    from shapely import LineString, STRtree
    from shapely.ops import polygonize, unary_union

    w, s, e, n = sinir.bounds
    kiyi = ox.features_from_bbox((w - 0.02, s - 0.02, e + 0.02, n + 0.02), {"natural": "coastline"})
    kiyi = kiyi[kiyi.geom_type.isin(["LineString", "MultiLineString"])]
    if kiyi.empty:
        return sinir  # denize kıyısı yok

    # Kıyı çizgilerini tek tek segmentlere ayır (yön bilgisi korunur)
    segmentler = []
    for geom in kiyi.geometry:
        for cizgi in getattr(geom, "geoms", [geom]):
            c = np.asarray(cizgi.coords)
            segmentler += [LineString([a, b]) for a, b in zip(c[:-1], c[1:])]
    agac = STRtree(segmentler)

    def kara_mi(parca):
        p = parca.representative_point()
        (ax, ay), (bx, by) = segmentler[agac.nearest(p)].coords
        # Çapraz çarpım > 0 ise nokta segmentin solundadır, yani karadadır
        return (bx - ax) * (p.y - ay) - (by - ay) * (p.x - ax) > 0

    # Sınır + kıyı çizgileriyle kapalı alanları oluştur, sınır içindekileri al
    parcalar = polygonize(unary_union([*kiyi.geometry, sinir.boundary]))
    parcalar = [p for p in parcalar if sinir.contains(p.representative_point())]
    return unary_union([p for p in parcalar if kara_mi(p)])
