"""Step 3b — EDGAR filing-behavior warnings before the restatement notice, for all 18 companies.

Warnings: NT 10-K / NT 10-Q (late report), 8-K Item 4.01 (auditor change), 8-K Item 3.01 (listing problem).
For cases: first warning filed within 4 years BEFORE the restatement notice, and lead time in months.
For peers: any warning in the same windows (2014–2023) = false alarm.
Output: data/warnings_leadtime.csv
"""
import json, os, time
import pandas as pd
import requests
from analysis_multi import COMPANIES

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT


def all_filings(cik):
    path = os.path.join(RAW, f"submissions_CIK{str(cik).zfill(10)}.json")
    if os.path.exists(path):
        d = json.load(open(path))
        if "all" in d:
            return pd.DataFrame(d["all"])
    time.sleep(0.35)
    d = requests.get(f"https://data.sec.gov/submissions/CIK{str(cik).zfill(10)}.json", headers=UA, timeout=60).json()
    frames = [pd.DataFrame(d["filings"]["recent"])]
    for f in d["filings"].get("files", []):
        time.sleep(0.35)
        frames.append(pd.DataFrame(requests.get(f"https://data.sec.gov/submissions/{f['name']}", headers=UA, timeout=60).json()))
    d["all"] = pd.concat(frames).to_dict("list")
    json.dump(d, open(path, "w"))
    return pd.DataFrame(d["all"])


rows = []
for t, (cik, role, group, event) in COMPANIES.items():
    f = all_filings(cik)
    items = f["items"].fillna("")
    w = f[(f.form.isin(["NT 10-K", "NT 10-Q"])) |
          (f.form.str.startswith("8-K") & (items.str.contains("4.01") | items.str.contains("3.01")))].copy()
    w["kind"] = [fm if fm.startswith("NT") else ("auditor change" if "4.01" in (it or "") else "listing problem")
                 for fm, it in zip(w.form, w["items"])]
    if role == "case":
        lo = str((pd.Timestamp(event) - pd.Timedelta(days=4 * 365)).date())
        x = w[(w.filingDate >= lo) & (w.filingDate < event)].sort_values("filingDate")
        rows.append(dict(ticker=t, role=role, group=group, event=event,
                         first_warning=x.filingDate.iloc[0] if len(x) else None,
                         first_warning_kind=x.kind.iloc[0] if len(x) else None,
                         n_warnings_before=len(x),
                         lead_months=round((pd.Timestamp(event) - pd.Timestamp(x.filingDate.iloc[0])).days / 30.4, 1) if len(x) else None))
    else:
        x = w[(w.filingDate >= "2014-01-01") & (w.filingDate <= "2023-12-31")]
        rows.append(dict(ticker=t, role=role, group=group, event=None,
                         first_warning=x.filingDate.min() if len(x) else None,
                         first_warning_kind=", ".join(sorted(set(x.kind))) if len(x) else None,
                         n_warnings_before=len(x), lead_months=None))
out = pd.DataFrame(rows)
out.to_csv(os.path.join(HERE, "data", "warnings_leadtime.csv"), index=False)
pd.set_option("display.width", 200)
print(out.to_string())
