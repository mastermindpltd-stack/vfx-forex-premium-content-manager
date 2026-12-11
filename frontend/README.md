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

The dashboard build does not deploy the site. GitHub Pages or another host must be configured after the content pipeline and snapshot sync are complete.
