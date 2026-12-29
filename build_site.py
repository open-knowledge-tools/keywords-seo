#!/usr/bin/env python3
"""Build a pre-rendered, multilingual Media Operations Guide from seo-data.json.

Usage:
  python build_site.py
  python build_site.py --base-url https://www.your-domain.example
  python build_site.py --base-url https://www.your-domain.example --output public

The --base-url option enables absolute canonical/hreflang URLs and sitemap.xml.
No keyword metrics are invented; source nulls remain null in the source JSON and UI.
"""
from __future__ import annotations
import argparse, html, json, os, re, shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "seo-data.json"
BASE_PATH = ""  # URL prefix for GitHub Project Pages, e.g. "/keywords-seo"
SITE_BASE_URL = ""  # Absolute deployed site URL including Project Pages subpath
SITE_NAME = "Media Operations Guide"
BUILD_TIMESTAMP = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
BUILD_DATE_LABEL = datetime.now(timezone.utc).strftime("%d %b %Y")

# Google Tag Manager current manual web-container snippet. This is injected
# exactly once into every generated document, immediately after opening <head>.
GTM_CONTAINER_ID = "GTM-5LW9FQ52"
GTM_HEAD_SNIPPET = f'''<!-- Google Tag Manager -->
<script async src="https://www.googletagmanager.com/gtm.js?id={GTM_CONTAINER_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
</script>
<!-- End Google Tag Manager -->'''

LOCALE_NAMES = {"en-IN": "English (India)", "hi-IN": "हिन्दी (भारत)", "te-IN": "తెలుగు (భారతదేశం)", "ta-IN": "தமிழ் (இந்தியா)"}
LOCALE_SLUGS = {"en-IN": "en-in", "hi-IN": "hi-in", "te-IN": "te-in", "ta-IN": "ta-in"}


def e(value):
    if value is None: return "<span class=\"not-provided\">Not supplied in source JSON</span>"
    if isinstance(value, bool): return "True" if value else "False"
    return html.escape(str(value), quote=True)


def jdump(value):
    return html.escape(json.dumps(value, ensure_ascii=False, indent=2), quote=False)


def slugify_path(path: str) -> str:
    path = path if path.startswith("/") else "/" + path
    return path if path.endswith("/") else path + "/"


def pretty_key(k: str) -> str:
    return re.sub(r"([a-z])([A-Z])", r"\1 \2", str(k)).replace("_", " ").replace("-", " ").strip().capitalize()


def render_value(value, depth=0):
    """Recursive display of every nested JSON value."""
    if value is None:
        return '<span class="not-provided">Not supplied (null)</span>'
    if isinstance(value, bool):
        return '<span class="value-bool">' + ("true" if value else "false") + '</span>'
    if isinstance(value, (str, int, float)):
        return '<span>' + e(value) + '</span>'
    if isinstance(value, list):
        if not value: return '<span class="empty-value">Empty list</span>'
        return '<ul class="value-list">' + ''.join('<li>' + render_value(item, depth + 1) + '</li>' for item in value) + '</ul>'
    if isinstance(value, dict):
        if not value: return '<span class="empty-value">Empty object</span>'
        rows = []
        for k, v in value.items():
            rows.append('<div class="nested-field"><div class="nested-field-label">' + e(pretty_key(k)) + '</div><div class="nested-field-value">' + render_value(v, depth + 1) + '</div></div>')
        return '<div class="nested-fields">' + ''.join(rows) + '</div>'
    return '<span>' + e(value) + '</span>'


def field_block(label, value, cls=""):
    return '<section class="field-block ' + cls + '"><h4>' + e(pretty_key(label)) + '</h4><div>' + render_value(value) + '</div></section>'


def section(title, body, intro=None, anchor=None):
    aid = (' id="' + e(anchor) + '"') if anchor else ""
    intro_html = '<p class="section-intro">' + e(intro) + '</p>' if intro else ""
    return '<section class="content-section"' + aid + '><div class="section-heading"><h2>' + e(title) + '</h2></div>' + intro_html + body + '</section>'


def details(label, value, opened=False):
    op = " open" if opened else ""
    return '<details class="source-details"' + op + '><summary>' + e(label) + '</summary><div class="details-body">' + render_value(value) + '</div></details>'


def list_cards(items, link_fn=None, empty="No entries supplied."):
    if not items: return '<p class="empty-value">' + e(empty) + '</p>'
    out = []
    for item in items:
        if isinstance(item, dict):
            label = item.get("name") or item.get("title") or item.get("id") or item.get("key") or "Entry"
            sub = item.get("description") or item.get("supports") or item.get("publisher") or ""
            out.append('<article class="mini-card"><strong>' + e(label) + '</strong>' + ('<p>' + render_value(sub) + '</p>' if sub else '') + '</article>')
        else:
            out.append('<article class="mini-card"><span>' + e(item) + '</span></article>')
    return '<div class="mini-grid">' + ''.join(out) + '</div>'


def operation_href(op, locale):
    loc = op.get("locales", {}).get(locale, {})
    raw = loc.get("url") or op.get("seo", {}).get("onPageElements", {}).get("urlPattern") or ("/" + op.get("slug", "") + "/")
    return slugify_path(raw)


def page_routes(locale):
    prefix = "" if locale == "en-IN" else "/" + LOCALE_SLUGS[locale]
    return {
        "home": "/" if locale == "en-IN" else prefix + "/",
        "operations": prefix + "/operations/",
        "dictionary": prefix + "/dictionary/",
        "research": prefix + "/research/",
        "methodology": prefix + "/methodology/",
        "scenarios": prefix + "/scenarios/",
        "measurement": prefix + "/measurement/",
        "about": prefix + "/about/",
        "privacy": prefix + "/privacy/",
    }


def abs_url(base, path):
    return base.rstrip("/") + (path if path.startswith("/") else "/" + path) if base else None


def locale_is_indexable(data, locale):
    """Non-English locale pages stay noindex until every supplied operation translation is reviewed."""
    if locale == "en-IN": return True
    statuses = [op.get("locales", {}).get(locale, {}).get("translationStatus", "missing") for op in data.get("operations", [])]
    return bool(statuses) and all(status not in ("missing", "machine_draft_requires_native_and_technical_review") and "requires_review" not in str(status) for status in statuses)


