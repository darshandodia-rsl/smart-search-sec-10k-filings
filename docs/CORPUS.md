# Rebuild the corpus

How to rebuild the 10-K corpus from SEC EDGAR. Back to the [README](../README.md).

The corpus (~5 GB, in `data/edgar-software-corpus/`) is not in git; it is rebuilt from SEC EDGAR.
Filings never change once filed, so freezing the **company list** is enough to get the same corpus.
That frozen list and the build outputs are in `corpus/snapshot/`.

**One-time setup** (set `SEC_USER_AGENT` in `.env` first; SEC requires a name and email):
```bash
.venv/bin/pip install -r corpus/requirements.txt
corpus/setup_crawler.sh        # edgar-crawler at a pinned commit + our rate-limit patch + config.json
```

**A. Exact rebuild from the frozen company list (recommended)**
```bash
cp corpus/snapshot/companies.csv data/edgar-software-corpus/
cp corpus/snapshot/ciks.txt      data/edgar-software-corpus/scripts/

cd data/edgar-software-corpus/edgar-crawler
../../../.venv/bin/python download_filings.py   # 10-Ks 2015–2025, throttled to 8 req/s
../../../.venv/bin/python extract_items.py      # Items 1, 1A, 7, 7A -> JSON (1,018 filings)
cd ../../..

.venv/bin/python corpus/step3_manifest.py       # keep FY2015–2024, dedupe -> manifest.csv (950)
cmp data/edgar-software-corpus/manifest.csv corpus/snapshot/manifest.csv && echo "corpus matches snapshot"
```

**B. Re-run the company selection from scratch** (replaces the two `cp` lines in A)
```bash
.venv/bin/python corpus/step1_candidates.py  # all SEC tickers -> software SIC 7370–7374 with an FY2024 10-K
.venv/bin/python corpus/step1b_extras.py     # adds PANW, FTNT, AAPL (hardware SIC codes)
.venv/bin/python corpus/step2_select.py      # fixes known data errors, ranks by public float, keeps top 130
```
SEC's live data (tickers, floats, new filings) keeps changing, so route B will **not** give
exactly the same 130 companies today; check the floats for new data errors as `step2_select.py`
does. To reproduce the original selection, copy `corpus/snapshot/step1_raw.csv` and `extra.csv`
into `data/edgar-software-corpus/scripts/` and run only `step2_select.py`.

`corpus/spot_check.py` prints 5 random extractions next to the raw filing, for a by-eye check.
