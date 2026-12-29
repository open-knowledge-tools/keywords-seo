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
        ("Dictionary", page_routes(locale)["dictionary"], "dictionary"),
        ("Research & SEO", page_routes(locale)["research"], "research"),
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
    return f'''<footer class="site-footer"><div class="footer-grid"><div><strong>Visual Perception</strong><p>Recorded-video processing operation catalogue, SEO content specification and multilingual terminology reference.</p></div><div><strong>Explore</strong><a href="/operations/" data-route>All operations</a><a href="/dictionary/" data-route>Dictionary</a><a href="/research/" data-route>Research & SEO</a><a href="/methodology/" data-route>Methodology</a><a href="/data/seo-data.json" download>Download source JSON ↗</a></div><div><strong>Important</strong><p>Keyword phrases are research candidates, not measured demand. Confirm supported functionality and keyword metrics before publishing claims.</p><p class="footer-version">Schema version {e(data.get('schemaVersion',''))}</p></div></div><div class="footer-bottom">© Visual Perception · SEO content planning reference · Multilingual drafts require language and technical review.</div></footer>'''


def shell(data, locale, path, title, description, content, canonical=None, alternates=None, jsonld=None, route_map=None):
    route_map = route_map or {k: page_routes(v)[k] for v in LOCALE_NAMES for k in ["home"]}
    alternates = alternates or {}
    jsonld = jsonld or {"@context":"https://schema.org","@type":"WebPage"}
    head = meta_head(title, description, canonical, alternates, locale, jsonld, noindex=not locale_is_indexable(data, locale))
    header = shared_header(locale, path, route_map)
    return f'''<!doctype html><html lang="{e(locale)}"><head>{head}<meta name="vp-base-path" content="{e(BASE_PATH)}"><link rel="stylesheet" href="/styles.css"><link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='15' fill='%231b65d8'/%3E%3Ctext x='50%25' y='56%25' font-size='25' text-anchor='middle' fill='white' font-family='Arial' font-weight='bold'%3EVP%3C/text%3E%3C/svg%3E"></head><body data-locale="{e(locale)}" data-path="{e(path)}">{header}<main id="page-content" class="page-shell">{content}</main>{footer(data)}<script src="/app.js" defer></script></body></html>'''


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
    content.append(section("Operation scope", field_block("Boundary",scope.get("boundary"))+field_block("Not included unless separately implemented",scope.get("notIncludedUnlessSeparatelyImplemented")),"Use this scope to keep SEO copy and product claims aligned with the defined operation."))
    # SEO core fields, every top-level SEO field is visibly rendered.
    seo_fields=["primaryKeyword","secondaryKeywords","longTailKeywordCandidates","intentClassificationStatus","intentNote","semanticVerbs","naturalLanguageQueries","faqQuestions","recommendedPageType","onPageElements","contentPoints","comparisonTopics","proofAssets","conversionContent","keywordIntentByCluster","queryCoverage"]
    seo_body=''.join(field_block(k,seo.get(k)) for k in seo_fields)
    content.append(section("SEO keyword and content specification",seo_body,"This section renders every field in the operation's seo object."))
    query_items=seo.get("naturalLanguageQueries",[])
    query_html='<div class="question-list">'+''.join('<div class="question-item"><span>Search query</span><p>'+e(q)+'</p></div>' for q in query_items)+'</div>' if query_items else '<p class="empty-value">No natural-language queries supplied.</p>'
    faq_items=seo.get("faqQuestions",[])
    faq_html='<div class="question-list">'+''.join('<article class="question-item"><span>FAQ question · answer not supplied in source</span><h3>'+e(q)+'</h3><p class="editorial-note">Create an answer only after confirming the supported product behaviour, input constraints, output behaviour and relevant limitations. Do not invent a capability.</p></article>' for q in faq_items)+'</div>' if faq_items else '<p class="empty-value">No FAQ questions supplied.</p>'
    content.append(section("Complete-sentence searches people may use",query_html,"Search sentences are query candidates, not measured search demand."))
    content.append(section("Frequently asked questions to answer",faq_html,"The source provides questions, not approved answers. Each answer needs product and technical verification."))
    content.append(section("Questions the editor may need to ask",render_value(op.get("editorQuestions",[])),"Questions are inputs to collect only when needed. Do not assume an answer where source metadata or user intent is insufficient.","editor-questions"))
    # Locale variants in full, preserving each supplied field.
    locale_body=''
    for code in LOCALE_NAMES:
        locale_data=op.get("locales",{}).get(code)
        locale_body += '<details class="locale-panel"><summary><strong>'+e(LOCALE_NAMES[code])+'</strong><span>'+e((locale_data or {}).get("translationStatus","Locale record missing"))+'</span></summary><div class="locale-content">'+render_value(locale_data)+'</div></details>'
    content.append(section("Multilingual page content",locale_body,"Localized terms and questions are displayed exactly as supplied in the source JSON. Draft translations must be reviewed before publication."))
    # Dictionary references
    dictionary_body=[]
    for key in op.get("dictionaryKeys",[]):
        item=data.get("dictionary",{}).get(key)
        if item:
            dictionary_body.append('<article class="dictionary-card" id="term-'+e(key)+'"><div class="dictionary-card-head"><h3>'+e(item.get("term",key))+'</h3><code>'+e(key)+'</code></div><p>'+e(item.get("dictionaryMeaning"))+'</p>'+field_block("Part of speech",item.get("partOfSpeech"))+field_block("Synonyms",item.get("synonyms",[]))+field_block("Search keys",item.get("searchKeys",[]))+field_block("Common phrases",item.get("commonPhrases",[]))+field_block("Localized terms",item.get("localizedTerms",{}))+field_block("Lexical variants",item.get("lexicalVariants",[]))+field_block("Notes",item.get("notes"))+field_block("Locale note",item.get("localeNote"))+'</article>')
        else:
            dictionary_body.append('<p class="not-provided">Dictionary key not found in source: '+e(key)+'</p>')
    content.append(section("Dictionary words, synonyms and search phrases",'<div class="dictionary-grid">'+''.join(dictionary_body)+'</div>',"Only dictionary entries explicitly referenced by this operation are expanded here. The full 127-entry dictionary is available in the Dictionary section."))
    related=[]
    op_map={x["id"]:x for x in data["operations"]}
    for rid in op.get("relatedOperationIds",[]):
        other=op_map.get(rid)
        if other:
            related.append(f'<a class="related-link" href="{e(operation_href(other,locale))}" data-route><span>{e(rid)}</span><strong>{e(other["locales"].get(locale,{}).get("displayName",other["name"]))}</strong><span>View operation →</span></a>')
    content.append(section("Related operations",'<div class="related-grid">'+''.join(related)+'</div>' if related else '<p class="empty-value">No related operations listed.</p>'))
    content.append(section("Keyword research validation",render_value(op.get("keywordResearch",{}))+field_block("Keyword research status",op.get("keywordResearch",{}).get("status")),"Metrics are intentionally not fabricated. Search volume, keyword difficulty, CPC, intent and SERP competition must come from dated tool evidence."))
    content.append(section("Editor question and product-safety policy",render_value(op.get("editorQuestionsPolicy",{}))))
    # Explicit completeness section: no source keys omitted.
    content.append(details("Complete original operation JSON · all source fields",op,False))
    content.append('<div class="page-actions"><a class="button secondary" href="'+e(page_routes(locale)["operations"])+'" data-route>← All operations</a><a class="button primary" href="'+e(page_routes(locale)["dictionary"])+'" data-route>Explore dictionary →</a></div>')
    main=''.join(content)
    return path,shell(data,locale,path,title,desc,main,canonical,alternates_for_operation(op,base),jsonld,locale_routes)


