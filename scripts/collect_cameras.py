"""Hourly: count vehicles on every daylit camera in config/cameras.json.

Writes:
  data/counts/YYYY/MM/DATE.csv   one row per camera per new frame
  data/boxes/YYYY/MM/DATE.jsonl  truck box positions (to filter static objects later)
  data/runs/YYYY/MM/DATE.csv     one row per run (health monitoring)

Frames themselves are never stored.
"""

import hashlib
import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from freightdata.frames import fetch_frame  # noqa: E402
from freightdata.geo import sun_elevation  # noqa: E402
from freightdata.storage import append_csv, append_jsonl, load_state, save_state  # noqa: E402

DAYLIGHT_SUN_DEG = 5
COUNT_HEADER = ["ts_utc", "camera_id", "state", "region", "provider", "route",
                "segment", "area", "sun_deg", "cars", "trucks", "trucks_conf50",
                "buses", "motorcycles"]
RUN_HEADER = ["ts_utc", "cameras", "daylit", "fetched", "new_frames", "bad_images",
              "seconds"]


def fetch(cam):
    try:
        return cam, fetch_frame(cam["url"])
    except Exception:
        return cam, None


def main():
    import argparse

    from PIL import Image

    ap = argparse.ArgumentParser()
    ap.add_argument("--ignore-sun", action="store_true", help="test: include dark cameras")
    ap.add_argument("--limit", type=int, help="test: only the first N cameras")
    ap.add_argument("--dry-run", action="store_true", help="test: print, write nothing")
    args = ap.parse_args()

    t0 = time.time()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    cams = json.loads((ROOT / "config" / "cameras.json").read_text())
    if args.limit:
        cams = cams[:: max(1, len(cams) // args.limit)][: args.limit]
    for c in cams:
        c["sun"] = sun_elevation(c["lat"], c["lon"], now)
    daylit = [c for c in cams if args.ignore_sun or c["sun"] > DAYLIGHT_SUN_DEG]
    print(f"{now.isoformat()} {len(daylit)}/{len(cams)} cameras in daylight")

    hashes = {} if args.dry_run else load_state("frame_hashes", {})
    fetched = new = bad = 0
    batch = []
    if daylit:
        with ThreadPoolExecutor(16) as ex:
            for cam, body in ex.map(fetch, daylit):
                if not body:
                    continue
                fetched += 1
                h = hashlib.md5(body).hexdigest()
                if hashes.get(cam["id"]) == h:
                    continue  # camera hasn't refreshed since the last run
                try:
                    im = Image.open(io.BytesIO(body)).convert("RGB")
                except Exception:
                    bad += 1
                    continue
                hashes[cam["id"]] = h
                batch.append((cam, im))
        new = len(batch)

    if batch:
        from freightdata.detect import Detector

        det = Detector(ROOT / ".models")
        rows, box_records = [], []
        for (cam, im), (n, boxes) in zip(batch, det.count([im for _, im in batch])):
            rows.append([now.isoformat(), cam["id"], cam["state"], cam["region"],
                         cam["provider"], cam["route"], cam["segment"], cam["area"],
                         round(cam["sun"], 1), n["cars"], n["trucks"],
                         n["trucks_conf50"], n["buses"], n["motorcycles"]])
            if boxes:
                box_records.append({"ts": now.isoformat(), "camera_id": cam["id"],
                                    "img": [im.width, im.height], "xywh_conf": boxes})
        if args.dry_run:
            for r in rows[:15]:
                print(r)
            from collections import Counter
            print(f"... {len(rows)} rows, {sum(r[10] for r in rows)} trucks, "
                  f"{sum(r[9] for r in rows)} cars")
            tried = Counter(c["state"] for c in daylit)
            got = Counter(c["state"] for c, _ in batch)
            print("frames fetched by state:",
                  {s: f"{got[s]}/{tried[s]}" for s in sorted(tried)})
            return
        append_csv("counts", now, COUNT_HEADER, rows)
        append_jsonl("boxes", now, box_records)

    if args.dry_run:
        return
    save_state("frame_hashes", hashes)
    secs = round(time.time() - t0)
    append_csv("runs", now, RUN_HEADER,
               [[now.isoformat(), len(cams), len(daylit), fetched, new, bad, secs]])
    print(f"fetched {fetched}, new frames {new}, bad {bad}, {secs}s")


if __name__ == "__main__":
    main()
