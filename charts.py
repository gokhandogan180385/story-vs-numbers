"""MiMedx pilot — charts (PNG) for the Word report. Palette: colorblind-safe categorical colors."""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

HERE = os.path.dirname(os.path.abspath(__file__))
D = lambda f: os.path.join(HERE, "data", f)
C = lambda f: os.path.join(HERE, "charts", f)
SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e1"
S = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]  # categorical slots 1-4, fixed order
CO = {"MDXG": S[0], "OSIR": S[1], "PEER_A": S[2]}
NAME = {"MDXG": "MiMedx (SEC case)", "OSIR": "Osiris (SEC case)", "PEER_A": "Peer A (medical devices, clean peer)"}
plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "axes.edgecolor": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False})

first = pd.read_csv(D("panel_first_reported.csv"))
ben = pd.read_csv(D("beneish.csv"))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(C(name), dpi=200)
    plt.close(fig)


# 1. MiMedx: sales vs receivables vs operating cash flow vs net income (as first reported)
m = first[(first.ticker == "MDXG") & first.year.between(2011, 2016)]
fig, ax = plt.subplots(figsize=(7.5, 4))
for col, lab, c in [("revenue", "Revenue", S[0]), ("ar", "Accounts receivable", S[1]),
                    ("cfo", "Operating cash flow", S[2]), ("ni", "Net income", S[3])]:
    ax.plot(m.year, m[col] / 1e6, color=c, lw=2, marker="o", ms=5, label=lab)
    ax.annotate(f"{m[col].iloc[-1]/1e6:,.0f}", (m.year.iloc[-1], m[col].iloc[-1] / 1e6),
                xytext=(6, 0), textcoords="offset points", va="center", color=INK2, fontsize=9)
ax.axvspan(2014.5, 2015.5, color="#f0efec", zorder=0)
ax.text(2015, ax.get_ylim()[1] * 0.92, "2015: receivables double,\ncash flow stays flat", ha="center",
        fontsize=8.5, color=INK2)
ax.set_title("MiMedx as originally reported ($ millions)", loc="left", fontsize=11, color=INK)
ax.set_xlim(2010.7, 2016.6)
ax.legend(loc="upper left", fontsize=8.5)
save(fig, "01_mimedx_sales_vs_cash.png")

# 2. Days sales outstanding (how many days of sales are sitting unpaid), three companies
fig, ax = plt.subplots(figsize=(7.5, 3.8))
for t in CO:
    b = ben[(ben.ticker == t) & ben.DSO.notna()]
    ax.plot(b.year, b.DSO, color=CO[t], lw=2, marker="o", ms=5, label=NAME[t])
ax.set_title("Days of sales not yet collected (DSO), as first reported", loc="left", fontsize=11)
ax.set_ylabel("days")
ax.legend(fontsize=8.5)
save(fig, "02_dso_peers.png")

# 3. Beneish M-score by year with the -1.78 threshold
fig, ax = plt.subplots(figsize=(7.5, 3.8))
for t in CO:
    b = ben[(ben.ticker == t) & (ben.year <= 2018)]
    ax.plot(b.year, b.M, color=CO[t], lw=2, marker="o", ms=5, label=NAME[t])
ax.axhline(-1.78, color=INK2, lw=1, ls=(0, (4, 3)))
ax.text(2015.6, -1.5, "above −1.78 = Beneish risk zone", fontsize=8.5, color=INK2)
ax.set_ylim(-6, 3.5)
ax.set_title("Beneish M-score (higher = more manipulation risk)", loc="left", fontsize=11)
ax.legend(fontsize=8.5, loc="lower left")
save(fig, "03_mscore.png")

# 4. FY2016: original vs restated
items = [("Revenue", 245.0, 221.7), ("Net income", 12.0, 0.4), ("Receivables", 67.2, 1.9),
         ("Total assets", 193.3, 117.3), ("Equity", 133.0, 48.1)]
fig, ax = plt.subplots(figsize=(7.5, 3.8))
x = range(len(items))
ax.bar([i - 0.2 for i in x], [a for _, a, _ in items], width=0.38, color=S[0], label="Original 10-K (Mar 1, 2017)")
ax.bar([i + 0.2 for i in x], [b for _, _, b in items], width=0.38, color=S[1], label="Restated 10-K (Mar 17, 2020)")
for i, (_, a, b) in enumerate(items):
    ax.text(i - 0.2, a + 3, f"{a:,.1f}", ha="center", fontsize=8.5, color=INK2)
    ax.text(i + 0.2, b + 3, f"{b:,.1f}", ha="center", fontsize=8.5, color=INK2)
