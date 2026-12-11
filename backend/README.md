# Backend

## Research engine (Stages 2–4)

Implemented under `backend/research/`:

- `models.py`: evidence, research claims, verification result, source tiers, timezone-aware timestamps and HTTP(S) URL validation.
- `verify_claim()`: accepts an explicitly designated authoritative source for the claim, or corroboration from multiple distinct publisher names.
- `normalize.py` and `topics.py`: topic normalization, 45-day duplicate lookback, verified-news selection and reviewed evergreen fallback.
- `feeds.py`: RSS 2.0 and Atom parsing, publication timestamp extraction, feed-host allowlists, redirect rejection, bounded streaming, hardened XML parsing and duplicate-headline suppression.
- `economic_data.py`: FRED observations, BLS time-series data (public v1 or registered v2), and generic BEA GetData queries.
- `secondary_news.py`: Finnhub Forex/general market-news discovery and NewsAPI Everything search; keeps publisher, original article URL and publication timestamp, but does not download article bodies.
- `copywriting.py`: research-grounded OpenAI Responses API writer; validates fact/source IDs, creates one feed/story text pack and Tanglish, English and Hindi headline/caption variants.
- `image_generation.py`: OpenAI Image API generation and reference-image edits, with explicit approval/path gates and exact canvas validation.
- `rendering.py`: Pillow-based exact 1080×1350 feed and 1080×1920 story rendering, crop-without-stretch, dark text-safe gradient, and multilingual font requirement.
- `packaging.py`: validates both PNG canvases, source/claim references, 45-day topic history, approved brand assets, and writes a date-based ZIP with the required directory structure.
- `pipeline.py`: manual-first orchestration from a human-reviewed JSON brief through copy, one shared DR.WOLF master image, feed/story rendering, ZIP QA, generation-history updates and static dashboard snapshot/preview syncing.
- `cli.py`: local registry validation by default; network access only when explicitly invoked with `--fetch-feeds`.

### Configured official feeds

- Federal Reserve press releases: `https://www.federalreserve.gov/feeds/press_all.xml`
- ECB press releases and speeches: `https://www.ecb.europa.eu/rss/press.html`
- BLS latest releases: `https://www.bls.gov/feed/bls_latest.rss`

Bank of England remains listed but its feed is disabled until its exact official endpoint is confirmed. Reuters, Bloomberg, CNBC, Investing.com and Forex Factory are directory entries only; no unauthorized scraping or unapproved feed access is performed.

### Structured economic data adapters

- FRED: `FREDClient.fetch_observations(series_id, ...)`; requires `FRED_API_KEY`.
- BLS: `BLSClient.fetch_series(series_ids, start_year=..., end_year=...)`; uses public v1 when no key is configured, registered v2 when `BLS_API_KEY` is supplied.
- BEA: `BEAClient.get_data(dataset_name, ...)`; requires `BEA_API_KEY`.

Store keys only in local environment variables or GitHub Actions Secrets. `.env.example` contains empty placeholders. Never commit real credentials.

**Critical timestamp rule:** FRED observation dates, BLS year/period values and BEA TimePeriod fields describe the period measured, not the release/publication timestamp. API retrieval time is recorded separately. A release timestamp must come from an official release feed or a separately verified release calendar; this code does not invent one.

### Secondary news access

- Finnhub uses the `X-Finnhub-Token` header and its `/api/v1/news` endpoint. The client validates the market-news category and converts the provider Unix timestamp to UTC.
- NewsAPI uses the `X-Api-Key` header and its `/v2/everything` endpoint. The client validates query/page size and parses the publisher's UTC `publishedAt` value.
- Both providers are discovery layers only. Preserve the original publisher and article URL; do not treat an aggregator as an independent publisher, and do not republish article bodies. Confirm that the selected provider plan permits production use before enabling it. Finnhub plan limits and NewsAPI account terms still apply.

### Visual generation and rendering

The Image API uses `gpt-image-2.5-sunburst` by default. Generation masters use 16-pixel-aligned dimensions (`1088x1360` and `1088x1936`), then Pillow crops to the exact Instagram canvases. For DR.WOLF, use `edit_approved_character_reference()` only after the reference file is stored under `brand/` and explicitly approved. The renderer requires licensed Tamil/Latin and Devanagari-capable fonts for Tanglish/Hindi. Font files are not bundled yet; see `brand/fonts/README.md`.

### Copywriting

Set `OPENAI_API_KEY` and optionally `OPENAI_MODEL` (default: `gpt-6.2-astra`). Build a `ContentBrief` only from verified claims with timestamped source references, or from a reviewed evergreen topic, then call `OpenAIContentWriter.generate()`. The Responses API returns JSON text which is validated before a draft is returned. This stage creates copy only; it does not create images or publish.

### Daily ZIP packaging

Call `package_daily_content()` with the validated draft, both final PNG paths, verified facts, source references, reviewed-evergreen status and topic history. It creates `VFX_FOREX_YYYY-MM-DD.zip`, validates the archive after writing, and refuses to overwrite an existing date pack or package unapproved brand assets. It does not publish the ZIP.

### Manual generation

1. Copy `data/brief_template.json` to `data/daily_brief.json` and edit it. For news, add verified facts with source IDs and timestamped source references. For evergreen, keep `reviewed_evergreen: true`.
2. Add an approved DR.WOLF reference inside `brand/` and install the licensed fonts documented in `brand/fonts/README.md`.
3. Set the required OpenAI key/model and asset paths in the local environment.
4. Run `python -m backend.research.cli --run-daily --brief data/daily_brief.json --approve-dr-wolf-reference`.

The explicit flag is a per-run approval gate. The command creates a dated ZIP, copies the ZIP and preview PNGs into `frontend/public/`, updates the dashboard snapshot and records local content/topic history. Rebuild the frontend with `cd frontend && npm run build` to include the refreshed dashboard data. The `Manual VFX FOREX Daily Content` GitHub Actions workflow offers the same operation with a required per-run reference approval input, repository secrets/variables and an uploaded ZIP artifact. It does not publish to Instagram or run on a schedule.

### Run locally

```bash
python -m pip install -r requirements.txt
python -m backend.research.cli
python -m backend.research.cli --fetch-feeds
```

The fetch command writes a local JSON snapshot to `output/research/latest_feed_items.json` by default. Economic-data clients are callable from Python but are not yet wired into a scheduled pipeline.

### Verification caveats

Publisher-name diversity is only a first-pass independence check. Distinct publisher names do not prove independent reporting; syndicated copies and shared underlying releases need a source-lineage check. A feed item or API observation is a research lead, not a verified financial claim. Primary-source authority must be explicitly scoped to the subject of each claim.

### Not implemented yet

Secondary-news discovery adapters and the OpenAI copywriter are implemented but are not wired into a scheduled content pipeline. No automatic research-to-content scheduling, dashboard, or publishing are operational. The manual-first orchestration and ZIP packager are implemented; production use is blocked until the approved reference, licensed fonts and API credentials are supplied. The visual modules are implemented and mock-tested, but no production images have been generated. Do not schedule a production run or publish from this stage.
