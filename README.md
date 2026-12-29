# Media Operations Guide

A static, multilingual reference website for common recorded-video processing tasks. It explains practical use cases, prerequisites, technical terms, natural-language examples and workflow considerations.

> **Scope:** This website is an information resource. It does not accept media uploads or execute video processing. Do not describe it as a live converter, editor or processing service unless that functionality is independently implemented and verified.

## What is included

- 50 public task guides with readable names and slug-based URLs. Internal operation identifiers are not included in the public content model or generated pages.
- 600 authored scenario-search examples, 12 per task. These are editorial candidates, not observed search queries, search volume, keyword difficulty, rankings or evidence of customer demand.
- 127 technical dictionary entries with meanings, synonyms, search terms and related task links.
- Four language editions: English, Hindi, Telugu and Tamil. Non-English editions remain `noindex` until native-language and technical review is complete.
- Pre-rendered HTML pages for search engine crawling, plus a client-side router and search interface.
- SEO metadata, canonical URLs, hreflang for approved locales, sitemap, robots.txt, favicon, social-sharing image and custom 404.
- Google Tag Manager container integration, Bing verification file and an optional consent-gated direct GA4 integration point. Avoid configuring duplicate GA4 collection through both routes.

## Public identifier policy

Task pages, browser-visible navigation, breadcrumbs, search results and the published JSON payload use readable names and stable slugs. Internal operation codes are not shown or included in the public data JSON. The source is a public website repository, so no credentials or secrets should ever be stored in it. Internal product identifiers are identifiers, not authentication secrets.

## Scenario phrase evidence status

The 600 phrases are written examples based on practical workflows. They are not real-time search logs or proof of market demand. Measure actual Google and Bing query performance through their webmaster tools after verification and indexing.

## Project structure

```text
media-operations-guide/
├── index.html
├── 404.html
├── app.js
├── styles.css
├── site-config.js
├── build_site.py
├── robots.txt
├── sitemap.xml
├── BingSiteAuth.xml
├── assets/
│   ├── favicon.svg
│   └── og-image.png
├── data/
│   └── seo-data.json
├── operations/
├── scenarios/
├── dictionary/
├── research/
├── methodology/
├── measurement/
├── about/
├── privacy/
├── en-in/
├── hi-in/
├── te-in/
└── ta-in/
```

## Run locally on Windows

Requirements: Python 3. No Node.js, npm, database or frontend framework is required.

```powershell
py build_site.py
py -m http.server 8000
```

Open `http://localhost:8000/`. Use an HTTP server instead of opening `index.html` directly because search loads the JSON catalogue with `fetch()`.

## Build for the current GitHub Project Pages repository

Current hosting URL:

`https://open-knowledge-tools.github.io/keywords-seo/`

Build locally using:

```powershell
py build_site.py --base-url https://open-knowledge-tools.github.io --base-path /keywords-seo --output _site
```

The generated page paths, CSS, JavaScript, JSON, canonical URLs, hreflang links and sitemap use the correct project subpath.

## GitHub Pages deployment

The workflow at `.github/workflows/deploy.yml` detects User Pages versus Project Pages, builds the HTML into `_site`, preserves the Bing verification file and publishes the GitHub Pages artifact.

1. Commit source files to the `main` branch of `open-knowledge-tools/keywords-seo`.
2. In GitHub, open **Settings → Pages** and select **GitHub Actions** as the deployment source.
3. Push a commit to `main` or run the workflow manually.
4. Confirm the deployment workflow succeeds.
5. Check the homepage, one task page, CSS, JavaScript, public JSON, robots.txt, sitemap and Bing verification file.

Typical update:

```powershell
git add .
git commit -m "Improve media task guide"
git push origin main
```

## Search engine setup

- Verify the exact GitHub Pages URL-prefix property in Google Search Console.
- Submit `https://open-knowledge-tools.github.io/keywords-seo/sitemap.xml`.
- Add the site to Bing Webmaster Tools and verify using the published `BingSiteAuth.xml` file.
- Inspect priority task pages and review crawl/indexing reports.
- A sitemap helps discovery but does not guarantee indexing or ranking.

## Measurement

- Google Search Console reports Google search impressions, clicks, CTR, average position and query/page data.
- Bing Webmaster Tools reports Bing discovery and search performance.
- GitHub Insights → Traffic measures repository-level signals, not complete hosted website sessions.
- GA4 can measure website visits and navigation only after the site owner configures it and implements a suitable consent flow.
- Start the experiment log on the actual analytics activation date. Do not invent baseline traffic or infer demand from search phrase counts.

## Privacy and analytics

The GTM container code is intentionally public and is not a password. Keep Google account credentials, GTM permissions, private API keys and access tokens out of the repository. Configure analytics tags and consent behaviour in the GTM container and verify that page views are not duplicated by a simultaneous direct GA4 integration.

## Content and technical quality rules

- Do not claim that this site can process files.
- Do not claim a format, size limit, privacy guarantee, processing speed or output quality without evidence from the software or service being described.
- Keep related tasks linked by readable slugs, not internal product identifiers.
- Keep example search phrases labelled as illustrative until verified through actual search data.
- Review localized wording with native-language editors before enabling indexing.
