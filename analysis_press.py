"""MiMedx pilot — story layer 2: earnings press releases (8-K Item 2.02, Exhibit 99.1).

For every earnings release 2013–2018:
  * downloads the press release from EDGAR (polite: <= 3 requests per second, cached)
  * scores tone with the Loughran-McDonald finance dictionary
  * counts "hype" phrases (record results, strong growth, exceeded guidance ...)
Then joins each release with that quarter's numbers from 10-Q/10-K XBRL
(revenue, receivables, days sales outstanding) to build a simple story-vs-numbers table.

Output: data/press_releases_MDXG.csv, data/story_vs_numbers_MDXG.csv
"""
import json, os, re, time
from collections import defaultdict
import pandas as pd
import requests
from bs4 import BeautifulSoup
import pysentiment2 as ps

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
PR_DIR = os.path.join(RAW, "press_releases")
os.makedirs(PR_DIR, exist_ok=True)
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT
CIK = "1376339"
GAP = 0.35  # SEC asks for no more than 10 requests per second; stay far below


def get(url):
    time.sleep(GAP)
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    return r


HYPE = [r"\brecord\b", r"\bstrong(?:er|est)?\b", r"\bexceed(?:ed|s)?\b", r"\boutstanding\b",
        r"\brobust\b", r"\bmomentum\b", r"\bexceptional\b", r"\bunprecedented\b", r"\bsignificant(?:ly)? (?:growth|increase)",
        r"\braise[sd]? (?:its |our )?(?:guidance|outlook)", r"\bconsecutive quarter"]

sub = json.load(open(os.path.join(RAW, "submissions_MDXG.json")))["filings"]["recent"]
eightks = [(sub["filingDate"][i], sub["accessionNumber"][i]) for i in range(len(sub["form"]))
           if sub["form"][i] == "8-K" and "2.02" in sub["items"][i] and "2013-01-01" <= sub["filingDate"][i] <= "2018-12-31"]

lm = ps.LM()
rows = []
for filed, accn in sorted(eightks):
    cache = os.path.join(PR_DIR, f"{filed}_{accn}.txt")
    if not os.path.exists(cache):
        folder = f"https://www.sec.gov/Archives/edgar/data/{CIK}/{accn.replace('-', '')}"
        items = get(folder + "/index.json").json()["directory"]["item"]
        ex = [it["name"] for it in items if re.search(r"ex(?:hibit)?[-_ ]?99|press|release", it["name"], re.I) and it["name"].lower().endswith((".htm", ".html", ".txt"))]
        if not ex:
            print("no exhibit 99 in", filed, accn)
            continue
        html = get(f"{folder}/{sorted(ex)[0]}").text
        text = re.sub(r"\s+", " ", BeautifulSoup(html, "lxml").get_text(" "))
        open(cache, "w").write(text)
    text = open(cache).read()
    low = text.lower()
    # only the narrative part: stop before the financial tables
    cut = re.search(r"condensed consolidated (?:balance sheets|statements of operations)", low)
    story = text[: cut.start()] if cut else text
    tok = lm.tokenize(story)
    s = lm.get_score(tok)
    n = max(len(tok), 1)
    hype = sum(len(re.findall(p, story.lower())) for p in HYPE)
    rows.append(dict(filed=filed, accn=accn, words=len(tok),
                     positive_pct=round(100 * s["Positive"] / n, 2), negative_pct=round(100 * s["Negative"] / n, 2),
                     hype_count=hype, hype_per_1000=round(1000 * hype / n, 2),
                     mentions_record=len(re.findall(r"\brecord\b", story.lower())),
                     mentions_investigation=len(re.findall(r"investigat", low)),
                     first_line=story[:160]))
    print(filed, rows[-1]["words"], "words, hype", hype, "pos%", rows[-1]["positive_pct"])

pr = pd.DataFrame(rows)
pr.to_csv(os.path.join(HERE, "data", "press_releases_MDXG.csv"), index=False)

# ---- quarterly numbers from XBRL (as first reported) ----
facts = json.load(open(os.path.join(RAW, "companyfacts_MDXG.json")))["facts"]["us-gaap"]


def quarterly(tags, duration):
    out = {}
    for tag in tags:
        for u in facts.get(tag, {}).get("units", {}).get("USD", []):
            if u["form"] not in ("10-Q", "10-K"):
                continue
            end = u["end"]
            if duration:
                if "start" not in u:
                    continue
                days = (pd.Timestamp(end) - pd.Timestamp(u["start"])).days
                if not 80 <= days <= 100:
                    continue
            elif "start" in u:
                continue
            if end not in out or u["filed"] < out[end][0]:  # earliest = as first reported
                out[end] = (u["filed"], u["val"])
    return {k: v[1] for k, v in out.items()}


rev = quarterly(["SalesRevenueGoodsNet", "SalesRevenueNet", "Revenues",
                 "RevenueFromContractWithCustomerExcludingAssessedTax"], True)
ar = quarterly(["AccountsReceivableNetCurrent"], False)
q = pd.DataFrame({"revenue": pd.Series(rev), "ar": pd.Series(ar)})
q.index = pd.to_datetime(q.index)
q = q.sort_index()
q = q[(q.index >= "2013-01-01") & (q.index <= "2018-12-31")]
q["dso"] = q.ar / q.revenue * 91
q["revenue_growth_yoy_pct"] = (q.revenue / q.revenue.shift(4) - 1) * 100
q["ar_growth_yoy_pct"] = (q.ar / q.ar.shift(4) - 1) * 100

# match each press release to the quarter it reports (latest quarter end before the filing date)
pr["filed_dt"] = pd.to_datetime(pr.filed)
pr["quarter_end"] = pr.filed_dt.apply(lambda d: max([x for x in q.index if x < d - pd.Timedelta(days=5)], default=pd.NaT))
sv = pr.merge(q, left_on="quarter_end", right_index=True, how="left")
sv = sv[["filed", "quarter_end", "hype_count", "hype_per_1000", "positive_pct", "negative_pct",
         "revenue", "ar", "dso", "revenue_growth_yoy_pct", "ar_growth_yoy_pct", "mentions_investigation"]]
sv.to_csv(os.path.join(HERE, "data", "story_vs_numbers_MDXG.csv"), index=False)
pd.set_option("display.width", 220)
print(sv.round(1).to_string())
