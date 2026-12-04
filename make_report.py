"""Builds 'Story vs Numbers - Pilot Report.docx' from the data/ and charts/ outputs."""
import os
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches

HERE = os.path.dirname(os.path.abspath(__file__))
D = lambda f: os.path.join(HERE, "data", f)
C = lambda f: os.path.join(HERE, "charts", f)
b = pd.read_csv(D("beneish.csv"))
bf = pd.read_csv(D("benford_by_filing.csv"))
tt = pd.read_csv(D("text_tone_MDXG.csv"))

d = Document()
d.styles["Normal"].font.name = "Calibri"
d.styles["Normal"].font.size = Pt(11)


def T(head, rows):
    t = d.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]
        c.text = ""
        c.paragraphs[0].add_run(h).bold = True
    for r in rows:
        cs = t.add_row().cells
        for i, v in enumerate(r):
            cs[i].text = str(v)
    d.add_paragraph()


def B(items):
    for i in items:
        d.add_paragraph(i, style="List Bullet")


def fig(name, caption):
    d.add_picture(C(name), width=Inches(6.3))
    p = d.add_paragraph(caption)
    p.runs[0].italic = True


d.add_heading("Story vs. Numbers: Could public data have caught MiMedx (and 8 other restatements) early?", 0)
p = d.add_paragraph("Gokhan Dogan · Research prototype v0.1, December 2026 · "
                    "All data public (SEC EDGAR, Yahoo Finance). Outputs are risk flags, not accusations.")
p.runs[0].italic = True

d.add_heading("1. The question", 1)
d.add_paragraph("Using only information that was public at the time, would simple data-mining checks on SEC filings "
                "have flagged MiMedx Group before its accounting problems became public? And would they stay quiet "
                "for a clean company in the same industry?")

d.add_heading("2. Companies and ground truth (verified on EDGAR)", 1)
T(["Company", "Role", "SIC", "Events on EDGAR"], [
    ["MiMedx Group (MDXG)", "SEC enforcement case (2019)", "3841 Surgical & medical instruments",
     "Late-filing notices (NT 10-K) Mar 2, 2018 and Mar 1, 2019 · Restatement notice (8-K Item 4.02) Jun 7, 2018 · "
     "Restated 10-K Mar 17, 2020 (2015 and 2016 figures restated)"],
    ["Osiris Therapeutics (OSIR)", "SEC enforcement case (2017)", "2836 Biological products",
     "Restatement notices (8-K Item 4.02) Nov 20, 2015 and Mar 15, 2016 · several late-filing notices 2014–2018 · "
     "10-K/A Mar 27, 2017"],
    ["Peer A (medical devices)", "Clean peer", "–", "No restatement notices found"],
])
d.add_paragraph("Background to cite from SEC press releases in the final project (not re-verified in this pilot): "
                "the SEC charged MiMedx and former executives in 2019 over revenue recognition with distributors, "
                "and the SEC also charged Osiris over its 2014–2015 accounting.")

d.add_heading("3. Data", 1)
T(["Dataset", "Used for", "Size in pilot"], [
    ["SEC XBRL company facts API (data.sec.gov)", "Every reported number, every version, per filing", "3 companies, ~8 MB"],
    ["SEC submissions API", "Filing dates, late-filing and restatement notices", "3 companies"],
    ["MiMedx 10-K documents (FY2012–FY2020)", "Text tone of management's discussion (MD&A)", "8 filings"],
    ["MiMedx earnings press releases (8-K Item 2.02, Exhibit 99.1)", "Story layer: hype and tone vs the quarter's numbers", "41 releases, Mar 2013 – Apr 2018"],
    ["SEC XBRL quarterly facts (10-Q/10-K)", "Quarterly revenue, receivables, DSO as first reported", "2013–2018"],
    ["SEC Form 4 insider filings (raw XML)", "Insider open-market buys and sales", "132 filings, 194 transactions, 2013–2018"],
    ["SEC XBRL company facts + full filing histories, 18 companies", "Scaled test: 9 restatement cases, 9 clean peers", "about 67 MB, fiscal years 2013–2024"],
    ["Yahoo Finance (yfinance)", "Monthly share price 2013–2020", "96 months"],
    ["GDELT news API", "News volume and tone", "NOT collected: GDELT rate-limited this connection; retrying"],
    ["News timeline (data/news_timeline_MDXG.csv)", "Dated public events with sources", "11 events; EDGAR-verified or marked 'secondary'"],
])

