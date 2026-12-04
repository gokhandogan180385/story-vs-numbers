"""Step 5 — build dashboard.html: a single self-contained page from the pilot's results.

Open it in any browser (double-click). No installation. Charts use Chart.js from cdnjs.
Re-run after any analysis script to refresh: python3 make_dashboard.py
"""
import json, os
import numpy as np
import pandas as pd
from analysis_multi import COMPANIES

HERE = os.path.dirname(os.path.abspath(__file__))
D = lambda f: os.path.join(HERE, "data", f)
RAW = os.path.join(HERE, "data", "raw")

NAMES = {"MDXG": "MiMedx Group", "OSIR": "Osiris Therapeutics", "PEER_A": "Peer A (medical devices)",
         "SNCR": "Synchronoss Technologies", "PEER_B": "Peer B (software)", "PEER_C": "Peer C (software)",
         "SMCI": "Super Micro Computer", "PEER_D": "Peer D (computer hardware)", "GVA": "Granite Construction",
         "PEER_E": "Peer E (construction)", "PEER_F": "Peer F (construction)", "PLUG": "Plug Power",
         "PEER_G": "Peer G (fuel cells)", "IDEX": "Ideanomics", "PEER_H": "Peer H (vehicles)", "TUP": "Tupperware",
         "PEER_I": "Peer I (consumer products)", "TIO": "Tingo Group"}

sc = pd.read_csv(D("multi_scores.csv"))
sim = pd.read_csv(D("similarity.csv"))
lead = pd.read_csv(D("multi_leadtime.csv")).set_index("ticker")
wlead = pd.read_csv(D("warnings_leadtime.csv")).set_index("ticker")
met = pd.read_csv(D("multi_metrics.csv"))
peer_sim_median = float(sim[sim.role == "peer"].full_sim_tfidf.median())
peer_sim_cut = float(sim[sim.role == "peer"].full_sim_tfidf.quantile(0.20))


def clean(v):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return None
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else round(float(v), 3)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def warnings_for(cik):
    """EDGAR warning events 2013-2024 for one company. Uses data/warnings_events.csv when present
    (written on first run from the raw filing lists), so the dashboard rebuilds without data/raw/."""
    ev_path = D("warnings_events.csv")
    if os.path.exists(ev_path):
        ev = pd.read_csv(ev_path)
        ev = ev[ev.cik == cik]
        return [{"date": r.date, "kind": r.kind} for r in ev.itertuples()]
    d = json.load(open(os.path.join(RAW, f"submissions_CIK{str(cik).zfill(10)}.json")))
    f = pd.DataFrame(d["all"] if "all" in d else d["filings"]["recent"])
    f = f[(f.filingDate >= "2013-01-01") & (f.filingDate <= "2024-12-31")]
    items = f["items"].fillna("")
    out = []
    for r, it in zip(f.itertuples(), items):
        kind = None
        if r.form in ("NT 10-K", "NT 10-Q"):
            kind = "Late report (" + r.form + ")"
        elif r.form.startswith("8-K") and "4.02" in it:
            kind = "Restatement notice (8-K Item 4.02)"
        elif r.form.startswith("8-K") and "4.01" in it:
            kind = "Auditor change (8-K Item 4.01)"
        elif r.form.startswith("8-K") and "3.01" in it:
            kind = "Stock-exchange listing problem (8-K Item 3.01)"
        if kind:
            out.append({"date": r.filingDate, "kind": kind})
    return sorted(out, key=lambda x: x["date"])


companies = []
for t, (cik, role, group, event) in COMPANIES.items():
    s = sc[sc.ticker == t].sort_values("year")
    tx = sim[sim.ticker == t].sort_values("fy")
    years = []
    for r in s.itertuples():
        reasons = []
        if r.f_m:
            reasons.append(f"M-score {r.M:.2f} is above −1.78 (manipulation-risk zone); receivables-vs-sales index "
                           f"{r.DSRI:.2f}, sales growth {r.SGI:.2f}x, accruals {r.TATA:+.2f} of assets.")
        if r.f_dso and not pd.isna(r.dso_jump):
            prev = r.DSO / (1 + r.dso_jump)
            reasons.append(f"Days of sales not yet collected jumped from {prev:.0f} to {r.DSO:.0f} (+{r.dso_jump:.0%}).")
        if r.f_acc:
            reasons.append(f"Reported profit exceeded operating cash flow by {r.TATA:.0%} of total assets.")
        tr = tx[tx.fy == r.year]
        sim_v = float(tr.full_sim_tfidf.iloc[0]) if len(tr) and not pd.isna(tr.full_sim_tfidf.iloc[0]) else None
        if sim_v is not None and sim_v < peer_sim_cut:
            reasons.append(f"10-K heavily rewritten vs the year before (similarity {sim_v:.2f}; clean peers typically "
                           f"{peer_sim_median:.2f}).")
        years.append({k: clean(v) for k, v in dict(
            year=r.year, filed=r.filed, M=r.M, DSO=r.DSO, TATA=r.TATA, sim=sim_v,
            f_m=r.f_m, f_dso=r.f_dso, f_acc=r.f_acc, f_text=(sim_v is not None and sim_v < peer_sim_cut),
            misstated=r.misstated, before_event=r.before_event).items()} | {"reasons": reasons})
    # add text-only years not in the numbers table
    have = {y["year"] for y in years}
    for r in tx.itertuples():
        if r.fy not in have and not pd.isna(r.full_sim_tfidf):
            v = float(r.full_sim_tfidf)
            years.append(dict(year=int(r.fy), filed=r.filed, M=None, DSO=None, TATA=None, sim=round(v, 3),
                              f_m=False, f_dso=False, f_acc=False, f_text=v < peer_sim_cut, misstated=False,
                              before_event=True,
                              reasons=[f"10-K heavily rewritten vs the year before (similarity {v:.2f}; clean peers "
                                       f"typically {peer_sim_median:.2f})."] if v < peer_sim_cut else []))
    years.sort(key=lambda y: y["year"])
    c = dict(ticker=t, name=NAMES[t], role=role, group=group, event=event,
             years=years, warnings=warnings_for(cik),
             numbers_lead=clean(lead.loc[t, "lead_months"]) if t in lead.index else None,
             warning_lead=clean(wlead.loc[t, "lead_months"]) if t in wlead.index else None,
             first_warning_kind=clean(wlead.loc[t, "first_warning_kind"]) if t in wlead.index else None)
    companies.append(c)

if not os.path.exists(D("warnings_events.csv")):
    pd.DataFrame([dict(cik=COMPANIES[c["ticker"]][0], ticker=c["ticker"], **w) for c in companies for w in c["warnings"]]
                 ).to_csv(D("warnings_events.csv"), index=False)

summary = dict(
    metrics=[{k: clean(v) for k, v in r.items()} for r in met.to_dict("records")],
    peer_sim_median=round(peer_sim_median, 3), peer_sim_cut=round(peer_sim_cut, 3),
    built=pd.Timestamp.now().strftime("%Y-%m-%d"))

html = open(os.path.join(HERE, "dashboard_template.html")).read()
html = html.replace("/*__DATA__*/", "const DATA = " + json.dumps({"companies": companies, "summary": summary}) + ";")
open(os.path.join(HERE, "dashboard.html"), "w").write(html)
print("dashboard.html written:", len(companies), "companies")
