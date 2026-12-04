"""Step 3 — scale the numbers layer to 9 restatement cases and 9 clean peers, and measure accuracy.

For every company-year (fiscal years 2013–2024), using values AS FIRST REPORTED:
  * Beneish M-score (flag: M > -1.78)
  * DSO jump (flag: days sales outstanding up > 25% vs prior year)
  * Accruals (flag: (net income - operating cash flow) / total assets > 0.05)
  * combined flag: at least 2 of the 3

Ground truth ("misstated year"): revenue, net income, receivables or total assets changed by more than 2%
between the first and the latest 10-K version of that fiscal year (detected from EDGAR XBRL), plus one
manual label (Tingo FY2022: SEC alleged fabricated financials; never restated — verify in SEC complaint).

Outputs: data/multi_panel.csv, data/multi_scores.csv, data/multi_metrics.csv, data/multi_leadtime.csv
"""
import json, os, time
from collections import defaultdict
import numpy as np
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Your Name your.email@example.com")}  # SEC asks for a contact; set SEC_USER_AGENT

# ticker: (cik, role, group, first restatement notice / event date)
COMPANIES = {
    "MDXG": (1376339, "case", "Medical devices", "2018-06-07"),
    "OSIR": (1360886, "case", "Medical devices", "2015-11-20"),
    "IART": (917520, "peer", "Medical devices", None),
    "SNCR": (1131554, "case", "Software", "2017-06-13"),
    "PRGS": (876167, "peer", "Software", None),
    "CSGS": (1005757, "peer", "Software", None),
    "SMCI": (1375365, "case", "Computer hardware", "2018-11-15"),
    "NTAP": (1002047, "peer", "Computer hardware", None),
    "GVA": (861459, "case", "Construction", "2020-07-27"),
    "STRL": (874238, "peer", "Construction", None),
    "ROAD": (1718227, "peer", "Construction", None),
    "PLUG": (1093691, "case", "Fuel cells", "2021-03-16"),
    "FCEL": (886128, "peer", "Fuel cells", None),
    "IDEX": (837852, "case", "Vehicles", "2021-11-16"),
    "BLBD": (1589526, "peer", "Vehicles", None),
    "TUP": (1008654, "case", "Consumer products", "2023-03-16"),
    "LCUT": (874396, "peer", "Consumer products", None),
    "TIO": (854800, "case", "Agri-fintech", "2023-12-26"),
}
MANUAL_MISSTATED = {("TIO", 2022)}
YEARS = range(2013, 2025)

TAGS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "SalesRevenueGoodsNet", "RevenueFromContractWithCustomerIncludingAssessedTax"],
    "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold",
             "CostOfGoodsSoldExcludingDepreciationDepletionAndAmortization"],
    "sga": ["SellingGeneralAndAdministrativeExpense"],
    "dep": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "Depreciation",
            "DepreciationAmortizationAndAccretionNet"],
    "ar": ["AccountsReceivableNetCurrent", "AccountsReceivableNet", "ReceivablesNetCurrent"],
    "ca": ["AssetsCurrent"], "ppe": ["PropertyPlantAndEquipmentNet"], "ta": ["Assets"],
    "cl": ["LiabilitiesCurrent"], "ltd": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "ni": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
}
DURATION = {"revenue", "cogs", "sga", "dep", "ni", "cfo"}


def facts(ticker, cik):
    path = os.path.join(RAW, f"companyfacts_{ticker}.json")
    if not os.path.exists(path):
        time.sleep(0.35)
        r = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{str(cik).zfill(10)}.json", headers=UA, timeout=90)
        r.raise_for_status()
        open(path, "wb").write(r.content)
    return json.load(open(path))["facts"].get("us-gaap", {})


def fy_end_month(f):
    """Most common end month of full-year revenue/net income facts in 10-Ks."""
    months = defaultdict(int)
    for tag in TAGS["revenue"] + TAGS["ni"]:
        for u in f.get(tag, {}).get("units", {}).get("USD", []):
            if u["form"].startswith("10-K") and "start" in u:
                if 350 <= (pd.Timestamp(u["end"]) - pd.Timestamp(u["start"])).days <= 380:
                    months[pd.Timestamp(u["end"]).month] += 1
    return max(months, key=months.get) if months else 12