def meta_head(title, description, canonical, alternates, locale, jsonld, noindex=False):
    items = [f'<title>{e(title)}</title>', f'<meta name="description" content="{e(description)}">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             ('<meta name="robots" content="noindex,follow">' if noindex else '<meta name="robots" content="index,follow">'),
             '<meta charset="utf-8">', '<meta name="theme-color" content="#102a43">',
             f'<meta property="og:site_name" content="{e(SITE_NAME)}"><meta property="og:type" content="website"><meta property="og:locale" content="{e(locale.replace('-', '_'))}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}">',
             f'<meta name="last-modified" content="{e(BUILD_TIMESTAMP)}">',
             f'<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(description)}">']
    if canonical: items.append(f'<meta property="og:url" content="{e(canonical)}">')
    if canonical: items.append(f'<link rel="canonical" href="{e(canonical)}">')
    for lang, url in alternates.items():
        if url and lang != "x-default": items.append(f'<link rel="alternate" hreflang="{e(lang)}" href="{e(url)}">')
    if alternates.get("x-default"):
        items.append(f'<link rel="alternate" hreflang="x-default" href="{e(alternates["x-default"])}">')
    items.append('<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/") + '</script>')
    return '\n'.join(items)


def breadcrumb_jsonld(base, crumbs):
    if not base: return {"@context":"https://schema.org", "@type":"WebPage"}
    els=[]
    for i,(name,path) in enumerate(crumbs,1):
        els.append({"@type":"ListItem","position":i,"name":name,"item":abs_url(base,path)})
    return {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":els}


def shared_header(locale, current_path, route_map):
    locale_options = []
    for code, label in LOCALE_NAMES.items():
        target = route_map.get(code) or page_routes(code)["home"]
        selected = " selected" if code == locale else ""
        locale_options.append(f'<option value="{e(target)}"{selected}>{e(label)}</option>')

    nav = [
        ("Explore tasks", page_routes(locale)["operations"]),
        ("Use cases", page_routes(locale)["scenarios"]),
        ("Dictionary", page_routes(locale)["dictionary"]),
        ("Research", page_routes(locale)["research"]),
        ("About", page_routes(locale)["about"]),
    ]
    nav_html = "".join(
        f'<a href="{e(url)}" data-route class="nav-link">{e(label)}</a>'
        for label, url in nav
    )
    return f'''<a class="skip-link" href="#page-content">Skip to content</a>
<header class="site-header"><div class="header-inner">
<a class="brand" href="{e(page_routes(locale)['home'])}" data-route aria-label="Media Operations Guide home"><span class="brand-mark">MG</span><span><strong>Media Operations Guide</strong><small>Practical video workflows</small></span></a>
<nav class="primary-nav" aria-label="Primary navigation">{nav_html}</nav>
<div class="header-actions"><label class="search-wrap"><span class="sr-only">Search tasks, problems and technical terms</span><input id="global-search" type="search" placeholder="Search a task or describe a problem…" autocomplete="off"><kbd>/</kbd></label>
<select id="locale-switch" aria-label="Choose language">{''.join(locale_options)}</select><button class="icon-button" id="theme-toggle" type="button" aria-label="Toggle colour theme" title="Toggle colour theme">◐</button><button class="menu-toggle" id="menu-toggle" type="button" aria-label="Open navigation" aria-expanded="false">☰</button></div>
</div><div id="search-results" class="search-results" hidden></div></header>'''
def footer(data):
    return f'''<footer class="site-footer"><div class="footer-grid"><div><strong>Media Operations Guide</strong><p>An independent reference for common video-processing tasks, real-world workflows, technical terms and practical decisions.</p><p class="footer-version">This website explains media tasks; it does not upload or process files.</p></div><div><strong>Explore</strong><a href="/operations/" data-route>All video tasks</a><a href="/scenarios/" data-route>Use cases</a><a href="/dictionary/" data-route>Media dictionary</a><a href="/research/" data-route>Research standards</a><a href="/measurement/" data-route>Traffic measurement</a></div><div><strong>About this guide</strong><a href="/about/" data-route>Scope and editorial policy</a><a href="/privacy/" data-route>Privacy and analytics</a><a href="/methodology/" data-route>Language and publishing</a><p class="footer-version">Reference build updated {e(BUILD_DATE_LABEL)}</p></div></div><div class="footer-bottom">© Media Operations Guide · Search examples are illustrative, not measured demand · Verify software capabilities before relying on them.</div></footer>'''
def shell(data, locale, path, title, description, content, canonical=None, alternates=None, jsonld=None, route_map=None):
    route_map = route_map or {k: page_routes(v)[k] for v in LOCALE_NAMES for k in ["home"]}
    alternates = alternates or {}
    jsonld = jsonld or {"@context":"https://schema.org","@type":"WebPage"}
    head = meta_head(title, description, canonical, alternates, locale, jsonld, noindex=not locale_is_indexable(data, locale))
    if SITE_BASE_URL:
        og_image = SITE_BASE_URL.rstrip("/") + "/assets/og-image.png"
        head += f'\n<meta property="og:image" content="{e(og_image)}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{e(og_image)}">'
    header = shared_header(locale, path, route_map)
    return f'''<!doctype html><html lang="{e(locale)}"><head>{GTM_HEAD_SNIPPET}{head}<meta name="site-base-path" content="{e(BASE_PATH)}"><link rel="stylesheet" href="/styles.css"><link rel="icon" href="/assets/favicon.svg" type="image/svg+xml"><meta name="color-scheme" content="light dark"></head><body data-locale="{e(locale)}" data-path="{e(path)}">{header}<main id="page-content" class="page-shell">{content}</main>{footer(data)}<aside id="analytics-consent" class="consent-banner" hidden aria-label="Optional analytics consent"><div><strong>Help us understand site usage</strong><p>Optional analytics can measure page visits and navigation. It stays off unless configured and you choose to allow it. See the <a href="/privacy/" data-route>privacy notice</a>.</p></div><div class="consent-actions"><button type="button" class="button secondary" id="analytics-deny">No thanks</button><button type="button" class="button primary" id="analytics-accept">Allow analytics</button></div></aside><script src="/site-config.js"></script><script src="/app.js" defer></script></body></html>'''


def locale_is_indexable_from_operation(op, locale):
    if locale == "en-IN": return True
    status = op.get("locales", {}).get(locale, {}).get("translationStatus", "missing")
    return status not in ("missing", "machine_draft_requires_native_and_technical_review") and "requires_review" not in str(status)


def alternates_for_operation(op, base):
    result={}
    for locale in LOCALE_NAMES:
        url=abs_url(base,operation_href(op,locale))
        if url and locale_is_indexable_from_operation(op, locale): result[locale]=url
    if base: result["x-default"]=abs_url(base,operation_href(op,"en-IN"))
    return result


def route_map_for_operation(op):
    return {loc:operation_href(op,loc) for loc in LOCALE_NAMES}




def render_scenario_groups(op):
    groups = op.get("seo", {}).get("realWorldScenarioKeywords", {}).get("groups", [])
    cards=[]
    for group in groups:
        queries=''.join('<li><span class="scenario-query">'+e(item.get("query", ""))+'</span><span class="scenario-status">Candidate phrase · not search-volume verified</span></li>' for item in group.get("searchPhrases", []))
        cards.append('<article class="scenario-card"><div class="scenario-card-top"><span class="scenario-kicker">REAL-WORLD WORKFLOW</span><span class="scenario-count">'+str(len(group.get("searchPhrases", [])))+' search phrases</span></div><h3>'+e(group.get("scenarioTitle", "Scenario"))+'</h3><p class="scenario-when">'+e(group.get("whenUseful", ""))+'</p><ul class="scenario-query-list">'+queries+'</ul><p class="scenario-guidance">'+e(group.get("contentGuidance", ""))+'</p></article>')
    return '<div class="scenario-grid">'+''.join(cards)+'</div>' if cards else '<p class="empty-value">No scenario keyword candidates supplied.</p>'


def render_operation(op, data, locale, base):
    loc = op.get("locales", {}).get(locale, {})
    seo = op.get("seo", {})
    name = loc.get("displayName") or op.get("name", "Video processing task")
    # Public page titles use the neutral site name, not internal product branding.
    title = f"{name} | {SITE_NAME}"
    desc = loc.get("metaDescription") or seo.get("onPageElements", {}).get("metaDescription") or (
        f"Understand {name}: when it is useful, what inputs it needs, key decisions and related video-processing tasks."
    )
    path = operation_href(op, locale)
    canonical = abs_url(base, path)
    crumbs = [("Home", page_routes(locale)["home"]), ("Explore tasks", page_routes(locale)["operations"]), (name, path)]
    jsonld = breadcrumb_jsonld(base, crumbs)
    locale_routes = route_map_for_operation(op)
    scope = op.get("scope", {})
    content = []
    content.append(f'''<div class="breadcrumbs"><a href="{e(page_routes(locale)['home'])}" data-route>Home</a><span>›</span><a href="{e(page_routes(locale)['operations'])}" data-route>Explore tasks</a><span>›</span><span>{e(name)}</span></div>
<header class="operation-hero"><div class="eyebrow"><span>{e(op.get('category', 'Video processing'))}</span><span class="candidate-pill">Practical guide · illustrative search examples</span></div><h1>{e(name)}</h1><p class="hero-subtitle">{e(seo.get('primaryKeyword', ''))}</p><div class="hero-meta"><span>Media processing reference</span><span>Updated {e(BUILD_DATE_LABEL)}</span></div></header>''')

    scenario_data = seo.get("realWorldScenarioKeywords", {})
    scenario_count = sum(len(group.get("searchPhrases", [])) for group in scenario_data.get("groups", []))
    content.append(
        '<div class="operation-highlights">'
        '<article><span>MAIN TASK</span><strong>' + e(seo.get("primaryKeyword", "Video processing guide")) + '</strong><small>Common wording used to describe this task</small></article>'
        '<article><span>WHEN IT HELPS</span><strong>' + str(len(scenario_data.get("groups", []))) + ' workflows</strong><small>Practical situations and use cases</small></article>'
        '<article><span>SEARCH EXAMPLES</span><strong>' + str(scenario_count) + ' phrases</strong><small>Illustrative ways a person may describe the problem</small></article>'
        '</div>'
    )
    content.append('<nav class="operation-toc" aria-label="On this page"><strong>On this page</strong><a href="#operation-scope">What this task covers</a><a href="#real-world-scenarios">When it is useful</a><a href="#keyword-specification">Related search terms</a><a href="#sentence-searches">Questions</a><a href="#faqs">FAQs</a><a href="#editor-questions">What to decide</a><a href="#dictionary-terms">Technical terms</a><a href="#related-operations">Related tasks</a></nav>')
    content.append('<div class="site-scope-note"><strong>Independent task guide.</strong><span>This page explains the task, its common situations, prerequisites and technical decisions. File upload and processing are not performed on this reference website.</span></div>')
    content.append(section("What this task covers", field_block("Scope", scope.get("boundary")) + field_block("What is outside this task", scope.get("notIncludedUnlessSeparatelyImplemented")), "A clear boundary helps you choose the right task and avoid confusing it with related operations.", "operation-scope"))
    content.append(section("When this task is useful", render_scenario_groups(op), "Explore common situations and example search phrases. These phrases are illustrative, not measured live search queries or search-volume data.", "real-world-scenarios"))

    seo_fields = ["primaryKeyword", "secondaryKeywords", "longTailKeywordCandidates", "intentClassificationStatus", "intentNote", "semanticVerbs", "naturalLanguageQueries", "faqQuestions", "recommendedPageType", "onPageElements", "contentPoints", "comparisonTopics", "proofAssets", "conversionContent", "keywordIntentByCluster", "queryCoverage"]
    seo_body = ''.join(field_block(key, seo.get(key)) for key in seo_fields)
    content.append(section("Related search terms and content topics", seo_body, "These terms help describe the task in everyday language and technical vocabulary.", "keyword-specification"))

    query_items = seo.get("naturalLanguageQueries", [])
    query_html = '<div class="question-list">' + ''.join('<div class="question-item"><span>Example question</span><p>' + e(query) + '</p></div>' for query in query_items) + '</div>' if query_items else '<p class="empty-value">No example questions supplied.</p>'
    faq_items = seo.get("faqQuestions", [])
    faq_html = '<div class="question-list">' + ''.join('<article class="question-item"><span>Question to answer</span><h3>' + e(question) + '</h3><p class="editorial-note">An accurate answer should confirm supported formats, input requirements, output behaviour and relevant limitations.</p></article>' for question in faq_items) + '</div>' if faq_items else '<p class="empty-value">No FAQ questions supplied.</p>'
    content.append(section("Questions people may ask", query_html, "Natural-language examples help explain what this task is for.", "sentence-searches"))
    content.append(section("Frequently asked questions", faq_html, "Questions to help readers understand the task. Answers must be checked against the software or service they choose.", "faqs"))
    content.append(section("What to decide before processing", render_value(op.get("editorQuestions", [])), "These are practical decisions to make before choosing settings or starting a workflow. Only request details that are relevant to the chosen task.", "editor-questions"))

    locale_body = ''
    for code in LOCALE_NAMES:
        locale_data = op.get("locales", {}).get(code)
        locale_body += '<details class="locale-panel"><summary><strong>' + e(LOCALE_NAMES[code]) + '</strong><span>' + e((locale_data or {}).get("translationStatus", "Locale record missing")) + '</span></summary><div class="locale-content">' + render_value(locale_data) + '</div></details>'
    content.append(section("Language and terminology", locale_body, "Localized terminology is provided for reference. Draft translations require native-language and technical review.", "multilingual-content"))

    dictionary_body = []
    for key in op.get("dictionaryKeys", []):
        item = data.get("dictionary", {}).get(key)
        if item:
            dictionary_body.append(
                '<article class="dictionary-card" id="term-' + e(key) + '"><div class="dictionary-card-head"><h3>' + e(item.get("term", key)) +
                '</h3></div><p>' + e(item.get("dictionaryMeaning")) + '</p>' +
                field_block("Part of speech", item.get("partOfSpeech")) +
                field_block("Synonyms", item.get("synonyms", [])) +
                field_block("Search terms", item.get("searchKeys", [])) +
                field_block("Common phrases", item.get("commonPhrases", [])) +
                field_block("Localized terms", item.get("localizedTerms", {})) +
                field_block("Notes", item.get("notes")) +
                '</article>'
            )
    content.append(section("Technical terms explained", '<div class="dictionary-grid">' + ''.join(dictionary_body) + '</div>', "Understand the terminology used in this guide. The complete dictionary contains additional related terms.", "dictionary-terms"))

    related = []
    operation_map = {item["slug"]: item for item in data["operations"]}
    for related_slug in op.get("relatedOperationSlugs", []):
        other = operation_map.get(related_slug)
        if other:
            related.append(
                f'<a class="related-link" href="{e(operation_href(other, locale))}" data-route><strong>{e(other["locales"].get(locale, {}).get("displayName", other["name"]))}</strong><span>Explore related task →</span></a>'
            )
    content.append(section("Related video tasks", '<div class="related-grid">' + ''.join(related) + '</div>' if related else '<p class="empty-value">No related tasks listed.</p>', anchor="related-operations"))

    content.append(section("Search research and limitations", render_value(op.get("keywordResearch", {})), "Search-volume, ranking and competition figures are not supplied unless verified with dated, attributable research data."))
    content.append(section("Practical guidance and safety considerations", render_value(op.get("editorQuestionsPolicy", {}))))
    technical_details = {key: value for key, value in op.items() if key not in ("slug", "relatedOperationSlugs")}
    content.append(details("Additional reference details", technical_details, False))
    content.append('<div class="page-actions"><a class="button secondary" href="' + e(page_routes(locale)["operations"]) + '" data-route>← Explore all tasks</a><a class="button primary" href="' + e(page_routes(locale)["dictionary"]) + '" data-route>Open media dictionary →</a></div>')
    return path, shell(data, locale, path, title, desc, ''.join(content), canonical, alternates_for_operation(op, base), jsonld, locale_routes)
def render_home(data, locale, base):
    routes = page_routes(locale)
    title = "Media Operations Guide | Practical Video Processing Reference" + (" | Draft" if locale != "en-IN" else "")
    desc = "Understand common video-processing tasks with practical guides, real-world examples, technical explanations and workflow considerations."
    content = []
    content.append(f'''<section class="home-hero"><div class="hero-copy">
<div class="eyebrow"><span class="live-dot"></span> INDEPENDENT MEDIA REFERENCE <span class="version-chip">Practical task guides</span></div>
<h1>Find the right video task.<br><em>Know what to do next.</em></h1>
<p>Explore clear guides to common video-processing work—from checking a file and trimming a clip to improving picture quality, managing sound and preparing media for delivery.</p>
<div class="hero-ctas"><a class="button primary" href="{e(routes["operations"])}" data-route>Explore video tasks <span>→</span></a><a class="button secondary" href="{e(routes["scenarios"])}" data-route>Start with a real-world problem</a></div>
<div class="hero-proof"><span>50 practical task guides</span><span>600 use-case examples</span><span>127 technical terms</span></div>
</div><div class="hero-orbit"><div class="orbit-ring ring-one"></div><div class="orbit-ring ring-two"></div><div class="orbit-core"><b>MEDIA</b><small>OPERATIONS<br>GUIDE</small></div><span class="orbit-node node-a">VIDEO</span><span class="orbit-node node-b">EDIT</span><span class="orbit-node node-c">AUDIO</span><span class="orbit-node node-d">QUALITY</span></div></section>''')

    # A clear, task-first set of routes.
    quick_tasks = [
        ("Prepare a video", "Inspect file details, check compatibility, choose streams and understand available formats.", "video-metadata-and-stream-inspection"),
        ("Edit a clip", "Select a time range, trim unwanted sections, split footage or join clips.", "video-trimming-and-clipping"),
        ("Improve the picture", "Correct brightness and colour, rotate footage, reduce noise or stabilise motion.", "brightness-contrast-and-gamma-adjustment"),
        ("Review and deliver", "Check technical quality, inspect audio and prepare a video for playback or sharing.", "video-technical-quality-assessment"),
    ]
    operation_by_slug = {operation["slug"]: operation for operation in data["operations"]}
    cards = ''.join(
        f'<a class="quick-card task-start-card" href="{e(operation_href(operation_by_slug[slug], locale) if slug in operation_by_slug else routes["operations"])}" data-route><span class="task-start-label">START WITH A TASK</span><strong>{e(label)}</strong><span>{e(description)}</span><b>Open related guide →</b></a>'
        for label, description, slug in quick_tasks
    )
    content.append(section("What are you trying to do?", '<div class="quick-grid task-start-grid">' + cards + '</div>', "Start with the result you need. Browse the relevant task guides and compare their scope before choosing a workflow."))

    groups = {}
    for operation in data["operations"]:
        groups.setdefault(operation.get("category", "Other"), []).append(operation)
    group_html = []
    for category, operations in groups.items():
        cards = []
        for operation in operations:
            name = operation.get("locales", {}).get(locale, {}).get("displayName", operation["name"])
            keyword = operation.get("locales", {}).get(locale, {}).get("primaryKeyword", operation.get("seo", {}).get("primaryKeyword", ""))
            cards.append(
                f'<a class="operation-card" href="{e(operation_href(operation, locale))}" data-route>'
                f'<span class="card-category">{e(category)}</span><h3>{e(name)}</h3><p>{e(keyword)}</p>'
                f'<span class="card-arrow">Explore this task ↗</span></a>'
            )
        group_html.append(
            f'<div class="category-group"><div class="category-title"><h3>{e(category)}</h3><span>{len(operations)} guides</span></div>'
            f'<div class="operation-grid">{"".join(cards)}</div></div>'
        )
    content.append(section("Explore the video task library", ''.join(group_html), "Each guide explains what the task does, when it may help, which inputs and decisions matter, and what related tasks to consider."))

    scenario_samples = []
    for operation in data["operations"][:10]:
        scenario_groups = operation.get("seo", {}).get("realWorldScenarioKeywords", {}).get("groups", [])
        for group in scenario_groups[:1]:
            phrases = group.get("searchPhrases", [])
            if phrases:
                query = phrases[0].get("query", "")
                if query:
                    scenario_samples.append(
                        '<a class="scenario-sample" href="' + e(operation_href(operation, locale)) +
                        '#real-world-scenarios" data-route><strong>' + e(query) +
                        '</strong><b>Explore the related guide ↗</b></a>'
                    )
    content.append(section("Start with a real-world situation", '<div class="scenario-sample-grid">' + ''.join(scenario_samples[:8]) + '</div>', "Examples show common ways people describe a media task. They are illustrative search-language examples, not observed search logs."))

    how_it_works = '''<div class="workflow-steps">
<article><span>01</span><h3>Describe the task</h3><p>Search by operation name, file problem or the result you want.</p></article>
<article><span>02</span><h3>Check the requirements</h3><p>Review inputs, formats, settings and technical limits relevant to the task.</p></article>
<article><span>03</span><h3>Choose a suitable workflow</h3><p>Compare related tasks and use the guide to evaluate the software or service you intend to use.</p></article>
</div>'''
    content.append(section("How to use these guides", how_it_works, "The site is a practical reference. It helps you understand and select a workflow; it does not process files itself."))

    content.append(section("Explore more resources", '<div class="quick-grid">'
        f'<a class="quick-card" href="{e(routes["dictionary"])}" data-route><strong>Media dictionary</strong><span>Understand codecs, containers, frame rates, bitrate and other technical terms.</span><b>Explore terminology →</b></a>'
        f'<a class="quick-card" href="{e(routes["scenarios"])}" data-route><strong>Use-case explorer</strong><span>Find guides through practical media scenarios and example questions.</span><b>Browse use cases →</b></a>'
        f'<a class="quick-card" href="{e(routes["about"])}" data-route><strong>About this reference</strong><span>Read the editorial scope, review approach and capability boundaries.</span><b>Read about the guide →</b></a>'
        f'<a class="quick-card" href="{e(routes["measurement"])}" data-route><strong>Traffic measurement</strong><span>Understand the difference between search impressions, clicks and website visits.</span><b>View measurement guide →</b></a>'
        '</div>'))

    content.append('<div class="site-scope-note home-scope-note"><strong>Independent information resource</strong><span>This website provides explanations and workflow guidance. It does not currently accept uploads, edit files or run media-processing jobs. Check the features and policies of any external software before using it.</span></div>')
    content.append(f'<p class="content-updated">Reference build updated <time datetime="{e(BUILD_TIMESTAMP)}">{e(BUILD_DATE_LABEL)}</time>.</p>')

    alternates = {}
    if base:
        alternates = {loc: abs_url(base, page_routes(loc)["home"]) for loc in LOCALE_NAMES if locale_is_indexable(data, loc)}
        alternates["x-default"] = abs_url(base, "/")
    path = routes["home"]
    canonical = abs_url(base, path)
    jsonld = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": canonical or "/"}
    return path, shell(data, locale, path, title, desc, ''.join(content), canonical, alternates, jsonld,
                       {loc: page_routes(loc)["home"] for loc in LOCALE_NAMES})
def page_heading(kicker, title, description):
    return '<header class="page-heading"><div class="eyebrow">' + e(kicker) + '</div><h1>' + e(title) + '</h1><p>' + e(description) + '</p></header>'


def render_operations_index(data, locale, base):
    routes = page_routes(locale)
    title = "Video Processing Tasks | Media Operations Guide" + (" | Draft" if locale != "en-IN" else "")
    desc = "Browse practical guides to video-processing tasks, including file inspection, conversion, editing, enhancement, quality checks and delivery."
    cards = []
    for operation in data["operations"]:
        name = operation.get("locales", {}).get(locale, {}).get("displayName", operation["name"])
        keyword = operation.get("locales", {}).get(locale, {}).get("primaryKeyword", operation.get("seo", {}).get("primaryKeyword", ""))
        cards.append(
            f'<a class="operation-card" data-category="{e(operation.get("category", ""))}" data-route href="{e(operation_href(operation, locale))}">'
            f'<span class="card-category">{e(operation.get("category", ""))}</span><h3>{e(name)}</h3><p>{e(keyword)}</p>'
            f'<span class="card-arrow">Explore this task ↗</span></a>'
        )
    categories = sorted(set(item.get("category", "Other") for item in data["operations"]))
    filters = '<button class="filter-chip active" data-filter="all">All tasks (' + str(len(data["operations"])) + ')</button>'
    filters += ''.join(
        f'<button class="filter-chip" data-filter="{e(category)}">{e(category)} ({sum(1 for item in data["operations"] if item.get("category") == category)})</button>'
        for category in categories
    )
    body = '<div class="filter-bar" role="group" aria-label="Filter video tasks">' + filters + '</div>'
    body += '<div id="operations-grid" class="operation-grid">' + ''.join(cards) + '</div>'
    body += '<p id="filter-empty" class="empty-value" hidden>No tasks match this category.</p>'
    body = page_heading("VIDEO TASK LIBRARY", "Explore video-processing tasks", "Choose a task by name or category. Each guide explains common uses, prerequisites, important decisions and related workflows.") + body
    path = routes["operations"]
    canonical = abs_url(base, path)
    alternates = {loc: abs_url(base, page_routes(loc)["operations"]) for loc in LOCALE_NAMES if locale_is_indexable(data, loc)} if base else {}
    return path, shell(data, locale, path, title, desc,
                       section("Browse by task category", body, "Choose the task that best describes the result you are trying to achieve."),
                       canonical, alternates,
                       breadcrumb_jsonld(base, [("Home", routes["home"]), ("Explore tasks", path)]),
                       {loc: page_routes(loc)["operations"] for loc in LOCALE_NAMES})
def render_dictionary(data, locale, base):
    routes = page_routes(locale)
    title = "Video Processing Dictionary | Media Operations Guide" + (" | Draft" if locale != "en-IN" else "")
    desc = "Understand common video-processing terms with dictionary meanings, synonyms, search keys, example phrases and localized terminology."
    entries = []
    operation_map = {operation["slug"]: operation for operation in data["operations"]}
    for key, item in data.get("dictionary", {}).items():
        localized = item.get("localizedTerms", {})
        related_links = []
        for related_slug in item.get("relatedOperationSlugs", []):
            operation = operation_map.get(related_slug)
            if operation:
                display_name = operation.get("locales", {}).get(locale, {}).get("displayName", operation["name"])
                related_links.append(f'<a href="{e(operation_href(operation, locale))}" data-route>{e(display_name)}</a>')
        entries.append(
            f'''<article class="term-card" id="{e(key)}" data-term="{e((item.get('term','') + ' ' + ' '.join(item.get('searchKeys',[])) + ' ' + ' '.join(item.get('synonyms',[]))).lower())}">
<div class="dictionary-card-head"><h2>{e(item.get('term', key))}</h2></div>
<p class="part-of-speech">{e(item.get('partOfSpeech',''))}</p><p class="definition">{e(item.get('dictionaryMeaning',''))}</p>
{field_block('Synonyms', item.get('synonyms', []))}{field_block('Search terms', item.get('searchKeys', []))}
{field_block('Common phrases', item.get('commonPhrases', []))}{field_block('Localized terms', localized)}
{field_block('Lexical variants', item.get('lexicalVariants', []))}{field_block('Notes', item.get('notes'))}
{field_block('Locale note', item.get('localeNote'))}
<div class="related-tags">{''.join(related_links)}</div>
{details('Additional dictionary reference', {k:v for k,v in item.items() if k not in ('relatedOperationSlugs',)})}
</article>'''
        )
    body = '<div class="dictionary-toolbar"><label>Search the dictionary <input id="dictionary-filter" type="search" placeholder="Search a term, synonym or phrase"></label><span>' + str(len(entries)) + ' terms</span></div>'
    body += '<div class="dictionary-grid" id="dictionary-grid">' + ''.join(entries) + '</div>'
    body += '<p id="dictionary-empty" class="empty-value" hidden>No dictionary terms match your search.</p>'
    body = page_heading("MEDIA TERMINOLOGY", "Video processing dictionary", "Understand the words used in video workflows, including formats, streams, codecs, timing, picture quality and delivery.") + section(
        "Definitions and related terminology", body, "Each entry includes meaning, synonyms, search terms and related task guides."
    )
    path = routes["dictionary"]
    canonical = abs_url(base, path)
    alternates = {loc: abs_url(base, page_routes(loc)["dictionary"]) for loc in LOCALE_NAMES if locale_is_indexable(data, loc)} if base else {}
    return path, shell(data, locale, path, title, desc, body, canonical, alternates,
                       breadcrumb_jsonld(base, [("Home", routes["home"]), ("Dictionary", path)]),
                       {loc: page_routes(loc)["dictionary"] for loc in LOCALE_NAMES})
def render_research(data, locale, base):
    r=page_routes(locale); title="Search Research & Keyword Validation | Media Operations Guide" + (" | Draft" if locale != "en-IN" else ""); desc="Review the search research method, keyword validation requirements, source links and metric capture template."
    rm=data.get("researchMethod",{}); sections=[]
    for key,val in rm.items(): sections.append(field_block(key,val))
    sources=[]
    for s in data.get("sources",[]):
        supports=''.join('<li>'+e(x)+'</li>' for x in s.get("supports",[]))
        sources.append(f'<article class="source-card"><div class="source-top"><span>{e(s.get("publisher"))}</span><code>{e(s.get("id"))}</code></div><h3><a href="{e(s.get("url"))}" target="_blank" rel="noopener noreferrer">{e(s.get("title"))} ↗</a></h3><p>{e(s.get("sourceType"))}</p><ul>{supports}</ul><p class="source-url">{e(s.get("url"))}</p>{details("Complete source record",s)}</article>')
    metric=field_block("Metric capture template",data.get("metricCaptureTemplate",{}))
    content=section("Research methodology",''.join(sections),"The supplied research method and validation requirements are displayed without inventing numeric keyword metrics.")
    content+=section("Research and documentation sources",'<div class="source-grid">'+''.join(sources)+'</div>')
    content+=section("Keyword metric capture template",metric,"Populate these fields only with dated, attributable exports or recorded tool results. Keep unavailable values null.")
    content+=details("Complete source objects · researchMethod, sources and metricCaptureTemplate",{"researchMethod":rm,"sources":data.get("sources",[]),"metricCaptureTemplate":data.get("metricCaptureTemplate",{})})
    content=page_heading("SEO EVIDENCE WORKSPACE", "Research and keyword validation", "Method, sources and evidence fields for validating keyword candidates in the correct market.")+content
    path=r["research"]; canon=abs_url(base,path); alternates={loc:abs_url(base,page_routes(loc)["research"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return path,shell(data,locale,path,title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Research",path)]),{loc:page_routes(loc)["research"] for loc in LOCALE_NAMES})


def render_methodology(data, locale, base):
    r=page_routes(locale); title="Multilingual Publishing Standards | Media Operations Guide" + (" | Draft" if locale != "en-IN" else ""); desc="Implementation guidance for multilingual SEO, locale routing, hreflang, translation workflow, complete operation content sections and publishing safeguards."
    content=section("Multilingual SEO configuration",render_value(data.get("multilingualSEO",{})),"The source JSON defines English, Hindi, Telugu and Tamil locale metadata, URL strategy, hreflang guidance, translation workflow and assumptions to avoid.")
    content+=section("Required content template for every operation",render_value(data.get("contentTemplatePerOperation",{})),"These requirements are product content checks, not a claim that search engines will display every element as a rich result.")
    integrity={"schemaVersion":data.get("schemaVersion"),"document":data.get("document"),"importantDataIntegrityNotes":data.get("importantDataIntegrityNotes")}
    content+=section("Document metadata and integrity",render_value(integrity))
    content+=details("Complete original multilingualSEO and contentTemplatePerOperation objects",{"multilingualSEO":data.get("multilingualSEO",{}),"contentTemplatePerOperation":data.get("contentTemplatePerOperation",{})})
    content=page_heading("PUBLISHING STANDARD", "Multilingual SEO and content standards", "Locale routing, translation review, crawlability, structured data and content completeness requirements.")+content
    path=r["methodology"]; canon=abs_url(base,path); alternates={loc:abs_url(base,page_routes(loc)["methodology"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return path,shell(data,locale,path,title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Methodology",path)]),{loc:page_routes(loc)["methodology"] for loc in LOCALE_NAMES})




def render_scenarios(data, locale, base):
    routes = page_routes(locale)
    title = "Video Processing Use Cases | Media Operations Guide"
    desc = "Find video-processing guides through real-world workflows, practical problems and natural-language example searches."
    groups = {}
    for operation in data.get("operations", []):
        groups.setdefault(operation.get("category", "Other"), []).append(operation)
    sections = []
    for category, operations in groups.items():
        cards = []
        for operation in operations:
            scenario_groups = operation.get("seo", {}).get("realWorldScenarioKeywords", {}).get("groups", [])
            samples = []
            for group in scenario_groups[:2]:
                phrases = group.get("searchPhrases", [])
                query = phrases[0].get("query", "") if phrases else ""
                if query:
                    samples.append('<li>' + e(query) + '</li>')
            display_name = operation.get("locales", {}).get(locale, {}).get("displayName", operation["name"])
            cards.append(
                '<article class="scenario-index-card"><div><span class="scenario-count">Practical examples</span></div>'
                '<h3><a href="' + e(operation_href(operation, locale)) + '" data-route>' + e(display_name) + '</a></h3>'
                '<ul>' + ''.join(samples) + '</ul>'
                '<a class="text-link" href="' + e(operation_href(operation, locale)) + '#real-world-scenarios" data-route>Explore scenarios and examples →</a></article>'
            )
        sections.append(
            '<section class="scenario-category"><div class="category-title"><h2>' + e(category) + '</h2><span>' + str(len(operations)) + ' guides</span></div>'
            '<div class="scenario-index-grid">' + ''.join(cards) + '</div></section>'
        )
    content = page_heading("USE-CASE EXPLORER", "Find a guide through a real-world media problem",
                           "Start with a situation or question. Explore practical workflows and find the video-processing task most closely related to it.")
    content += '<div class="site-scope-note"><strong>About these examples</strong><span>Search phrases are editorial examples written to describe practical situations. They are not actual search logs, measured keyword demand or proof that a processing service is available.</span></div>'
    content += ''.join(sections)
    canonical = abs_url(base, routes["scenarios"])
    alternates = {loc: abs_url(base, page_routes(loc)["scenarios"]) for loc in LOCALE_NAMES if locale_is_indexable(data, loc)} if base else {}
    return routes["scenarios"], shell(data, locale, routes["scenarios"], title, desc, content, canonical, alternates,
                                      breadcrumb_jsonld(base, [("Home", routes["home"]), ("Use cases", routes["scenarios"])]),
                                      {loc: page_routes(loc)["scenarios"] for loc in LOCALE_NAMES})
def render_measurement(data, locale, base):
    r=page_routes(locale)
    title="Website & Search Traffic Measurement | Media Operations Guide"
    desc="A transparent measurement guide for search impressions, search clicks, repository traffic and optional consent-based website analytics."
    content=page_heading("MEASUREMENT & EVIDENCE", "Measure our own search and visitor results", "Use our deployed website's own data to learn which pages are discovered, which search queries earn clicks and what visitors explore. Do not substitute external keyword-volume estimates for actual results.")
    content+='<div class="measurement-grid">'
    content+='<article class="measurement-card"><span class="measurement-label">ORGANIC SEARCH</span><h2>Google Search Console</h2><p>Use this to see actual queries that showed the site in Google Search, impressions, clicks, click-through rate, average position, indexed URLs, country and device dimensions.</p><ul><li>Verify the exact deployed property.</li><li>Submit the generated sitemap.</li><li>Review Performance → Search results → Queries and Pages.</li><li>Inspect indexing and crawl issues before interpreting low traffic.</li></ul><a class="button primary" href="https://search.google.com/search-console" target="_blank" rel="noopener noreferrer">Open Search Console ↗</a></article>'
    content+='<article class="measurement-card"><span class="measurement-label">HOSTING REPOSITORY</span><h2>GitHub repository Traffic</h2><p>GitHub Insights → Traffic provides repository visitor, referrer and popular-content signals. GitHub documents a rolling 14-day window. It measures repository traffic signals, not a complete analytics view of every public website session.</p><ul><li>Open the keywords-seo repository.</li><li>Select Insights → Traffic.</li><li>Review visitors, referrers and popular content.</li><li>Do not treat repository views as Google Search impressions.</li></ul><a class="button primary" href="https://github.com/open-knowledge-tools/keywords-seo/graphs/traffic" target="_blank" rel="noopener noreferrer">Open repository traffic ↗</a></article>'
    content+='<article class="measurement-card"><span class="measurement-label">OPTIONAL WEBSITE ANALYTICS</span><h2>Google Analytics 4</h2><p>Use GA4 only if you want website page views, sessions, engagement and navigation events. This project includes a consent-gated integration point; no Measurement ID is included and analytics stays disabled by default.</p><ul><li>Create a GA4 web data stream for the deployed site.</li><li>Set the Measurement ID in <code>site-config.js</code>.</li><li>Publish a privacy notice appropriate to your use and jurisdiction.</li><li>Test the Realtime report after a visitor consents.</li></ul><a class="button secondary" href="https://analytics.google.com/" target="_blank" rel="noopener noreferrer">Open Google Analytics ↗</a></article>'
    content+='</div>'
    content+=section("Which source answers which question?", """<div class="comparison-table-wrap"><table class="comparison-table"><thead><tr><th>Question</th><th>Best evidence source</th><th>What it tells us</th></tr></thead><tbody><tr><td>What did people search for on Google?</td><td>Search Console</td><td>Actual query strings, impressions and clicks where reported.</td></tr><tr><td>Which pages are visible in Google?</td><td>Search Console</td><td>Page-level search performance and indexing status.</td></tr><tr><td>Which repository pages and referrers are popular?</td><td>GitHub Insights → Traffic</td><td>Repository traffic signals over GitHub's documented 14-day window.</td></tr><tr><td>How do visitors navigate the website?</td><td>Optional GA4 after consent</td><td>Page views, engagement and configured events; dependent on consent and analytics setup.</td></tr></tbody></table></div>""")
    content+=section("Measurement rules",'<div class="measurement-rules"><p><strong>Do not invent baseline numbers.</strong> Start recording from the date each source is configured.</p><p><strong>Keep search and site traffic separate.</strong> Search impressions are not visits; clicks are not unique users; GitHub repository traffic is not a complete page analytics system.</p><p><strong>Keep a dated experiment log.</strong> Record deployment date, content change, URL, locale, Search Console query/page data and reporting window.</p><p><strong>Expect a discovery delay.</strong> A sitemap can help discovery but does not guarantee crawling, indexing or ranking.</p></div>')
    canon=abs_url(base,r["measurement"]); alternates={loc:abs_url(base,page_routes(loc)["measurement"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return r["measurement"],shell(data,locale,r["measurement"],title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Measurement",r["measurement"])]),{loc:page_routes(loc)["measurement"] for loc in LOCALE_NAMES})


def render_about(data, locale, base):
    routes = page_routes(locale)
    title = "About This Media Guide | Scope and Editorial Standards"
    desc = "Learn what this media-processing reference covers, how its task guides are reviewed and what the site does not provide."
    site = data.get("siteExperience", {})
    content = page_heading(
        "ABOUT THIS GUIDE",
        "A practical reference for video-processing work",
        "This independent guide explains common recorded-video tasks so media users, developers and teams can understand the purpose of an operation, the situations where it helps and the decisions that affect a workflow."
    )
    content += section("What this website provides",
        '<div class="about-panel"><p>' + e(site.get("sitePurpose", "")) + '</p>'
        '<p><strong>What it does not do:</strong> this site does not accept media uploads or execute video processing. It provides explanations, terminology, use cases and workflow guidance.</p></div>')
    content += section("What the guide covers",
        '<div class="highlight-list"><div><strong>Common video-processing tasks</strong><span>File inspection, conversion, trimming, enhancement, audio handling, quality checks and delivery.</span></div>'
        '<div><strong>Related but separate capabilities</strong><span>AI inference, object detection, speech recognition and semantic understanding require separate models and services.</span></div>'
        '<div><strong>Live video and recording</strong><span>Live CCTV ingestion, continuous recording, event monitoring and alerting are different workflows from processing an existing video file.</span></div>'
        '<div><strong>Originals and outputs</strong><span>Guides should explain whether a workflow copies, remuxes, transcodes or otherwise transforms source media.</span></div></div>')
    content += section("Editorial and evidence policy",
        '<div class="measurement-rules"><p><strong>Clear technical boundaries.</strong> Similar terms are explained separately where their meanings differ.</p>'
        '<p><strong>Honest search examples.</strong> Scenario phrases are authored examples, not observed user queries, search volume or proof of demand.</p>'
        '<p><strong>Evidence-based claims.</strong> Supported formats, file limits, speed, quality, privacy and device claims must be checked against the software or service being described.</p>'
        '<p><strong>Language review.</strong> Localized content remains a draft until it has been reviewed by a fluent editor with relevant technical knowledge.</p>'
        '<p><strong>Current reference date.</strong> Each generated edition shows when its pages were last built. This date indicates a site build, not live verification of every external product or service.</p></div>')
    content += section("Suggest a correction",
        '<p>Use the public issue tracker to suggest a correction to a task definition, technical explanation, search example or translation. Include the affected page, current wording, proposed wording and a technical reference where available.</p>'
        '<a class="button primary" href="https://github.com/open-knowledge-tools/keywords-seo/issues" target="_blank" rel="noopener noreferrer">Suggest an editorial correction ↗</a>')
    canonical = abs_url(base, routes["about"])
    alternates = {loc: abs_url(base, page_routes(loc)["about"]) for loc in LOCALE_NAMES if locale_is_indexable(data, loc)} if base else {}
    return routes["about"], shell(data, locale, routes["about"], title, desc, content, canonical, alternates,
                                  breadcrumb_jsonld(base, [("Home", routes["home"]), ("About", routes["about"])]),
                                  {loc: page_routes(loc)["about"] for loc in LOCALE_NAMES})
def render_privacy(data, locale, base):
    r=page_routes(locale)
    title="Privacy & Optional Analytics | Media Operations Guide"
    desc="Read how this independent reference site handles local search, optional analytics consent and external measurement services."
    content=page_heading("PRIVACY & ANALYTICS", "Privacy and measurement choices", "This static reference site is designed to work without visitor analytics being enabled. Optional analytics must be configured by the site owner and accepted by the visitor before the analytics tag loads.")
    content+=section("What the site does by default", """<ul class="value-list"><li>The operation search runs in the visitor's browser using the published JSON catalogue.</li><li>The site does not provide a video upload or file-processing feature.</li><li>No analytics Measurement ID is bundled by default.</li><li>No analytics tag is loaded unless the site owner configures a valid ID and the visitor accepts optional analytics.</li></ul>""")
    content+=section("Optional analytics",'<p>If the site owner configures a Google Analytics 4 Measurement ID in <code>site-config.js</code>, the site presents an optional consent prompt. If the visitor declines, the analytics script is not loaded. If the visitor accepts, configured page-view events may be sent to Google Analytics. Review the applicable Google policies and local legal requirements before enabling this feature.</p><p><button type="button" class="button secondary" id="analytics-preferences">Review analytics preference</button></p>')
    content+=section("Search Console and GitHub measurements", """<p>Google Search Console is a site-owner service for aggregated search performance and indexing diagnostics. GitHub Insights Traffic is a repository-level measurement feature. They are not scripts that this website injects into visitors' browsers.</p>""")
    content+=section("Changes and contact", """<p>This notice should be reviewed whenever the site's analytics configuration, hosting setup or data handling changes. For a correction to this notice, use the public repository issue tracker.</p><a class="text-link" href="https://github.com/open-knowledge-tools/keywords-seo/issues" target="_blank" rel="noopener noreferrer">Repository issue tracker ↗</a>""")
    canon=abs_url(base,r["privacy"]); alternates={loc:abs_url(base,page_routes(loc)["privacy"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return r["privacy"],shell(data,locale,r["privacy"],title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Privacy",r["privacy"])]),{loc:page_routes(loc)["privacy"] for loc in LOCALE_NAMES})


def prefix_html_paths(content: str) -> str:
    """Prefix root-relative internal URLs for GitHub Project Pages subpaths."""
    if not BASE_PATH:
        return content
    # Prefix internal href/src/value attributes only. This covers navigation,
    # static assets, JSON download, and the language selector; external URLs
    # (https://...), protocol-relative URLs (//...) and fragment-only links
    # remain untouched.
    pattern = re.compile(r"((?:href|src|value)=[\"'])/(?!/)")
    return pattern.sub(lambda match: match.group(1) + BASE_PATH + "/", content)


def write_page(out, path, content):
    path=slugify_path(path)
    target=out / path.lstrip("/") / "index.html"
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(prefix_html_paths(content),encoding="utf-8")


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--base-url",default="",help="Production origin, e.g. https://username.github.io")
    ap.add_argument("--base-path",default="",help="URL subpath for project hosting, e.g. /keywords-seo; leave empty for domain-root hosting")
    ap.add_argument("--output",default=str(ROOT),help="Output directory (default: project root)")
    args=ap.parse_args()
    base=args.base_url.strip().rstrip("/")
    if base:
        u=urlparse(base)
        if u.scheme not in ("http","https") or not u.netloc: raise SystemExit("--base-url must be an absolute http(s) origin")
        if u.path not in ("", "/"): raise SystemExit("--base-url must be an origin without a subdirectory")
    global BASE_PATH, SITE_BASE_URL
    BASE_PATH=args.base_path.strip()
    if BASE_PATH in ("", "/"):
        BASE_PATH=""
    else:
        if not BASE_PATH.startswith("/"):
            BASE_PATH="/"+BASE_PATH
        BASE_PATH=BASE_PATH.rstrip("/")
        if "//" in BASE_PATH or any(part in (".", "..") for part in BASE_PATH.split("/")) or "?" in BASE_PATH or "#" in BASE_PATH:
            raise SystemExit("--base-path must be a simple URL path such as /keywords-seo")
    canonical_base = base + BASE_PATH if base else ""
    SITE_BASE_URL = canonical_base
    out=Path(args.output).resolve(); out.mkdir(parents=True,exist_ok=True)
    data=json.loads(DATA_PATH.read_text(encoding="utf-8"))
    public_source_text = json.dumps(data, ensure_ascii=False)
    if re.search(r"VID-\d{3}", public_source_text, flags=re.I) or "relatedOperationIds" in public_source_text:
        raise SystemExit("Public content must not contain internal operation identifiers or identifier relationships")
    ops=data.get("operations",[]); dictionary=data.get("dictionary",{})
    if len(ops)!=50: raise SystemExit(f"Expected 50 operations; found {len(ops)}")
    slugs=[o.get("slug") for o in ops]
    if len(set(slugs)) != 50 or any(not slug for slug in slugs):
        raise SystemExit("Expected 50 unique, non-empty operation slugs")
    if any("id" in op or "relatedOperationIds" in op for op in ops):
        raise SystemExit("Internal operation identifiers must not appear in the public content source")
    if len(dictionary)!=127: raise SystemExit(f"Expected 127 dictionary entries; found {len(dictionary)}")
    phrase_total = 0
    all_scenario_phrases = []
    for op in ops:
        for locale in LOCALE_NAMES:
            if locale not in op.get("locales",{}): raise SystemExit(f"Missing {locale} locale data on {op.get('slug')}")
        groups = op.get("seo",{}).get("realWorldScenarioKeywords",{}).get("groups",[])
        counts = [len(g.get("searchPhrases",[])) for g in groups]
        if len(groups) != 4 or counts != [3,3,3,3]:
            raise SystemExit(f"{op.get('id')} must have 4 scenario groups x 3 phrases; found {counts}")
        phrase_total += sum(counts)
        all_scenario_phrases.extend(item.get("query", "").strip().casefold() for group in groups for item in group.get("searchPhrases", []))
    if phrase_total != 600: raise SystemExit(f"Expected 600 scenario search phrase candidates; found {phrase_total}")
    if len(set(all_scenario_phrases)) != 600: raise SystemExit("Scenario search phrase candidates must be non-empty and unique across all operations")
    if any(not phrase for phrase in all_scenario_phrases): raise SystemExit("Scenario search phrase candidates must not be empty")
    # copy runtime assets and data to output root.
    for fname in ("app.js","styles.css","site-config.js"):
        src=ROOT/fname
        if src.exists() and src.resolve() != (out/fname).resolve(): shutil.copy2(src,out/fname)
    assets_src=ROOT/"assets"; assets_dest=out/"assets"
    if assets_src.exists() and assets_src.resolve() != assets_dest.resolve():
        shutil.copytree(assets_src,assets_dest,dirs_exist_ok=True)
    data_dest=out/"data"/"seo-data.json"; data_dest.parent.mkdir(parents=True,exist_ok=True)
    data_dest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    bing_auth = ROOT / "BingSiteAuth.xml"
    if bing_auth.exists() and bing_auth.resolve() != (out / "BingSiteAuth.xml").resolve():
        shutil.copy2(bing_auth, out / "BingSiteAuth.xml")
    generated=[]
    # Homepage and auxiliary section pages for every locale.
    for locale in LOCALE_NAMES:
        generated.append(render_home(data,locale,canonical_base))
        generated.append(render_operations_index(data,locale,canonical_base))
        generated.append(render_dictionary(data,locale,canonical_base))
        generated.append(render_research(data,locale,canonical_base))
        generated.append(render_methodology(data,locale,canonical_base))
        generated.append(render_scenarios(data,locale,canonical_base))
        generated.append(render_measurement(data,locale,canonical_base))
        generated.append(render_about(data,locale,canonical_base))
        generated.append(render_privacy(data,locale,canonical_base))
        for op in ops: generated.append(render_operation(op,data,locale,canonical_base))
    # Canonical default home at root.
    for path,html_doc in generated:
        write_page(out,path,html_doc)
    # root index is the English (India) landing page.
    en_home=next(doc for path,doc in generated if path=="/")
    (out/"index.html").write_text(prefix_html_paths(en_home),encoding="utf-8")
    # GitHub Pages custom 404 page with helpful internal destinations.
    err_content = page_heading("PAGE NOT FOUND", "We could not find that page", "The address may have changed or the link may be incomplete. Search the operation catalogue or return to the homepage.")
    err_content += '<div class="quick-grid"><a class="quick-card" href="/operations/" data-route><strong>Browse all video tasks</strong><span>Find a task by name, category or use case.</span><b>Explore operations →</b></a><a class="quick-card" href="/scenarios/" data-route><strong>Browse real-world scenarios</strong><span>Start with a video problem and find a related operation.</span><b>Explore scenarios →</b></a></div>'
    err_doc = shell(data,"en-IN","/404.html","Page not found | Media Operations Guide","The requested page was not found. Browse the video task library or explore practical use cases.",err_content,None,{}, {"@context":"https://schema.org","@type":"WebPage"},{loc:page_routes(loc)["home"] for loc in LOCALE_NAMES})
    err_doc = err_doc.replace('<meta name="robots" content="index,follow">','<meta name="robots" content="noindex,follow">')
    (out/"404.html").write_text(prefix_html_paths(err_doc),encoding="utf-8")
    # A simple robots.txt. Sitemap directive is appended only when base URL is known.
    robots="User-agent: *\nAllow: /\n"
    if canonical_base: robots += f"Sitemap: {canonical_base}/sitemap.xml\n"
    (out/"robots.txt").write_text(robots,encoding="utf-8")
    # Sitemap: only absolute production URLs may be submitted.
    if canonical_base:
        all_paths={"/"}
        for locale in LOCALE_NAMES:
            if locale_is_indexable(data, locale):
                all_paths.update(page_routes(locale).values())
                for op in ops: all_paths.add(operation_href(op,locale))
        urlset=['<?xml version="1.0" encoding="UTF-8"?>','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
        for p in sorted(all_paths):
            urlset.append('<url><loc>'+html.escape(abs_url(canonical_base,p))+'</loc><lastmod>'+BUILD_TIMESTAMP+'</lastmod>')
            # Add localized alternates when path corresponds to same page type or operation.
            alt_paths=[]
            if p=="/" or p in [page_routes(l)["home"] for l in LOCALE_NAMES]:
                alt_paths=[(l,page_routes(l)["home"]) for l in LOCALE_NAMES if locale_is_indexable(data,l)]
            elif any(p==page_routes(l)[key] for l in LOCALE_NAMES for key in ("operations","dictionary","research","methodology","scenarios","measurement","about","privacy")):
                for l in LOCALE_NAMES:
                    for key in ("operations","dictionary","research","methodology","scenarios","measurement","about","privacy"):
                        if p==page_routes(l)[key]:
                            alt_paths=[(ll,page_routes(ll)[key]) for ll in LOCALE_NAMES if locale_is_indexable(data,ll)]; break
                    if alt_paths: break
            else:
                for op in ops:
                    if p in [operation_href(op,l) for l in LOCALE_NAMES]:
                        alt_paths=[(l,operation_href(op,l)) for l in LOCALE_NAMES if locale_is_indexable(data,l)]; break
            for lang,apath in alt_paths:
                urlset.append('<xhtml:link rel="alternate" hreflang="'+html.escape(lang)+'" href="'+html.escape(abs_url(canonical_base,apath))+'" />')
            urlset.append('</url>')
        urlset.append('</urlset>')
        (out/"sitemap.xml").write_text('\n'.join(urlset),encoding="utf-8")
    else:
        # Do not invent a canonical domain; preserve a deployment template.
        (out/"SITEMAP-SETUP.txt").write_text("Run: python build_site.py --base-url https://www.your-production-domain.com\nThis generates absolute canonical URLs, hreflang links and sitemap.xml. Replace the example with your real production origin.\n",encoding="utf-8")
    print(json.dumps({"output":str(out),"operations":len(ops),"dictionaryEntries":len(dictionary),"locales":len(LOCALE_NAMES),"operationPages":len(ops)*len(LOCALE_NAMES),"scenarioPhraseCandidates":phrase_total,"allGeneratedPages":len(generated),"custom404":True,"baseUrlConfigured":bool(base),"basePath":BASE_PATH,"canonicalBase":canonical_base,"sitemapGenerated":bool(canonical_base)},indent=2))

if __name__=="__main__": main()
