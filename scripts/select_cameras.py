"""Build config/cameras.json from transport departments' own camera catalogs.

Re-run occasionally (monthly) to pick up new or retired cameras:

    python scripts/select_cameras.py

Selection rules:
  * interstates only (plus any road inside a port/border hot spot)
  * rural cameras thinned to one per RURAL_SPACING_KM along each route, then
    capped per state so no single state dominates the national picture
  * metro (commuter-baseline) cameras capped per metro area
"""

import hashlib
import json
import random
import re
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from freightdata.frames import txdot_url  # noqa: E402
from freightdata.geo import (km_between, mercator_to_latlon, region_for,  # noqa: E402
                             segment_for)
from freightdata.net import get_json  # noqa: E402

OUT = ROOT / "config" / "cameras.json"
METRO_CAP = 10           # commuter-baseline cameras per metro area
RURAL_SPACING_KM = 4     # minimum spacing between rural cameras on one route
RURAL_CAP_PER_STATE = 220

ROUTE_RE = re.compile(r"\b(?:I|IH)[- ]?(\d{1,3})\b")

# Extra non-interstate freight routes worth keeping everywhere.
EXTRA_ROUTES = {"SR-99", "SR-58", "SR-60", "SR-91", "SR-905", "SR-47", "SR-103",
                "US-59", "SR-167", "SR-509", "SR-18"}

ATIS_511 = {  # state: host (all run the same "511" platform)
    "GA": "511ga.org", "FL": "fl511.com", "AZ": "www.az511.gov",
    "NV": "www.nvroads.com", "ID": "511.idaho.gov", "LA": "511la.org",
    "PA": "www.511pa.com", "CT": "ctroads.org", "NE511": "newengland511.org",
}
TXDOT_DISTRICTS = ["LRD", "ELP", "SAT", "AUS", "DAL", "FTW", "HOU", "AMA",
                   "WAC", "ABL", "ODA", "BMT", "TYL"]
CALTRANS_ROUTES = {"I-5", "I-8", "I-10", "I-15", "I-40", "I-80", "I-205",
                   "I-580", "I-605", "I-710"} | EXTRA_ROUTES


def norm_route(text):
    m = ROUTE_RE.search(text or "")
    return f"I-{int(m.group(1))}" if m else ""


def cam(cid, state, provider, route, name, lat, lon, url):
    return {"id": cid, "state": state, "provider": provider, "route": route,
            "name": (name or "").strip(), "lat": round(float(lat), 5),
            "lon": round(float(lon), 5), "url": url}


# ---------------------------------------------------------------- providers

def caltrans():
    out = []
    for d in range(1, 13):
        url = f"https://cwwp2.dot.ca.gov/data/d{d}/cctv/cctvStatusD{d:02d}.json"
        try:
            rows = get_json(url)["data"]
        except Exception as e:
            print(f"  caltrans d{d}: {e}")
            continue
        for row in rows:
            c = row["cctv"]
            loc, img = c["location"], c["imageData"]["static"]
            route = (loc.get("route") or "").strip()
            if c.get("inService") != "true" or not img.get("currentImageURL"):
                continue
            if route not in CALTRANS_ROUTES:
                route = ""  # may still qualify inside a hot spot
            out.append(cam(f"ca-d{d}-{c['index']}", "CA", "caltrans", route,
                           loc.get("locationName"), loc["latitude"], loc["longitude"],
                           img["currentImageURL"]))
    return out


def wsdot():
    out = []
    data = get_json("https://data.wsdot.wa.gov/travelcenter/Cameras.json")
    for f in data["features"]:
        a = f["attributes"]
        title = a.get("CameraTitle") or ""
        m = re.match(r"(SR|US) (\d+)", title)
        route = norm_route(title) or (f"{m.group(1)}-{m.group(2)}" if m else "")
        if not a.get("ImageURL"):
            continue
        lat, lon = mercator_to_latlon(f["geometry"]["x"], f["geometry"]["y"])
        out.append(cam(f"wa-{a['CameraID']}", "WA", "wsdot", route, title, lat, lon,
                       a["ImageURL"]))
    return out


def oregon():
    src = json.loads((ROOT / "config" / "oregon_tripcheck.json").read_text())
    return [cam(c["id"].replace("world-or-", "or-"), "OR", "odot", norm_route(c["name"]),
                c["name"], c["lat"], c["lon"], c["url"]) for c in src["cameras"]]


def txdot():
    out = []
    for d in TXDOT_DISTRICTS:
        try:
            data = get_json("https://its.txdot.gov/its/DistrictIts/"
                            f"GetCctvStatusListByDistrict?districtCode={d}")
        except Exception as e:
            print(f"  txdot {d}: {e}")
            continue
        seen = set()
        for rows in (data.get("roadwayCctvStatuses") or {}).values():
            for r in rows if isinstance(rows, list) else []:
                icd = (r.get("icd_Id") or "").strip()
                lat, lon = r.get("latitude"), r.get("longitude")
                if (r.get("statusDescription") != "Device Online" or r.get("hasSnapshot") is False
                        or not icd or icd in seen or not isinstance(lat, float)):
                    continue
                seen.add(icd)
                name = r.get("name") or icd
                stable = hashlib.md5(icd.encode()).hexdigest()[:10]
                out.append(cam(f"tx-{d.lower()}-{stable}", "TX",
                               "txdot", norm_route(name), name, lat, lon, txdot_url(d, icd)))
        time.sleep(0.5)
    return out