ax.set_xticks(list(x), [n for n, _, _ in items])
ax.set_title("MiMedx 2016: what was reported vs. the truth ($ millions)", loc="left", fontsize=11)
ax.legend(fontsize=8.5)
save(fig, "04_restatement_fy2016.png")

# 5. Stock price with model flag, news and EDGAR events
p = pd.read_csv(D("prices_MDXG_monthly.csv"), header=[0, 1], index_col=0, parse_dates=True)
close = p[("Close", "MDXG")].dropna()
ev = pd.read_csv(D("news_timeline_MDXG.csv"), parse_dates=["date"])
fig, ax = plt.subplots(figsize=(7.5, 4.6))
ax.plot(close.index, close.values, color=S[0], lw=2, zorder=3)
style = {"model": (S[1], "-", "Model flag"), "news": (S[3], (0, (1, 2)), "News"),
         "company": (S[3], (0, (1, 2)), "News"), "edgar": (INK2, (0, (4, 3)), "EDGAR filing")}
short = {"2016-02-29": "1 Model flag", "2017-10-31": "2 Short-seller reports", "2018-02-20": "3 Investigation 8-K",
         "2018-06-07": "4 Restatement notice", "2018-11-07": "5 Delisting", "2020-03-17": "6 Restated 10-K"}
seen = set()
for r in ev.itertuples():
    col, ls, lab = style[r.layer]
    ax.axvline(r.date, color=col, lw=1.4 if r.layer == "model" else 1, ls=ls, zorder=2,
               label=None if lab in seen else lab)
    seen.add(lab)
    k = r.date.strftime("%Y-%m-%d")
    if k in short:
        ax.text(r.date, close.max() * 1.02, short[k].split()[0], ha="center", fontsize=8.5, color=INK, fontweight="bold")
ax.set_ylim(0, close.max() * 1.1)
ax.set_title("MiMedx share price ($) with model flag, news and EDGAR events", loc="left", fontsize=11)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.legend(fontsize=8, loc="lower right")
fig.text(0.01, 0.01, "  ".join(short.values()), fontsize=7.5, color=INK2)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(C("05_price_timeline.png"), dpi=200)
plt.close(fig)

# 6. Story vs numbers, quarterly: press-release hype (top) and receivables vs revenue growth (bottom)
sv = pd.read_csv(D("story_vs_numbers_MDXG.csv"), parse_dates=["filed", "quarter_end"])
sv["gap"] = sv.ar_growth_yoy_pct - sv.revenue_growth_yoy_pct
med = sv.hype_per_1000.median()
sv["mismatch_flag"] = (sv.gap > 25) & (sv.hype_per_1000 >= med)
sv.to_csv(D("story_vs_numbers_MDXG.csv"), index=False)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.5, 5.6), sharex=True, gridspec_kw={"height_ratios": [1, 1.2]})
a1.bar(sv.filed, sv.hype_per_1000, width=20, color=[S[1] if f else S[0] for f in sv.mismatch_flag])
a1.axhline(med, color=INK2, lw=1, ls=(0, (4, 3)))
a1.set_title("Story: hype words per 1,000 words in MiMedx earnings releases", loc="left", fontsize=10.5)
a1.text(sv.filed.min(), med + 1, " median", fontsize=8, color=INK2)
q = sv.dropna(subset=["revenue_growth_yoy_pct"]).drop_duplicates("quarter_end")
a2.plot(q.quarter_end, q.revenue_growth_yoy_pct, color=S[0], lw=2, marker="o", ms=4, label="Revenue growth, year over year %")
a2.plot(q.quarter_end, q.ar_growth_yoy_pct, color=S[2], lw=2, marker="o", ms=4, label="Receivables growth, year over year %")
a2.axhline(0, color=GRID, lw=1)
a2.set_title("Numbers: receivables vs revenue growth (as first reported)", loc="left", fontsize=10.5)
a2.legend(fontsize=8, loc="upper right")
for d in sv[sv.mismatch_flag].filed:
    a1.text(d, 0.5, "!", ha="center", fontsize=9, color=SURF, fontweight="bold")
a2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
fig.text(0.01, 0.005, "Orange bars = mismatch flag: hype at or above median while receivables grow 25+ points faster than revenue.",
         fontsize=7.5, color=INK2)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(C("06_story_vs_numbers.png"), dpi=200)
plt.close(fig)
print("flags:", list(sv[sv.mismatch_flag].filed.dt.strftime("%Y-%m-%d")))