d.add_heading("4. Methods", 1)
B(["As first reported: for each year, the value from the earliest 10-K that reported it, so there is no hindsight. "
   "The latest version is kept separately to measure the restatement.",
   "Beneish M-score (8 ratios: receivables vs sales, gross margin, asset quality, sales growth, depreciation, "
   "SG&A, accruals, leverage). Threshold −1.78. Extreme ratios capped to 0.25–4 (noted per year in beneish.csv).",
   "Days sales outstanding (DSO): how many days of sales sit unpaid. Compared with the peer.",
   "Accruals: profit minus operating cash flow, divided by total assets.",
   "Benford's law: first-digit test over all dollar values in each 10-K. Mean absolute deviation (MAD), "
   "Nigrini thresholds (above 0.015 = nonconformity).",
   "Original vs restated: every value that changed between its first and latest 10-K version.",
   "Text tone: Loughran-McDonald finance dictionary on the MD&A section; counts of key words."])

d.add_heading("5. Results", 1)
d.add_heading("5.1 The restatement: what was reported vs. the truth", 2)
fig("04_restatement_fy2016.png", "Figure 1. MiMedx fiscal 2016, original 10-K vs restated 10-K (EDGAR XBRL).")
d.add_paragraph("2016 net income fell 97% (from $12.0M to $0.4M), receivables from $67.2M to $1.9M, total assets "
                "39%, and shareholders' equity 64%. The restated balance sheet adds up exactly (cash $30.3M + "
                "receivables $1.9M + inventory $15.9M + other $11.4M = current assets $59.5M). "
                "2015 equity was restated too ($108.0M → $34.7M).")

d.add_heading("5.2 Sales that don't turn into cash", 2)
fig("01_mimedx_sales_vs_cash.png", "Figure 2. MiMedx as originally reported. In 2015 receivables doubled "
    "($26.7M → $53.8M) and profit jumped ($6.2M → $29.4M) while operating cash flow barely moved ($16.8M → $18.8M).")
fig("02_dso_peers.png", "Figure 3. Days sales outstanding. MiMedx about 100 days in 2012–2016 vs about 52 for "
    "the clean peer; after the cleanup it fell to 74, 52 and 39 days.")

d.add_heading("5.3 Beneish M-score", 2)
fig("03_mscore.png", "Figure 4. M-score by year, as first reported. Dashed line = −1.78.")
rows = []
for t in ["MDXG", "OSIR", "PEER_A"]:
    x = b[b.ticker == t]
    rows.append([t, f"{int(x.flag.sum())} of {len(x)}",
                 ", ".join(str(y) for y in x[x.flag].year) or "none"])
T(["Company", "Years flagged", "Which years"], rows)
B(["MiMedx: flagged for FY2015 from the 10-K filed Feb 29, 2016 — about 27 months before the restatement notice "
   "(Jun 7, 2018). Main drivers: receivables growing faster than sales (DSRI 1.27) and profit above cash flow "
   "(positive accruals).",
   "MiMedx 2012–2013 flags are driven mostly by very fast growth (sales ×3.5 and ×2.2). Fast growth alone pushes the "
   "score up, so growth companies get false alarms. Needs a growth adjustment.",
   "Peer A (medical devices, clean peer): never flagged in 8 years. No false positives.",
   "Osiris: flagged 2012–2014 and 2018, but its data has gaps (several years only exist in restated form) and "
   "capped ratios. Treat as indicative only."])

d.add_heading("5.4 Benford's law", 2)
pre = bf[bf.filed < "2020"].groupby("ticker").verdict.value_counts().unstack(fill_value=0)
T(["Company (10-Ks filed before 2020)", "acceptable", "marginal", "nonconformity"],
  [[t, int(pre.loc[t].get("acceptable", 0)), int(pre.loc[t].get("marginal", 0)),
    int(pre.loc[t].get("nonconformity", 0))] for t in ["MDXG", "OSIR", "PEER_A"]])
