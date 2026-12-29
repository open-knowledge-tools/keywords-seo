#!/usr/bin/env python3
"""Build a pre-rendered, multilingual Visual Perception SEO site from seo-data.json.

Usage:
  python build_site.py
  python build_site.py --base-url https://www.your-domain.example
  python build_site.py --base-url https://www.your-domain.example --output public

The --base-url option enables absolute canonical/hreflang URLs and sitemap.xml.
No keyword metrics are invented; source nulls remain null in the source JSON and UI.
"""
from __future__ import annotations
import argparse, html, json, os, re, shutil
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "seo-data.json"
BASE_PATH = ""  # URL prefix for GitHub Project Pages, e.g. "/keywords-seo"
SITE_BASE_URL = ""  # Absolute deployed site URL including Project Pages subpath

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
             '<meta charset="utf-8">', '<meta name="theme-color" content="#10213a">',
             f'<meta property="og:type" content="website"><meta property="og:locale" content="{e(locale.replace('-', '_'))}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}">',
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
    route_json = json.dumps(route_map, ensure_ascii=False).replace('"','&quot;')
    locale_options = []
    for code, name in LOCALE_NAMES.items():
        target = route_map.get(code) or page_routes(code)["home"]
        sel = " selected" if code == locale else ""
        locale_options.append(f'<option value="{e(target)}"{sel}>{e(name)}</option>')
    nav = [
        ("Home", route_map.get("home", page_routes(locale)["home"]), "home"),
        ("50 Operations", page_routes(locale)["operations"], "operations"),
        ("Scenarios", page_routes(locale)["scenarios"], "scenarios"),
        ("Dictionary", page_routes(locale)["dictionary"], "dictionary"),
        ("Research", page_routes(locale)["research"], "research"),
        ("Methodology", page_routes(locale)["methodology"], "methodology"),
    ]
    nav_html = ''.join(f'<a href="{e(url)}" data-route class="nav-link">{e(label)}</a>' for label,url,_ in nav)
    return f'''<a class="skip-link" href="#page-content">Skip to content</a>
<header class="site-header"><div class="header-inner">
<a class="brand" href="{e(page_routes(locale)['home'])}" data-route aria-label="Visual Perception home"><span class="brand-mark">VP</span><span><strong>Visual Perception</strong><small>Common Media Foundation</small></span></a>
<nav class="primary-nav" aria-label="Primary navigation">{nav_html}</nav>
<div class="header-actions"><label class="search-wrap"><span class="sr-only">Search operations, keywords and questions</span><input id="global-search" type="search" placeholder="Search operations, keywords, questions…" autocomplete="off"><kbd>/</kbd></label>
<select id="locale-switch" aria-label="Choose language">{''.join(locale_options)}</select><button class="icon-button" id="theme-toggle" type="button" aria-label="Toggle colour theme" title="Toggle colour theme">◐</button><button class="menu-toggle" id="menu-toggle" type="button" aria-label="Open navigation" aria-expanded="false">☰</button></div>
</div><div id="search-results" class="search-results" hidden></div></header>'''


def footer(data):
    return f'''<footer class="site-footer"><div class="footer-grid"><div><strong>Visual Perception</strong><p>Independent reference catalogue for recorded-video processing operations, real-world workflows, search vocabulary and multilingual terminology.</p><p class="footer-version">This website explains operations; it does not currently upload or process media files.</p></div><div><strong>Explore</strong><a href="/operations/" data-route>All 50 operations</a><a href="/scenarios/" data-route>Real-world scenarios</a><a href="/dictionary/" data-route>Dictionary</a><a href="/research/" data-route>Research & SEO</a><a href="/measurement/" data-route>Traffic measurement</a></div><div><strong>About this site</strong><a href="/about/" data-route>About & editorial policy</a><a href="/privacy/" data-route>Privacy & analytics</a><a href="/methodology/" data-route>SEO methodology</a><a href="/data/seo-data.json" download>Download source data ↗</a><p class="footer-version">Schema version {e(data.get('schemaVersion',''))}</p></div></div><div class="footer-bottom">© Visual Perception · Use-case keyword candidates are not measured search demand · Verify every product capability before making a claim.</div></footer>'''


