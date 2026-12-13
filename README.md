# HydroLab — University of Thessaly

Official redesigned bilingual (**EL / EN**) website for the **Laboratory of Hydrology and Aquatic Systems Analysis (HydroLab)**, Department of Civil Engineering, University of Thessaly (Volos, Greece).

Built with a **Static-First Jamstack architecture** for instant page loads, zero hosting cost, strict schema safety, no-code content editing, and automated weekly publication harvesting.

> **Για αναλυτικές οδηγίες διαχείρισης στα Ελληνικά** (Pages CMS, GitHub Secrets, έγκριση εβδομαδιαίων PRs, τοπική εκτέλεση & deploy), δείτε το **[ADMIN_GUIDE.md](./ADMIN_GUIDE.md)**.

---

## Architecture & Tech Stack

- **Framework:** [Astro](https://astro.build/) (Static Export / SSG) + TypeScript + Tailwind CSS v4
- **Content as Code:** Strictly typed collections validated at build time via **Zod** ([`src/content.config.ts`](./src/content.config.ts))
- **Bilingual Routing:** Full Greek (`/el/`) & English (`/en/`) routes with `hreflang` alternates and instant language switcher
- **No-Code Admin UI:** [Pages CMS](https://pagescms.org/) configured via [`.pages.yml`](./.pages.yml)
- **Weekly Publication Sync:** Zero-dependency Python 3.12 multi-source harvester ([`scripts/sync_publications.py`](./scripts/sync_publications.py)) orchestrated via GitHub Actions ([`.github/workflows/weekly-sync.yml`](./.github/workflows/weekly-sync.yml))
- **SEO & Accessibility:** Automated `sitemap-index.xml`, `robots.txt`, OpenGraph tags, **JSON-LD** (`ResearchOrganization`, `Person`, `ScholarlyArticle`), WebP imagery, Light/Dark mode, and CI audit script ([`scripts/check_site.py`](./scripts/check_site.py))

---

## Repository Structure

```text
hydrolab-site/
├── data/
│   ├── members.json                # Central member registry (ORCID, Scholar, Scopus, OpenAlex, URLs)
│   ├── publications.json           # Deduplicated publications synced weekly
│   ├── manual_overrides.json       # Protected custom tags, featured flags, PDF links & exclude_ids
│   └── theses.json                 # Completed PhD dissertations archive
├── public/
│   ├── favicon.svg
│   ├── robots.txt
│   └── images/                     # Optimized WebP/JPG assets & official member portraits
├── scripts/
│   ├── sync_publications.py        # Multi-source harvester + DOI/fuzzy deduplicator + PR summary
│   ├── test_sync.py                # Unit tests for deduplication, linking & overrides
│   └── check_site.py               # Automated SEO, JSON-LD, accessibility & internal link auditor
├── src/
│   ├── content.config.ts           # Strict Zod schemas for all Astro Content Collections
│   ├── content/
│   │   ├── members/                # Bilingual member Markdown profiles
│   │   ├── projects/               # Active & historical funded research projects
│   │   ├── courses/                # Undergraduate & postgraduate courses (JSON)
│   │   ├── infrastructure/         # Research themes, facilities & UTHBAL/UTHRL models
│   │   └── news/                   # Bilingual news & events
│   ├── components/                 # Header, Footer, HydroLogo, MemberAvatar, PublicationExplorer, LeafletMap
│   ├── i18n/ui.ts                  # EL / EN dictionary & URL helpers
│   ├── layouts/BaseLayout.astro    # SEO, JSON-LD, fonts & zero-FOUC theme toggle
│   └── pages/                      # Dynamic [lang] bilingual routes built statically to /el/ & /en/
├── .github/workflows/
│   ├── weekly-sync.yml             # Sunday 03:00 UTC sync + build check + automated PR
│   └── ci-deploy.yml               # CI validation + static dist artifact + GitHub Pages deploy
├── .pages.yml                      # Pages CMS zero-code editor configuration
└── ADMIN_GUIDE.md                  # Full Greek administrator handbook
```

---

## Quick Start

```bash
# Install dependencies
npm install

# Local development server
npm run dev

# Build static site (outputs clean HTML/CSS/JS to dist/)
npm run build

# Run static SEO, Accessibility, JSON-LD & internal link checks
python3 scripts/check_site.py

# Run publication sync unit tests
python3 -m unittest discover -s scripts -p "test_*.py" -v

# Dry-run weekly publication sync (no files modified)
python3 scripts/sync_publications.py --dry-run
```

---

## Deployment Options

| Target | How |
|---|---|
| **GitHub Pages** | Enable GitHub Actions Pages source & set repo variable `ENABLE_GITHUB_PAGES=true`. |
| **Cloudflare Pages** | Connect repo → Build command `npm run build` → Output directory `dist`. |
| **University Server (`civ.uth.gr`)** | Upload the generated `dist/` folder (or download the `hydrolab-static-dist` artifact from GitHub Actions). Pure static HTML — no server runtime needed. |
