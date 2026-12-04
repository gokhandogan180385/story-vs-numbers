"""Polite GDELT DOC 2.0 API client for the Story vs. Numbers project.

GDELT asks for at most one request every 5 seconds. This client:
  * waits at least MIN_GAP seconds between ANY two requests (shared across runs via a timestamp file)
  * never runs requests in parallel
  * on a "Please limit requests" reply, backs off: 2, 4, 8 ... up to 30 minutes, then gives up
  * caches every successful answer in data/gdelt/, so the same question is never asked twice

Usage:
  python3 gdelt_client.py "MiMedx" 20170101 20190101
  -> data/gdelt/MiMedx_timelinevolraw_20170101_20190101.csv (news volume per day)
     data/gdelt/MiMedx_timelinetone_20170101_20190101.csv  (average news tone per day)
"""
import os, sys, time, urllib.parse
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "data", "gdelt")
STAMP = os.path.join(CACHE, ".last_request")
API = "https://api.gdeltproject.org/api/v2/doc/doc"
MIN_GAP = 6            # seconds; GDELT's rule is 5, keep a margin
MAX_BACKOFF = 30 * 60  # seconds
HEADERS = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT
os.makedirs(CACHE, exist_ok=True)


def _wait_for_slot():
    try:
        last = float(open(STAMP).read())
    except (OSError, ValueError):
        last = 0.0
    gap = time.time() - last
    if gap < MIN_GAP:
        time.sleep(MIN_GAP - gap)
    open(STAMP, "w").write(str(time.time()))


def fetch(query, mode, start, end):
    """Return CSV text for one GDELT question; cached on disk."""
    name = f"{query.replace(' ', '_')}_{mode}_{start}_{end}.csv"
    path = os.path.join(CACHE, name)
    if os.path.exists(path):
        return open(path).read()
    params = {"query": query, "mode": mode, "format": "csv",
              "startdatetime": f"{start}000000", "enddatetime": f"{end}000000"}
    backoff = 120
    while True:
        _wait_for_slot()
        r = requests.get(API, params=params, headers=HEADERS, timeout=90)
        text = r.text
        if r.ok and "Please limit requests" not in text and text.count("\n") > 2:
            open(path, "w").write(text)
            return text
        if backoff > MAX_BACKOFF:
            raise RuntimeError(f"GDELT still refusing after backoff: {text[:120]!r}")
        print(f"  GDELT busy/limited, waiting {backoff // 60} min ...", flush=True)
        time.sleep(backoff)
        backoff *= 2


if __name__ == "__main__":
    q, s, e = (sys.argv[1:4] if len(sys.argv) >= 4 else ("MiMedx", "20170101", "20190101"))
    for m in ("timelinevolraw", "timelinetone"):
        txt = fetch(q, m, s, e)
        print(m, "rows:", txt.count("\n"))
