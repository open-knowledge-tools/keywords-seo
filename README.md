# Visual Perception — 50 Operations SEO Website add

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

## Deploy to GitHub Pages (recommended: GitHub user site)

This project currently emits domain-root URLs such as `/styles.css`, `/app.js` and `/operations/`. For the included workflow, create a GitHub **user-site repository** named exactly `<YOUR-GITHUB-USERNAME>.github.io`. This gives the site a domain-root URL, `https://<YOUR-GITHUB-USERNAME>.github.io/`, which matches the generated routes.

1. Create a new GitHub repository named exactly `<YOUR-GITHUB-USERNAME>.github.io` (replace the placeholder with your GitHub account username).
2. Extract this project ZIP and open a terminal in the extracted `vp_seo_site` folder.
3. Run the site locally first using the commands in Quick start (`py -m http.server 8000` on Windows, then open `http://localhost:8000/`).
4. Initialize Git, commit the files and push the `main` branch. The `.github/workflows/deploy.yml` workflow is already included and builds the HTML into `_site` with the correct root-domain canonical URLs and sitemap.
5. In GitHub, open the repository's **Settings → Pages**. Under **Build and deployment → Source**, select **GitHub Actions**.
6. Open the **Actions** tab and watch **Build and deploy Visual Perception SEO site**. When it completes successfully, open `https://<YOUR-GITHUB-USERNAME>.github.io/`.
7. Future pushes to `main` automatically rebuild and redeploy the site. You can also run the workflow manually from the Actions tab.

### Windows PowerShell commands

Run these commands from the extracted project folder after creating the empty GitHub repository (replace the URL):

```powershell
git init
git branch -M main
git add .
git commit -m "Add Visual Perception SEO website"
git remote add origin https://github.com/YOUR-USERNAME/YOUR-USERNAME.github.io.git
git push -u origin main
```

If Git says `remote origin already exists`, use `git remote set-url origin https://github.com/YOUR-USERNAME/YOUR-USERNAME.github.io.git` instead of `git remote add origin ...`.

### Important: ordinary project repositories use a subpath

A repository named `vp-seo-website` normally publishes at `https://<username>.github.io/vp-seo-website/`. The current generator is configured for domain-root hosting and its root-relative links will not work correctly at that subpath without a base-path update. Do not use the included user-site workflow unchanged for an ordinary project repository. Use the user-site repository name above, configure a custom domain at the domain root, or first adapt the generator and runtime URLs for the repository subpath.

### Local build with your real GitHub user-site URL

You can also generate the production files locally before pushing:

```powershell
py build_site.py --base-url https://YOUR-USERNAME.github.io --output _site
```

The GitHub Actions workflow performs this build automatically, so the local production build is optional.
