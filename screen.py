"""Screen any SEC-listed company today: a forward-looking risk card from its latest filings.

Usage:
  python3 screen.py TICKER1 TICKER2         # one or more tickers
  python3 screen.py --file watchlist.txt     # one ticker per line
  python3 screen.py TICKER --refresh          # re-download instead of using the cache
  python3 screen.py ACME:1234567             # ticker with its SEC CIK number

For each company it checks the last 3 fiscal years (values as first reported) and the last 3 years of filings:
  * numbers: Beneish M-score > -1.78, days sales outstanding up > 25%, accruals > 5% of assets
  * EDGAR warnings: late-filing notices (NT 10-K/10-Q), auditor changes (8-K Item 4.01),
    listing problems (8-K Item 3.01), non-reliance on past statements (8-K Item 4.02)
and prints a risk level (Low / Elevated / High) with the plain-English reasons behind it.
Output: data/screen_results.csv

A flag means "look closer". It is not evidence of fraud and not investment advice.
"""
import argparse, json, os, sys, time
import pandas as pd
import requests
import analysis_multi as am

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
os.makedirs(RAW, exist_ok=True)
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}
TODAY = pd.Timestamp.today().normalize()
am.YEARS = range(TODAY.year - 6, TODAY.year + 1)  # recent years only


def get_json(url, path, refresh):
    if os.path.exists(path) and not refresh:
        return json.load(open(path))
    time.sleep(0.35)  # stay far below the SEC's 10 requests per second
    r = requests.get(url, headers=UA, timeout=90)
    r.raise_for_status()
    open(path, "wb").write(r.content)
    return r.json()


def cik_lookup(refresh):
    known = {t: (v[0], t) for t, v in am.COMPANIES.items()}
    try:
        d = get_json("https://www.sec.gov/files/company_tickers.json", os.path.join(RAW, "company_tickers.json"), refresh)
    except requests.RequestException as e:
        print(f"SEC ticker list unavailable ({e}); set SEC_USER_AGENT to 'Your Name your@email', "
              "or pass tickers as TICKER:CIK")
        return known
    return {**known, **{v["ticker"].upper(): (int(v["cik_str"]), v["title"]) for v in d.values()}}


def recent_warnings(cik, refresh):
    cached = os.path.join(RAW, f"submissions_CIK{cik:010d}.json")  # also written by analysis_warnings.py
    d = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", cached, refresh)
    f = pd.DataFrame(d["filings"]["recent"])
    f = f[pd.to_datetime(f.filingDate) >= TODAY - pd.DateOffset(years=3)]
    items = f["items"].fillna("")
    out = []
    for form, it, date in zip(f.form, items, f.filingDate):
        if form in ("NT 10-K", "NT 10-Q"):
            out.append((date, f"late-filing notice ({form})"))
        elif form.startswith("8-K"):
            for code, label in (("4.02", "past statements no longer reliable (8-K Item 4.02)"),
                                ("4.01", "auditor change (8-K Item 4.01)"),
                                ("3.01", "listing problem (8-K Item 3.01)")):
                if code in it:
                    out.append((date, label))
    return sorted(out)


def screen(ticker, cik, name, refresh):
    if refresh:
        p = os.path.join(RAW, f"companyfacts_{ticker}.json")
        if os.path.exists(p):
            os.remove(p)
    s = am.score(am.panel(ticker, cik)).dropna(subset=["M"]).tail(3)
    reasons, points = [], 0
    for r in s.itertuples():
        if r.M > -1.78:
            points += 1
            reasons.append(f"FY{r.year}: Beneish M-score {r.M:.2f} is above the -1.78 risk line")
        if pd.notna(r.dso_jump) and r.dso_jump > 0.25:
            points += 1
            reasons.append(f"FY{r.year}: days of sales not yet collected rose {r.dso_jump:.0%} to {r.DSO:.0f} days")
        if r.TATA > 0.05:
            points += 1
            reasons.append(f"FY{r.year}: profit ran ahead of cash flow (accruals {r.TATA:.1%} of assets)")
    warns = recent_warnings(cik, refresh)
    points += 2 * len({w[1] for w in warns})
    reasons += [f"{d}: {w}" for d, w in warns]
    level = "High" if points >= 4 else "Elevated" if points >= 2 else "Low"
    if s.empty:
        level, reasons = "No data", ["no usable XBRL financials in the last fiscal years"] + reasons
    return dict(ticker=ticker, company=name, risk=level, points=points,
                years=", ".join(f"FY{y}" for y in s.year), reasons=" | ".join(reasons))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--file", help="text file with one ticker per line")
    ap.add_argument("--refresh", action="store_true", help="re-download data instead of using the cache")
    a = ap.parse_args()
    tickers = [t.upper() for t in a.tickers]
    if a.file:
        tickers += [l.strip().upper() for l in open(a.file) if l.strip() and not l.startswith("#")]
    if not tickers:
        ap.error("give at least one ticker")
    lookup = cik_lookup(a.refresh)
    rows = []
    for t in tickers:
        if ":" in t:  # TICKER:CIK works without the SEC ticker list
            t, c = t.split(":", 1)
            lookup[t] = (int(c), lookup.get(t, (0, t))[1])
        if t not in lookup:
            print(f"\n{t}: not found in the SEC ticker list, skipped")
            continue
        cik, name = lookup[t]
        try:
            r = screen(t, cik, name, a.refresh)
        except Exception as e:  # one bad company should not stop a watchlist
            print(f"\n{t}: could not be screened ({e})")
            continue
        rows.append(r)
        print(f"\n{t} · {name} · risk: {r['risk']} ({r['points']} points; {r['years'] or 'no years'})")
        for line in r["reasons"].split(" | ") if r["reasons"] else ["no flags in the last 3 years"]:
            print("  -", line)
    if rows:
        pd.DataFrame(rows).to_csv(os.path.join(HERE, "data", "screen_results.csv"), index=False)
        print("\nsaved data/screen_results.csv")


if __name__ == "__main__":
    sys.exit(main())