def render_home(data, locale, base):
    r=page_routes(locale); prefix="" if locale=="en-IN" else "/"+LOCALE_SLUGS[locale]
    title="Visual Perception | 50 Video Processing Operations & Multilingual SEO" + (f" | {LOCALE_NAMES[locale]} draft" if locale != "en-IN" else "")
    desc="Explore the Visual Perception catalogue of 50 recorded-video processing operations, SEO keyword candidates, editor questions, terminology and multilingual content guidance."
    content=[]
    content.append('''<section class="home-hero"><div class="hero-copy"><div class="eyebrow"><span class="live-dot"></span> COMMON MEDIA FOUNDATION <span class="version-chip">Schema v5</span></div><h1>Every video operation.<br><em>Clearly defined.</em></h1><p>Explore the 50-operation video-processing catalogue, its search vocabulary, natural-language queries, editor questions and multilingual SEO content.</p><div class="hero-ctas"><a class="button primary" href="'''+e(r["operations"])+'''" data-route>Explore all 50 operations <span>→</span></a><a class="button secondary" href="'''+e(r["methodology"])+'''" data-route>SEO implementation guide</a></div><div class="hero-proof"><span>50 operation records</span><span>127 dictionary entries</span><span>4 locale records</span></div></div><div class="hero-orbit"><div class="orbit-ring ring-one"></div><div class="orbit-ring ring-two"></div><div class="orbit-core"><b>VP</b><small>MEDIA<br>FOUNDATION</small></div><span class="orbit-node node-a">VIDEO</span><span class="orbit-node node-b">SEO</span><span class="orbit-node node-c">I18N</span><span class="orbit-node node-d">TOOLS</span></div></section>''')
    counts=f'''<div class="metric-grid"><article class="metric-card"><strong>50</strong><span>Video operations</span><small>VID-001 to VID-050</small></article><article class="metric-card"><strong>{len(data.get('dictionary',{}))}</strong><span>Dictionary entries</span><small>Meanings, synonyms, search keys</small></article><article class="metric-card"><strong>4</strong><span>Locales</span><small>English, Hindi, Telugu, Tamil</small></article><article class="metric-card"><strong>{sum(len(o.get('seo',{}).get('naturalLanguageQueries',[])) for o in data['operations'])}</strong><span>English sentence queries</span><small>Candidate wording, unvalidated volume</small></article></div>'''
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
    content.append(section("Browse the 50 video operations",''.join(group_html),"Each operation has its own indexable page with keywords, natural-language queries, FAQs, editor questions, terminology and locale-specific metadata."))
    quick=[("Operations",r["operations"],"Browse every VID entry"),("Dictionary",r["dictionary"],"Explore 127 defined terms"),("Research & SEO",r["research"],"Research tools and evidence"),("Methodology",r["methodology"],"Multilingual and publishing rules")]
    content.append(section("Explore the complete content system",'<div class="quick-grid">'+''.join(f'<a class="quick-card" href="{e(u)}" data-route><strong>{e(n)}</strong><span>{e(d)}</span><b>Explore →</b></a>' for n,u,d in quick)+'</div>'))
    content.append('<p class="disclaimer">SEO keyword phrases are candidate research inputs. They are not verified search demand, search-volume estimates, rankings or a guarantee of processing functionality.</p>')
    alternates={}
    if base:
        alternates={loc:abs_url(base,page_routes(loc)["home"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)}; alternates["x-default"]=abs_url(base,"/")
    path=r["home"]
    canon=abs_url(base,path)
    return path,shell(data,locale,path,title,desc,''.join(content),canon,alternates,breadcrumb_jsonld(base,[("Home",path)]),{loc:page_routes(loc)["home"] for loc in LOCALE_NAMES})


def page_heading(kicker, title, description):
    return '<header class="page-heading"><div class="eyebrow">' + e(kicker) + '</div><h1>' + e(title) + '</h1><p>' + e(description) + '</p></header>'


def render_operations_index(data, locale, base):
    r=page_routes(locale); title="All 50 Video Processing Operations | Visual Perception" + (f" | {LOCALE_NAMES[locale]} draft" if locale != "en-IN" else ""); desc="Browse all 50 Visual Perception video-processing operations by category. Explore operation scope, SEO keywords, natural-language searches, FAQs, editor questions and multilingual variants."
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
    r=page_routes(locale); title="Video Processing Dictionary: Terms, Meanings & Synonyms | Visual Perception" + (f" | {LOCALE_NAMES[locale]} draft" if locale != "en-IN" else ""); desc="Browse the Visual Perception glossary of 127 media-processing terms, dictionary meanings, synonyms, search keys, common phrases, lexical variants and localized terms."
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
    r=page_routes(locale); title="SEO Research, Keyword Validation & Sources | Visual Perception" + (f" | {LOCALE_NAMES[locale]} draft" if locale != "en-IN" else ""); desc="Review the Visual Perception SEO research methodology, keyword validation requirements, source links and metric capture template."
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
    r=page_routes(locale); title="Multilingual SEO, Publishing & Content Standards | Visual Perception" + (f" | {LOCALE_NAMES[locale]} draft" if locale != "en-IN" else ""); desc="Implementation guidance for multilingual SEO, locale routing, hreflang, translation workflow, complete operation content sections and publishing safeguards."
    content=section("Multilingual SEO configuration",render_value(data.get("multilingualSEO",{})),"The source JSON defines English, Hindi, Telugu and Tamil locale metadata, URL strategy, hreflang guidance, translation workflow and assumptions to avoid.")
    content+=section("Required content template for every operation",render_value(data.get("contentTemplatePerOperation",{})),"These requirements are product content checks, not a claim that search engines will display every element as a rich result.")
    integrity={"schemaVersion":data.get("schemaVersion"),"document":data.get("document"),"importantDataIntegrityNotes":data.get("importantDataIntegrityNotes")}
    content+=section("Document metadata and integrity",render_value(integrity))
    content+=details("Complete original multilingualSEO and contentTemplatePerOperation objects",{"multilingualSEO":data.get("multilingualSEO",{}),"contentTemplatePerOperation":data.get("contentTemplatePerOperation",{})})
    content=page_heading("PUBLISHING STANDARD", "Multilingual SEO and content standards", "Locale routing, translation review, crawlability, structured data and content completeness requirements.")+content
    path=r["methodology"]; canon=abs_url(base,path); alternates={loc:abs_url(base,page_routes(loc)["methodology"]) for loc in LOCALE_NAMES if locale_is_indexable(data,loc)} if base else {}
    return path,shell(data,locale,path,title,desc,content,canon,alternates,breadcrumb_jsonld(base,[("Home",r["home"]),("Methodology",path)]),{loc:page_routes(loc)["methodology"] for loc in LOCALE_NAMES})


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
    global BASE_PATH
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
    out=Path(args.output).resolve(); out.mkdir(parents=True,exist_ok=True)
    data=json.loads(DATA_PATH.read_text(encoding="utf-8"))
    ops=data.get("operations",[]); dictionary=data.get("dictionary",{})
    if len(ops)!=50: raise SystemExit(f"Expected 50 operations; found {len(ops)}")
    ids=[o.get("id") for o in ops]
    if len(set(ids))!=50 or any(not x for x in ids): raise SystemExit("Operation IDs must be 50 unique, non-empty values")
    if len(dictionary)!=127: raise SystemExit(f"Expected 127 dictionary entries; found {len(dictionary)}")
    for op in ops:
        for locale in LOCALE_NAMES:
            if locale not in op.get("locales",{}): raise SystemExit(f"Missing {locale} locale data on {op.get('id')}")
    # copy runtime assets and data to output root.
    for fname in ("app.js","styles.css"):
        src=ROOT/fname
        if src.exists() and src.resolve() != (out/fname).resolve(): shutil.copy2(src,out/fname)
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
        for op in ops: generated.append(render_operation(op,data,locale,canonical_base))
    # Canonical default home at root.
    for path,html_doc in generated:
        write_page(out,path,html_doc)
    # root index is the English (India) landing page.
    en_home=next(doc for path,doc in generated if path=="/")
    (out/"index.html").write_text(prefix_html_paths(en_home),encoding="utf-8")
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
            elif any(p==page_routes(l)[key] for l in LOCALE_NAMES for key in ("operations","dictionary","research","methodology")):
                for l in LOCALE_NAMES:
                    for key in ("operations","dictionary","research","methodology"):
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
    print(json.dumps({"output":str(out),"operations":len(ops),"dictionaryEntries":len(dictionary),"locales":len(LOCALE_NAMES),"operationPages":len(ops)*len(LOCALE_NAMES),"allGeneratedPages":len(generated),"baseUrlConfigured":bool(base),"basePath":BASE_PATH,"canonicalBase":canonical_base,"sitemapGenerated":bool(canonical_base)},indent=2))

if __name__=="__main__": main()
