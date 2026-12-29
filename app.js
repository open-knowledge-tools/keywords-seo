/* Media Operations Guide: lightweight client-side navigation and search.
 * Every operation page is also emitted as complete static HTML for crawler access.
 */
(() => {
  'use strict';

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  let sourceDataPromise;
  let analyticsInitialized = false;

  function configuredAnalyticsId() {
    const id = window.MEDIA_GUIDE_CONFIG?.analytics?.googleAnalyticsMeasurementId || '';
    return /^G-[A-Z0-9]+$/i.test(id) ? id : '';
  }

  function analyticsConsent() {
    try { return localStorage.getItem('media-guide-analytics-consent') || 'unset'; }
    catch (_) { return 'unset'; }
  }

  function trackPageView() {
    const id = configuredAnalyticsId();
    if (!id || analyticsConsent() !== 'granted' || typeof window.gtag !== 'function') return;
    window.gtag('event', 'page_view', {
      page_title: document.title,
      page_location: window.location.href,
      page_path: window.location.pathname + window.location.search
    });
  }

  function startOptionalAnalytics() {
    const id = configuredAnalyticsId();
    if (!id || analyticsConsent() !== 'granted' || analyticsInitialized) return;
    analyticsInitialized = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function(){ window.dataLayer.push(arguments); };
    window.gtag('consent', 'default', { analytics_storage: 'denied', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied' });
    window.gtag('js', new Date());
    window.gtag('consent', 'update', { analytics_storage: 'granted' });
    window.gtag('config', id, { send_page_view: false });
    const script = document.createElement('script');
    script.async = true;
    script.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
    script.onerror = () => { analyticsInitialized = false; };
    document.head.appendChild(script);
    trackPageView();
  }

  function setupAnalyticsConsent() {
    const id = configuredAnalyticsId();
    const banner = $('#analytics-consent');
    if (!id || !banner) return;
    const consent = analyticsConsent();
    if (consent === 'granted') startOptionalAnalytics();
    else if (consent === 'unset') banner.hidden = false;
  }

  function saveAnalyticsConsent(value) {
    try { localStorage.setItem('media-guide-analytics-consent', value); } catch (_) { /* Storage may be disabled. */ }
    const banner = $('#analytics-consent');
    if (banner) banner.hidden = true;
    if (typeof window.gtag === 'function') window.gtag('consent', 'update', { analytics_storage: value === 'granted' ? 'granted' : 'denied' });
    if (value === 'granted') startOptionalAnalytics();
  }

  // The same build supports domain-root hosting and GitHub Project Pages
  // (for example /keywords-seo/). The generator writes this value into each page.
  const BASE_PATH = ($('meta[name="site-base-path"]')?.content || '').replace(/\/$/, '');

  function withBasePath(path) {
    if (!path || typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//')) return path;
    if (!BASE_PATH || path === BASE_PATH || path.startsWith(BASE_PATH + '/')) return path;
    return BASE_PATH + path;
  }

  function currentLocale() {
    return document.body?.dataset.locale || 'en-IN';
  }

  function safeUrl(raw) {
    try {
      const url = new URL(raw, window.location.origin);
      return url.origin === window.location.origin ? url : null;
    } catch (_) {
      return null;
    }
  }

  function updateHeadFrom(nextDoc) {
    const nextHead = nextDoc.head;
    document.title = nextDoc.title || 'Media Operations Guide';
    document.documentElement.lang = nextDoc.documentElement.lang || 'en-IN';
    // Replace page-specific SEO and social metadata on client-side route changes.
    const pageMetaSelector = 'meta[name="description"], meta[name="robots"], meta[name^="twitter:"], meta[property^="og:"]';
    document.head.querySelectorAll(pageMetaSelector).forEach(node => node.remove());
    nextHead.querySelectorAll(pageMetaSelector).forEach(node => document.head.appendChild(node.cloneNode(true)));

    // Canonical and alternate annotations come from the pre-rendered destination page.
    $$('link[rel="canonical"], link[rel="alternate"][hreflang]').forEach(node => node.remove());
    nextHead.querySelectorAll('link[rel="canonical"], link[rel="alternate"][hreflang]').forEach(node => {
      document.head.appendChild(node.cloneNode(true));
    });
    const currentJsonLd = $('script[type="application/ld+json"]');
    const nextJsonLd = nextHead.querySelector('script[type="application/ld+json"]');
    if (currentJsonLd) currentJsonLd.remove();
    if (nextJsonLd) document.head.appendChild(nextJsonLd.cloneNode(true));
    document.documentElement.dataset.pageTitle = nextDoc.title || '';
  }

  async function navigate(url, push = true) {
    const safe = safeUrl(url);
    if (!safe) return;
    if (safe.pathname === window.location.pathname && safe.search === window.location.search) {
      if (safe.hash) document.getElementById(decodeURIComponent(safe.hash.slice(1)))?.scrollIntoView({ behavior: 'smooth' });
      else window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }
    try {
      const response = await fetch(safe.pathname + safe.search, {
        headers: { 'X-Requested-With': 'Media-Guide-Router' },
        credentials: 'same-origin'
      });
      if (!response.ok) throw new Error(`Route returned ${response.status}`);
      const markup = await response.text();
      const nextDoc = new DOMParser().parseFromString(markup, 'text/html');
      const nextMain = $('#page-content', nextDoc);
      const currentMain = $('#page-content');
      if (!nextMain || !currentMain) throw new Error('Page content was not found');

      const nextHeader = $('.site-header', nextDoc);
      const currentHeader = $('.site-header');
      const nextFooter = $('.site-footer', nextDoc);
      const currentFooter = $('.site-footer');
      updateHeadFrom(nextDoc);
      currentMain.replaceWith(nextMain);
      if (nextHeader && currentHeader) currentHeader.replaceWith(nextHeader);
      if (nextFooter && currentFooter) currentFooter.replaceWith(nextFooter);
      document.body.dataset.locale = nextDoc.body.dataset.locale || 'en-IN';
      document.body.dataset.path = nextDoc.body.dataset.path || safe.pathname;
      if (push) history.pushState({ path: safe.pathname }, '', safe.pathname + safe.search + safe.hash);
      closeSearch();
      if (safe.hash) {
        requestAnimationFrame(() => document.getElementById(decodeURIComponent(safe.hash.slice(1)))?.scrollIntoView({ behavior: 'instant' }));
      } else {
        window.scrollTo({ top: 0, behavior: 'instant' });
      }
      document.dispatchEvent(new CustomEvent('media-guide:pagechange'));
      trackPageView();
    } catch (error) {
      // Real navigation is the robust fallback when the host does not permit fetch routing.
      window.location.assign(safe.href);
    }
  }

  document.addEventListener('click', event => {
    const anchor = event.target.closest('a[data-route]');
    if (!anchor || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || anchor.target === '_blank') return;
    const url = safeUrl(anchor.href);
    if (!url) return;
    event.preventDefault();
    navigate(url.href, true);
  });

  window.addEventListener('popstate', () => navigate(window.location.href, false));

  function loadData() {
    if (!sourceDataPromise) {
      sourceDataPromise = fetch(withBasePath('/data/seo-data.json'), { cache: 'force-cache' }).then(response => {
        if (!response.ok) throw new Error('Could not load SEO data');
        return response.json();
      });
    }
    return sourceDataPromise;
  }

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  }

  function flatten(value) {
    if (value == null) return '';
    if (Array.isArray(value)) return value.map(flatten).join(' ');
    if (typeof value === 'object') return Object.entries(value).map(([key, item]) => `${key} ${flatten(item)}`).join(' ');
    return String(value);
  }

  function closeSearch() {
    const panel = $('#search-results');
    if (panel) panel.hidden = true;
  }

  function operationUrl(operation, locale) {
    return withBasePath(operation.locales?.[locale]?.url || operation.locales?.['en-IN']?.url || `/en-in/tools/video/${operation.slug}/`);
  }

  function dictionaryUrl(locale, key) {
    const prefix = locale === 'en-IN' ? '' : `/${locale.toLowerCase()}`;
    return withBasePath(`${prefix}/dictionary/`) + `#${encodeURIComponent(key)}`;
  }

  let searchTimer;
  async function runSearch(query) {
    const panel = $('#search-results');
    if (!panel) return;
    const q = query.trim().toLocaleLowerCase();
    if (!q) { closeSearch(); return; }
    panel.hidden = false;
    panel.innerHTML = '<div class="search-status">Searching task guides and technical terms…</div>';
    try {
      const data = await loadData();
      const locale = currentLocale();
      const matches = [];
      const stopWords = new Set(['the','and','for','with','from','that','this','what','when','where','how','can','could','does','will','into','your','you','are','was','use','using']);
      const tokens = q.split(/\s+/).map(token => token.replace(/^[^a-z0-9]+|[^a-z0-9]+$/g, '')).filter(token => token.length > 2 && !stopWords.has(token));
      const scoreText = (haystack, exactLabel = '') => {
        if (haystack.includes(q)) return exactLabel.toLowerCase() === q ? 100 : (exactLabel.toLowerCase().startsWith(q) ? 80 : 55);
        if (!tokens.length) return 0;
        const matched = tokens.filter(token => haystack.includes(token)).length;
        if (matched === tokens.length) return 34 + matched;
        return matched >= 2 && matched / tokens.length >= 0.65 ? 16 + matched : 0;
      };
      for (const op of data.operations || []) {
        const title = op.locales?.[locale]?.displayName || op.name;
        const haystack = flatten({ name: op.name, category: op.category, seo: op.seo, editorQuestions: op.editorQuestions, locale: op.locales }).toLocaleLowerCase();
        const score = scoreText(haystack, title);
        if (score) matches.push({ score, type: 'operation', title, subtitle: `${op.category} · ${(op.seo?.realWorldScenarioKeywords?.groups || []).length} workflows · ${(op.seo?.realWorldScenarioKeywords?.phraseCount || 0)} examples`, href: operationUrl(op, locale) });
      }
      for (const [key, item] of Object.entries(data.dictionary || {})) {
        const haystack = flatten(item).toLocaleLowerCase();
        const score = scoreText(haystack, item.term || key);
        if (score) matches.push({ score, type: 'dictionary', title: item.term || key, subtitle: `Dictionary · ${(item.synonyms || []).slice(0, 4).join(', ')}`, href: dictionaryUrl(locale, key) });
      }
      matches.sort((a, b) => b.score - a.score || a.title.localeCompare(b.title));
      const results = matches.slice(0, 10);
      panel.innerHTML = results.length ? results.map(item => `<a class="search-result" data-route href="${escapeHtml(item.href)}"><span class="search-result-type">${escapeHtml(item.type)}</span><strong>${escapeHtml(item.title)}</strong><small>${escapeHtml(item.subtitle)}</small></a>`).join('') : '<div class="search-status">No matching guides or terms. Try describing the task in a different way.</div>';
    } catch (_) {
      panel.innerHTML = '<div class="search-status">Search data is unavailable. Open the site through a local or production web server and try again.</div>';
    }
  }

  function bindPageControls() {
    const search = $('#global-search');
    if (search) {
      search.addEventListener('input', () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => runSearch(search.value), 140);
      });
      search.addEventListener('focus', () => { if (search.value.trim()) runSearch(search.value); });
      search.addEventListener('keydown', event => { if (event.key === 'Escape') { closeSearch(); search.blur(); } });
    }
    const locale = $('#locale-switch');
    if (locale) locale.addEventListener('change', () => { if (locale.value) navigate(locale.value, true); });

    const theme = $('#theme-toggle');
    if (theme) theme.addEventListener('click', () => {
      const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem('media-guide-theme', next); } catch (_) { /* Storage may be disabled. */ }
      theme.setAttribute('aria-label', next === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
    });

    const analyticsAccept = $('#analytics-accept');
    if (analyticsAccept) analyticsAccept.addEventListener('click', () => saveAnalyticsConsent('granted'));
    const analyticsDeny = $('#analytics-deny');
    if (analyticsDeny) analyticsDeny.addEventListener('click', () => saveAnalyticsConsent('denied'));
    const analyticsPreferences = $('#analytics-preferences');
    if (analyticsPreferences) analyticsPreferences.addEventListener('click', () => {
      try { localStorage.removeItem('media-guide-analytics-consent'); } catch (_) { /* Storage may be disabled. */ }
      if (typeof window.gtag === 'function') window.gtag('consent', 'update', { analytics_storage: 'denied' });
      const banner = $('#analytics-consent');
      if (banner && configuredAnalyticsId()) banner.hidden = false;
    });

    const menu = $('#menu-toggle');
    if (menu) menu.addEventListener('click', () => {
      const header = $('.site-header');
      const open = header?.classList.toggle('menu-open');
      menu.setAttribute('aria-expanded', String(Boolean(open)));
    });

    $$('.filter-chip').forEach(button => button.addEventListener('click', () => {
      $$('.filter-chip').forEach(item => item.classList.toggle('active', item === button));
      const filter = button.dataset.filter;
      let visible = 0;
      $$('.operation-card[data-category]').forEach(card => {
        const show = filter === 'all' || card.dataset.category === filter;
        card.hidden = !show;
        if (show) visible++;
      });
      const empty = $('#filter-empty');
      if (empty) empty.hidden = visible > 0;
    }));

    const dictionaryFilter = $('#dictionary-filter');
    if (dictionaryFilter) dictionaryFilter.addEventListener('input', () => {
      const term = dictionaryFilter.value.trim().toLocaleLowerCase();
      let visible = 0;
      $$('.term-card').forEach(card => {
        const show = !term || (card.dataset.term || '').includes(term);
        card.hidden = !show;
        if (show) visible++;
      });
      const empty = $('#dictionary-empty');
      if (empty) empty.hidden = visible > 0;
    });
  }

  document.addEventListener('click', event => {
    if (!event.target.closest('.search-wrap') && !event.target.closest('#search-results')) closeSearch();
  });
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !event.ctrlKey && !event.metaKey && !event.altKey && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {
      event.preventDefault(); $('#global-search')?.focus();
    }
  });

  try {
    const savedTheme = localStorage.getItem('media-guide-theme');
    if (savedTheme === 'dark' || savedTheme === 'light') document.documentElement.dataset.theme = savedTheme;
  } catch (_) { /* Storage may be disabled. */ }

  setupAnalyticsConsent();
  bindPageControls();
  document.addEventListener('media-guide:pagechange', bindPageControls);
})();
