"""Geography helpers: distances, metro areas, freight hot spots, sun position."""

import math
from datetime import datetime

# (name, lat, lon, radius_km). Cameras inside a radius are "metro" (commuter
# traffic dominates); the rest are "rural" (long-haul freight dominates).
METROS = [
    # West
    ("seattle", 47.61, -122.33, 35), ("tacoma", 47.25, -122.44, 15),
    ("portland", 45.52, -122.68, 30), ("spokane", 47.66, -117.43, 15),
    ("salem", 44.94, -123.03, 10), ("eugene", 44.05, -123.09, 12),
    ("medford", 42.33, -122.87, 10), ("boise", 43.61, -116.20, 18),
    ("sacramento", 38.58, -121.49, 25), ("sf_bay", 37.77, -122.42, 40),
    ("san_jose", 37.34, -121.89, 20), ("fresno", 36.74, -119.79, 15),
    ("bakersfield", 35.37, -119.02, 12), ("los_angeles", 34.05, -118.24, 45),
    ("inland_empire", 34.06, -117.35, 25), ("san_diego", 32.72, -117.16, 22),
    ("las_vegas", 36.17, -115.14, 25), ("reno", 39.53, -119.81, 15),
    ("phoenix", 33.45, -112.07, 40), ("tucson", 32.22, -110.97, 20),
    # Texas and South
    ("dallas", 32.78, -96.80, 35), ("fort_worth", 32.75, -97.33, 25),
    ("houston", 29.76, -95.37, 40), ("san_antonio", 29.42, -98.49, 28),
    ("austin", 30.27, -97.74, 25), ("el_paso_city", 31.80, -106.40, 12),
    ("new_orleans", 29.95, -90.07, 25), ("baton_rouge", 30.45, -91.15, 15),
    ("shreveport", 32.52, -93.75, 12), ("atlanta", 33.75, -84.39, 40),
    ("jacksonville", 30.33, -81.66, 25), ("orlando", 28.54, -81.38, 30),
    ("tampa", 27.95, -82.46, 30), ("miami", 25.95, -80.25, 45),
    # Midwest and East
    ("des_moines", 41.59, -93.62, 15), ("pittsburgh", 40.44, -80.00, 22),
    ("philadelphia", 39.95, -75.17, 30), ("harrisburg", 40.27, -76.88, 12),
    ("hartford", 41.76, -72.67, 18), ("new_haven", 41.31, -72.92, 12),
    ("boston", 42.36, -71.06, 30), ("providence", 41.82, -71.41, 12),
]

# Freight hot spots get their own segment: each measures something specific
# (container drayage at ports, cross-border trade at land crossings).
HOTSPOTS = [
    ("port_la_lb", 33.77, -118.22, 9),
    ("port_houston", 29.72, -95.05, 12),
    ("port_savannah", 32.12, -81.15, 12),
    ("port_jacksonville", 30.40, -81.55, 10),
    ("border_otay_mesa", 32.56, -116.95, 6),
    ("border_laredo", 27.55, -99.48, 18),
    ("border_el_paso", 31.76, -106.42, 9),
    ("border_nogales", 31.34, -110.94, 8),
]


def km_between(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def segment_for(lat, lon):
    """Return (segment, area) for a camera location."""
    for name, a, b, r in HOTSPOTS:
        if km_between(lat, lon, a, b) <= r:
            return name.split("_", 1)[0], name  # "port" / "border"
    for name, a, b, r in METROS:
        if km_between(lat, lon, a, b) <= r:
            return "metro", name
    return "rural", ""


def region_for(lat, lon):
    """Coarse US freight region, used to balance the national index."""
    if lon < -114:
        return "west"
    if lon < -100:
        return "mountain"
    if lat < 37 and lon < -88:
        return "south_central"
    if lat < 37:
        return "southeast"
    if lon < -82:
        return "midwest"
    return "northeast"


def mercator_to_latlon(x, y):
    lon = x / 6378137.0 * 180 / math.pi
    lat = math.degrees(2 * math.atan(math.exp(y / 6378137.0)) - math.pi / 2)
    return lat, lon


def sun_elevation(lat, lon, when: datetime):
    """Approximate solar elevation in degrees (UTC datetime, ~1 degree accuracy)."""
    day = when.timetuple().tm_yday
    hours = when.hour + when.minute / 60
    decl = -23.44 * math.cos(math.radians(360 / 365 * (day + 10)))
    hour_angle = math.radians(15 * (hours + lon / 15 - 12))
    la, de = math.radians(lat), math.radians(decl)
    s = math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(hour_angle)
    return math.degrees(math.asin(s))
