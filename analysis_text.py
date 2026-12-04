"""MiMedx pilot — story layer.

Downloads MiMedx 10-K filings (FY2012–FY2019), cuts out the MD&A section
(Item 7, management's own explanation of the results) and scores its tone with the
Loughran-McDonald finance dictionary (pysentiment2). Output: data/text_tone_MDXG.csv
"""
import json, os, re, time
import pandas as pd
import requests
from bs4 import BeautifulSoup
import pysentiment2 as ps

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT
CIK = "1376339"

sub = json.load(open(os.path.join(RAW, "submissions_MDXG.json")))["filings"]["recent"]
filings = [(sub["filingDate"][i], sub["form"][i], sub["accessionNumber"][i], sub["primaryDocument"][i],
            sub["reportDate"][i]) for i in range(len(sub["form"]))
           if sub["form"][i] == "10-K" and "2013" <= sub["filingDate"][i] <= "2021-12-31"]

lm = ps.LM()
rows = []
os.makedirs(os.path.join(RAW, "10k_text"), exist_ok=True)
for filed, form, accn, doc, period in sorted(filings):
    cache = os.path.join(RAW, "10k_text", f"MDXG_{filed}.txt")
    if os.path.exists(cache):
        text = open(cache).read()
    else:
        url = f"https://www.sec.gov/Archives/edgar/data/{CIK}/{accn.replace('-', '')}/{doc}"
        html = requests.get(url, headers=UA, timeout=60).text
        text = BeautifulSoup(html, "lxml").get_text(" ")
        text = re.sub(r"\s+", " ", text)
        open(cache, "w").write(text)
        time.sleep(0.3)
    # MD&A = from the last "Item 7. Management's Discussion" heading to "Item 7A"/"Item 8"
    starts = [m.start() for m in re.finditer(r"item\s*7\.?\s*management.s discussion", text, re.I)]
    start = starts[-1] if starts else None
    end = None
    if start is not None:
        m = re.search(r"item\s*7a\.?|item\s*8\.?\s*financial statements", text[start + 100:], re.I)
        end = start + 100 + m.start() if m else None
    mdna = text[start:end] if start is not None else ""
    tok = lm.tokenize(mdna)
    s = lm.get_score(tok)
    n = max(len(tok), 1)
    low = mdna.lower()
    rows.append(dict(filed=filed, fiscal_year=period[:4], words=len(tok),
                     positive_pct=round(100 * s["Positive"] / n, 2),
                     negative_pct=round(100 * s["Negative"] / n, 2),
                     polarity=round(s["Polarity"], 3),
                     mentions_record_claims=len(re.findall(r"\brecord (?:revenue|sales|quarter|year|net sales|growth|results)", low)),
                     mentions_distributor=len(re.findall(r"distributor", low)),
                     mentions_restat=len(re.findall(r"restat", low)),
                     mentions_investigation=len(re.findall(r"investigation", low))))
    print(rows[-1])

pd.DataFrame(rows).to_csv(os.path.join(HERE, "data", "text_tone_MDXG.csv"), index=False)