d.add_paragraph("Before 2020 Benford separated the groups: the clean peer had no nonconforming filing, Osiris had 5 "
                "and MiMedx 2 (including the original FY2016 10-K, MAD 0.019). But after 2020 the clean peer also "
                "failed twice, and each filing has only 130–940 numbers. Conclusion: a supporting signal, not a "
                "verdict on its own.")

d.add_heading("5.5 Story layer: MiMedx's own words (MD&A tone)", 2)
T(["Fiscal year", "Negative words %", "Positive words %", "\"distributor\" mentions", "\"restat…\" mentions"],
  [[r.fiscal_year, r.negative_pct, r.positive_pct, r.mentions_distributor, r.mentions_restat]
   for r in tt.itertuples()])
d.add_paragraph("Honest result: the dictionary tone of the 10-K was mildly negative every year and roughly doubled "
                "only after the scandal (legal and investigation language). It did not warn early. One clue: "
                "mentions of distributors jumped from 6 to 13 in the FY2016 10-K, and distributors were exactly "
                "where the problem was. So the \"story\" layer was tested in two more places: the earnings press releases (section 5.8 — this is "
                "where the early mismatch flag of Oct 13, 2015 came from) and a sourced news timeline (section 5.6; "
                "GDELT news volume is still pending).")

d.add_heading("5.6 Timeline", 2)
fig("05_price_timeline.png", "Figure 5. MiMedx monthly share price with the model flag (orange), news (dotted) "
    "and EDGAR filings (dashed). The price fell from about $16.75 (Jan 2018) to $4.25 (Jul 2018).")
ev = pd.read_csv(D("news_timeline_MDXG.csv"))
T(["Date", "Event", "Source", "Check"], [[r.date, r.event, r.source, r.source_quality] for r in ev.itertuples()])
d.add_paragraph("Dates marked 'secondary' come from Wikipedia, BioSpace or the New York Post and should be replaced with "
                "primary sources (the short-seller reports themselves, SEC releases) in the final project. Events marked "
                "'month only' show the 1st of the month.")
d.add_paragraph("Lead time: the model flag (Feb 29, 2016) came about 20 months before the short-seller reports "
                "(fall 2017), about 2 years before the company's own investigation 8-K (Feb 20, 2018) and 27 months "
                "before the restatement notice (Jun 7, 2018).")

d.add_heading("5.7 Filing-behavior signals (machine-readable)", 2)
d.add_paragraph("Every 8-K carries item codes, so warning events can be detected automatically from EDGAR without "
                "reading any text. MiMedx in 2018 had them all:")
T(["Signal", "8-K item / form", "MiMedx date(s)"], [
    ["Earnings postponed + investigation", "Items 2.02 / 7.01 with investigation wording", "2018-02-20"],
    ["Late annual report", "NT 10-K", "2018-03-02, 2019-03-01"],
    ["Exchange listing problem", "Item 3.01", "2018-03-05, 2018-05-18, 2018-11-07"],
    ["Statements no longer reliable", "Item 4.02", "2018-06-07"],
    ["Auditor change", "Item 4.01", "2018-12-07"],
])
d.add_paragraph("These are late signals (the problem is already surfacing), but they are precise and free. In the full "
                "project they serve two jobs: an automatic alert, and ground-truth labels for training and testing the "
                "early signals.")

d.add_heading("5.8 Story vs. numbers: earnings press releases", 2)
d.add_paragraph("MiMedx put out 41 earnings releases in 2013–2018. From 2015 it issued a short 'pre-announcement' "
                "about two weeks before each full report, with headlines like 'Revenue Exceeds Upper End of Guidance'. "
                "I counted hype phrases (record, strong, exceeded, robust, momentum, raised guidance and similar) per "
                "1,000 words of narrative text, and compared them with the same quarter's numbers.")
