"""Step 4 — year-over-year 10-K text similarity ("Lazy Prices" idea) for the 18 companies.

For each company and fiscal year in its window (cases: 5 years before the restatement notice;
peers: the same years as their industry's case), download the original 10-K, keep only
Item 1A (Risk Factors) and Item 7 (MD&A) as plain text, then delete the HTML (disk-light).

Similarity of each section with the previous year's version, two ways:
  * TF-IDF cosine similarity (word-count vectors; the method used in the research literature)
  * LSA embedding cosine (TF-IDF compressed to 100 dense dimensions with TruncatedSVD) — a light,
    no-download stand-in for word embeddings such as GloVe
Low similarity = big rewrite. Flag: similarity below the 20th percentile of all peer company-years.

Output: data/similarity.csv, data/similarity_eval.csv
"""
import gzip, json, os, re, time
import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics.pairwise import cosine_similarity
from analysis_multi import COMPANIES

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
SEC_DIR = os.path.join(RAW, "10k_sections")
os.makedirs(SEC_DIR, exist_ok=True)
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT

# window per industry group: from 5 years before the earliest case notice to the latest notice
groups = {}
for t, (cik, role, group, event) in COMPANIES.items():
    if role == "case":
        y = int(event[:4])
        lo, hi = groups.get(group, (9999, 0))
        groups[group] = (min(lo, y - 5), max(hi, y))


def filings(cik):
    d = json.load(open(os.path.join(RAW, f"submissions_CIK{str(cik).zfill(10)}.json")))
    f = pd.DataFrame(d["all"]) if "all" in d else pd.DataFrame(d["filings"]["recent"])
    return f[f.form == "10-K"]


def sections(text):
    """Cut Item 1A and Item 7 using the LAST heading match (the first is usually the table of contents)."""
    def cut(start_pat, end_pat):
        starts = [m.start() for m in re.finditer(start_pat, text, re.I)]
        best = ""
        for st in starts[::-1]:
            m = re.search(end_pat, text[st + 200:], re.I)
            chunk = text[st: st + 200 + m.start()] if m else ""
            if len(chunk) > len(best):
                best = chunk
            if len(best) > 5000:
                break
        return best
    risk = cut(r"item\s*1a\.?\s*[-—:]?\s*risk\s+factors", r"item\s*1b\.?|item\s*2\.?\s*[-—:]?\s*propert")
    mdna = cut(r"item\s*7\.?\s*[-—:]?\s*management.s\s+discussion", r"item\s*7a\.?|item\s*8\.?\s*[-—:]?\s*financial\s+statements")
    return risk, mdna


rows = []
for t, (cik, role, group, event) in COMPANIES.items():
    if group not in groups:
        continue
    lo, hi = groups[group]
    f = filings(cik)
    for r in f.itertuples():
        fy = int(str(r.reportDate)[:4]) if isinstance(r.reportDate, str) and r.reportDate else int(r.filingDate[:4]) - 1
        if not lo <= fy <= hi:
            continue
        if role == "case" and r.filingDate >= event:
            continue
        cache = os.path.join(SEC_DIR, f"{t}_{fy}.json")
        full_cache = os.path.join(SEC_DIR, f"{t}_{fy}_full.txt.gz")
        if not os.path.exists(full_cache):
            if os.path.exists(cache):
                os.remove(cache)
        if not os.path.exists(cache):
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{r.accessionNumber.replace('-', '')}/{r.primaryDocument}"
            time.sleep(0.35)
            resp = requests.get(url, headers=UA, timeout=120)
            if not resp.ok:
                print("skip", t, fy, resp.status_code)
                continue
            text = re.sub(r"\s+", " ", BeautifulSoup(resp.content, "lxml").get_text(" "))
            risk, mdna = sections(text)
            json.dump({"filed": r.filingDate, "risk": risk, "mdna": mdna}, open(cache, "w"))  # HTML is not kept
            with gzip.open(full_cache, "wt") as g:
                g.write(text)
        d = json.load(open(cache))
        with gzip.open(full_cache, "rt") as g:
            full = g.read()
        rows.append(dict(ticker=t, role=role, group=group, event=event, fy=fy, filed=d["filed"],
                         risk=d["risk"], mdna=d["mdna"], full=full))