def atis_511(state, host):
    out, start = [], 0
    while True:
        q = urllib.parse.quote(json.dumps({"columns": [], "start": start, "length": 100}))
        try:
            d = get_json(f"https://{host}/List/GetData/Cameras?query={q}")
        except Exception as e:
            print(f"  {state} {host}: {e}")
            break
        rows = d.get("data") or []
        for r in rows:
            imgs = [i for i in r.get("images") or []
                    if i.get("imageUrl") and not i.get("disabled") and not i.get("blocked")]
            wkt = ((r.get("latLng") or {}).get("geography") or {}).get("wellKnownText", "")
            m = re.match(r"POINT \(([-\d.]+) ([-\d.]+)\)", wkt)
            if not imgs or not m:
                continue
            name = r.get("location") or imgs[0].get("description") or ""
            route = norm_route(r.get("roadway") or "") or norm_route(name)
            out.append(cam(f"{state.lower()}-{r['id']}", state, f"511-{state.lower()}",
                           route, name, m.group(2), m.group(1),
                           f"https://{host}{imgs[0]['imageUrl']}"))
        start += len(rows)
        if not rows or start >= d.get("recordsTotal", 0):
            break
        time.sleep(0.3)
    return out


def iowa():
    out, offset = [], 0
    base = ("https://services.arcgis.com/8lRhdTsQyJpO52F1/arcgis/rest/services/"
            "Traffic_Cameras_View/FeatureServer/0/query")
    while True:
        q = urllib.parse.urlencode({"where": "1=1", "outFields": "*", "outSR": 4326,
                                    "resultOffset": offset, "resultRecordCount": 1000,
                                    "f": "json"})
        d = get_json(f"{base}?{q}")
        feats = d.get("features") or []
        for f in feats:
            a, g = f["attributes"], f.get("geometry") or {}
            if not a.get("ImageURL") or "x" not in g:
                continue
            out.append(cam(f"ia-{a['device_id']}", "IA", "iowadot",
                           norm_route(a.get("Route") or ""), a.get("Desc_"),
                           g["y"], g["x"], a["ImageURL"]))
        offset += len(feats)
        if not feats or not d.get("exceededTransferLimit"):
            break
    return out


# ---------------------------------------------------------------- selection

def thin(cams, spacing_km):
    """Keep cameras at least spacing_km apart along each (state, route)."""
    kept = []
    by_route = defaultdict(list)
    for c in cams:
        by_route[(c["state"], c["route"])].append(c)
    for group in by_route.values():
        group.sort(key=lambda c: (c["lat"], c["lon"]))
        chosen = []
        for c in group:
            if all(km_between(c["lat"], c["lon"], k["lat"], k["lon"]) >= spacing_km
                   for k in chosen):
                chosen.append(c)
        kept += chosen
    return kept


def main():
    sources = [("CA", caltrans), ("WA", wsdot), ("OR", oregon), ("TX", txdot),
               ("IA", iowa)] + [(s, (lambda s=s, h=h: atis_511(s, h)))
                                for s, h in ATIS_511.items()]
    raw = []
    for state, fn in sources:
        try:
            got = fn()
        except Exception as e:
            print(f"  {state}: failed ({e})")
            got = []
        print(f"  {state:6} {len(got):5} cameras in catalog")
        raw += got

    seen, cams = set(), []
    for c in raw:
        if c["url"] in seen:
            continue
        seen.add(c["url"])
        c["segment"], c["area"] = segment_for(c["lat"], c["lon"])
        c["region"] = region_for(c["lat"], c["lon"])
        if c["segment"] in ("port", "border") or c["route"]:
            cams.append(c)

    hot = [c for c in cams if c["segment"] in ("port", "border")]
    metro = [c for c in cams if c["segment"] == "metro"]
    rural = thin([c for c in cams if c["segment"] == "rural"], RURAL_SPACING_KM)

    rng = random.Random(42)  # deterministic sampling
    rural_kept = []
    by_state = defaultdict(list)
    for c in rural:
        by_state[c["state"]].append(c)
    for group in by_state.values():
        rng.shuffle(group)
        rural_kept += group[:RURAL_CAP_PER_STATE]

    metro_kept = []
    by_metro = defaultdict(list)
    for c in metro:
        by_metro[c["area"]].append(c)
    for group in by_metro.values():
        rng.shuffle(group)
        metro_kept += group[:METRO_CAP]

    chosen = sorted(hot + rural_kept + metro_kept, key=lambda c: (c["state"], c["id"]))
    OUT.write_text(json.dumps(chosen, indent=1))
    print(f"\nselected {len(chosen)} cameras")
    print(" by state:  ", dict(Counter(c["state"] for c in chosen)))
    print(" by segment:", dict(Counter(c["segment"] for c in chosen)))
    print(" by region: ", dict(Counter(c["region"] for c in chosen)))
    print(" hot spots: ", dict(Counter(c["area"] for c in hot)))
    print(" top routes:", Counter(c["route"] for c in chosen).most_common(15))


if __name__ == "__main__":
    main()
