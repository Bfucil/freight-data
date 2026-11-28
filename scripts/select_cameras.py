"""Build config/cameras.json from the transport departments' own catalogs.

Re-run occasionally (monthly) to pick up new or retired cameras:

    python scripts/select_cameras.py
"""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from freightdata.geo import mercator_to_latlon, segment_for  # noqa: E402
from freightdata.net import get_json  # noqa: E402

OUT = ROOT / "config" / "cameras.json"
METRO_CAP = 12  # commuter-baseline cameras kept per metro area

CALTRANS_ROUTES = {
    "I-5", "I-8", "I-10", "I-15", "I-40", "I-80", "I-205", "I-580", "I-605",
    "I-710", "SR-47", "SR-58", "SR-60", "SR-91", "SR-99", "SR-103", "SR-152",
    "SR-905",
}
WSDOT_ROUTES = {"I-5", "I-82", "I-90", "I-405", "SR-18", "SR-167", "SR-509"}
OREGON_ROUTES = {"I-5", "I-82", "I-84"}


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
            if c.get("inService") != "true" or route not in CALTRANS_ROUTES:
                continue
            if not img.get("currentImageURL"):
                continue
            out.append({
                "id": f"ca-d{d}-{c['index']}", "provider": "caltrans", "route": route,
                "name": loc.get("locationName", ""), "lat": float(loc["latitude"]),
                "lon": float(loc["longitude"]), "url": img["currentImageURL"],
            })
    return out


def wsdot():
    out = []
    data = get_json("https://data.wsdot.wa.gov/travelcenter/Cameras.json")
    for f in data["features"]:
        a = f["attributes"]
        m = re.match(r"(I-\d+|SR \d+|US \d+)", a.get("CameraTitle") or "")
        route = m.group(1).replace(" ", "-") if m else ""
        if route not in WSDOT_ROUTES or not a.get("ImageURL"):
            continue
        lat, lon = mercator_to_latlon(f["geometry"]["x"], f["geometry"]["y"])
        out.append({
            "id": f"wa-{a['CameraID']}", "provider": "wsdot", "route": route,
            "name": a["CameraTitle"], "lat": round(lat, 5), "lon": round(lon, 5),
            "url": a["ImageURL"],
        })
    return out


def oregon():
    src = json.loads((ROOT / "config" / "oregon_tripcheck.json").read_text())
    out = []
    for c in src["cameras"]:
        m = re.search(r"\bI-(5|82|84)\b", c["name"])
        route = f"I-{m.group(1)}" if m else ""
        if route in OREGON_ROUTES:
            out.append({"id": c["id"].replace("world-or-", "or-"), "provider": "odot",
                        "route": route, "name": c["name"], "lat": c["lat"],
                        "lon": c["lon"], "url": c["url"]})
    return out


def main():
    cams = caltrans() + wsdot() + oregon()
    seen, unique = set(), []
    for c in cams:  # some partner cameras appear in two catalogs
        if c["url"] not in seen:
            seen.add(c["url"])
            unique.append(c)

    per_metro, chosen = defaultdict(int), []
    for c in unique:
        c["segment"], c["area"] = segment_for(c["lat"], c["lon"])
        if c["segment"] == "metro":
            per_metro[c["area"]] += 1
            if per_metro[c["area"]] > METRO_CAP:
                continue
        chosen.append(c)

    OUT.write_text(json.dumps(chosen, indent=1))
    print(f"selected {len(chosen)} cameras")
    print(" by provider:", dict(Counter(c["provider"] for c in chosen)))
    print(" by segment: ", dict(Counter(c["segment"] for c in chosen)))
    print(" top routes: ", Counter(c["route"] for c in chosen).most_common(12))


if __name__ == "__main__":
    main()