def shell(data, locale, path, title, description, content, canonical=None, alternates=None, jsonld=None, route_map=None):
    route_map = route_map or {k: page_routes(v)[k] for v in LOCALE_NAMES for k in ["home"]}
    alternates = alternates or {}
    jsonld = jsonld or {"@context":"https://schema.org","@type":"WebPage"}
    head = meta_head(title, description, canonical, alternates, locale, jsonld, noindex=not locale_is_indexable(data, locale))
    if SITE_BASE_URL:
        og_image = SITE_BASE_URL.rstrip("/") + "/assets/og-image.png"
        head += f'\n<meta property="og:image" content="{e(og_image)}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{e(og_image)}">'
    header = shared_header(locale, path, route_map)
    return f'''<!doctype html><html lang="{e(locale)}"><head>{GTM_HEAD_SNIPPET}{head}<meta name="vp-base-path" content="{e(BASE_PATH)}"><link rel="stylesheet" href="/styles.css"><link rel="icon" href="/assets/favicon.svg" type="image/svg+xml"><meta name="color-scheme" content="light dark"></head><body data-locale="{e(locale)}" data-path="{e(path)}">{header}<main id="page-content" class="page-shell">{content}</main>{footer(data)}<aside id="analytics-consent" class="consent-banner" hidden aria-label="Optional analytics consent"><div><strong>Help us understand site usage</strong><p>Optional analytics can measure page visits and navigation. It stays off unless configured and you choose to allow it. See the <a href="/privacy/" data-route>privacy notice</a>.</p></div><div class="consent-actions"><button type="button" class="button secondary" id="analytics-deny">No thanks</button><button type="button" class="button primary" id="analytics-accept">Allow analytics</button></div></aside><script src="/site-config.js"></script><script src="/app.js" defer></script></body></html>'''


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
    loc = op.get("locales",{}).get(locale,{})
    seo=op.get("seo",{})
    name=loc.get("displayName") or op.get("name")
    title=loc.get("titleTag") or seo.get("onPageElements",{}).get("titleTag") or f"{name} | Visual Perception"
    desc=loc.get("metaDescription") or seo.get("onPageElements",{}).get("metaDescription") or f"Explore {name} in the Visual Perception video-processing catalogue."
    path=operation_href(op,locale)
    canonical=abs_url(base,path)
    crumbs=[("Home",page_routes(locale)["home"]),("50 Operations",page_routes(locale)["operations"]),(op["id"]+" · "+name,path)]
    jsonld=breadcrumb_jsonld(base,crumbs)
    locale_routes=route_map_for_operation(op)
    scope=op.get("scope",{})
    content=[]
    content.append(f'''<div class="breadcrumbs"><a href="{e(page_routes(locale)['home'])}" data-route>Home</a><span>›</span><a href="{e(page_routes(locale)['operations'])}" data-route>Operations</a><span>›</span><span>{e(op['id'])}</span></div>
<header class="operation-hero"><div class="eyebrow"><span class="id-pill">{e(op['id'])}</span><span>{e(op.get('category',''))}</span><span class="candidate-pill">SEO candidates · not volume-validated</span></div><h1>{e(name)}</h1><p class="hero-subtitle">{e(seo.get('primaryKeyword',''))}</p><div class="hero-meta"><span>Internal operation: {e(op['id'])}</span><span>URL: <code>{e(path)}</code></span></div></header>''')
    scenario_data=seo.get("realWorldScenarioKeywords",{})
    scenario_count=sum(len(g.get("searchPhrases",[])) for g in scenario_data.get("groups",[]))
    content.append('<div class="operation-highlights"><article><span>PRIMARY SEARCH TERM</span><strong>'+e(seo.get("primaryKeyword", "Not supplied"))+'</strong><small>Candidate wording · demand not measured</small></article><article><span>REAL-WORLD WORKFLOWS</span><strong>'+str(len(scenario_data.get("groups",[])))+' scenarios</strong><small>Practical situations in which this operation may help</small></article><article><span>SEARCH PHRASES</span><strong>'+str(scenario_count)+' candidates</strong><small>Natural-language problem searches</small></article></div>')
    content.append('<nav class="operation-toc" aria-label="On this page"><strong>On this page</strong><a href="#operation-scope">Scope</a><a href="#real-world-scenarios">Real-world scenarios</a><a href="#keyword-specification">SEO keywords</a><a href="#sentence-searches">Search questions</a><a href="#faqs">FAQs</a><a href="#editor-questions">Editor questions</a><a href="#dictionary-terms">Dictionary</a><a href="#related-operations">Related operations</a></nav>')
    content.append('<div class="site-scope-note"><strong>Reference catalogue, not an online processor.</strong><span>This page explains the operation, scenarios and technical decisions. It does not claim that file upload or processing is available on this website.</span></div>')
    content.append(section("Operation scope", field_block("Boundary",scope.get("boundary"))+field_block("Not included unless separately implemented",scope.get("notIncludedUnlessSeparatelyImplemented")),"Use this scope to keep SEO copy and product claims aligned with the defined operation.","operation-scope"))
    content.append(section("Real-world scenarios and search phrases",render_scenario_groups(op),"Twelve use-case-based search phrase candidates are grouped into four concrete workflows. These are editorial ideas, not measured live searches or proof that this feature is currently available in the VP application.","real-world-scenarios"))
    # SEO core fields, every top-level SEO field is visibly rendered.
    seo_fields=["primaryKeyword","secondaryKeywords","longTailKeywordCandidates","intentClassificationStatus","intentNote","semanticVerbs","naturalLanguageQueries","faqQuestions","recommendedPageType","onPageElements","contentPoints","comparisonTopics","proofAssets","conversionContent","keywordIntentByCluster","queryCoverage"]
    seo_body=''.join(field_block(k,seo.get(k)) for k in seo_fields)
    content.append(section("SEO keyword and content specification",seo_body,"This section renders every field in the operation's seo object.","keyword-specification"))
    query_items=seo.get("naturalLanguageQueries",[])
    query_html='<div class="question-list">'+''.join('<div class="question-item"><span>Search query</span><p>'+e(q)+'</p></div>' for q in query_items)+'</div>' if query_items else '<p class="empty-value">No natural-language queries supplied.</p>'
    faq_items=seo.get("faqQuestions",[])
    faq_html='<div class="question-list">'+''.join('<article class="question-item"><span>FAQ question · answer not supplied in source</span><h3>'+e(q)+'</h3><p class="editorial-note">Create an answer only after confirming the supported product behaviour, input constraints, output behaviour and relevant limitations. Do not invent a capability.</p></article>' for q in faq_items)+'</div>' if faq_items else '<p class="empty-value">No FAQ questions supplied.</p>'
    content.append(section("Complete-sentence searches people may use",query_html,"Search sentences are query candidates, not measured search demand.","sentence-searches"))
    content.append(section("Frequently asked questions to answer",faq_html,"The source provides questions, not approved answers. Each answer needs product and technical verification.","faqs"))
    content.append(section("Questions the editor may need to ask",render_value(op.get("editorQuestions",[])),"Questions are inputs to collect only when needed. Do not assume an answer where source metadata or user intent is insufficient.","editor-questions"))
    # Locale variants in full, preserving each supplied field.
    locale_body=''
    for code in LOCALE_NAMES:
        locale_data=op.get("locales",{}).get(code)
        locale_body += '<details class="locale-panel"><summary><strong>'+e(LOCALE_NAMES[code])+'</strong><span>'+e((locale_data or {}).get("translationStatus","Locale record missing"))+'</span></summary><div class="locale-content">'+render_value(locale_data)+'</div></details>'
    content.append(section("Multilingual page content",locale_body,"Localized terms and questions are displayed exactly as supplied in the source JSON. Scenario phrase translations remain pending native-language and technical review.","multilingual-content"))
    # Dictionary references
    dictionary_body=[]
    for key in op.get("dictionaryKeys",[]):
        item=data.get("dictionary",{}).get(key)
        if item:
            dictionary_body.append('<article class="dictionary-card" id="term-'+e(key)+'"><div class="dictionary-card-head"><h3>'+e(item.get("term",key))+'</h3><code>'+e(key)+'</code></div><p>'+e(item.get("dictionaryMeaning"))+'</p>'+field_block("Part of speech",item.get("partOfSpeech"))+field_block("Synonyms",item.get("synonyms",[]))+field_block("Search keys",item.get("searchKeys",[]))+field_block("Common phrases",item.get("commonPhrases",[]))+field_block("Localized terms",item.get("localizedTerms",{}))+field_block("Lexical variants",item.get("lexicalVariants",[]))+field_block("Notes",item.get("notes"))+field_block("Locale note",item.get("localeNote"))+'</article>')
        else:
            dictionary_body.append('<p class="not-provided">Dictionary key not found in source: '+e(key)+'</p>')
    content.append(section("Dictionary words, synonyms and search phrases",'<div class="dictionary-grid">'+''.join(dictionary_body)+'</div>',"Only dictionary entries explicitly referenced by this operation are expanded here. The full 127-entry dictionary is available in the Dictionary section.","dictionary-terms"))
    related=[]
    op_map={x["id"]:x for x in data["operations"]}
    for rid in op.get("relatedOperationIds",[]):
        other=op_map.get(rid)
        if other:
            related.append(f'<a class="related-link" href="{e(operation_href(other,locale))}" data-route><span>{e(rid)}</span><strong>{e(other["locales"].get(locale,{}).get("displayName",other["name"]))}</strong><span>View operation →</span></a>')
    content.append(section("Related operations",'<div class="related-grid">'+''.join(related)+'</div>' if related else '<p class="empty-value">No related operations listed.</p>',anchor="related-operations"))
    content.append(section("Keyword research validation",render_value(op.get("keywordResearch",{}))+field_block("Keyword research status",op.get("keywordResearch",{}).get("status")),"Metrics are intentionally not fabricated. Search volume, keyword difficulty, CPC, intent and SERP competition must come from dated tool evidence."))
    content.append(section("Editor question and product-safety policy",render_value(op.get("editorQuestionsPolicy",{}))))
    # Explicit completeness section: no source keys omitted.
    content.append(details("Complete original operation JSON · all source fields",op,False))
    content.append('<div class="page-actions"><a class="button secondary" href="'+e(page_routes(locale)["operations"])+'" data-route>← All operations</a><a class="button primary" href="'+e(page_routes(locale)["dictionary"])+'" data-route>Explore dictionary →</a></div>')
    main=''.join(content)
    return path,shell(data,locale,path,title,desc,main,canonical,alternates_for_operation(op,base),jsonld,locale_routes)