def points(f, tag, duration, endm):
    out = defaultdict(list)
    for u in f.get(tag, {}).get("units", {}).get("USD", []):
        if not u["form"].startswith("10-K"):
            continue
        end = pd.Timestamp(u["end"])
        if duration:
            if "start" not in u or not 350 <= (end - pd.Timestamp(u["start"])).days <= 380:
                continue
        elif "start" in u:
            continue
        # 52/53-week years end a few days around the month boundary: snap to the nearest fiscal month end
        near = [pd.Timestamp(year=end.year + dy, month=endm, day=1) + pd.offsets.MonthEnd(0) for dy in (-1, 0, 1)]
        me = min(near, key=lambda x: abs((end - x).days))
        if abs((end - me).days) > 7:
            continue
        fy = me.year
        out[fy].append((u["filed"], u["val"]))
    return out


def panel(ticker, cik, event=None):
    f = facts(ticker, cik)
    endm = fy_end_month(f)
    rows = []
    for y in YEARS:
        row = {"ticker": ticker, "year": y}
        for which in ("first", "latest", "restated"):
            for c, tags in TAGS.items():
                val, filed = np.nan, None
                for tag in tags:
                    pts = [p for p in sorted(points(f, tag, c in DURATION, endm).get(y, [])) if not (c == "ar" and p[1] == 0)]
                    if which == "restated":
                        if not event:
                            pts = []
                        else:
                            lo, hi = event, str((pd.Timestamp(event) + pd.Timedelta(days=730)).date())
                            pts = [p for p in pts if lo <= p[0] <= hi]
                    if pts:
                        filed, val = pts[0] if which in ("first", "restated") else pts[-1]
                        break
                row[f"{c}_{which}"] = val
                if c == "revenue" and which == "first":
                    row["filed_first"] = filed
        rows.append(row)
    return pd.DataFrame(rows)


def score(p):
    p = p.sort_values("year").reset_index(drop=True)
    g = lambda c, i: p.loc[i, f"{c}_first"]
    out = []
    for i in range(1, len(p)):
        def R(a, b):
            if pd.isna(a) or pd.isna(b) or b == 0:
                return 1.0
            return float(np.clip(a / b, 0.25, 4))
        s, s0 = g("revenue", i), g("revenue", i - 1)
        if pd.isna(s) or pd.isna(s0) or s <= 0 or s0 <= 0:
            out.append(dict(year=int(p.loc[i, "year"]), M=np.nan))
            continue
        dsri = R(g("ar", i) / s, g("ar", i - 1) / s0)
        gmi = R((s0 - g("cogs", i - 1)) / s0, (s - g("cogs", i)) / s)
        aqi = R(1 - (g("ca", i) + g("ppe", i)) / g("ta", i), 1 - (g("ca", i - 1) + g("ppe", i - 1)) / g("ta", i - 1))
        sgi = R(s, s0)
        depi = R(g("dep", i - 1) / (g("dep", i - 1) + g("ppe", i - 1)), g("dep", i) / (g("dep", i) + g("ppe", i)))
        sgai = R(g("sga", i) / s, g("sga", i - 1) / s0)
        ta = g("ta", i)
        tata = (g("ni", i) - g("cfo", i)) / ta if not any(pd.isna(x) for x in (g("ni", i), g("cfo", i), ta)) else 0.0
        ltd = lambda j: 0 if pd.isna(g("ltd", j)) else g("ltd", j)
        lvgi = R((g("cl", i) + ltd(i)) / ta, (g("cl", i - 1) + ltd(i - 1)) / g("ta", i - 1))
        m = -4.84 + .92 * dsri + .528 * gmi + .404 * aqi + .892 * sgi + .115 * depi - .172 * sgai + 4.679 * tata - .327 * lvgi
        dso, dso0 = g("ar", i) / s * 365, g("ar", i - 1) / s0 * 365
        out.append(dict(year=int(p.loc[i, "year"]), filed=p.loc[i, "filed_first"], M=m, DSRI=dsri, SGI=sgi, TATA=tata,
                        DSO=dso, dso_jump=(dso / dso0 - 1) if dso0 and not pd.isna(dso0) else np.nan))
    return pd.DataFrame(out)


