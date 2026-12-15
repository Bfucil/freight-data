# freight-data

[![On GitHub's Eye View](https://img.shields.io/badge/on-GitHub's_Eye_View-39d0ff)](https://johnnythetank.github.io/githubs-eye-view/#layers=highway-truck-counts,us-border-wait-trucks)

Hourly, automated counts of trucks and cars on about 2,650 public highway
cameras across 13 US states plus New England, and commercial truck wait times at US land
border crossings.
It runs on GitHub Actions and needs no server.

**Only counts are stored.** Camera images are downloaded, analysed in memory and
thrown away.

## What's collected

| Dataset | Folder | Frequency | Contents |
|---|---|---|---|
| Camera counts | `data/counts/YYYY/MM/DATE.csv` | Hourly, daylight only | Per camera: cars, trucks, confident trucks (`trucks_conf50`), buses, motorcycles |
| Truck boxes | `data/boxes/YYYY/MM/DATE.jsonl` | Hourly | Position and size of each detected truck (for filtering parked objects and trailer-type analysis) |
| Border waits | `data/border/YYYY/MM/DATE.csv` | Hourly | Commercial lanes at every US land crossing: status, delay minutes, lanes open |
| Run log | `data/runs/YYYY/MM/DATE.csv` | Hourly | Cameras in daylight, fetched, new frames, runtime |

Cameras (`config/cameras.json`) come from the transport departments' own
catalogs: CA, WA, OR, TX, IA, GA, FL, AZ, NV, ID, LA, PA, CT and New England.
They're filtered to interstates (plus key freight routes), thinned to one camera
per 4 km of each route, and capped per state so the national picture isn't
dominated by one state. Each camera is tagged with `state`, `region` and `segment`:

- `rural`: long-haul freight dominates
- `metro`: commuter baseline (capped at 10 per metro area)
- `port`: LA/Long Beach, Houston, Savannah, Jacksonville approaches
- `border`: Laredo, El Paso, Otay Mesa, Nogales commercial crossings

Rebuild the list with `python scripts/select_cameras.py`.

## How detection works

A pretrained YOLOv8s model counts COCO classes car, truck, bus and motorcycle.
The `truck` class also includes vans and pickups. `trucks_conf50` (confidence
0.5 or higher) skews towards semis. Frames that haven't changed since the last
run are skipped, and only cameras with the sun at least 5° above the horizon
are processed.

## Run locally

```
pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
pip install -r requirements.txt
python scripts/collect_border.py
python scripts/collect_cameras.py --ignore-sun --limit 40 --dry-run   # quick test
```

## Sources and credits

- California Department of Transportation (Caltrans), CCTV camera data
- Washington State Department of Transportation (WSDOT), traveler cameras
- Oregon Department of Transportation: camera courtesy of ODOT (TripCheck). The
  camera inventory comes via the MIT-licensed
  [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view) catalog.
- Texas Department of Transportation (TxDOT), ITS camera snapshots
- Iowa Department of Transportation, traffic cameras (open data, CC BY 4.0)
- 511 traveller information systems of Georgia, Florida, Arizona, Nevada, Idaho,
  Louisiana, Pennsylvania, Connecticut and New England (Vermont, New Hampshire,
  Maine)
- U.S. Customs and Border Protection, Border Wait Times (public domain)

Derived counts in `data/` are published for research. Check each agency's terms
before any commercial use of their imagery.
