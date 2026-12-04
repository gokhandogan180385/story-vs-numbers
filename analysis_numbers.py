"""MiMedx pilot — numbers layer.

Builds an annual panel from SEC XBRL company facts for MiMedx (MDXG, SEC enforcement case),
Osiris Therapeutics (OSIR, SEC enforcement case) and Peer A (medical devices) (PEER_A, clean peer).

Two views of every number:
  * as first reported  -> value from the earliest 10-K that reported that fiscal year
                          (what an investor could see at the time; no hindsight)
  * latest             -> value from the most recent filing (includes restatements)

Outputs (data/): panel_first_reported.csv, panel_latest.csv, beneish.csv,
benford_by_filing.csv, restatement_diff_<T>.csv
"""
import json, os, math
from collections import defaultdict
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")
OUT = os.path.join(HERE, "data")
COMPANIES = {"MDXG": "MiMedx (SEC case)", "OSIR": "Osiris (SEC case)", "PEER_A": "Peer A (medical devices, clean peer)"}
YEARS = range(2011, 2020)

# XBRL tags tried in order for each concept (companies use different tags over time)
TAGS = {
    "revenue": ["Revenues", "SalesRevenueNet", "SalesRevenueGoodsNet",
                "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax"],
    "cogs": ["CostOfGoodsSold", "CostOfRevenue", "CostOfGoodsAndServicesSold",
             "CostOfGoodsSoldExcludingDepreciationDepletionAndAmortization"],
    "sga": ["SellingGeneralAndAdministrativeExpense"],
    "dep": ["Depreciation", "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
            "DepreciationAmortizationAndAccretionNet"],
    "ar": ["AccountsReceivableNetCurrent", "AccountsReceivableNet"],
    "ca": ["AssetsCurrent"],
    "ppe": ["PropertyPlantAndEquipmentNet"],
    "ta": ["Assets"],
    "cl": ["LiabilitiesCurrent"],
    "ltd": ["LongTermDebtNoncurrent", "LongTermDebt", "ConvertibleNotesPayable"],
    "ni": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
}
DURATION = {"revenue", "cogs", "sga", "dep", "ni", "cfo"}


def load(t):
    return json.load(open(os.path.join(RAW, f"companyfacts_{t}.json")))["facts"].get("us-gaap", {})


def annual_points(facts, tag, duration):
    """{fiscal_year: [(filed, form, accn, value), ...]} for full-year values in 10-K filings."""
    out = defaultdict(list)
    for u in facts.get(tag, {}).get("units", {}).get("USD", []):
        if not u["form"].startswith("10-K"):
            continue
        end = pd.Timestamp(u["end"])
        if duration:
            if "start" not in u:
                continue
            days = (end - pd.Timestamp(u["start"])).days
            if not 350 <= days <= 380:
                continue
        elif "start" in u:
            continue
        if end.month != 12:  # all three companies have December fiscal year ends
            continue
        out[end.year].append((u["filed"], u["form"], u["accn"], u["val"]))
    return out


def build_panel(t, which):
    facts = load(t)
    rows = {y: {"ticker": t, "year": y} for y in YEARS}
    for concept, tags in TAGS.items():
        for y in YEARS:
            best = None
            for tag in tags:  # first tag that has a value for this year wins
                pts = annual_points(facts, tag, concept in DURATION).get(y)
                if pts and concept == "ar":  # a 0 receivable next to a nonzero one is a tagging quirk
                    pts = [p for p in pts if p[3] != 0]
                if pts:
                    pts = sorted(pts)
                    best = pts[0] if which == "first" else pts[-1]
                    rows[y][concept + "_tag"] = tag
                    break
            rows[y][concept] = best[3] if best else np.nan
            if concept == "sga" and not best:  # some filers split SG&A into two lines
                parts = []
                for tag in ("SellingAndMarketingExpense", "GeneralAndAdministrativeExpense"):
                    pts = sorted(annual_points(facts, tag, True).get(y, []))
                    if pts:
                        parts.append((pts[0] if which == "first" else pts[-1])[3])
                if len(parts) == 2:
                    rows[y]["sga"] = sum(parts)
                    rows[y]["sga_tag"] = "Selling+G&A"
            if concept == "revenue" and best:
                rows[y]["filed"] = best[0]
    return pd.DataFrame(rows.values())