def misstated(p, role):
    """Misstated = key item changed > 2% between first report and the version filed within 2 years after the
    restatement notice. Peers had no restatement, so their changes are routine re-presentation, not errors."""
    lab = {}
    for r in p.itertuples():
        changed = False
        if role == "case":
            for c in ("revenue", "ni", "ar", "ta"):
                a, b = getattr(r, f"{c}_first"), getattr(r, f"{c}_restated")
                if not (pd.isna(a) or pd.isna(b)) and abs(b - a) / max(abs(a), 1) > 0.02:
                    changed = True
        lab[r.year] = changed
    return lab


if __name__ == "__main__":
    all_p, all_s = [], []
    for t, (cik, role, group, event) in COMPANIES.items():
        p = panel(t, cik, event)
        p["role"], p["group"] = role, group
        all_p.append(p)
        s = score(p)
        lab = misstated(p, role)
        s["ticker"], s["role"], s["group"], s["event"] = t, role, group, event
        s["misstated"] = [lab.get(y, False) or (t, y) in MANUAL_MISSTATED for y in s.year]
        all_s.append(s)
        print(t, role, "years with data:", int(s.M.notna().sum()), "misstated years:", list(s[s.misstated].year))
    P = pd.concat(all_p)
    S = pd.concat(all_s)
    S = S[S.M.notna()].copy()
    S["f_m"] = S.M > -1.78
    S["f_dso"] = S.dso_jump > 0.25
    S["f_acc"] = S.TATA > 0.05
    S["f_combo"] = S[["f_m", "f_dso", "f_acc"]].sum(axis=1) >= 2
    # only years that were reported BEFORE the company's event count for evaluation (no hindsight)
    S["before_event"] = S.apply(lambda r: r.event is None or (isinstance(r.filed, str) and r.filed < r.event), axis=1)
    P.to_csv(os.path.join(HERE, "data", "multi_panel.csv"), index=False)
    S.to_csv(os.path.join(HERE, "data", "multi_scores.csv"), index=False)

    E = S[S.before_event]
    truth = E.misstated & (E.role == "case")
    met = []
    for f in ("f_m", "f_dso", "f_acc", "f_combo"):
        tp = int((E[f] & truth).sum()); fp = int((E[f] & ~truth).sum())
        fn = int((~E[f] & truth).sum()); tn = int((~E[f] & ~truth).sum())
        peer_rate = E[E.role == "peer"][f].mean()
        met.append(dict(signal=f, TP=tp, FP=fp, FN=fn, TN=tn,
                        precision=round(tp / (tp + fp), 2) if tp + fp else np.nan,
                        recall=round(tp / (tp + fn), 2) if tp + fn else np.nan,
                        peer_false_alarm_rate=round(peer_rate, 2)))
    M = pd.DataFrame(met)
    M.to_csv(os.path.join(HERE, "data", "multi_metrics.csv"), index=False)

    lead = []
    for t, (cik, role, group, event) in COMPANIES.items():
        if role != "case":
            continue
        lo = str((pd.Timestamp(event) - pd.Timedelta(days=4 * 365)).date())
        x = E[(E.ticker == t) & (E.f_m | E.f_combo) & (E.filed >= lo)].sort_values("filed")
        first = x.iloc[0] if len(x) else None
        lead.append(dict(ticker=t, group=group, event=event,
                         first_flag_filed=first.filed if first is not None else None,
                         first_flag_year=int(first.year) if first is not None else None,
                         lead_months=round((pd.Timestamp(event) - pd.Timestamp(first.filed)).days / 30.4, 1) if first is not None else None,
                         misstated_years=list(S[(S.ticker == t) & S.misstated].year)))
    L = pd.DataFrame(lead)
    L.to_csv(os.path.join(HERE, "data", "multi_leadtime.csv"), index=False)
    pd.set_option("display.width", 220)
    print("\n", M.to_string())
    print("\n", L.to_string())
