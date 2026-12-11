# Backend

## Research engine (Stage 2)

Implemented under `backend/research/`:
- `models.py`: evidence, research claim, verification result, source tiers, timezone-aware ISO-8601 parsing, HTTP(S) URL validation.
- `verify_claim()`: accepts an explicitly designated authoritative source for the claim, or corroboration from multiple distinct publisher names. A source is not globally authoritative merely because it is a central bank or government body.
- `normalize.py`: normalized topic and cluster keys.
- `topics.py`: 45-day configurable duplicate lookback; only verified research candidates or manually reviewed evergreen items can be selected.
- `cli.py`: validates the local source registry; it makes no network requests and publishes nothing.

Evergreen candidates are stored in `data/evergreen_topics.json`. Research tests live in `tests/test_research_engine.py`.

## Verification caveats

Publisher-name diversity is only a first-pass independence check. Before production, source adapters must detect syndicated/wire copies and shared underlying releases. Material claims must retain the exact supporting URLs and publication timestamps. Primary-source authority must be explicitly scoped to the subject of the claim.

## Not implemented yet

No live news/calendar fetchers, source-specific API clients, market-data feed, AI copy generation, image generation, rendering, final asset QA, ZIP packaging, website dashboard, or publishing are operational. Do not schedule a production run or publish from this stage.

## Next stage

Add permitted, documented RSS/API adapters with source-specific rate limits, normalized research records, source timestamp extraction, deduplication of syndicated stories, and adapter contract tests. Use official releases as primary evidence for their own data.