D = pd.DataFrame(rows).sort_values(["ticker", "fy"]).drop_duplicates(["ticker", "fy"], keep="first")
out = []
for sec in ("full", "risk", "mdna"):
    docs = D[sec].fillna("").tolist()
    n_words = pd.Series([len(x.split()) for x in docs], index=D.index)
    med = n_words.groupby(D.ticker).transform("median")
    ok = list((n_words > 300) & (n_words >= 0.5 * med) & (n_words <= 2 * med)) if sec != "full" else list(n_words > 1000)
    tfidf = TfidfVectorizer(stop_words="english", min_df=2, max_df=0.95, sublinear_tf=True,
                            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b")
    X = tfidf.fit_transform([d if k else "" for d, k in zip(docs, ok)])
    Z = TruncatedSVD(n_components=20, random_state=0).fit_transform(X)  # 20 dims: fewer than documents, so it really compresses
    D[f"{sec}_ok"] = ok
    D[f"{sec}_X"] = list(range(len(D)))
    sims_t, sims_z = [], []
    for i, r in enumerate(D.itertuples()):
        prev = D.index.get_loc(D.index[i - 1]) if i > 0 else None
        if i > 0 and D.iloc[i - 1].ticker == r.ticker and D.iloc[i - 1].fy == r.fy - 1 and ok[i] and ok[i - 1]:
            sims_t.append(float(cosine_similarity(X[i], X[i - 1])[0, 0]))
            sims_z.append(float(cosine_similarity(Z[i:i + 1], Z[i - 1:i])[0, 0]))
        else:
            sims_t.append(np.nan)
            sims_z.append(np.nan)
    D[f"{sec}_sim_tfidf"] = sims_t
    D[f"{sec}_sim_lsa"] = sims_z

S = D.drop(columns=["full", "risk", "mdna", "full_X", "risk_X", "mdna_X"])
for col in ("full_sim_tfidf", "risk_sim_tfidf", "mdna_sim_tfidf"):
    cut = S[S.role == "peer"][col].quantile(0.20)
    S[col + "_flag"] = S[col] < cut
    print(col, "peer 20th percentile =", round(cut, 3))
S["text_flag"] = S.full_sim_tfidf_flag  # main measure: whole document
S.to_csv(os.path.join(HERE, "data", "similarity.csv"), index=False)

ev = []
for t, (cik, role, group, event) in COMPANIES.items():
    x = S[(S.ticker == t) & S.full_sim_tfidf.notna()]
    if role == "case":
        lo = str((pd.Timestamp(event) - pd.Timedelta(days=4 * 365)).date())
        fl = x[x.text_flag & (x.filed >= lo) & (x.filed < event)].sort_values("filed")
        ev.append(dict(ticker=t, role=role, years_scored=len(x), flagged_years=list(x[x.text_flag].fy),
                       first_flag_filed=fl.filed.iloc[0] if len(fl) else None,
                       lead_months=round((pd.Timestamp(event) - pd.Timestamp(fl.filed.iloc[0])).days / 30.4, 1) if len(fl) else None,
                       min_full_sim=round(x.full_sim_tfidf.min(), 3) if len(x) else None))
    else:
        ev.append(dict(ticker=t, role=role, years_scored=len(x), flagged_years=list(x[x.text_flag].fy),
                       first_flag_filed=None, lead_months=None,
                       min_full_sim=round(x.full_sim_tfidf.min(), 3) if len(x) else None))
E = pd.DataFrame(ev)
E.to_csv(os.path.join(HERE, "data", "similarity_eval.csv"), index=False)
pd.set_option("display.width", 200)
print(E.to_string())
print("mean similarity case vs peer:\n", S.groupby("role")[["full_sim_tfidf", "full_sim_lsa", "risk_sim_tfidf", "mdna_sim_tfidf"]].mean().round(3))
print("sections passing quality gate:", int(S.risk_ok.sum()), "risk,", int(S.mdna_ok.sum()), "mdna of", len(S))
