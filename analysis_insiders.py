"""MiMedx pilot — insider trading layer (SEC Form 4).

Downloads every Form 4 / 4/A filed for MiMedx in 2013–2018 (raw XML, polite pace, cached),
extracts each non-derivative transaction, and summarises open-market sales (code S)
and purchases (code P) by month and by person.

Transaction codes (SEC): S = open-market sale, P = open-market purchase,
F = shares withheld for tax, M = option exercise, A = grant/award, G = gift.

Output: data/insider_transactions_MDXG.csv, data/insider_monthly_MDXG.csv
"""
import json, os, re, time
import xml.etree.ElementTree as ET
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
DIR = os.path.join(RAW, "form4")
os.makedirs(DIR, exist_ok=True)
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT
CIK = "1376339"
GAP = 0.35

sub = json.load(open(os.path.join(RAW, "submissions_MDXG.json")))["filings"]["recent"]
filings = [(sub["filingDate"][i], sub["accessionNumber"][i], sub["primaryDocument"][i])
           for i in range(len(sub["form"]))
           if sub["form"][i] in ("4", "4/A") and "2013-01-01" <= sub["filingDate"][i] <= "2018-12-31"]


def txt(node, path):
    el = node.find(path)
    return el.text.strip() if el is not None and el.text else None


rows = []
for filed, accn, doc in sorted(filings):
    raw_doc = doc.split("/")[-1]  # drop the "xslF345X03/" rendering prefix to get the raw XML
    cache = os.path.join(DIR, f"{accn}.xml")
    if not os.path.exists(cache):
        url = f"https://www.sec.gov/Archives/edgar/data/{CIK}/{accn.replace('-', '')}/{raw_doc}"
        time.sleep(GAP)
        r = requests.get(url, headers=UA, timeout=60)
        if not r.ok:
            print("skip", filed, accn, r.status_code)
            continue
        open(cache, "wb").write(r.content)
    try:
        root = ET.parse(cache).getroot()
    except ET.ParseError:
        print("bad xml", accn)
        continue
    owner = txt(root, "reportingOwner/reportingOwnerId/rptOwnerName")
    rel = root.find("reportingOwner/reportingOwnerRelationship")
    title = txt(rel, "officerTitle") if rel is not None else None
    director = (txt(rel, "isDirector") or "0") in ("1", "true") if rel is not None else False
    for t in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
        shares = float(txt(t, "transactionAmounts/transactionShares/value") or 0)
        price = float(txt(t, "transactionAmounts/transactionPricePerShare/value") or 0)
        rows.append(dict(filed=filed, accn=accn, owner=owner, title=title, director=director,
                         date=txt(t, "transactionDate/value"), code=txt(t, "transactionCoding/transactionCode"),
                         acq_disp=txt(t, "transactionAmounts/transactionAcquiredDisposedCode/value"),
                         shares=shares, price=price, value=shares * price,
                         owned_after=float(txt(t, "postTransactionAmounts/sharesOwnedFollowingTransaction/value") or 0),
                         amendment=accn in [a for f, a, d in filings if "4a" in d.lower()]))

tx = pd.DataFrame(rows)
tx["date"] = pd.to_datetime(tx.date)
tx = tx.drop_duplicates(subset=["owner", "date", "code", "shares", "price"])  # 4/A repeats
tx.to_csv(os.path.join(HERE, "data", "insider_transactions_MDXG.csv"), index=False)

open_mkt = tx[tx.code.isin(["S", "P"])].copy()
open_mkt["signed_value"] = open_mkt.value.where(open_mkt.code == "P", -open_mkt.value)
open_mkt["sale_value"] = open_mkt.value.where(open_mkt.code == "S", 0)
open_mkt["purchase_value"] = open_mkt.value.where(open_mkt.code == "P", 0)
monthly = open_mkt.set_index("date")[["sale_value", "purchase_value", "signed_value"]].resample("MS").sum()
monthly.to_csv(os.path.join(HERE, "data", "insider_monthly_MDXG.csv"))

pd.set_option("display.width", 200)
print(len(tx), "transactions;", tx.code.value_counts().to_dict())
s = open_mkt[open_mkt.code == "S"]
p = open_mkt[open_mkt.code == "P"]
print("\nOpen-market SALES by year ($M):", (s.groupby(s.date.dt.year).value.sum() / 1e6).round(2).to_dict())
print("Open-market PURCHASES by year ($M):", (p.groupby(p.date.dt.year).value.sum() / 1e6).round(2).to_dict())
print("\nTop sellers:\n", (s.groupby(["owner", "title"]).value.sum() / 1e6).round(2).sort_values(ascending=False).head(10))
print("\nTop buyers:\n", (p.groupby(["owner", "title"]).value.sum() / 1e6).round(2).sort_values(ascending=False).head(10))
print("\nBiggest single sales:\n", s.sort_values("value", ascending=False).head(10)[["date", "owner", "title", "shares", "price", "value"]].to_string())