# 7. Insider trading (Form 4): open-market purchases (up) and sales (down) by month, with price on top
im = pd.read_csv(D("insider_monthly_MDXG.csv"), parse_dates=["date"])
im = im[(im.date >= "2013-01-01") & (im.date <= "2018-12-31")]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.5, 5.2), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
pc = close[(close.index >= "2013-01-01") & (close.index <= "2018-12-31")]
a1.plot(pc.index, pc.values, color=S[0], lw=2)
a1.set_title("MiMedx share price ($)", loc="left", fontsize=10.5)
for d in ["2015-10-13", "2016-01-11"]:
    for ax in (a1, a2):
        ax.axvline(pd.Timestamp(d), color=S[1], lw=1.2)
a1.text(pd.Timestamp("2015-10-13"), pc.max() * 0.95, " mismatch\n flags", fontsize=8, color=INK2, va="top")
a2.bar(im.date, im.purchase_value / 1e6, width=25, color=S[2], label="Purchases")
a2.bar(im.date, -im.sale_value / 1e6, width=25, color=S[3], label="Sales")
a2.axhline(0, color=INK2, lw=0.8)
a2.set_title("Insider open-market trades per month ($ millions; sales shown below zero)", loc="left", fontsize=10.5)
a2.legend(fontsize=8, loc="lower left")
a2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
fig.tight_layout()
fig.savefig(C("07_insiders.png"), dpi=200)
plt.close(fig)

# 8. Scaled test: months of warning before the restatement notice, per case, two signal types
lt = pd.read_csv(D("multi_leadtime.csv"))
wl = pd.read_csv(D("warnings_leadtime.csv"))
wl = wl[wl.role == "case"].set_index("ticker")
NM = {"MDXG": "MiMedx", "OSIR": "Osiris", "SNCR": "Synchronoss", "SMCI": "Super Micro", "GVA": "Granite",
      "PLUG": "Plug Power", "IDEX": "Ideanomics", "TUP": "Tupperware", "TIO": "Tingo"}
lt = lt.set_index("ticker").loc[list(NM)]
fig, ax = plt.subplots(figsize=(7.5, 4.4))
y = range(len(NM))[::-1]
for yi, t in zip(y, NM):
    a = lt.loc[t, "lead_months"]
    b = wl.loc[t, "lead_months"]
    ax.plot([0, max(x for x in (a, b) if pd.notna(x))], [yi, yi], color=GRID, lw=1, zorder=1)
    if pd.notna(a):
        ax.scatter(a, yi + 0.12, s=60, color=S[0], zorder=3, label="Numbers flag (M-score / combined)" if t == "MDXG" else None)
    else:
        ax.text(-1, yi + 0.12, "missed", fontsize=7.5, color=INK2, ha="right", va="center")
    ax.scatter(b, yi - 0.12, s=60, color=S[1], marker="D", zorder=3, label="EDGAR warning (late filing / auditor / listing)" if t == "MDXG" else None)
ax.set_yticks(list(y), [f"{NM[t]} ({lt.loc[t, 'event'][:4]})" for t in NM])
ax.set_xlim(-8, 52)
ax.set_xlabel("months before the restatement notice")
ax.set_title("How early each signal fired (within 4 years before the notice)", loc="left", fontsize=11)
ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.45, -0.16), ncol=2)
save(fig, "08_scaled_leadtime.png")

# 9. Year-over-year whole-10-K similarity: cases vs peers
sm = pd.read_csv(D("similarity.csv"))
sm = sm[sm.full_sim_tfidf.notna()]
cut = sm[sm.role == "peer"].full_sim_tfidf.quantile(0.20)
fig, ax = plt.subplots(figsize=(7.5, 3.6))
import numpy as np
rng = np.random.default_rng(0)
for k, (role, col, lab) in enumerate([("peer", S[2], "Clean peers"), ("case", S[0], "Restatement cases")]):
    v = sm[sm.role == role].full_sim_tfidf
    ax.scatter(v, k + rng.uniform(-0.15, 0.15, len(v)), s=36, color=col, alpha=0.85, label=f"{lab} (median {v.median():.3f}, n={len(v)})")
ax.axvline(cut, color=INK2, lw=1, ls=(0, (4, 3)))
ax.text(cut - 0.004, 1.42, "flag zone: below peers' 20th percentile", fontsize=8, color=INK2, ha="right")
ax.set_yticks([0, 1], ["Clean peers", "Restatement cases"])
ax.set_ylim(-0.5, 1.6)
ax.set_xlabel("similarity of a 10-K with the previous year's 10-K (1 = identical)")
ax.set_title("How much of the 10-K was rewritten, year over year", loc="left", fontsize=11)
ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.45, -0.22), ncol=2)
save(fig, "09_text_similarity.png")
print("charts done")

