# Visual Perception — 50 Operations SEO Website

A static, multilingual catalogue website generated from the supplied `seo-data.json` (schema version 5). It includes pre-rendered HTML pages for every operation and locale, plus client-side navigation, search, dictionary filtering, category filtering and a light/dark theme.

## Included content

- 50 operation records: `VID-001` through `VID-050`.
- 127 dictionary entries with meanings, synonyms, search keys, common phrases and localized terms.
- Four locale records: `en-IN`, `hi-IN`, `te-IN`, `ta-IN`.
- All per-operation SEO fields, keyword candidates, sentence queries, FAQ questions, editor questions, scope boundaries, locale metadata, keyword-research fields and policy fields.
- Complete original operation and dictionary records in expandable source-data sections.
- Research methodology, research references, multilingual SEO rules, content template and metric-capture template.

## Quick start

Use a local HTTP server. Do not open `index.html` directly using `file://`, because browser security blocks the JSON fetch used by global search.

### Windows PowerShell

```powershell
cd path\to\VP-SEO-Website
py -m http.server 8000
```

### macOS / Linux

```bash
cd /path/to/VP-SEO-Website
python3 -m http.server 8000
```

Open `http://localhost:8000/`.

## URL routing

Every page is generated as a real directory `index.html`. The site does not depend on a catch-all SPA rewrite to serve operation pages. The JavaScript router enhances internal navigation using the History API and fetches the corresponding pre-rendered HTML. If JavaScript navigation is unavailable, normal anchor navigation still works.

Examples:

- `/` — English (India) home
- `/operations/` — all 50 operations
- `/dictionary/` — complete dictionary
- `/research/` — research methods and sources
- `/methodology/` — multilingual SEO and content standards
- `/en-in/tools/video/video-metadata-and-stream-inspection/` — an English operation page
- `/hi-in/tools/video/video-metadata-and-stream-inspection/` — Hindi operation page
- `/te-in/tools/video/video-metadata-and-stream-inspection/` — Telugu operation page
- `/ta-in/tools/video/video-metadata-and-stream-inspection/` — Tamil operation page

Actual operation slugs are sourced from `seo-data.json`; examples above illustrate the route structure.

## Build or rebuild the website

The `build_site.py` script reads `data/seo-data.json` and regenerates all page HTML, copies the runtime assets and writes `robots.txt`.

```bash
python build_site.py
```

The builder validates that the data contains exactly 50 unique operation IDs, 127 dictionary entries and all four locale records for every operation.

## Production SEO configuration — required

The production domain was not supplied, so this package does **not** invent a canonical domain. Before publishing, rebuild with the actual site origin (scheme + host only; do not include a subdirectory):

```bash
python build_site.py --base-url https://www.your-real-domain.com
```

This generates:

- Absolute, self-referencing canonical URLs.
- Absolute `hreflang` alternates for approved/indexable locale versions.
- `x-default` alternates.
- `sitemap.xml` with absolute URLs and localized alternate annotations.
- A `robots.txt` sitemap directive.

Do not submit the sitemap until the real production domain and deployment paths are correct. If the site is hosted below a URL subdirectory, adapt the builder's root-path strategy before deploying; the current configuration intentionally assumes domain-root hosting.

## Multilingual publishing gate

The source JSON marks the non-English operation text as `machine_draft_requires_native_and_technical_review`. Accordingly, Hindi, Telugu and Tamil pages are generated for review and navigation, but carry `noindex,follow` and are excluded from the sitemap and hreflang alternates until their translations are approved.

After native-language and technical review, update the relevant `translationStatus` values in `data/seo-data.json` to an explicit approved value (for example `native_and_technical_reviewed`), then rebuild. Do not change the status merely to force indexing; the review must actually be completed. Check that page title, meta description, H1, search phrases, FAQs, dictionary terms and user-facing technical explanations are linguistically accurate.

## Search-engine considerations implemented

- Complete static HTML is served at each operation URL; the page content is not dependent on JavaScript rendering.
- Unique title and meta description values are sourced from the operation's locale record.
- Semantic H1/H2/H3 structure, descriptive internal links, breadcrumbs and responsive layout.
- Configurable canonical URLs, hreflang alternates, XML sitemap and robots.txt.
- Search phrases and FAQ questions are visible as page content. FAQPage rich-result structured data is deliberately not emitted: Google removed documentation for the FAQ rich result in June 2026.
- Only BreadcrumbList JSON-LD is emitted when a production base URL is configured. No fake review ratings, pricing or unsupported SoftwareApplication claims are added.
- No keyword volume, CPC, difficulty, intent or ranking metrics are fabricated. Null values remain null in the source dataset.
- No keyword stuffing or hidden keyword blocks are used.
- Original operation boundaries and exclusions are displayed to avoid promising features not established by the source.

