# VFX FOREX Premium Content Manager

A research-first editorial content platform for VFX FOREX. The initial release establishes the project architecture and safety rules; automated financial publishing remains disabled until source verification, visual QA, and end-to-end tests pass.

## Daily output
- One Instagram feed post (1080x1350)
- One Instagram story (1080x1920)
- Captions, CTA, hashtags, source references, and research notes
- Date-stamped ZIP: `VFX_FOREX_YYYY-MM-DD.zip`

## Architecture
- `frontend/`: responsive React + TypeScript dashboard
- `backend/`: Python research, verification, editorial, rendering, QA, and packaging services
- `brand/`: approved DR.WOLF and VFX FOREX assets
- `data/`: source registry and topic/content ledgers
- `.github/workflows/`: scheduled and manual workflows

## Safety and editorial policy
1. Official central-bank and government releases are authoritative for their own data.
2. News claims require source URLs, publication timestamps, and corroboration where material.
3. Clearly label confirmed facts separately from market interpretation.
4. Never invent prices, events, statistics, quotes, or chart data.
5. If research fails verification, use a reviewed evergreen educational topic.
6. Do not publish automatically until the complete content pack passes factual, visual, and packaging QA.
7. Respect source terms, robots policies, rate limits, and licensed-feed requirements.
8. Never commit credentials. Use GitHub Actions Secrets and local environment variables.

## Development status
- Stage 1: repository foundation committed.
- Stage 2: research provenance, timezone-aware timestamps, claim verification, duplicate-topic selection, reviewed evergreen fallback, and unit tests committed.
- Stage 3: official RSS/Atom ingestion for Federal Reserve, ECB and BLS; timestamped provenance, feed host allowlists, redirect rejection, bounded XML parsing, duplicate headline suppression, and adapter tests committed.
- Stage 4: structured FRED, BLS and BEA API clients committed with explicit API-key requirements and observation-period versus publication-time separation.
- Stage 5: Finnhub and NewsAPI discovery clients committed; publisher, original article URL and publication timestamps are retained without downloading article bodies.
- Stage 6: OpenAI Responses API copywriter committed; validates verified fact/source IDs and produces Tanglish, English and Hindi text variants.
- Stage 7: OpenAI Image API generation/edit support and exact-size Instagram feed/story composition committed; DR.WOLF image use is gated on an approved reference and licensed multilingual fonts.
- Stage 8: dated ZIP packager committed with required folders, source/fact references, image QA, duplicate-topic checks, and overwrite protection.
- Stage 9: manual-first orchestrator and JSON brief template committed; generation requires an approved DR.WOLF reference, licensed fonts and OpenAI API credentials.
- Stage 10: responsive React dashboard committed with Overview, Research, Content Preview, History/Downloads and Automation sections.
- Stage 11: successful manual pack generation can refresh dashboard JSON, copy feed/story previews and expose the dated ZIP download.
- Stage 12: an explicitly approved, manual-only GitHub Actions workflow can generate a pack, update history/dashboard data, build the dashboard and upload a ZIP artifact. No 7 AM schedule or Instagram publishing is enabled.
- Stage 13: Cloudflare Pages deployment workflow added; deploys the built dashboard from GitHub Actions using the `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` repository secrets. Create the Pages project once in Cloudflare before the first deployment.
- Manual research-to-copy-to-visual-to-ZIP orchestration is available. Automated research scheduling, dashboard and publishing are not implemented yet.
- Automatic publishing remains disabled until live-source and end-to-end QA gates pass.

## Target schedule
07:00 Asia/Kolkata (01:30 UTC). GitHub Actions cron is UTC and may require operational monitoring.