fig("06_story_vs_numbers.png", "Figure 6. Top: hype per 1,000 words in each release (orange = mismatch flag). "
    "Bottom: year-over-year growth of revenue and receivables, as first reported.")
sv = pd.read_csv(D("story_vs_numbers_MDXG.csv"))
fl = sv[sv.mismatch_flag]
T(["Release", "Quarter", "Hype /1,000 words", "Revenue growth YoY", "Receivables growth YoY", "DSO (days)"],
  [[r.filed, str(r.quarter_end)[:10], r.hype_per_1000, f"{r.revenue_growth_yoy_pct:.0f}%", f"{r.ar_growth_yoy_pct:.0f}%",
    f"{r.dso:.0f}"] for r in fl.itertuples()])
B(["Mismatch rule (simple, first version): hype at or above the median AND receivables growing at least 25 points "
   "faster than revenue. It fired on Oct 13, 2015 and Jan 11, 2016.",
   "That is about 4.5 months earlier than the annual M-score flag (Feb 29, 2016), about 2 years before the "
   "short-seller reports and about 2 years and 8 months before the restatement notice.",
   "In Q3–Q4 2015 receivables grew about 100% a year while revenue grew 31–46%; days sales outstanding rose from "
   "61 (Q4 2014) to 94 (Q4 2015). The releases kept the 'exceeds guidance' tone.",
   "Hype peaked in Q2–Q3 2017 (about 32 per 1,000 words), during the public fight with short sellers. By then "
   "receivables growth had slowed, so the rule did not fire. A future version should also watch 'hype rising while "
   "scrutiny rises'.",
   "After the scandal the language flips: the Feb 20, 2018 release has 1 hype phrase and 5 mentions of the "
   "investigation; Apr 26, 2018 ('unreviewed' results) has 10."])
d.add_paragraph("Caveats: the hype word list was chosen by us and needs testing on other companies; 2 flags is not "
                "statistics. Next: the same rule on peers (does Peer A trigger it?) and FinBERT sentiment.")

d.add_heading("5.9 Insider trading (Form 4)", 2)
d.add_paragraph("Every Form 4 filed for MiMedx in 2013–2018 was parsed: 194 transactions. Most are grants, option "
                "exercises and tax withholding. The signal that matters is open-market trading: code S (sale) and "
                "code P (purchase).")
fig("07_insiders.png", "Figure 7. Top: share price. Bottom: insider open-market purchases (green, up) and sales "
    "(yellow, down) per month. Orange lines: the two story-vs-numbers flags.")
T(["Year", "Open-market sales ($M)", "Open-market purchases ($M)"],
  [["2013", "1.50", "0.07"], ["2014", "3.04", "0"], ["2015", "2.52", "1.11"], ["2016", "0.56", "0.95"],
   ["2017", "2.46", "0"], ["2018", "0", "0"]])
B(["The textbook signal (heavy insider selling right before the collapse) did NOT appear. Sales were steady and "
   "moderate (about $10M over five years, 80% by the President/COO), and stopped completely in 2018.",
   "The opposite appeared instead: the Chairman & CEO bought about $1.0M of stock on Nov 10, 2015 — four weeks after "
   "the first mismatch flag — and another $0.95M in May 2016, both while the numbers were later restated. "
   "A public insider purchase sends a confidence message to the market.",
   "Lesson for the model: insider trading is not a one-direction signal. 'Insiders buying while the story-vs-numbers "
   "gap is wide' may be a red flag too. One case is not proof; this must be tested on the other restatement cases and peers.",
   "Context to verify in the SEC complaint (2019) before citing: the former CEO and COO were among the executives "
   "the SEC charged."])

d.add_heading("5.10 Scaling up: 9 restatement cases and 9 clean peers (2015–2023)", 2)
d.add_paragraph("To test whether MiMedx was a lucky hit, the numbers layer and the EDGAR warning layer were run on "
                "9 companies that filed a restatement notice (8-K Item 4.02) and 9 clean peers from the same "
                "industries (no restatement, auditor change or late filing since 2017, checked on EDGAR). Very large "
                "companies were left out on purpose: their misstatements are small relative to their size.")