## Technical notes

- Vanilla HTML, CSS and JavaScript; Python is used only to pre-render static pages.
- No framework, database, build dependency or third-party runtime package is required.
- `app.js` provides same-origin routing, Back/Forward support, keyword/dictionary search, category filters, dictionary filtering and theme toggle.
- `data/seo-data.json` is the authoritative source. Edit it and run `build_site.py` to refresh the pages.
- This is a content catalogue / SEO frontend. It does not implement actual video processing or claim that the 50 operations are executable in the VP product.

## Files

- `index.html` — English homepage and starting point.
- `app.js` — client-side router and interactive features.
- `styles.css` — responsive visual system.
- `data/seo-data.json` — original SEO and multilingual source data.
- `build_site.py` — static page generator.
- `robots.txt` — crawler access rules; production Sitemap line is added by a base-URL build.
- `SITEMAP-SETUP.txt` — production domain configuration reminder when no base URL was provided.
- `en-in/`, `hi-in/`, `te-in/`, `ta-in/` and other route folders — pre-rendered pages.

## Go-live checklist

1. Confirm that all actual operation capabilities, accepted formats, limits, output behaviour and privacy/storage claims match the VP implementation.
2. Complete and approve translations before changing any locale's `translationStatus` away from its review-required value.
3. Rebuild with the production origin and deploy the generated directory at the domain root over HTTPS.
4. Verify robots.txt, canonical URLs, hreflang alternates, sitemap locations and HTTP status codes on the deployed host.
5. Verify domain ownership in Google Search Console and Bing Webmaster Tools, submit the sitemap and inspect representative English and approved localized URLs.
6. Test page rendering and mobile usability; measure Core Web Vitals and fix performance issues on real hosting.
7. Validate BreadcrumbList structured data and rendered HTML. Do not add structured data for features, ratings, pricing or review claims that are not genuinely present.
8. Import dated country/language keyword metrics from the chosen SEO tool. Preserve source, database, date checked, match type and nulls for unavailable values.

## Deploy to GitHub Pages (Project Pages and User Pages supported)

The GitHub Actions workflow detects the repository type automatically:

- **Project Pages** repository such as `open-knowledge-tools/keywords-seo`: automatically builds URLs with `/keywords-seo/` as the base path.
- **User Pages** repository such as `open-knowledge-tools/open-knowledge-tools.github.io`: automatically uses the domain root with no repository subpath.

The current deployment target from the provided URL is:

`https://open-knowledge-tools.github.io/keywords-seo/`

### One-time GitHub configuration

1. Push this project to the existing repository `open-knowledge-tools/keywords-seo` on the `main` branch.
2. Open the repository's **Settings → Pages**.
3. Under **Build and deployment → Source**, select **GitHub Actions**.
4. Open the **Actions** tab and run or monitor **Build and deploy Visual Perception SEO site**.
5. After the workflow succeeds, open `https://open-knowledge-tools.github.io/keywords-seo/`.

The workflow reads the repository name from GitHub's environment. It derives `/keywords-seo` for a project repository and no prefix for a user-site repository. You do not have to hardcode the repository name in the workflow.

### Windows commands to update the existing repository

Extract the ZIP, open PowerShell in the `vp_seo_site` folder, then run:

```powershell
git status
git add .
git commit -m "Fix GitHub Pages project base path"
git push origin main
```

If you extracted the corrected package into a new folder rather than updating your existing Git working copy, copy the new files over the repository's working folder first. Preserve `.git` so the existing remote and branch configuration remain intact. If this is a fresh local checkout, clone the existing repository first:

```powershell
git clone https://github.com/open-knowledge-tools/keywords-seo.git
```

Then replace its tracked website source files with the corrected package contents and commit/push.

### Local testing with the GitHub Project Pages path

The default local preview runs at the root (`http://localhost:8000/`). To test the exact `/keywords-seo/` path locally, generate to `_site`, copy the build into a subfolder, then serve the preview root:

```powershell
py build_site.py --base-url https://open-knowledge-tools.github.io --base-path /keywords-seo --output _site
New-Item -ItemType Directory -Force _preview/keywords-seo | Out-Null
Copy-Item _site/* _preview/keywords-seo/ -Recurse -Force
py -m http.server 8000 --directory _preview
```

Open `http://localhost:8000/keywords-seo/`.

### SEO URLs on Project Pages

For the current project deployment, generated canonical URLs, hreflang alternates and sitemap entries include the repository subpath. The sitemap will be:

`https://open-knowledge-tools.github.io/keywords-seo/sitemap.xml`

The workflow writes the correct `Sitemap:` directive into the deployed `robots.txt`. Verify the deployed sitemap and canonical URLs after Actions completes.

