# Visual Perception — Video Operations & Scenario SEO Catalogue

A static, multilingual reference website for the Visual Perception Common Media Foundation. It documents the 50 recorded-video operations, dictionary terms, technical scope, editor questions, and real-world workflow examples.

> **Important product boundary:** this website is an informational catalogue. It does not accept media uploads or process, convert, encode, edit, analyse, or export video files. Do not describe it as a live online video-processing tool unless that functionality is separately shipped and verified in the VP application.

## What is included

- **50 operation records** — VID-001 through VID-050, preserving the original catalogue IDs and definitions.
- **600 scenario-based search phrase candidates** — 12 per operation, in four real-world workflow groups with three natural-language searches per group.
- **127 dictionary entries** — definitions, parts of speech, synonyms, search keys, common phrases and locale notes.
- **Four locale structures** — English (India), Hindi, Telugu and Tamil.
- **236 pre-rendered HTML pages** — 200 operation pages plus nine section pages for each of four locales.
- **Custom 404 page**, responsive styling, client-side routing and on-site search.
- **SEO files** — canonical URLs, hreflang (only for approved/indexable locales), `robots.txt`, `sitemap.xml`, page descriptions, social metadata, favicon and Open Graph image.
- **Measurement guide** — explains Google Search Console, GitHub repository Traffic and optional consent-based Google Analytics 4.

## Scenario phrase evidence status

The 600 phrases are editorially authored long-tail query candidates based on practical workflows. They are **not** observed user queries, search-volume estimates, keyword-difficulty scores, CPC values, ranking results or evidence of product demand. Do not relabel them as measured keywords.

The four scenario groups per operation explain a use situation, provide three candidate natural-language searches, and give content guidance. Review each scenario with a video-processing subject-matter expert and, when possible, compare it with actual Search Console query data after launch.

## Project structure

```text
keywords-seo/
├── index.html                 # English landing page
├── 404.html                  # Generated custom GitHub Pages 404 page
├── app.js                    # Router, search, filters, theme and optional analytics
├── styles.css                # Responsive design system
├── site-config.js             # Optional GA4 ID; blank by default
├── build_site.py              # Pre-renders all static pages
├── robots.txt                 # Sitemap line added on production build
├── sitemap.xml                # Generated when --base-url is configured
├── assets/
│   ├── favicon.svg
│   └── og-image.png
├── data/
│   └── seo-data.json          # Authoritative operation and SEO content
├── .github/workflows/
│   └── deploy.yml             # GitHub Actions deployment
├── operations/                # Generated operation index
├── dictionary/                # Generated glossary
├── scenarios/                 # Generated scenario explorer
├── measurement/               # Generated measurement guide
├── research/                  # SEO research source inventory
├── methodology/               # Publishing and localization rules
├── about/                     # Editorial policy and site scope
├── privacy/                   # Privacy and optional analytics notice
├── en-in/                     # English operation pages
├── hi-in/                     # Hindi locale pages (draft/noindex until reviewed)
├── te-in/                     # Telugu locale pages (draft/noindex until reviewed)
└── ta-in/                     # Tamil locale pages (draft/noindex until reviewed)
```

Generated pages are rebuilt by `build_site.py`; edit the source JSON, builder, CSS or JavaScript, not an individual generated `index.html`, unless you intend to make a temporary manual-only change.

## Run locally on Windows

Requirements: Python 3. No Node.js, npm, database or build framework is required.

```powershell
cd C:\path\to\keywords-seo
py build_site.py
py -m http.server 8000
```

Open `http://localhost:8000/`. Use a local HTTP server instead of double-clicking `index.html`, because the site search loads `data/seo-data.json` using `fetch()`.

## Build for the current GitHub Project Pages repository

The current deployment URL is:

`https://open-knowledge-tools.github.io/keywords-seo/`

To reproduce this build locally:

```powershell
py build_site.py --base-url https://open-knowledge-tools.github.io --base-path /keywords-seo --output _site
```

The generated HTML, static asset links, JSON fetch path, canonical URLs, hreflang URLs and sitemap include `/keywords-seo/` correctly.

## GitHub Pages deployment

The workflow at `.github/workflows/deploy.yml` detects User Pages versus Project Pages automatically. For this repository it derives `/keywords-seo` as the base path and builds the static pages into `_site`.

1. Commit the website source files to the `main` branch of `open-knowledge-tools/keywords-seo`.
2. On GitHub, open **Settings → Pages** and select **GitHub Actions** as the deployment source.
3. Push a commit to `main` or manually run the workflow from the Actions tab.
4. Confirm the deployment action completed successfully.
5. Check the deployed homepage, at least one operation page, `styles.css`, `app.js`, `data/seo-data.json`, `robots.txt`, `sitemap.xml` and `404.html`.

Typical update:

```powershell
git add .
git commit -m "Update VP operation scenario content"
git push origin main
```

## Search-engine setup and validation

