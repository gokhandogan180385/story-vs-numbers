# Story vs. Numbers

### An open-source early-warning system for financial reporting risk

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](requirements.txt) [![Data: SEC EDGAR](https://img.shields.io/badge/data-SEC%20EDGAR%20(free)-brightgreen)](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) [![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE) [![Status](https://img.shields.io/badge/status-v0.3-orange)](#roadmap) [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24768902.svg)](https://doi.org/10.5281/zenodo.24768902)

Companies tell one story in their press releases and annual reports. Their filings tell another one in the numbers. Story vs. Numbers measures the gap between the two and turns it into a risk flag that you can run on any SEC-listed company today, before a restatement, an auditor resignation or a collapse makes the news.

```bash
python3 screen.py TICKER      # a risk card for any SEC-listed company
```
The card gives a Low, Elevated or High rating and a dated, plain-English reason for every point, for example *"late-filing notice (NT 10-K)"*, *"auditor change (8-K Item 4.01)"* or *"profit ran ahead of cash flow"*. The examples in this README are historical back-test cases only.

It is free, transparent and reproducible. It uses public SEC EDGAR data only, needs no API key, and gives a plain-English reason for every flag.

![Story vs. Numbers dashboard](charts/dashboard_preview.png)

> A flag means "look closer". It is not an accusation of fraud and not investment advice.

---

## Does it work? The back-test

Before trusting a forward-looking signal, I tested it on the past. I took nine U.S. companies that later restated their financials (2015–2023) and matched each one with a clean company from the same industry. I then asked whether the signals, using only data public at the time, would have raised a flag before the company filed its non-reliance notice (8-K Item 4.02).

| Finding | Result |
|---|---|
| Restatement cases with at least one early signal | 9 of 9 |
| Cases with EDGAR warning events before the restatement notice | 9 of 9, median lead time about 26 months |
| Clean peers with no EDGAR warnings | 7 of 9 |
| Numbers rule "2 of 3 signals": precision / recall / share of clean peer-years flagged | 0.25 / 0.27 / 7% |
| 10-K year-over-year text similarity, cases vs. peers (median) | 0.865 vs. 0.894 (Mann-Whitney p = 0.012) |
| Cases flagged early by numbers and text combined | 7 of 9 |

**The cases:** MiMedx Group, Osiris Therapeutics, Synchronoss Technologies, Super Micro Computer (2018), Granite Construction, Plug Power, Ideanomics, Tupperware Brands and Tingo Group.

### Case study: MiMedx Group, flagged 27 months early

- Its earnings releases kept headlines like "revenue exceeds guidance" while, in the second half of 2015, receivables roughly doubled year over year (as first reported) and quarterly revenue growth slowed from 46% to 31%. The story-versus-numbers rule fired on October 13, 2015.
- The Beneish M-score crossed the risk line for fiscal 2015, from the 10-K filed February 29, 2016. That was 27 months before the June 7, 2018 restatement notice, and about 20 months before short sellers went public.
- The restatement later cut fiscal 2016 net income by 97% and receivables from $67.2M to $1.9M.
- Peer A (medical devices), the clean peer in the same industry, was never flagged.

## Who it is for

| User | How they can use it |
|---|---|
| **Forensic accountants and investigators** | Get a ranked short list of companies, and the exact years, to examine first. |
| **External auditors and audit committees** | Get an independent outside view for fraud-risk assessment, client acceptance and planning, with the reason behind every flag. |
| **Regulators, exchanges and policy researchers** | Run a free, transparent screen across all filers. Every rule is open and can be audited, unlike a black-box score. |
| **Investors, credit analysts and lenders** | Check a watchlist before buying a stock, extending credit or underwriting a bond. |
| **Compliance and risk teams** | Monitor counterparties and portfolio companies for late filings, auditor changes and listing problems. |
| **Journalists and academics** | Start from a reproducible baseline built only on public filings. |

## How it works

Three independent layers, each computed only from information that was public at the time:

1. **Numbers.** Forensic-accounting ratios on XBRL financial data *as first reported*: Beneish M-score, days sales outstanding, total accruals, Benford's law, and original-vs-restated differences.
2. **Story.** Promotional language in earnings releases set against the same quarter's fundamentals, Loughran-McDonald tone, and year-over-year 10-K similarity (the "Lazy Prices" effect).
3. **EDGAR warnings.** Machine-readable filing events: late-filing notices (NT 10-K/10-Q), auditor changes (8-K Item 4.01), listing problems (8-K Item 3.01) and non-reliance on past statements (8-K Item 4.02).

No single signal is proof. What carries the information is several signals agreeing, and the story moving away from the numbers.

## Quick start

```bash
git clone https://github.com/gokhandogan180385/story-vs-numbers.git
cd story-vs-numbers
pip install -r requirements.txt
export SEC_USER_AGENT="Your Name your.email@example.com"   # required by the SEC fair-access policy

python3 screen.py TICKER1 TICKER2         # risk card for any listed company (or TICKER:CIK)
python3 screen.py --file watchlist.txt     # a whole watchlist; results in data/screen_results.csv
python3 make_dashboard.py && open dashboard.html
```

| Script | What it does |
|---|---|
| `screen.py` | **Forward-looking screen:** a risk card for any SEC-listed company from its latest filings |
| `fetch_data.py` | Raw SEC company facts and filing histories, plus monthly prices |
| `analysis_numbers.py` | Point-in-time panel, Beneish M-score, Benford's law, original-vs-restated differences |
| `analysis_text.py` | Loughran-McDonald tone of 10-K filings |
| `analysis_press.py` | Promotional language in 8-K earnings releases (Exhibit 99.1) vs. quarterly numbers |
| `analysis_insiders.py` | Form 4 insider transactions |
| `find_cases.py` | Screens EDGAR for restatement candidates (8-K Item 4.02) |
| `analysis_multi.py` | Back-test on 18 companies: precision, recall, lead time |
| `analysis_warnings.py` | EDGAR warning events and their lead time |
| `analysis_similarity.py` | 10-K year-over-year TF-IDF cosine similarity |
| `charts.py`, `make_report.py`, `make_dashboard.py` | Figures, Word report, interactive dashboard |
| `gdelt_client.py` | Rate-limited client for the GDELT news API (see Known issues) |

Downloads are cached in `data/raw/` (not committed), and requests stay far below the SEC's limit of 10 per second. The back-test result tables in `data/*.csv` are included, so the dashboard and report can be rebuilt without downloading anything.

## Methods

- **No hindsight.** Each fiscal year uses the value from the first filing that reported it, so the back-test never benefits from later corrections.
- **Ground truth from EDGAR, not from headlines.** A firm-year counts as misstated when revenue, net income, receivables or total assets changed by more than 2% between the original filing and the version filed after the 8-K Item 4.02 notice. Routine re-presentation, such as the 2018 ASC 606 revenue-standard change, does not count.
- **Case–control design.** Each case is matched with a clean peer from the same industry. Mega-caps are left out, because at that size a misstatement is too small to move the ratios.
- **Stack:** Python, pandas, NumPy, scikit-learn, SciPy, BeautifulSoup, pysentiment2, matplotlib, python-docx and Chart.js.

## Known issues and limitations

- **News layer not included yet (GDELT blocking).** The plan includes news volume and tone from the free GDELT DOC 2.0 API. During development the API kept answering "Please limit requests", even with a single request every 6+ seconds and exponential back-off. `gdelt_client.py` is ready, but v0.1 uses a hand-built, sourced news timeline for MiMedx instead (`data/news_timeline_MDXG.csv`). The next step is GDELT's bulk GKG files, which don't go through the rate limit.
- **Small back-test.** The sample is 9 cases and 9 peers. It shows the idea works, but it is not a production-grade accuracy estimate.
- **Thresholds.** The −1.78 M-score threshold comes from Beneish (1999), and the 25-point mismatch threshold is a first estimate. Both should be re-tuned on a larger panel.
- **Coverage.** `screen.py` needs XBRL financials, so very new listings with fewer than two annual reports get little or no numbers signal.
- **Tingo Group's** FY2022 label rests on the company's own Item 4.02 non-reliance notice of December 26, 2023, filed after the SEC's fraud charges; final judgments were entered by default in August 2024, and no restated report was ever filed.

## Roadmap

Contributions are welcome. Open an issue or a pull request:

- [ ] Bulk screen of every SEC filer that researchers can run on their own machine
- [ ] News layer from GDELT bulk files
- [ ] FinBERT or sentence embeddings in place of the hand-made word list
- [x] A machine-learning model trained on all 8-K Item 4.02 restatements: see [Restatement Risk ML](https://github.com/gokhandogan180385/restatement-risk-ml) (out-of-sample AUC 0.73, SHAP explanations)
- [ ] S-1 and 424B prospectus checks for companies preparing to list
- [ ] Other markets, starting with Borsa Istanbul (KAP disclosures)

If this project is useful to you, please ⭐ star the repo so that more people can find it.

## Motivation

In September 2026, Turkey's Capital Markets Board ordered 131 investment funds into liquidation after their values had been inflated through thinly traded stocks. About 456,000 individual investors were affected, and the Borsa Istanbul main index fell more than 18% (Reuters; Deutsche Welle).

I have spent more than 15 years building data platforms in regulated industries (banking, insurance, telecom and media) in Turkey, the UK and the US. In my experience the damaging errors are rarely dramatic. They are quiet wrong numbers that nobody questioned. Story vs. Numbers is my attempt to question them early, with data that anyone can download.

## References

- Beneish, M. D. (1999). The detection of earnings manipulation. *Financial Analysts Journal*, 55(5), 24–36.
- Cohen, L., Malloy, C., & Nguyen, Q. (2020). Lazy prices. *Journal of Finance*, 75(3), 1371–1415.
- Loughran, T., & McDonald, B. (2011). When is a liability not a liability? *Journal of Finance*, 66(1), 35–65.
- Nigrini, M. J. (2012). *Benford's Law: Applications for Forensic Accounting, Auditing, and Fraud Detection*. Wiley.
- U.S. Securities and Exchange Commission. EDGAR application programming interfaces.

## Citation

```
Dogan, G. (2026). Story vs. Numbers: An open-source early-warning system for financial reporting risk (v0.3). Zenodo. https://doi.org/10.5281/zenodo.24768902
```

GitHub's "Cite this repository" button gives the same citation in BibTeX.

## Author

**Gokhan Dogan** is a data engineer and data scientist with 15+ years of experience in banking, insurance, telecom and media. He is on GitHub as [@gokhandogan180385](https://github.com/gokhandogan180385).

Released under the [MIT License](LICENSE).