def render_home(data, locale, base):
    r=page_routes(locale); prefix="" if locale=="en-IN" else "/"+LOCALE_SLUGS[locale]
    title="Visual Perception | 50 Video Operations" + (" | Draft" if locale != "en-IN" else "")
    desc="Explore 50 video operations, 600 real-world search phrase candidates, technical definitions and multilingual terminology from Visual Perception."
    content=[]
    content.append('''<section class="home-hero"><div class="hero-copy"><div class="eyebrow"><span class="live-dot"></span> COMMON MEDIA FOUNDATION <span class="version-chip">Schema v5</span></div><h1>Every video operation.<br><em>Clearly defined.</em></h1><p>Explore the 50-operation video-processing catalogue, its search vocabulary, natural-language queries, editor questions and multilingual SEO content.</p><div class="hero-ctas"><a class="button primary" href="'''+e(r["operations"])+'''" data-route>Explore all 50 operations <span>→</span></a><a class="button secondary" href="'''+e(r["methodology"])+'''" data-route>SEO implementation guide</a></div><div class="hero-proof"><span>50 operation records</span><span>600 scenario search phrases</span><span>127 dictionary entries</span></div></div><div class="hero-orbit"><div class="orbit-ring ring-one"></div><div class="orbit-ring ring-two"></div><div class="orbit-core"><b>VP</b><small>MEDIA<br>FOUNDATION</small></div><span class="orbit-node node-a">VIDEO</span><span class="orbit-node node-b">SEO</span><span class="orbit-node node-c">I18N</span><span class="orbit-node node-d">TOOLS</span></div></section>''')
    counts=f'''<div class="metric-grid"><article class="metric-card"><strong>50</strong><span>Video operations</span><small>VID-001 to VID-050</small></article><article class="metric-card"><strong>{len(data.get('dictionary',{}))}</strong><span>Dictionary entries</span><small>Meanings, synonyms, search keys</small></article><article class="metric-card"><strong>4</strong><span>Locales</span><small>English, Hindi, Telugu, Tamil</small></article><article class="metric-card"><strong>{sum(o.get('seo',{}).get('realWorldScenarioKeywords',{}).get('phraseCount',0) for o in data['operations'])}</strong><span>Scenario phrase candidates</span><small>12 per operation · not demand metrics</small></article></div>'''
    content.append(counts)
    # data integrity notes always visible
    notes=list_cards(data.get("importantDataIntegrityNotes",[]))
    content.append(section("Data integrity and scope notes",notes,"Read these constraints before using the content to make product, marketing or implementation claims."))
    groups={}
    for op in data["operations"]: groups.setdefault(op.get("category","Uncategorized"),[]).append(op)
    group_html=[]
    for cat,ops in groups.items():
        cards=[]
        for op in ops:
            nm=op.get("locales",{}).get(locale,{}).get("displayName",op["name"])
            kw=op.get("locales",{}).get(locale,{}).get("primaryKeyword",op.get("seo",{}).get("primaryKeyword",""))
            cards.append(f'<a class="operation-card" href="{e(operation_href(op,locale))}" data-route><span class="card-id">{e(op["id"])}</span><h3>{e(nm)}</h3><p>{e(kw)}</p><span class="card-arrow">Open operation ↗</span></a>')
        group_html.append(f'<div class="category-group"><div class="category-title"><h3>{e(cat)}</h3><span>{len(ops)} operations</span></div><div class="operation-grid">'+''.join(cards)+'</div></div>')
    content.append(section("Browse the 50 video operations",''.join(group_html),"Each operation has a dedicated static page with its technical scope, practical scenario examples, search phrases, FAQs, editor questions and related terminology."))
    # A small selection of scenario phrase examples, each linked to its detailed operation page.
    samples=[]
    for op in data["operations"][:8]:
        groups=op.get("seo",{}).get("realWorldScenarioKeywords",{}).get("groups",[])
        if groups and groups[0].get("searchPhrases"):
            q=groups[0]["searchPhrases"][0].get("query","")
            samples.append('<a class="scenario-sample" href="'+e(operation_href(op,locale))+'#real-world-scenarios" data-route><span>'+e(op["id"])+'</span><strong>'+e(q)+'</strong><b>Explore scenario ↗</b></a>')
    content.append(section("Search by a real-world video problem",'<div class="scenario-sample-grid">'+''.join(samples)+'</div>',"Examples show how a person might describe a real workflow. They are candidate queries, not observed search logs."))
    content.append(section("Measure actual site discovery and visits",'<div class="quick-grid"><a class="quick-card" href="'+e(r["measurement"])+'" data-route><strong>Traffic measurement guide</strong><span>Separate Search Console clicks and impressions, GitHub repository traffic and optional website analytics.</span><b>Understand measurement →</b></a><a class="quick-card" href="'+e(r["scenarios"])+'" data-route><strong>Scenario explorer</strong><span>Browse operation pages through practical problems and workflows.</span><b>Explore scenarios →</b></a></div>'))
    quick=[("Operations",r["operations"],"Browse every VID entry"),("Dictionary",r["dictionary"],"Explore 127 defined terms"),("Research & SEO",r["research"],"Research tools and evidence"),("Methodology",r["methodology"],"Multilingual and publishing rules")]
    content.append(section("Explore the complete content system",'<div class="quick-grid">'+''.join(f'<a class="quick-card" href="{e(u)}" data-route><strong>{e(n)}</strong><span>{e(d)}</span><b>Explore →</b></a>' for n,u,d in quick)+'</div>'))
    content.append('<p class="disclaimer">This is an informational operation catalogue, not a live video-processing service. Scenario search phrases are editorial candidates, not observed searches, search-volume estimates, rankings or a guarantee of product functionality.</p>')
    alternates={}
    if base:
        alternates={loc:abs_url(base,page_routes(loc)["home"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)}; alternates["x-default"]=abs_url(base,"/")
    path=r["home"]
    canon=abs_url(base,path)
    return path,shell(data,locale,path,title,desc,''.join(content),canon,alternates,breadcrumb_jsonld(base,[("Home",path)]),{loc:page_routes(loc)["home"] for loc in LOCALE_NAMES})


def page_heading(kicker, title, description):
    return '<header class="page-heading"><div class="eyebrow">' + e(kicker) + '</div><h1>' + e(title) + '</h1><p>' + e(description) + '</p></header>'


def render_operations_index(data, locale, base):
    r=page_routes(locale); title="50 Video Operations | Visual Perception" + (" | Draft" if locale != "en-IN" else ""); desc="Browse all 50 video operations by category, with technical scope, scenario search phrases, FAQs, editor questions and related terms."
    cards=[]
    for op in data["operations"]:
        name=op.get("locales",{}).get(locale,{}).get("displayName",op["name"])
        kw=op.get("locales",{}).get(locale,{}).get("primaryKeyword",op.get("seo",{}).get("primaryKeyword",""))
        cards.append(f'<a class="operation-card" data-category="{e(op.get("category",""))}" data-route href="{e(operation_href(op,locale))}"><span class="card-id">{e(op["id"])}</span><h3>{e(name)}</h3><p>{e(op.get("category",""))} · {e(kw)}</p><span class="card-arrow">View full SEO record ↗</span></a>')
    categories=sorted(set(o.get("category","Uncategorized") for o in data["operations"]))
    filters='<button class="filter-chip active" data-filter="all">All ({len(data["operations"])})</button>'+''.join(f'<button class="filter-chip" data-filter="{e(c)}">{e(c)} ({sum(1 for o in data["operations"] if o.get("category")==c)})</button>' for c in categories)
    body='<div class="filter-bar" role="group" aria-label="Filter operations">'+filters+'</div><div id="operations-grid" class="operation-grid">'+''.join(cards)+'</div><p id="filter-empty" class="empty-value" hidden>No operations match this category.</p>'
    body=page_heading("COMMON MEDIA FOUNDATION", "All 50 video-processing operations", "Browse every operation ID and open its full SEO and multilingual specification.")+body
    path=r["operations"]; canon=abs_url(base,path)
    alternates={loc:abs_url(base,page_routes(loc)["operations"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return path,shell(data,locale,path,title,desc,section("50 recorded-video processing operations",body,"The operation names and IDs are preserved from the original Visual Perception catalogue."),canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Operations",path)]),{loc:page_routes(loc)["operations"] for loc in LOCALE_NAMES})


def render_dictionary(data, locale, base):
    r=page_routes(locale); title="Video Processing Terms & Definitions | Visual Perception" + (" | Draft" if locale != "en-IN" else ""); desc="Explore 127 video-processing terms with dictionary meanings, synonyms, search keys, common phrases and localized terminology."
    entries=[]
    for key,item in data.get("dictionary",{}).items():
        loc=item.get("localizedTerms",{})
        related=item.get("relatedOperationIds",[])
        related_links=[]
        op_map={o["id"]:o for o in data["operations"]}
        for rid in related:
            o=op_map.get(rid)
            if o: related_links.append(f'<a href="{e(operation_href(o,locale))}" data-route>{e(rid)}</a>')
        entries.append(f'''<article class="term-card" id="{e(key)}" data-term="{e((item.get('term','')+' '+ ' '.join(item.get('searchKeys',[]))+' '+ ' '.join(item.get('synonyms',[]))).lower())}"><div class="dictionary-card-head"><h2>{e(item.get('term',key))}</h2><code>{e(key)}</code></div><p class="part-of-speech">{e(item.get('partOfSpeech',''))}</p><p class="definition">{e(item.get('dictionaryMeaning',''))}</p>{field_block('Synonyms',item.get('synonyms',[]))}{field_block('Search keys',item.get('searchKeys',[]))}{field_block('Common phrases',item.get('commonPhrases',[]))}{field_block('Localized terms',loc)}{field_block('Lexical variants',item.get('lexicalVariants',[]))}{field_block('Notes',item.get('notes'))}{field_block('Locale note',item.get('localeNote'))}<div class="related-tags">{''.join(related_links)}</div>{details('Complete source dictionary record',item)}</article>''')
    body=f'<div class="dictionary-toolbar"><label>Filter dictionary terms <input id="dictionary-filter" type="search" placeholder="Search term, synonym or phrase"></label><span>{len(entries)} entries · exact source records</span></div><div class="dictionary-grid" id="dictionary-grid">'+''.join(entries)+'</div><p id="dictionary-empty" class="empty-value" hidden>No dictionary entries match your search.</p>'
    path=r["dictionary"]; canon=abs_url(base,path); alternates={loc:abs_url(base,page_routes(loc)["dictionary"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    body=page_heading("TERMINOLOGY LIBRARY", "Video processing dictionary", "Definitions, synonyms, search keys, phrases and localized vocabulary from the source catalogue.")+section("Complete media-processing dictionary",body,"Every dictionary entry from the supplied JSON is displayed with all of its fields.")
    return path,shell(data,locale,path,title,desc,body,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Dictionary",path)]),{loc:page_routes(loc)["dictionary"] for loc in LOCALE_NAMES})


def render_research(data, locale, base):
    r=page_routes(locale); title="SEO Research & Keyword Validation | Visual Perception" + (" | Draft" if locale != "en-IN" else ""); desc="Review the Visual Perception SEO research methodology, keyword validation requirements, source links and metric capture template."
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
    r=page_routes(locale); title="Multilingual SEO Standards | Visual Perception" + (" | Draft" if locale != "en-IN" else ""); desc="Implementation guidance for multilingual SEO, locale routing, hreflang, translation workflow, complete operation content sections and publishing safeguards."
    content=section("Multilingual SEO configuration",render_value(data.get("multilingualSEO",{})),"The source JSON defines English, Hindi, Telugu and Tamil locale metadata, URL strategy, hreflang guidance, translation workflow and assumptions to avoid.")
    content+=section("Required content template for every operation",render_value(data.get("contentTemplatePerOperation",{})),"These requirements are product content checks, not a claim that search engines will display every element as a rich result.")
    integrity={"schemaVersion":data.get("schemaVersion"),"document":data.get("document"),"importantDataIntegrityNotes":data.get("importantDataIntegrityNotes")}
    content+=section("Document metadata and integrity",render_value(integrity))
    content+=details("Complete original multilingualSEO and contentTemplatePerOperation objects",{"multilingualSEO":data.get("multilingualSEO",{}),"contentTemplatePerOperation":data.get("contentTemplatePerOperation",{})})
    content=page_heading("PUBLISHING STANDARD", "Multilingual SEO and content standards", "Locale routing, translation review, crawlability, structured data and content completeness requirements.")+content
    path=r["methodology"]; canon=abs_url(base,path); alternates={loc:abs_url(base,page_routes(loc)["methodology"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return path,shell(data,locale,path,title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Methodology",path)]),{loc:page_routes(loc)["methodology"] for loc in LOCALE_NAMES})




def render_scenarios(data, locale, base):
    r=page_routes(locale)
    title="Video Processing Scenarios | Visual Perception"
    desc="Browse real-world workflows and natural-language search phrases for 50 video operations. Phrases are editorial candidates, not measured demand."
    groups={}
    for op in data.get("operations",[]): groups.setdefault(op.get("category", "Other"), []).append(op)
    out=[]
    for category, operations in groups.items():
        cards=[]
        for op in operations:
            scenario_groups=op.get("seo",{}).get("realWorldScenarioKeywords",{}).get("groups",[])
            samples=[]
            for group in scenario_groups[:2]:
                q=group.get("searchPhrases",[{}])[0].get("query","") if group.get("searchPhrases") else ""
                if q: samples.append('<li>'+e(q)+'</li>')
            cards.append('<article class="scenario-index-card"><div><span class="card-id">'+e(op["id"])+'</span><span class="scenario-count">12 query candidates</span></div><h3><a href="'+e(operation_href(op,locale))+'" data-route>'+e(op.get("locales",{}).get(locale,{}).get("displayName",op["name"]))+'</a></h3><ul>'+''.join(samples)+'</ul><a class="text-link" href="'+e(operation_href(op,locale))+'#real-world-scenarios" data-route>View all four scenarios and 12 phrases →</a></article>')
        out.append('<section class="scenario-category"><div class="category-title"><h2>'+e(category)+'</h2><span>'+str(len(operations))+' operations</span></div><div class="scenario-index-grid">'+''.join(cards)+'</div></section>')
    content=page_heading("SCENARIO EXPLORER", "Find an operation through a real-world video problem", "Explore 600 use-case-based search phrase candidates across the 50 recorded-video operations. Each phrase links to a page explaining when the operation is relevant and where its technical boundaries apply.")
    content+='<div class="site-scope-note"><strong>These are authored scenario examples.</strong><span>They are not live search queries, keyword-volume statistics or evidence that the corresponding processing capability is currently available in the application.</span></div>'
    content+=''.join(out)
    canon=abs_url(base,r["scenarios"]); alternates={loc:abs_url(base,page_routes(loc)["scenarios"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return r["scenarios"],shell(data,locale,r["scenarios"],title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Scenarios",r["scenarios"])]),{loc:page_routes(loc)["scenarios"] for loc in LOCALE_NAMES})


def render_measurement(data, locale, base):
    r=page_routes(locale)
    title="Website & Search Traffic Measurement | Visual Perception"
    desc="A transparent measurement guide for Visual Perception: Google Search Console, GitHub repository traffic and optional consent-based Google Analytics."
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
    r=page_routes(locale)
    title="About Visual Perception | Video Operations Catalogue"
    desc="Understand the scope, editorial principles, operation source, technical boundaries and update policy behind the Visual Perception media-processing reference."
    site=data.get("siteExperience",{})
    content=page_heading("ABOUT THE CATALOGUE", "A practical reference for recorded-video operations", "Visual Perception organises common recorded-video processing capabilities into a documented catalogue so product teams, developers and media users can understand the task, terminology, prerequisites and limits.")
    content+=section("What this website is",'<div class="about-panel"><p>'+e(site.get("sitePurpose", ""))+'</p><p><strong>Important:</strong> this site is informational. It does not currently accept uploads or execute video processing.</p></div>')
    content+=section("Scope of the 50 operations",'<div class="highlight-list"><div><strong>VID-001 to VID-050</strong><span>Recorded-video processing catalogue.</span></div><div><strong>Not the same as AI inference</strong><span>Object detection, speech recognition, semantic understanding and model inference are separate capabilities.</span></div><div><strong>Not the same as live capture</strong><span>Live CCTV ingestion, recording orchestration and alerting are separate product workflows.</span></div><div><strong>Originals and outputs</strong><span>Feature descriptions should explain source preservation, output behaviour and verifiable limitations.</span></div></div>')
    content+=section("Editorial and evidence policy",'<div class="measurement-rules"><p>Operation names and IDs are preserved from the original 50-operation catalogue.</p><p>Scenario phrase candidates are authored from plausible operational workflows. They are not claimed to be actual user queries, measured demand or search volume.</p><p>External documentation is used to verify technical definitions and platform guidance; external SEO metric estimates are not copied into this catalogue as facts.</p><p>Every product capability, supported format, size limit, processing time, privacy property and quality claim must be confirmed against the shipped implementation before publication.</p><p>Machine-draft translations remain out of the index until a native-language and technical review is completed.</p></div>')
    content+=section("How to suggest a correction",'<p>Use the repository issue tracker or pull-request workflow to propose a correction to an operation definition, technical boundary, search phrase or translation. Include the affected VID identifier, the current wording, the proposed wording and a supporting technical reference or reproducible example.</p><a class="button primary" href="https://github.com/open-knowledge-tools/keywords-seo/issues" target="_blank" rel="noopener noreferrer">Open repository issues ↗</a>')
    canon=abs_url(base,r["about"]); alternates={loc:abs_url(base,page_routes(loc)["about"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return r["about"],shell(data,locale,r["about"],title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("About",r["about"])]),{loc:page_routes(loc)["about"] for loc in LOCALE_NAMES})


def render_privacy(data, locale, base):
    r=page_routes(locale)
    title="Privacy & Optional Analytics | Visual Perception"
    desc="Read how the Visual Perception static reference site handles local search, optional analytics consent and external measurement services."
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
    ops=data.get("operations",[]); dictionary=data.get("dictionary",{})
    if len(ops)!=50: raise SystemExit(f"Expected 50 operations; found {len(ops)}")
    ids=[o.get("id") for o in ops]
    if len(set(ids))!=50 or any(not x for x in ids): raise SystemExit("Operation IDs must be 50 unique, non-empty values")
    if len(dictionary)!=127: raise SystemExit(f"Expected 127 dictionary entries; found {len(dictionary)}")
    phrase_total = 0
    all_scenario_phrases = []
    for op in ops:
        for locale in LOCALE_NAMES:
            if locale not in op.get("locales",{}): raise SystemExit(f"Missing {locale} locale data on {op.get('id')}")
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
    if DATA_PATH.resolve() != data_dest.resolve(): shutil.copy2(DATA_PATH,data_dest)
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
    err_content += '<div class="quick-grid"><a class="quick-card" href="/operations/" data-route><strong>Browse all 50 operations</strong><span>Find an operation by name, category or VID identifier.</span><b>Explore operations →</b></a><a class="quick-card" href="/scenarios/" data-route><strong>Browse real-world scenarios</strong><span>Start with a video problem and find a related operation.</span><b>Explore scenarios →</b></a></div>'
    err_doc = shell(data,"en-IN","/404.html","Page not found | Visual Perception","The requested page was not found. Browse the 50 video-processing operations or the scenario explorer.",err_content,None,{}, {"@context":"https://schema.org","@type":"WebPage"},{loc:page_routes(loc)["home"] for loc in LOCALE_NAMES})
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
            urlset.append('<url><loc>'+html.escape(abs_url(canonical_base,p))+'</loc>')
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