T(["Case (restatement notice)", "Industry", "Clean peer(s)"], [
    ["MiMedx (Jun 2018)", "Medical devices", "Peer A (medical devices)"], ["Osiris (Nov 2015)", "Medical devices", "Peer A (medical devices)"],
    ["Synchronoss (Jun 2017)", "Software", "Peer B (software), Peer C (software)"],
    ["Super Micro Computer (Nov 2018)", "Computer hardware", "Peer D (computer hardware)"],
    ["Granite Construction (Jul 2020)", "Construction", "Peer E (construction), Peer F (construction)"],
    ["Plug Power (Mar 2021)", "Fuel cells", "Peer G (fuel cells)"], ["Ideanomics (Nov 2021)", "Vehicles", "Peer H (vehicles)"],
    ["Tupperware (Mar 2023)", "Consumer products", "Peer I (consumer products)"], ["Tingo Group (Dec 2023)", "Agri-fintech", "—"]])
d.add_paragraph("Ground truth, built from EDGAR: a case's fiscal year counts as misstated when revenue, net income, "
                "receivables or total assets changed by more than 2% between the first report and the version filed "
                "within 2 years after the restatement notice. Peers' later changes (for example the 2018 revenue-rule "
                "change, ASC 606) are routine re-presentation, not errors. Tingo FY2022 is labeled by hand (SEC alleged "
                "fabricated financials; never restated — verify in the SEC complaint). Only years reported before the "
                "notice are scored, so there is no hindsight.")
mm = pd.read_csv(D("multi_metrics.csv"))
lab = {"f_m": "M-score > −1.78", "f_dso": "DSO jump > 25%", "f_acc": "Accruals > 5% of assets", "f_combo": "2 of 3 signals"}
T(["Numbers signal (company-years)", "Caught", "False alarms", "Precision", "Recall", "Peer-years flagged"],
  [[lab[r.signal], r.TP, r.FP, r.precision, r.recall, f"{r.peer_false_alarm_rate:.0%}"] for r in mm.itertuples()])
fig("08_scaled_leadtime.png", "Figure 8. Months before the restatement notice when each signal first fired "
    "(numbers flag = M-score or 2-of-3; EDGAR warning = late filing, auditor change or listing problem).")
wl = pd.read_csv(D("warnings_leadtime.csv"))
B(["Numbers alone: flagged 5 of 9 cases within the 4 years before the notice (MiMedx 27 months ahead, Plug Power "
   "24, Osiris 8; Ideanomics and Tingo flags came from years before their business changed, so they are weak). "
   "Missed: Synchronoss, Super Micro, Granite, Tupperware — their problems (software revenue timing, construction "
   "cost estimates, control failures) do not show up in the classic ratios. At company-year level the best numbers "
   "rule (2 of 3) had precision 0.25 and recall 0.27, with 7% of peer-years flagged.",
   "EDGAR warnings: all 9 cases had at least one late filing, auditor change or listing problem in the 4 years "
   "before the notice (median lead about 26 months; but only 0.5–5 months for Plug Power, Synchronoss and Granite). "
   "7 of 9 clean peers had none. The 2 peers with warnings had their own explainable situations: Peer G (fuel cells) "
   "and Peer H (vehicles) had warnings linked to ordinary business events in those years, with no restatement."
   "  Warnings are therefore reasons to look closer, not evidence of wrongdoing.",
   "Together: every case got at least one early signal from one of the two layers, and the layers complement each "
   "other (numbers caught MiMedx and Plug Power earlier than the warnings did).",
   "Honest limits: 9 cases is still small; some early warnings may be unrelated to the later restatement; the "
   "story layer (press releases) and insider layer were only built for MiMedx so far."])

d.add_heading("5.11 Text layer: how much of the 10-K was rewritten (\"Lazy Prices\")", 2)
d.add_paragraph("Research known as 'Lazy Prices' found that companies usually copy most of last year's 10-K, and that "
                "unusually large rewrites can signal trouble. For the 18 companies, 97 original 10-Ks inside each "
                "industry's window were downloaded; only the plain text was kept (compressed, about 22 MB). Each 10-K "
                "was compared with the previous year's using TF-IDF cosine similarity (1 = identical). Flag: "
                "similarity below the 20th percentile of the clean peers (0.849).")
