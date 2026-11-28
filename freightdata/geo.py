"""Geography helpers: distances, metro areas, sun position."""

import math
from datetime import datetime

# (name, lat, lon, radius_km). Cameras inside a radius are "metro" (commuter
# traffic dominates); the rest are "rural" (long-haul freight dominates).
METROS = [
    ("seattle", 47.61, -122.33, 35), ("tacoma", 47.25, -122.44, 15),
    ("portland", 45.52, -122.68, 30), ("spokane", 47.66, -117.43, 15),
    ("salem", 44.94, -123.03, 10), ("eugene", 44.05, -123.09, 12),
    ("medford", 42.33, -122.87, 10),
    ("sacramento", 38.58, -121.49, 25), ("sf_bay", 37.77, -122.42, 40),
    ("san_jose", 37.34, -121.89, 20), ("fresno", 36.74, -119.79, 15),
    ("bakersfield", 35.37, -119.02, 12), ("los_angeles", 34.05, -118.24, 45),
    ("inland_empire", 34.06, -117.35, 25), ("san_diego", 32.72, -117.16, 22),
]

# Freight hot spots get their own segment because they measure something
# specific (container drayage, cross-border trade).
HOTSPOTS = [
    ("port_la_lb", 33.77, -118.22, 9),
    ("border_otay_mesa", 32.56, -116.95, 6),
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
