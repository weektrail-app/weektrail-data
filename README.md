# Weektrail — GitHub Pages site

Static site for the **Weektrail** iPhone app: landing page, privacy policy, support page, and the public reference files the app can download (ETF constituent weights and SPY / QQQ benchmark prices).

## Contents

| Path | Purpose |
|---|---|
| `index.html` | Landing page (English / 简体中文 toggle) |
| `privacy.html` | Privacy policy, effective December 28, 2026 |
| `support.html` | Support & FAQ |
| `weights-v1.json` | ETF constituent weights for ETF look-through (21 built-in ETFs + TQQQ) |
| `benchmarks/spy.csv`, `benchmarks/qqq.csv` | Daily SPY / QQQ prices, `Date,Open,High,Low,Close,Volume`, unadjusted Close |
| `scripts/update_benchmarks.py` | Appends new daily closes (used by the workflow) |
| `.github/workflows/update-benchmarks.yml` | Weekly (Tuesday) + manual benchmark update |
| `assets/` | Stylesheet, language toggle script, icons |
| `app-store-copy.md` | App Store Connect listing draft — **do not publish**; move it out before pushing if the repo is public |

## Publish to GitHub Pages

1. Create a new **public** repository on GitHub (for example `weektrail-pages`). Public is required for the free GitHub Pages plan and for the app to download the files without authentication.
2. From this folder, push everything except `app-store-copy.md`:

   ```bash
   cd /workspace/weektrail-pages
   mkdir -p ../weektrail-pages-private && cp app-store-copy.md ../weektrail-pages-private/
   git init -b main
   git add .
   git rm --cached app-store-copy.md 2>/dev/null || true
   git commit -m "Weektrail site"
   git remote add origin https://github.com/weektrail-app/weektrail-data.git
   git push -u origin main
   ```

3. On GitHub: **Settings → Pages → Build and deployment**. Source: **Deploy from a branch**. Branch: **main**, folder: **/ (root)**. Save.
4. After a minute or two the site is at `https://weektrail-app.github.io/weektrail-data/`. Check:
   - `https://weektrail-app.github.io/weektrail-data/privacy.html` → App Store Connect **Privacy Policy URL**
   - `https://weektrail-app.github.io/weektrail-data/support.html` → App Store Connect **Support URL**
   - `https://weektrail-app.github.io/weektrail-data/weights-v1.json`
   - `https://weektrail-app.github.io/weektrail-data/benchmarks/spy.csv` and `.../benchmarks/qqq.csv`

## Point the app at the published files

Forge's in-progress Weektrail 1.0 prep adds `TigerCore/Sources/TigerCore/RemoteDataConfig.swift`, which holds one base URL for both the ETF weights file (`<base>/weights-v1.json`) and the benchmark files (`<base>/benchmarks/spy.csv`, `<base>/benchmarks/qqq.csv`). It is currently the placeholder `https://weektrail-app.github.io/weektrail-data`.

Once the real GitHub username and repository name are known, that one line must be changed to `https://weektrail-app.github.io/weektrail-data`. The published site for this repository is `https://weektrail-app.github.io/weektrail-data`.

## Benchmark updates

- The workflow runs Tuesdays 02:17 UTC (11:17 KST) and can be run by hand from **Actions → Update SPY / QQQ benchmarks → Run workflow**.
- It appends only completed trading days after the last stored date and never rewrites earlier rows. It commits only when a file changed.
- If the repository's Actions settings restrict workflow permissions, set **Settings → Actions → General → Workflow permissions** to **Read and write permissions**.
- The files currently end on 2026-12-21. The first workflow run appends the later trading days.

## weights-v1.json format

Decoded by the app as `ETFHoldingsSnapshot`:

```json
{
  "asOfDateText": "2026-12-22",
  "holdingsByETF": {
    "QQQ": [{ "symbol": "AAPL", "weight": 0.090 }]
  },
  "source": "remote"
}
```

Weights are fractions of the ETF (0 < weight ≤ 1), written as JSON numbers. Each ETF's weights must sum to at most 1.0001, with no duplicate symbols. TQQQ uses the same Nasdaq-100 weights as QQQ, so it is looked through at 1× its actual market value.
