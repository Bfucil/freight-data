"""Fetch the current frame for a camera, whatever its provider.

Most providers serve a plain JPEG/PNG at a URL. TxDOT wraps the image in JSON
(base64), so its cameras store a "txdot:" pseudo-URL.
"""

import base64
import json
import urllib.parse

from .net import get

TXDOT_SNAPSHOT = "https://its.txdot.gov/its/DistrictIts/GetCctvSnapshotByIcdId"


def txdot_url(district, icd_id):
    return "txdot:" + urllib.parse.urlencode({"icdId": icd_id, "districtCode": district})


def fetch_frame(url, timeout=20):
    """Return image bytes, or None if the camera didn't give a usable image."""
    if url.startswith("txdot:"):
        body, _ = get(f"{TXDOT_SNAPSHOT}?{url[6:]}", timeout=timeout, retries=1)
        snippet = (json.loads(body) or {}).get("snippet") or ""
        data = base64.b64decode(snippet.split(",", 1)[-1]) if snippet else b""
    else:
        data, ctype = get(url, timeout=timeout, retries=1)
        if ctype and not ctype.startswith("image"):
            return None
    return data if len(data) > 3000 else None