fig("09_text_similarity.png", "Figure 9. Year-over-year similarity of the whole 10-K, each dot = one company-year.")
T(["Measure", "Cases (median)", "Peers (median)", "One-sided Mann-Whitney p"],
  [["Whole 10-K", "0.865", "0.894", "0.012"], ["Risk Factors section", "0.928", "0.932", "0.35"],
   ["MD&A section", "0.795", "0.872", "0.10"]])
B(["Restatement companies rewrote their 10-Ks more than clean peers (whole document, p = 0.012). 33% of case-years "
   "were flagged vs 17% of peer-years.",
   "Within 4 years before the notice the text flag fired for Osiris (20 months ahead), Synchronoss (3.5), "
   "Tupperware (36), plus Ideanomics and Tingo (weak: business changes). Synchronoss and Tupperware were MISSED by "
   "the numbers, so the text layer adds coverage. Missed: MiMedx (its big rewrites were 2011–2013, a fast-growth "
   "period), Super Micro, Granite, Plug Power.",
   "Numbers + text together flagged 7 of 9 cases early; EDGAR warnings covered the other 2.",
   "Lessons: (1) section cutting is fragile — some companies style headings so they break apart in the text; a "
   "length check removed bad cuts (86 of 97 risk sections and 77 of 97 MD&A sections passed), and the whole document "
   "is the robust measure. (2) A 20-dimension LSA 'embedding' made every 10-K look ~0.99 similar (it keeps mostly "
   "shared boilerplate), so it was not useful; real word or sentence embeddings (GloVe, sentence transformers) are "
   "the next test, at the cost of a large model download."])

d.add_heading("5.12 Dashboard (demo for the final video)", 2)
B(["dashboard.html in this folder: one self-contained web page, opens in any browser, no installation (charts load "
   "from the Chart.js library online).",
   "Company view: pick any of the 18 companies → risk level (for cases: the 3 years before the notice), restatement "
   "notice, earliest warning, three small charts (M-score, days of sales not yet collected, 10-K similarity) with "
   "flagged years marked ▲, plain-English reasons per year, the EDGAR warning timeline and a data table.",
   "All companies: every case and peer with lead times and risk level, plus the accuracy table.",
   "How it works: the three layers and the ground-truth rule. Light and dark theme."])

d.add_heading("6. What the pilot shows", 1)
B(["Text layer: restatement companies rewrote their 10-Ks more than peers (p = 0.012) and the text flag caught 2 "
   "cases the numbers missed; numbers + text flagged 7 of 9 cases, EDGAR warnings the rest.",
   "Scaled to 9 recent cases: every case got at least one early signal (numbers flag or EDGAR warning); "
   "7 of 9 clean peers got none. Numbers alone catch about half; EDGAR warnings catch all, but sometimes late.",
   "The combined story-vs-numbers rule flagged MiMedx on Oct 13, 2015, from an upbeat earnings pre-announcement "
   "while receivables grew far faster than sales.",
   "Insider trading did not show the classic 'sell before the crash' pattern; the CEO bought ~$2M of stock during "
   "the flagged period instead. Signals can point the 'wrong' way, so they must be combined and tested.",
   "Yes, the numbers layer would have raised a flag for MiMedx about 20 months before the short-seller reports and "
   "27 months before the restatement notice, and stayed quiet for the clean peer.",
   "The strongest signals were simple: receivables growing faster than sales, profit above cash flow, and DSO about "
   "double the peer's.",
   "Benford and 10-K tone are weak on their own. Value comes from combining signals.",
   "Data cleaning is a real part of the work: XBRL tags change over time, and one tag reported receivables of $0 "
   "next to a real $51M. This is the \"quiet wrong number\" problem in practice."])

