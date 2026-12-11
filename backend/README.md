# Backend

## Research engine (Stages 2–3)

Implemented under `backend/research/`:

- `models.py`: evidence, research claims, verification result, source tiers, timezone-aware timestamps and HTTP(S) URL validation.
- `verify_claim()`: accepts an explicitly designated authoritative source for the claim, or corroboration from multiple distinct publisher names.
- `normalize.py` and `topics.py`: topic normalization, 45-day duplicate lookback, verified-news selection and reviewed evergreen fallback.
- `feeds.py`: RSS 2.0 and Atom parsing, publication timestamp extraction, URL provenance, feed-host allowlists, bounded response size, redirect rejection, and duplicate-headline suppression.
- `cli.py`: local registry validation by default; network access only when explicitly invoked with `--fetch-feeds`.

### Configured official feeds

- Federal Reserve press releases: `https://www.federalreserve.gov/feeds/press_all.xml`
- ECB press releases and speeches: `https://www.ecb.europa.eu/rss/press.html`
- BLS latest releases: `https://www.bls.gov/feed/bls_latest.rss`

Each feed is HTTPS-only and restricted to its configured host. Bank of England remains in the source directory but its feed is disabled until its official endpoint is verified. Reuters, Bloomberg, CNBC, Investing.com and Forex Factory are directory entries only; no unauthorized scraping or unapproved feed access is performed.

### Run locally

```bash
python -m pip install -r requirements.txt
python -m backend.research.cli
python -m backend.research.cli --fetch-feeds
```

The fetch command writes a local JSON snapshot to `output/research/latest_feed_items.json` by default. It does not create claims, verify market interpretations, generate posts, or publish content.

### Verification caveats

Publisher-name diversity is only a first-pass independence check. Distinct publisher names do not prove independent reporting; syndicated copies and shared underlying releases need a later source-lineage check. A feed item is a research lead, not a verified financial claim. Primary-source authority must be explicitly scoped to the subject of each claim.

### Not implemented yet

No FRED/BLS/BEA structured economic-data API adapters, Forex calendar integration, secondary-news licensed API adapters, AI copy generation, image generation, rendering, final asset QA, ZIP packaging, dashboard, or publishing are operational. Do not schedule a production run or publish from this stage.