def beneish(p):
    """8-variable Beneish M-score. Missing inputs -> neutral index (1.0; TATA 0) and are counted."""
    p = p.sort_values("year").reset_index(drop=True)
    out = []
    for i in range(1, len(p)):
        c, l = p.loc[i], p.loc[i - 1]
        miss = []

        def ratio(a, b, name, neutral=1.0):
            if any(pd.isna(x) for x in (a, b)) or b == 0:
                miss.append(name)
                return neutral
            r = a / b
            if not 0.25 <= r <= 4:  # cap extreme indices (tiny denominators), noted in output
                miss.append(name + "*capped")
                r = min(max(r, 0.25), 4)
            return r

        s, s0 = c.revenue, l.revenue
        dsri = ratio(c.ar / s if s else np.nan, l.ar / s0 if s0 else np.nan, "DSRI")
        gm = (s - c.cogs) / s if s else np.nan
        gm0 = (s0 - l.cogs) / s0 if s0 else np.nan
        gmi = ratio(gm0, gm, "GMI")
        aq = 1 - (c.ca + c.ppe) / c.ta
        aq0 = 1 - (l.ca + l.ppe) / l.ta
        aqi = ratio(aq, aq0, "AQI")
        sgi = ratio(s, s0, "SGI")
        d = c.dep / (c.dep + c.ppe) if not pd.isna(c.dep) else np.nan
        d0 = l.dep / (l.dep + l.ppe) if not pd.isna(l.dep) else np.nan
        depi = ratio(d0, d, "DEPI")
        sgai = ratio(c.sga / s if s else np.nan, l.sga / s0 if s0 else np.nan, "SGAI")
        tata = (c.ni - c.cfo) / c.ta if not any(pd.isna(x) for x in (c.ni, c.cfo, c.ta)) else (miss.append("TATA") or 0.0)
        ltd, ltd0 = (0 if pd.isna(c.ltd) else c.ltd), (0 if pd.isna(l.ltd) else l.ltd)
        lvgi = ratio((c.cl + ltd) / c.ta, (l.cl + ltd0) / l.ta, "LVGI")
        m = (-4.84 + 0.92 * dsri + 0.528 * gmi + 0.404 * aqi + 0.892 * sgi + 0.115 * depi
             - 0.172 * sgai + 4.679 * tata - 0.327 * lvgi)
        out.append(dict(ticker=c.ticker, year=int(c.year), M=m, DSRI=dsri, GMI=gmi, AQI=aqi, SGI=sgi,
                        DEPI=depi, SGAI=sgai, TATA=tata, LVGI=lvgi,
                        DSO=(c.ar / s * 365) if s else np.nan,
                        flag=m > -1.78, missing=",".join(miss)))
    return pd.DataFrame(out)


BENFORD = np.log10(1 + 1 / np.arange(1, 10))


def benford_by_filing(t):
    """First-digit test over every USD value reported in each 10-K (all tags, |value| >= 10)."""
    facts = load(t)
    by_accn = defaultdict(list)
    meta = {}
    for tag, body in facts.items():
        for u in body.get("units", {}).get("USD", []):
            if u["form"] in ("10-K", "10-K/A") and abs(u["val"]) >= 10:
                by_accn[u["accn"]].append(abs(u["val"]))
                meta[u["accn"]] = (u["filed"], u["form"], u.get("fy"))
    rows = []
    for accn, vals in by_accn.items():
        digits = [int(str(int(v))[0]) for v in vals]
        obs = np.bincount(digits, minlength=10)[1:] / len(digits)
        mad = float(np.mean(np.abs(obs - BENFORD)))
        verdict = ("close" if mad < 0.006 else "acceptable" if mad < 0.012
                   else "marginal" if mad < 0.015 else "nonconformity")
        filed, form, fy = meta[accn]
        rows.append(dict(ticker=t, accn=accn, filed=filed, form=form, fy=fy, n=len(vals),
                         MAD=round(mad, 4), verdict=verdict,
                         **{f"d{i}": round(obs[i - 1], 3) for i in range(1, 10)}))
    return pd.DataFrame(rows).sort_values("filed")


def restatement_diff(t):
    """Every annual value that changed between its first and its latest 10-K version."""
    facts = load(t)
    rows = []
    for tag, body in facts.items():
        for unit, pts in body.get("units", {}).items():
            if unit != "USD":
                continue
            groups = defaultdict(list)
            for u in pts:
                if u["form"].startswith("10-K"):
                    groups[(u.get("start"), u["end"])].append((u["filed"], u["val"]))
            for (start, end), vs in groups.items():
                vs = sorted(vs)
                first, last = vs[0][1], vs[-1][1]
                if first != last and max(abs(first), abs(last)) >= 1e5:
                    rows.append(dict(tag=tag, start=start, end=end, first_filed=vs[0][0], original=first,
                                     last_filed=vs[-1][0], latest=last, change=last - first,
                                     pct=(last - first) / abs(first) * 100 if first else np.nan))
    df = pd.DataFrame(rows)
    return df.sort_values("change", key=abs, ascending=False) if len(df) else df


if __name__ == "__main__":
    first = pd.concat([build_panel(t, "first") for t in COMPANIES])
    latest = pd.concat([build_panel(t, "latest") for t in COMPANIES])
    first.to_csv(os.path.join(OUT, "panel_first_reported.csv"), index=False)
    latest.to_csv(os.path.join(OUT, "panel_latest.csv"), index=False)
    b = pd.concat([beneish(first[first.ticker == t]) for t in COMPANIES])
    b.to_csv(os.path.join(OUT, "beneish.csv"), index=False)
    bf = pd.concat([benford_by_filing(t) for t in COMPANIES])
    bf.to_csv(os.path.join(OUT, "benford_by_filing.csv"), index=False)
    for t in ("MDXG", "OSIR"):
        restatement_diff(t).to_csv(os.path.join(OUT, f"restatement_diff_{t}.csv"), index=False)
    pd.set_option("display.width", 200)
    print(first[["ticker", "year", "revenue", "ar", "ni", "cfo", "ta"]].to_string())
    print(b[["ticker", "year", "M", "DSRI", "SGI", "TATA", "DSO", "flag", "missing"]].round(2).to_string())
    print(bf[["ticker", "filed", "form", "n", "MAD", "verdict"]].to_string())