1. Verify `https://open-knowledge-tools.github.io/keywords-seo/` in Google Search Console. Use a supported verification method for the property.
2. Submit `https://open-knowledge-tools.github.io/keywords-seo/sitemap.xml` in Search Console.
3. Inspect the homepage and a representative operation URL with URL Inspection. Review canonical selection, indexability and rendered HTML.
4. Monitor **Performance → Search results → Queries** and **Pages**. Record impressions, clicks, CTR, average position, country and device with the chosen date range.
5. Review indexing and page-experience reports. A submitted sitemap helps discovery but does not guarantee crawling, indexing or ranking.
6. Use actual queries from Search Console to improve titles, definitions, examples and FAQs. Do not add pages just to repeat variations of the same phrase.

## Measurement: distinguish search results from website usage

### Google Search Console

Use Search Console to measure Google Search visibility: search queries, impressions, clicks, CTR, average position, and performance by page, country, device and date (subject to Search Console reporting and privacy aggregation).

### GitHub Insights → Traffic

GitHub's Traffic tab is **repository-level** data. GitHub documents views/unique visitors, referrers and popular content over a rolling 14-day window. It is not a complete web analytics report for sessions on the GitHub Pages site, and its visitor figures must not be presented as exact site sessions.

### Optional Google Analytics 4

The project contains an opt-in, consent-gated GA4 integration. It is disabled unless a valid Measurement ID is configured, and the visitor grants optional analytics consent.

1. Create a GA4 web data stream for the published domain.
2. Open `site-config.js` and enter the web stream ID in `googleAnalyticsMeasurementId` (format `G-XXXXXXXXXX`).
3. Review and update the privacy notice for the hosting context, analytics settings and applicable legal requirements before enabling it.
4. Commit and deploy. The consent prompt appears when a valid ID is configured and the visitor has no saved choice.
5. Use the privacy page's **Review analytics preference** button to reopen the choice. Visitors can decline; the analytics tag is not loaded unless consent is granted.
6. Test page views in the GA4 Realtime report after giving consent.

Do not add measurement IDs, cookies, trackers or personal-data collection without reviewing applicable privacy rules and the site's notice. Search Console and GitHub repository Traffic do not require adding a visitor analytics script to these pages.

## Content editing guidance

- The authoritative data file is `data/seo-data.json`.
- Each operation must retain its `VID-001`–`VID-050` ID and its technical scope.
- Every operation must contain exactly four scenario groups with three phrases each (12 total). The builder validates 600 phrases across 50 operations and fails if a group is missing.
- Keep scenario titles, when-useful descriptions and query phrases specific to the operation. Avoid reusing the same generic examples across every operation.
- Label all unmeasured phrases as candidates. Populate metrics only from dated, real reports and record the provider, country database, language, date, match type and metric definition.
- Do not claim support for a codec, container, file-size limit, speed, privacy property, output quality, cost or capability until verified in the current shipped implementation.
- FAQs are displayed as questions where answers are not in the source. Write and publish an answer only after technical review. Do not add FAQ structured data merely to seek a rich result.
- Keep each operation page useful to a reader: explain when to use the operation, its boundary, required input facts, relevant settings, expected output characteristics, failure modes and when another operation is needed.

## Multilingual publishing gate

English (India) is the currently indexable language. Hindi, Telugu and Tamil pages are retained as drafts and carry `noindex` until native-language and media-technical reviewers approve the translations. The current scenario phrases are English; do not index a translated-language page while its search phrases and body remain untranslated or unreviewed. After review, update the appropriate locale records and translation status, rebuild, and verify hreflang and sitemap output.

## SEO and product truth

- The website is a reference catalogue, not a functioning video editor or processor.
- Do not use misleading “upload now”, “convert online”, “free video converter” or similar service language unless the web property really provides that service.
- Avoid keyword stuffing, doorway pages, duplicated pages and mass-generated pages with no added value.
- Use natural language in titles, headings and body copy; the scenario phrases are prompts for helpful examples, not a list to paste repeatedly.
- The generator outputs `WebPage`/`BreadcrumbList`-appropriate metadata only. Add additional structured data only when the page genuinely meets the relevant schema requirements.
- Ranking is not guaranteed. Search engines determine crawling, indexing and rankings independently.

## Key files

- `data/seo-data.json` — operation, keyword, question, glossary, locale and scenario source data.
- `build_site.py` — generator, URL prefixing, page metadata, sitemap and custom 404.
- `app.js` — navigation, dictionary and operation search, filters, theme, optional analytics consent.
- `styles.css` — visual design and responsive layouts.
- `site-config.js` — optional analytics configuration.
- `assets/og-image.png` — social-sharing image.
- `.github/workflows/deploy.yml` — automated GitHub Pages build and deployment.

## Google Tag Manager

The site generator injects the current Google Tag Manager web-container snippet for `GTM-5LW9FQ52` immediately after the opening `<head>` on every generated HTML page. The snippet is maintained in `build_site.py` as `GTM_HEAD_SNIPPET`; do not paste it separately into each generated page.

After deployment, verify the container with Google Tag Assistant. The container snippet only loads GTM; configure and publish the Google tag / GA4 tag inside the GTM workspace to start collecting analytics. This site uses client-side History API navigation, so ensure page views on browser-history changes are enabled in the Google tag (or configure a History Change trigger) to record in-site navigation. Keep `googleAnalyticsMeasurementId` blank in `site-config.js` if GA4 is managed by GTM, otherwise duplicate analytics tracking may occur.
