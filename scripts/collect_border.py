"""Hourly: commercial-truck wait times at every US land border crossing (CBP).

Writes data/border/YYYY/MM/DATE.csv with one row per crossing per run.
Source: U.S. Customs and Border Protection, bwt.cbp.gov (public domain).
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from freightdata.net import get_json  # noqa: E402
from freightdata.storage import append_csv  # noqa: E402

HEADER = ["ts_utc", "port_number", "border", "port_name", "crossing_name",
          "port_status", "cbp_date", "cbp_time", "max_lanes",
          "std_status", "std_delay_min", "std_lanes_open",
          "fast_status", "fast_delay_min", "fast_lanes_open"]


def lane(d):
    return [d.get("operational_status", ""), d.get("delay_minutes", ""),
            d.get("lanes_open", "")]


def main():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    rows = []
    for p in get_json("https://bwt.cbp.gov/api/bwtnew"):
        cv = p.get("commercial_vehicle_lanes") or {}
        if not cv or cv.get("maximum_lanes") in ("", "N/A", None):
            continue  # crossing has no commercial lanes
        rows.append([now.isoformat(), p.get("port_number"), p.get("border"),
                     p.get("port_name"), p.get("crossing_name"), p.get("port_status"),
                     p.get("date"), p.get("time"), cv.get("maximum_lanes")]
                    + lane(cv.get("standard_lanes") or {})
                    + lane(cv.get("FAST_lanes") or {}))
    append_csv("border", now, HEADER, rows)
    print(f"{now.isoformat()} {len(rows)} commercial crossings recorded")


if __name__ == "__main__":
    main()
