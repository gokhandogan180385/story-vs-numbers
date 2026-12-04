"""Step 0 — download the raw public data the pilot scripts start from (SEC EDGAR + Yahoo Finance).

Creates data/raw/ with:
  companyfacts_<TICKER>.json  SEC XBRL financial facts for MiMedx, Osiris and Peer A (medical devices)
  submissions_<TICKER>.json   SEC filing lists for the same three companies
and data/prices_MDXG_monthly.csv (monthly MiMedx share price).

Other scripts download the remaining data they need (and cache it) on first run.
SEC asks every automated user to identify themselves: set SEC_USER_AGENT, e.g.
  export SEC_USER_AGENT="Jane Doe jane@example.com"
"""
import os, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
os.makedirs(RAW, exist_ok=True)
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}
PILOT = {"MDXG": 1376339, "OSIR": 1360886, "PEER_A": None}

for ticker, cik in PILOT.items():
    for kind, url in (("companyfacts", f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"),
                      ("submissions", f"https://data.sec.gov/submissions/CIK{cik:010d}.json")):
        path = os.path.join(RAW, f"{kind}_{ticker}.json")
        if os.path.exists(path):
            continue
        time.sleep(0.35)  # stay far below the SEC's 10 requests per second
        r = requests.get(url, headers=UA, timeout=90)
        r.raise_for_status()
        open(path, "wb").write(r.content)
        print("saved", os.path.relpath(path, HERE))

prices = os.path.join(HERE, "data", "prices_MDXG_monthly.csv")
if not os.path.exists(prices):
    import yfinance as yf
    yf.download("MDXG", start="2013-01-01", end="2021-01-01", interval="1mo",
                progress=False, auto_adjust=True).to_csv(prices)
    print("saved data/prices_MDXG_monthly.csv")
print("done")