d.add_heading("7. Limitations", 1)
B(["Small sample: 9 restatement cases and 9 peers. Enough to show the idea, not enough for a final verdict.",
   "The −1.78 threshold comes from a 1999 study; it should be re-tuned on more data.",
   "MiMedx never filed original 10-Ks for 2017; Osiris 2015–2017 exist only in restated form.",
   "GDELT news volume and tone are not included yet (the free API rate-limited the requests). The news timeline is hand-built from cited sources.",
   "The hype word list is hand-made; the mismatch threshold (25 points) is a first guess.",
   "Results are risk flags, never proof of fraud."])

d.add_heading("8. Next steps", 1)
B(["Scale up to every company in the same industries (SEC bulk financial statement data sets) and measure precision and recall on hundreds of firms.",
   "Add a growth-adjusted score and a simple machine-learning model next to the M-score.",
   "Replace the hand-made hype list with FinBERT or sentence embeddings, and add GDELT news tone.",
   "Run the system on companies in other markets, starting with Borsa Istanbul disclosures (KAP).",
   "Publish the dashboard as a live web page that refreshes from EDGAR."])

d.add_heading("9. Using it going forward", 1)
d.add_paragraph("The back-test asks whether the signals would have worked in the past. The same checks also run on "
                "companies listed today: screen.py takes any ticker, scores its latest three fiscal years (as first "
                "reported) and its last three years of filings, and returns Low, Elevated or High with the reasons. "
                "Run on December 2, 2026, it rated Super Micro Computer High because of its 2024 auditor change, late "
                "filings and listing notices, and rated Peer D (computer hardware) and Peer A (medical devices) Low.")
B(["Forensic accountants and investigators: a short list of companies and years to examine first.",
   "External auditors and audit committees: an outside view for fraud-risk assessment and client acceptance.",
   "Regulators and exchanges: a free, transparent screen across all filers, with a reason behind every flag.",
   "Investors, credit analysts and lenders: a watchlist check before buying a stock, extending credit or "
   "underwriting a bond.",
   "Journalists and researchers: a reproducible starting point that uses only public filings."])

d.add_heading("10. Files and how to rerun", 1)
B(["analysis_numbers.py — numbers layer → data/panel_*.csv, beneish.csv, benford_by_filing.csv, restatement_diff_*.csv",
   "analysis_text.py — 10-K MD&A tone → data/text_tone_MDXG.csv",
   "analysis_press.py — earnings press releases + quarterly numbers → data/press_releases_MDXG.csv, story_vs_numbers_MDXG.csv",
   "analysis_insiders.py — Form 4 insider trades → data/insider_transactions_MDXG.csv, insider_monthly_MDXG.csv",
   "find_cases.py — screen candidate companies on EDGAR → data/case_screen.csv",
   "analysis_multi.py — scaled numbers test on 18 companies → data/multi_scores.csv, multi_metrics.csv, multi_leadtime.csv",
   "analysis_warnings.py — EDGAR warning codes and lead times → data/warnings_leadtime.csv",
   "analysis_similarity.py — 10-K year-over-year text similarity → data/similarity.csv, similarity_eval.csv",
   "make_dashboard.py + dashboard_template.html — builds dashboard.html (open by double-clicking; no installation)",
   "gdelt_client.py — polite GDELT news client (6 s gap, back-off, cache) → data/gdelt/",
   "charts.py — figures → charts/*.png",
   "make_report.py — builds this report",
   "screen.py — risk card for any listed company today → data/screen_results.csv",
   "data/raw/ — downloaded EDGAR JSON and 10-K text (re-download any time; public data)",
   "Run: python3 analysis_numbers.py && python3 analysis_text.py && python3 analysis_press.py && python3 analysis_insiders.py && python3 analysis_multi.py && python3 analysis_warnings.py && python3 analysis_similarity.py && python3 charts.py && python3 make_report.py && python3 make_dashboard.py"])
cp = d.core_properties
cp.author = cp.last_modified_by = "Gokhan Dogan"
cp.title = "Story vs Numbers - Pilot Report"
cp.comments = ""
import datetime as _dt
cp.created = cp.modified = _dt.datetime(2026, 12, 4)
d.save(os.path.join(HERE, "Story vs Numbers - Pilot Report.docx"))
print("report saved")
