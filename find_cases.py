"""Step 3 helper: verify candidate restatement cases on EDGAR.

For each company name: look up the CIK (EDGAR full-text company search), read the FULL filing history
(including older pages), and list 8-K Item 4.02 (restatement), Item 4.01 (auditor change),
Item 3.01 (listing problem) and NT 10-K (late annual report) dates from 2017 on, plus SIC and fiscal year end.
Polite pace: 0.35 s between requests. Output: data/case_screen.csv
"""
import json, os, sys, time
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT


def get(url):
    time.sleep(0.35)
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    return r


def find_cik(name):
    hits = get(f"https://efts.sec.gov/LATEST/search-index?keysTyped={requests.utils.quote(name)}").json()["hits"]["hits"]
    return [(h["_source"].get("entity"), h["_id"], h["_source"].get("tickers")) for h in hits[:5]]


def history(cik):
    cik10 = str(cik).zfill(10)
    path = os.path.join(RAW, f"submissions_CIK{cik10}.json")
    if os.path.exists(path):
        return json.load(open(path))
    d = get(f"https://data.sec.gov/submissions/CIK{cik10}.json").json()
    frames = [pd.DataFrame(d["filings"]["recent"])]
    for f in d["filings"].get("files", []):
        frames.append(pd.DataFrame(get(f"https://data.sec.gov/submissions/{f['name']}").json()))
    d["all"] = pd.concat(frames).to_dict("list")
    json.dump(d, open(path, "w"))
    return d


def screen(cik):
    d = history(cik)
    f = pd.DataFrame(d["all"])
    f = f[f.filingDate >= "2017-01-01"]
    items = f["items"].fillna("")
    pick = lambda mask: ", ".join(sorted(f[mask].filingDate.tolist()))
    k = f[f.form.isin(["10-K", "10-K/A"])]
    return dict(name=d["name"], cik=cik, tickers=",".join(d.get("tickers", [])), sic=d.get("sic"),
                sic_desc=d.get("sicDescription"), fy_end=d.get("fiscalYearEnd"),
                item_402=pick(f.form.str.startswith("8-K") & items.str.contains("4.02")),
                item_401=pick(f.form.str.startswith("8-K") & items.str.contains("4.01")),
                item_301=pick(f.form.str.startswith("8-K") & items.str.contains("3.01")),
                nt_10k=pick(f.form == "NT 10-K"),
                tenk_count=len(k), first_10k=k.filingDate.min() if len(k) else None,
                last_10k=k.filingDate.max() if len(k) else None)


if __name__ == "__main__":
    names = sys.argv[1:]
    rows = []
    for n in names:
        try:
            cands = find_cik(n)
            print(n, "->", cands[:3])
            if cands:
                rows.append(dict(query=n, **screen(cands[0][1])))
        except Exception as e:
            print("ERROR", n, e)
    out = pd.DataFrame(rows)
    p = os.path.join(HERE, "data", "case_screen.csv")
    if os.path.exists(p):
        out = pd.concat([pd.read_csv(p), out]).drop_duplicates("cik", keep="last")
    out.to_csv(p, index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 60)
    print(out[["query", "name", "cik", "sic", "fy_end", "item_402", "item_401", "nt_10k", "first_10k", "last_10k"]].to_string())
