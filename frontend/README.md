# VFX FOREX Premium Dashboard

Responsive React + TypeScript dashboard using Vite and a custom dark-obsidian / metallic-gold design.

## Local development

```bash
cd frontend
npm install
npm run dev
```

## Production build

```bash
npm run build
npm run preview
```

The current dashboard is a read-only UI. It reads static JSON snapshots from `public/data/dashboard.json` and `public/data/sources.json`. The initial state is intentionally empty: it does not invent daily packs, research counts, or automation runs.

## Sections

- Overview: system gates, latest pack status, source adapter count, automation status.
- Research: configured official feeds and API discovery providers.
- Content preview: exact feed/story canvas placeholders until a validated pack is connected.
- History & downloads: generated ZIP history when the snapshot is populated.
- Automation: schedule state and production prerequisites.

The manual daily pipeline refreshes `public/data/dashboard.json` and copies ZIPs/previews into `public/downloads/` and `public/previews/`. Rebuild after each run to include the latest snapshot. The GitHub Actions workflow builds and deploys the dashboard to GitHub Pages when frontend files change. The repository Pages source must be set to GitHub Actions.

GitHub Pages deployment is managed by `.github/workflows/deploy-dashboard.yml`.
