"""HTTP helpers with a polite, identifiable user agent."""

import json
import time
import urllib.parse
import urllib.request

USER_AGENT = "freight-data-collector/1.0 (public research; counts only, images not stored)"


def get(url, timeout=30, retries=2):
    # Some catalogs (e.g. Oregon TripCheck) contain raw spaces in image paths.
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@~!$'()*")
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), r.headers.get("content-type", "")
        except Exception as e:  # network hiccups are common on DOT servers
            last = e
            time.sleep(1 + attempt)
    raise last


def get_json(url, timeout=60):
    body, _ = get(url, timeout=timeout)
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = body.decode("cp1252")  # WSDOT's catalog is Windows-1252
    return json.loads(text)
