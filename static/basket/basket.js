/* NutriScan Smart Basket - front-end.
   Talks to the Flask API only with product IDs and quantities (never file paths). */
(function () {
    'use strict';

    var API = {
        products: '/api/basket/products', status: '/api/basket/status',
        one: '/api/basket/analyse-product', all: '/api/basket/analyse'
    };
    var KEY = 'nutriscan.basket.v1';
    var MAXQ = 20;
    var ROLES = ['front', 'back', 'nutrition'];                      // fixed order: Front -> Back -> Nutrition label
    var LABELS = ['Front of pack', 'Back of pack', 'Nutrition label'];
    var TAB_LABELS = ['Front', 'Back', 'Nutrition label'];
    var PALETTE = ['#2e4eae', '#a3410f', '#7d97e6', '#e0a820', '#2e8b3d', '#8795b6', '#d4433a', '#243f94'];

    var state = {
        products: [], byId: {}, categories: [], basket: {}, category: 'All', query: '',
        status: null, analysis: null, run: null, loadingCount: 0, view: 'shop',
        viewerId: null, lastFocus: null
    };

    /* ---------- helpers ---------- */
    var $ = function (s, r) { return (r || document).querySelector(s); };
    var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
    function esc(s) {
        return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
            return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
        });
    }
    function fmt(n, d) {
        if (n == null || isNaN(n)) return '\u2013';
        return String(Number(Number(n).toFixed(d == null ? 1 : d)));
    }
    function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }
    function setLoading(on) {
        state.loadingCount = Math.max(0, state.loadingCount + (on ? 1 : -1));
        $('#loadingBar').classList.toggle('active', state.loadingCount > 0);
    }
    var toastTimer;
    function toast(msg) {
        var t = $('#toast'); t.textContent = msg; t.classList.add('show');
        clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.remove('show'); }, 2200);
    }
    function api(url, opts, timeoutMs) {
        var ctl = new AbortController();
        var timer = setTimeout(function () { ctl.abort(); }, timeoutMs || 30000);
        var init = Object.assign({ signal: ctl.signal, headers: { 'Content-Type': 'application/json' } }, opts || {});
        return fetch(url, init).then(function (res) {
            return res.json().catch(function () { return null; }).then(function (data) {
                if (!res.ok) throw new Error((data && data.error) || ('Server error (' + res.status + ')'));
                return data;
            });
        }).catch(function (e) {
            if (e.name === 'AbortError') throw new Error('The request took too long and was cancelled.');
            if (e instanceof TypeError) throw new Error('Could not reach the NutriScan server. Check that it is still running.');
            throw e;
        }).then(function (d) { clearTimeout(timer); return d; }, function (e) { clearTimeout(timer); throw e; });
    }
    document.addEventListener('error', function (e) {          // missing image -> tidy placeholder instead of a broken icon
        var img = e.target;
        if (!img || img.tagName !== 'IMG' || img.dataset.failed) return;
        img.dataset.failed = '1';
        var ph = document.createElement('div');
        ph.className = 'ph'; ph.innerHTML = '<span>\uD83D\uDED2<small>Image missing</small></span>';
        img.replaceWith(ph);
    }, true);

    /* ---------- basket (localStorage) ---------- */
    function loadBasket() {
        var out = {};
        try {
            var raw = JSON.parse(localStorage.getItem(KEY) || '{}');
            Object.keys(raw || {}).forEach(function (id) {
                var q = parseInt(raw[id], 10);
                if (state.byId[id] && q > 0) out[id] = Math.min(MAXQ, q);     // drops unknown ids, clamps quantities
            });
        } catch (e) { /* private mode or corrupt value: start empty */ }
        return out;
    }
    function saveBasket() {
        try { localStorage.setItem(KEY, JSON.stringify(state.basket)); }
        catch (e) { showNotice('storage', 'Your browser is blocking storage, so the basket will be lost when you leave this page.'); }
    }
    function qty(id) { return state.basket[id] || 0; }
    function lineCount() { return Object.keys(state.basket).length; }
    function unitCount() { return Object.keys(state.basket).reduce(function (s, id) { return s + state.basket[id]; }, 0); }
    function setQty(id, q, silent) {
        if (!state.byId[id]) return;
        q = Math.max(0, Math.min(MAXQ, q));
        var before = qty(id);
        if (q === 0) delete state.basket[id]; else state.basket[id] = q;      // one entry per product, never duplicates
        saveBasket(); onBasketChanged();
        if (!silent && q > before && before === 0) { toast('Added ' + state.byId[id].name + ' to your basket'); bump(); }
    }
    function bump() {
        var b = $('#openBasket'); b.classList.remove('bump'); void b.offsetWidth; b.classList.add('bump');
    }

    /* ---------- notices ---------- */
    var notices = {};
    function showNotice(key, html, kind, actionLabel, action) {
        notices[key] = { html: html, kind: kind, actionLabel: actionLabel, action: action }; renderNotices();
    }
    function hideNotice(key) { delete notices[key]; renderNotices(); }
    function renderNotices() {
        var box = $('#notice'); box.innerHTML = '';
        Object.keys(notices).forEach(function (k) {
            var n = notices[k], d = document.createElement('div');
            d.className = 'notice' + (n.kind === 'error' ? ' error' : '');
            d.innerHTML = '<span>' + n.html + '</span>';
            if (n.actionLabel) {
                var b = document.createElement('button'); b.type = 'button'; b.textContent = n.actionLabel;
                b.addEventListener('click', n.action); d.appendChild(b);
            }
            box.appendChild(d);
        });
    }

    /* ---------- catalogue ---------- */
    function thumb(p) {
        return p.images.front
            ? '<img src="' + esc(p.images.front) + '" alt="' + esc(p.brand + ' ' + p.name) + ', front of pack" loading="lazy" decoding="async">'
            : '<div class="ph"><span>\uD83D\uDED2<small>No photo</small></span></div>';
    }
    function ctlHtml(p) {
        if (!p.analysable) return '<button class="add" type="button" disabled>Label photo missing</button>';
        var q = qty(p.id);
        if (!q) return '<button class="add" type="button" data-act="add">Add to Basket</button>';
        return '<div class="stepper" role="group" aria-label="Quantity of ' + esc(p.name) + '">' +
            '<button type="button" data-act="dec" aria-label="Remove one ' + esc(p.name) + '">\u2212</button>' +
            '<output aria-live="polite">' + q + '</output>' +
            '<button type="button" data-act="inc" aria-label="Add one more ' + esc(p.name) + '"' + (q >= MAXQ ? ' disabled' : '') + '>+</button></div>';
    }
    function matches(p) {
        if (state.category !== 'All' && p.category !== state.category) return false;
        var hay = (p.name + ' ' + p.brand + ' ' + p.category).toLowerCase();
        return state.query.toLowerCase().split(/\s+/).filter(Boolean).every(function (t) { return hay.indexOf(t) !== -1; });
    }
    function renderChips() {
        var cats = ['All'].concat(state.categories);
        $('#chips').innerHTML = cats.map(function (c) {
            return '<button class="chip" type="button" data-cat="' + esc(c) + '" aria-pressed="' + (c === state.category) + '">' + esc(c) + '</button>';
        }).join('');
    }
    function renderGrid() {
        var list = state.products.filter(matches), grid = $('#grid'), empty = $('#emptyState');
        grid.innerHTML = list.map(function (p) {
            var n = p.missing_images.length;
            return '<article class="card" data-id="' + esc(p.id) + '">' +
                '<button class="card-img" type="button" data-act="view" aria-label="View photos of ' + esc(p.brand + ' ' + p.name) + '">' + thumb(p) +
                '<span class="photos">' + (3 - n) + ' photos</span></button>' +
                '<div class="card-body"><h2 class="card-name">' + esc(p.name) + '</h2><p class="card-brand">' + esc(p.brand) + '</p>' +
                '<span class="tag">' + esc(p.category) + '</span></div>' +
                '<div class="card-foot"><div class="ctl" data-ctl="' + esc(p.id) + '">' + ctlHtml(p) + '</div></div></article>';
        }).join('');
        empty.hidden = list.length > 0;
        if (!list.length) {
            empty.textContent = state.products.length
                ? 'No products match \u201C' + state.query + '\u201D' + (state.category !== 'All' ? ' in ' + state.category : '') + '. Try another word or choose All.'
                : 'There are no products in the catalogue yet. Add products to product_dataset.json.';
        }
    }
    function refreshControls() {
        $$('[data-ctl]').forEach(function (el) {
            var p = state.byId[el.getAttribute('data-ctl')]; if (p) el.innerHTML = ctlHtml(p);
        });
        if (state.viewerId) $('#viewerCtl').innerHTML = ctlHtml(state.byId[state.viewerId]);
    }

    /* ---------- basket drawer ---------- */
    function renderDrawer() {
        var ids = Object.keys(state.basket), body = $('#drawerBody');
        if (!ids.length) {
            body.innerHTML = '<div class="drawer-empty"><strong>Your basket is empty</strong>Add a few products and NutriScan will read their nutrition labels.</div>';
        } else {
            body.innerHTML = ids.map(function (id) {
                var p = state.byId[id];
                return '<div class="line" data-id="' + esc(id) + '">' +
                    '<button class="line-img" type="button" data-act="view" aria-label="View photos of ' + esc(p.name) + '">' + thumb(p) + '</button>' +
                    '<div><p class="line-name">' + esc(p.name) + '</p><p class="line-brand">' + esc(p.brand) + '</p></div>' +
                    '<div class="line-side"><div class="ctl" style="width:112px">' + ctlHtml(p) + '</div>' +
                    '<button class="line-remove" type="button" data-act="remove">Remove</button></div></div>';
            }).join('');
        }
        var n = lineCount(), u = unitCount();
        $('#drawerSummary').textContent = n ? plural(n, 'product', 'products') + ' selected (' + plural(u, 'item', 'items') + ' in total)' : 'Nothing selected yet.';
        $('#analyseBtn').disabled = !n;
        $('#clearBtn').disabled = !n;
    }
    function onBasketChanged() {
        var u = unitCount(), n = lineCount();
        $('#basketCount').textContent = u;
        $('#openBasket').setAttribute('aria-label', 'Open basket, ' + plural(u, 'item', 'items'));
        refreshControls(); renderDrawer(); updateMobileBar();
    }
    function updateMobileBar() {
        var show = lineCount() > 0 && state.view === 'shop' && !isOpen('#drawer') && !state.viewerId;
        $('#mobileBar').hidden = !show;
        if (show) $('#mobileBarText').textContent = plural(lineCount(), 'product', 'products') + ', ' + plural(unitCount(), 'item', 'items');
    }
    function isOpen(sel) { return $(sel).classList.contains('open'); }
    function openDrawer() {
        state.lastFocus = document.activeElement;
        var d = $('#drawer'), s = $('#scrim');
        s.hidden = false; requestAnimationFrame(function () { s.classList.add('show'); d.classList.add('open'); });
        d.setAttribute('aria-hidden', 'false'); document.body.classList.add('locked'); updateMobileBar();
        setTimeout(function () { d.focus(); }, 60);
    }
    function closeDrawer() {
        var d = $('#drawer'), s = $('#scrim');
        d.classList.remove('open'); s.classList.remove('show'); d.setAttribute('aria-hidden', 'true');
        setTimeout(function () { s.hidden = true; }, 260);
        if (!state.viewerId) document.body.classList.remove('locked');
        updateMobileBar();
        if (state.lastFocus && state.lastFocus.focus) state.lastFocus.focus();
    }

    /* ---------- product viewer: swipeable Front -> Back -> Nutrition label ---------- */
    function viewerIndex() { var s = $('#slides'); return Math.max(0, Math.min(2, Math.round(s.scrollLeft / (s.clientWidth || 1)))); }
    function syncViewer() {
        var i = viewerIndex();
        $$('#vTabs .vtab').forEach(function (t, k) { t.setAttribute('aria-selected', k === i ? 'true' : 'false'); });
        $('#vPrev').disabled = i === 0; $('#vNext').disabled = i === 2;
    }
    function goTo(i, instant) {
        var s = $('#slides'); i = Math.max(0, Math.min(2, i));
        s.scrollTo({ left: i * s.clientWidth, behavior: instant ? 'auto' : 'smooth' });
    }
    function openViewer(id, start) {
        var p = state.byId[id]; if (!p) return;
        state.lastFocus = document.activeElement; state.viewerId = id;
        $('#slides').innerHTML = ROLES.map(function (role, i) {
            var src = p.images[role];
            var img = src ? '<img src="' + esc(src) + '" alt="' + esc(p.brand + ' ' + p.name + ', ' + LABELS[i].toLowerCase()) + '" decoding="async">'
                          : '<div class="ph"><span>\uD83D\uDCF7<small>' + esc(LABELS[i]) + ' photo is missing</small></span></div>';
            return '<figure class="slide' + (role === 'nutrition' ? ' is-label' : '') + '" aria-label="' + (i + 1) + ' of 3: ' + LABELS[i] + '">' +
                '<span class="slide-tag">' + LABELS[i] + '</span>' + img + '</figure>';
        }).join('');
        $('#vTabs').innerHTML = ROLES.map(function (role, i) {
            return '<button class="vtab' + (role === 'nutrition' ? ' label' : '') + '" type="button" role="tab" data-i="' + i + '" aria-selected="false"><i></i>' + TAB_LABELS[i] + '</button>';
        }).join('');
        $('#viewerTitle').textContent = p.name;
        $('#viewerMeta').textContent = p.brand + ', ' + p.category;
        $('#viewerCtl').innerHTML = ctlHtml(p);
        var v = $('#viewer'); v.hidden = false; v.setAttribute('aria-hidden', 'false');
        document.body.classList.add('locked'); updateMobileBar();
        goTo(start || 0, true); syncViewer();
        setTimeout(function () { $('#viewerClose').focus(); }, 50);
    }
    function closeViewer() {
        var v = $('#viewer'); v.hidden = true; v.setAttribute('aria-hidden', 'true');
        state.viewerId = null;
        if (!isOpen('#drawer')) document.body.classList.remove('locked');
        updateMobileBar();
        if (state.lastFocus && state.lastFocus.focus) state.lastFocus.focus();
    }

    /* ---------- views ---------- */
    function showView(v) {
        state.view = v;
        $('#shopView').hidden = v !== 'shop'; $('#analysisView').hidden = v !== 'analysis';
        $('#chips').hidden = v !== 'shop';
        document.querySelector('.search').style.visibility = v === 'shop' ? 'visible' : 'hidden';
        updateMobileBar(); window.scrollTo({ top: 0, behavior: 'auto' });
    }

    /* ---------- analysis ---------- */
    function startAnalysis(force) {
        var ids = Object.keys(state.basket); if (!ids.length) return;
        closeDrawer(); showView('analysis');
        state.analysis = null;
        state.run = { jobs: {}, order: ids, done: 0 };
        ids.forEach(function (id) { state.run.jobs[id] = { status: 'queued', note: '' }; });
        $('#report').hidden = true; $('#progress').hidden = false; renderProgress();
        setLoading(true);
        var queue = ids.slice();
        function worker() {
            if (!queue.length) return Promise.resolve();
            return analyseOne(queue.shift(), force).then(worker);
        }
        Promise.all([worker(), worker()]).then(function () { return buildReport(false); })
            .catch(function (e) { fatalAnalysisError(e); })
            .then(function () { setLoading(false); });
    }
    function analyseOne(id, force) {
        var job = state.run.jobs[id]; job.status = 'reading'; renderProgress();
        return api(API.one, { method: 'POST', body: JSON.stringify({ product_id: id, force: !!force }) }, 360000).then(function (r) {
            job.status = r.status === 'ok' ? 'done' : 'failed';
            job.note = r.status === 'ok' ? (r.cached ? 'Saved analysis used' : 'Label read') : (r.error || 'This label could not be read');
        }).catch(function (e) { job.status = 'failed'; job.note = e.message; })
          .then(function () { state.run.done++; renderProgress(); });
    }
    function renderProgress() {
        var run = state.run; if (!run) return;
        var total = run.order.length, pct = Math.round(run.done / total * 100);
        var STATUS = { queued: ['Waiting', ''], reading: ['Reading label', 'reading'], done: ['Done', 'done'], failed: ['Could not read', 'failed'] };
        $('#progress').innerHTML = '<div class="progress-card"><h2>Reading your nutrition labels</h2>' +
            '<p>' + (run.done < total ? 'Only the nutrition-label photo of each product is read. This can take a little while.' : 'Calculating your basket score\u2026') + '</p>' +
            '<div class="meter" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div>' +
            '<ul class="jobs">' + run.order.map(function (id) {
                var p = state.byId[id], j = run.jobs[id], s = STATUS[j.status];
                return '<li class="job"><div>' + thumb(p) + '</div><div><b>' + esc(p.name) + '</b><small>' + esc(j.note || p.brand) + '</small></div>' +
                    '<span class="status ' + s[1] + '">' + (j.status === 'reading' ? '<i class="spin"></i>' : '') + s[0] + '</span></li>';
            }).join('') + '</ul></div>';
    }
    function buildReport(keepScroll) {
        var y = window.scrollY;
        var items = Object.keys(state.basket).map(function (id) { return { product_id: id, quantity: state.basket[id] }; });
        if (!items.length) { showView('shop'); return Promise.resolve(); }
        return api(API.all, { method: 'POST', body: JSON.stringify({ items: items }) }, 360000).then(function (data) {
            state.analysis = data;
            $('#progress').hidden = true;
            var rep = $('#report'); rep.hidden = false; rep.innerHTML = reportHtml(data);
            animateRings();
            window.scrollTo({ top: keepScroll ? y : 0, behavior: 'auto' });
        });
    }
    function fatalAnalysisError(e) {
        $('#progress').hidden = true;
        var rep = $('#report'); rep.hidden = false;
        rep.innerHTML = '<div class="report"><div class="err-box"><p><b>The basket could not be analysed.</b> ' + esc(e.message) + '</p>' +
            '<button class="btn small" type="button" data-act="rerun">Try again</button></div></div>';
    }
    function retryProduct(id, btn) {
        if (btn) { btn.disabled = true; btn.textContent = 'Retrying\u2026'; }
        setLoading(true);
        api(API.one, { method: 'POST', body: JSON.stringify({ product_id: id, force: true }) }, 360000)
            .catch(function () { /* the report below shows the current state */ })
            .then(function () { return buildReport(true); })
            .catch(fatalAnalysisError)
            .then(function () { setLoading(false); });
    }
    function retryFailed() {
        var ids = state.analysis.products.filter(function (p) { return p.status !== 'ok'; }).map(function (p) { return p.product_id; });
        setLoading(true);
        var chain = Promise.resolve();
        ids.forEach(function (id) {
            chain = chain.then(function () { return api(API.one, { method: 'POST', body: JSON.stringify({ product_id: id, force: true }) }, 360000).catch(function () {}); });
        });
        chain.then(function () { return buildReport(true); }).catch(fatalAnalysisError).then(function () { setLoading(false); });
    }

    /* ---------- report rendering ---------- */
    var HERO_TONE = [[8, '#7be08a'], [6.5, '#c6e56a'], [5, '#ffd35c'], [3, '#ffa45c'], [0, '#ff8a80']];
    function heroTone(score) { for (var i = 0; i < HERO_TONE.length; i++) if (score >= HERO_TONE[i][0]) return HERO_TONE[i][1]; return '#fff'; }
    function ratioClass(key, pct) { return key === 'protein' || key === 'fibre' ? 'benefit' : ('limit' + (pct > 100 ? ' hot' : pct > 60 ? ' warm' : '')); }

    function heroHtml(b, summary) {
        if (!b.available) {
            var failed = summary.failed_ids.length;
            return '<section class="hero none" aria-labelledby="heroT"><h2 id="heroT">Your basket health score</h2>' +
                '<div><p class="hero-band">No basket score yet</p></div><p class="hero-reason">' + esc(b.reason) + '</p>' +
                '<div class="hero-flags">' + (failed ? '<button class="btn primary small" type="button" data-act="retry-failed">Retry ' + plural(failed, 'failed item', 'failed items') + '</button>' : '') + '</div></section>';
        }
        var tone = heroTone(b.score), flags = [];
        flags.push('<span class="flag">Reliability: ' + esc(b.reliability) + '</span>');
        if (b.provisional) flags.push('<span class="flag warn">Provisional score: ' + Math.round(b.coverage * 100) + '% of your items analysed</span>');
        flags.push('<span class="flag">' + plural(summary.selected, 'product', 'products') + ' in basket</span>');
        var ticks = [[0, '0'], [30, '3'], [50, '5'], [65, '6.5'], [80, '8'], [100, '10']].map(function (t) {
            return '<span style="left:' + t[0] + '%">' + t[1] + '</span>';
        }).join('');
        return '<section class="hero" style="--c:' + tone + '" aria-labelledby="heroT"><h2 id="heroT">Your basket health score</h2>' +
            '<div class="hero-main"><div><div class="hero-num" role="img" aria-label="Basket health score ' + fmt(b.score) + ' out of 10"><strong>' + fmt(b.score) + '</strong><span>/ 10</span></div>' +
            '<p class="hero-band">' + esc(b.band) + '</p></div>' +
            '<div class="scale" aria-hidden="true"><div class="scale-track"><span class="marker" data-left="' + (b.score * 10).toFixed(1) + '"></span></div><div class="scale-ticks">' + ticks + '</div></div></div>' +
            '<div class="hero-ribbon"><span class="ribbon">' + esc(b.classification.label) + '</span></div>' +
            '<p class="hero-reason">' + esc(b.classification.reason) + '</p><div class="hero-flags">' + flags.join('') + '</div></section>';
    }
    function animateRings() {                      // slides the score marker to its position
        requestAnimationFrame(function () { requestAnimationFrame(function () {
            $$('.scale .marker').forEach(function (m) { m.style.left = m.getAttribute('data-left') + '%'; });
        }); });
    }
    function statsHtml(b, products) {
        if (!b.available) return '';
        var n = products.filter(function (p) { return p.status === 'ok'; }).length;
        var defs = [['energy', 'Calories', 'kcal', 0], ['sugar', 'Sugar', 'g', 1], ['satfat', 'Saturated fat', 'g', 1], ['sodium', 'Sodium', 'mg', 0],
                    ['protein', 'Protein', 'g', 1], ['fibre', 'Fibre', 'g', 1], ['carbs', 'Carbohydrates', 'g', 1], ['fat', 'Total fat', 'g', 1]];
        var cards = defs.map(function (d) {
            var key = d[0], v = b.totals[key], pct = b.reference_percent[key] || 0, cov = b.totals_covered[key] || 0;
            return '<div class="stat"><p class="stat-k">' + d[1] + '</p><p class="stat-v">' + fmt(v, d[3]) + '<small>' + d[2] + '</small></p>' +
                '<div class="pbar ' + ratioClass(key, pct) + '"><i style="width:' + Math.min(100, pct) + '%"></i></div>' +
                '<p class="stat-n">' + fmt(pct, 0) + '% of a daily reference' + (cov < n ? '. Not listed on every label.' : '') + '</p></div>';
        }).join('');
        var idx = {}; products.forEach(function (p, i) { idx[p.name] = PALETTE[i % PALETTE.length]; });
        var src = [['sugar', 'Where the sugar comes from'], ['satfat', 'Where the saturated fat comes from'], ['sodium', 'Where the sodium comes from']].map(function (s) {
            var list = (b.contributions[s[0]] || []).filter(function (c) { return c.amount > 0; });
            if (!list.length) return '';
            return '<div class="source"><h3>' + s[1] + '</h3><div class="stack" role="img" aria-label="' + esc(s[1] + ': ' + list.map(function (c) { return c.name + ' ' + fmt(c.share, 0) + '%'; }).join(', ')) + '">' +
                list.map(function (c) { return '<i style="width:' + c.share + '%;background:' + (idx[c.name] || '#8795b6') + '" title="' + esc(c.name) + '"></i>'; }).join('') + '</div>' +
                '<ul class="legend">' + list.map(function (c) { return '<li><i style="background:' + (idx[c.name] || '#8795b6') + '"></i>' + esc(c.name) + ' ' + fmt(c.share, 0) + '%</li>'; }).join('') + '</ul></div>';
        }).join('');
        return '<section class="section" aria-labelledby="sumT"><h2 class="s-title" id="sumT">Nutritional summary</h2>' +
            '<p class="s-sub">Totals for the servings in your basket: quantity \u00D7 the serving size printed on each label. Bars compare against a general 2,000 kcal day.</p>' +
            '<div class="stats">' + cards + '</div><div class="sources">' + src + '</div></section>';
    }
    function nutrientTable(p) {
        var sg = p.serving && p.serving.grams;
        var head = '<thead><tr><th scope="col">Nutrient</th><th scope="col">Per 100 g</th><th scope="col">' + (sg ? 'Per serving (' + fmt(sg, 0) + ' g)' : 'Per serving') + '</th></tr></thead>';
        var rows = p.nutrients.map(function (n) {
            if (!n.found) return '<tr><th scope="row" style="font-weight:600;text-align:left">' + esc(n.label) + '</th><td class="na" colspan="2">Not found on the label</td></tr>';
            var lt = n.upper_bound ? '&lt;' : '';
            var per = n.per_serving == null ? '<td class="na">' + (sg ? '' : 'serving size not on label') + '</td>'
                : '<td class="' + (n.serving_source === 'calculated' ? 'calc' : '') + '">' + (n.serving_source === 'calculated' ? '\u2248 ' : '') + lt + fmt(n.per_serving, 2) + ' ' + n.unit + '</td>';
            return '<tr><th scope="row" style="font-weight:600;text-align:left">' + esc(n.label) + '</th><td>' + lt + fmt(n.per100, 2) + ' ' + n.unit + '</td>' + per + '</tr>';
        }).join('');
        return '<div class="ntable-wrap"><table class="ntable">' + head + '<tbody>' + rows + '</tbody></table></div>' +
            '<p class="legend-note">Per-100 g values are the common basis used for scoring. Values marked \u2248 are calculated from the per-100 g figure using the serving size.</p>';
    }
    function resultHtml(p) {
        var ok = p.status === 'ok', sc = p.score || {}, head, info = [], table = '';
        var dial = sc.available ? '<div class="dial" style="--p:' + sc.value + ';--c:' + sc.color + '" role="img" aria-label="Health score ' + sc.value + ' out of 100"><span><b>' + sc.value + '</b><small>/100</small></span></div>' : '';
        head = '<div class="res-head"><div class="res-img">' + (p.image ? '<img src="' + esc(p.image) + '" alt="' + esc(p.brand + ' ' + p.name) + '" loading="lazy">' : '<div class="ph">\uD83D\uDED2</div>') + '</div>' +
            '<div><h3 class="res-name">' + esc(p.name) + (p.quantity > 1 ? ' \u00D7 ' + p.quantity : '') + '</h3><p class="res-meta">' + esc(p.brand) + ', ' + esc(p.category) + '</p></div>' + dial + '</div>';
        var pills = [];
        if (p.classification && p.classification.key !== 'unknown') {
            pills.push('<span class="pill-c' + (p.classification.key === 'balanced' || p.classification.key === 'protein' ? ' good' : '') + '">' + esc(p.classification.label) + '</span>');
            var names = { sugar: 'High sugar', fat: 'High fat', sodium: 'High sodium', calorie: 'High calorie', protein: 'Protein-rich' };
            (p.classification.tags || []).forEach(function (t) { if (names[t]) pills.push('<span class="pill-c soft">Also: ' + names[t] + '</span>'); });
        }
        if (sc.available) pills.push('<span class="pill-c soft">Grade ' + esc(sc.grade) + ': ' + esc(sc.verdict) + '</span>');
        if (p.verification === 'ai') pills.push('<span class="pill-c good">Read by AI</span>');
        if (p.verification === 'unverified') pills.push('<span class="pill-c warn">OCR only: please verify</span>');
        if (p.crosscheck) pills.push('<span class="pill-c soft">' + (p.crosscheck.matched ? 'OCR also found ' + p.crosscheck.matched + ' of ' + p.crosscheck.checked + ' values' : 'OCR could not confirm the values') + '</span>');
        if (p.cached) pills.push('<span class="pill-c soft">Saved analysis</span>');
        if (pills.length) info.push('<div class="pills">' + pills.join('') + '</div>');
        if (p.classification && p.classification.reason) info.push('<p class="res-note">' + esc(p.classification.reason) + '</p>');
        var serving = p.serving && p.serving.grams ? 'One serving is ' + fmt(p.serving.grams, 0) + ' g' + (p.serving.text ? ' (' + esc(p.serving.text) + ')' : '') + '.' : 'No serving size in grams was found on this label.';
        info.push('<p class="res-note">' + serving + '</p>');
        if (!ok) {
            info.push('<div class="err-box"><p><b>' + (p.status === 'failed' ? 'This label could not be analysed.' : 'This label is incomplete.') + '</b> ' + esc(p.error || '') + '</p>' +
                (p.retryable !== false ? '<button class="btn small" type="button" data-act="retry" data-id="' + esc(p.product_id) + '">Retry this product</button>' : '') + '</div>');
        }
        if (sc.available) {
            info.push('<details class="how" style="padding:0 14px"><summary style="font-size:15px;padding:10px 0">How this score was reached</summary><div class="inner"><div class="comps">' +
                sc.components.map(function (c) {
                    var cls = c.kind === 'limit' ? 'limit' : 'benefit';
                    return '<div class="comp"><span>' + esc(c.label) + '</span><div class="pbar ' + cls + '"><i style="width:' + (c.found ? c.sub_score : 0) + '%"></i></div><span>' + (c.found ? fmt(c.value, 1) + ' ' + c.unit : 'not listed') + '</span></div>';
                }).join('') + '</div><p>Longer bars are better. Sugar, saturated fat, sodium and energy lower the score; fibre and protein raise it.</p></div></details>');
        }
        var notes = (sc.notes || []).concat(p.warnings || []);
        if (notes.length) info.push('<ul class="warn-list">' + notes.map(function (w) { return '<li>' + esc(w) + '</li>'; }).join('') + '</ul>');
        if (p.nutrients && p.nutrients.some(function (n) { return n.found; })) table = nutrientTable(p);
        return '<article class="res' + (ok ? '' : ' bad') + '">' + head + '<div class="res-col" style="display:grid;gap:10px;align-content:start">' + info.join('') + '</div><div class="res-col">' + table + '</div></article>';
    }
    function recHtml(review, b) {
        var out = '<section class="section rec" aria-labelledby="recT"><h2 class="s-title" id="recT">NutriScan Recommendations</h2>';
        if (!b.available) return out + '<p class="rec-summary">' + esc(review.summary || b.reason) + '</p></section>';
        function col(cls, title, items, none) {
            return '<div class="col ' + cls + '"><h3>' + title + '</h3>' + (items.length ? '<ul>' + items.map(function (i) { return '<li>' + esc(i) + '</li>'; }).join('') + '</ul>' : '<p class="none">' + none + '</p>') + '</div>';
        }
        out += '<p class="s-sub" style="margin:0">General basket review</p><p class="rec-summary">' + esc(review.summary) + '</p>' +
            '<div class="triple">' + col('good', 'What is good', review.good, 'No clear strengths yet.') +
            col('improve', 'What to improve', review.improve, 'Nothing stands out.') +
            col('balanced', 'Reasonably balanced', review.balanced, 'Nothing is clearly in the middle range.') + '</div>';
        out += '<h3 class="s-title" style="font-size:24px;margin-top:10px">Healthier alternatives</h3>';
        if (review.alternatives.length) {
            out += '<p class="s-sub" style="margin:0">General food ideas based on what is in your basket. These are <b>not</b> scanned or verified products.</p><div class="alts">' +
                review.alternatives.map(function (a) {
                    return '<div class="alt"><span class="badge-general">General suggestion, not scanned</span><h3>' + esc(a.headline) + '</h3><ul>' +
                        a.suggestions.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('') + '</ul><p class="basis"><b>Why:</b> ' + esc(a.basis) + '</p></div>';
                }).join('') + '</div>';
        } else {
            out += '<p class="s-sub" style="margin:0">Nothing in this basket needs a swap. Nice work.</p>';
        }
        if (review.verified_alternatives && review.verified_alternatives.length) {
            out += '<div><span class="badge-ver">Scanned in NutriScan</span><div class="verified">' + review.verified_alternatives.map(function (v) {
                return '<div class="vcard">' + (v.image ? '<img src="' + esc(v.image) + '" alt="">' : '<div class="ph">\uD83D\uDED2</div>') +
                    '<div><b>' + esc(v.name) + '</b><small>' + esc(v.brand) + ', ' + esc(v.classification) + ' (instead of ' + esc(v['for']) + ')</small></div><div class="pill-c good">' + v.score + '/100</div></div>';
            }).join('') + '</div></div>';
        } else {
            out += '<p class="legend-note">Verified swaps from the NutriScan catalogue appear here once other products in the same category have been analysed.</p>';
        }
        return out + '</section>';
    }
    function howHtml(b) {
        if (!b.available) return '';
        var bd = b.breakdown, pts = bd.points, pooled = bd.pooled_per100;
        var names = { energy: 'Energy (kcal)', sugar: 'Sugar (g)', satfat: 'Saturated fat (g)', sodium: 'Sodium (mg)', fibre: 'Fibre (g)', protein: 'Protein (g)' };
        var rows = ['energy', 'sugar', 'satfat', 'sodium', 'fibre', 'protein'].map(function (k) {
            var kind = k === 'fibre' || k === 'protein' ? 'credit' : 'penalty';
            var note = k === 'protein' && !pts.protein_counted ? ' (not credited: penalty points are high)' : '';
            return '<tr><th scope="row" style="text-align:left;font-weight:600">' + names[k] + '</th><td>' + fmt(pooled[k], 1) + '</td><td>' + pts[k] + ' ' + kind + ' points' + note + '</td></tr>';
        }).join('');
        var weights = bd.weights.map(function (w) {
            return '<tr><th scope="row" style="text-align:left;font-weight:600">' + esc(w.name) + '</th><td>' + w.quantity + ' \u00D7 ' + fmt(w.serving_g, 0) + ' g = ' + fmt(w.grams, 0) + ' g</td><td>' + fmt(w.share, 0) + '% of the basket</td></tr>';
        }).join('');
        var lim = b.limitations.length ? '<div><h4>Limitations of this score</h4><ul>' + b.limitations.map(function (l) { return '<li>' + esc(l) + '</li>'; }).join('') + '</ul></div>' : '';
        return '<details class="how"><summary>How your basket score is calculated</summary><div class="inner">' +
            '<p>NutriScan converts every product to a common <b>per 100 g</b> basis, then weights each product by <b>quantity \u00D7 the serving size on its label</b>. The combined basket is scored with the same Nutri-Score style points used for a single label (penalties for energy, sugar, saturated fat and sodium; credit for fibre and protein), mapped to 0\u2013100 and divided by 10. The calculation is done in Python and is not an average of the product scores, and the AI never produces the number.</p>' +
            '<div><h4>How much of each product is in the basket</h4><div class="ntable-wrap"><table class="ntable"><tbody>' + weights + '</tbody></table></div></div>' +
            '<div><h4>Combined basket, per 100 g, and the points it earned</h4><div class="ntable-wrap"><table class="ntable"><tbody>' + rows + '</tbody></table></div>' +
            '<p class="legend-note">Penalty points ' + pts.limit_total + ' minus credit points ' + pts.benefit_total + ' = ' + pts.raw + '.</p></div>' + lim + '</div></details>';
    }
    function reportHtml(d) {
        var b = d.basket, s = d.summary, failed = s.failed_ids.length;
        var banner = failed && b.available ? '<div class="notice"><span><b>' + plural(failed, 'product', 'products') + ' could not be analysed</b> and ' + (failed === 1 ? 'is' : 'are') + ' not in the score. Retry below.</span><button type="button" data-act="retry-failed">Retry</button></div>' : '';
        return '<div class="report">' + heroHtml(b, s) + banner + statsHtml(b, d.products) +
            '<section class="section" aria-labelledby="resT"><h2 class="s-title" id="resT">Individual product analysis</h2><p class="s-sub">' + plural(s.analysed, 'product', 'products') + ' analysed of ' + s.selected + '. Each score is out of 100.</p>' +
            '<div class="results">' + d.products.map(resultHtml).join('') + '</div></section>' +
            recHtml(d.review, b) + howHtml(b) +
            '<p class="disclaimer">NutriScan gives an informational estimate based on the Nutri-Score method for general foods. It is not medical advice, and values should be checked against the pack. Generated ' + esc(new Date(s.generated_at).toLocaleString()) + '.</p>' +
            '<div style="display:flex;flex-wrap:wrap;gap:8px;padding-bottom:30px"><button class="btn ghost" type="button" data-act="continue">Continue shopping</button>' +
            '<button class="btn ghost" type="button" data-act="rerun-force">Re-read all labels</button></div></div>';
    }

    /* ---------- events ---------- */
    function idFrom(el) { var h = el.closest('[data-id]'); return h ? h.getAttribute('data-id') : null; }
    function handleAct(e) {
        var el = e.target.closest('[data-act]'); if (!el) return false;
        var act = el.getAttribute('data-act'), id = idFrom(el) || state.viewerId;
        if (el.closest('#viewerCtl')) id = state.viewerId;
        if (act === 'view' && id) { openViewer(id, el.closest('.line') ? 0 : 0); return true; }
        if (act === 'add') { setQty(id, 1); return true; }
        if (act === 'inc') { setQty(id, qty(id) + 1); return true; }
        if (act === 'dec') { setQty(id, qty(id) - 1); return true; }
        if (act === 'remove') { setQty(id, 0); return true; }
        if (act === 'retry') { retryProduct(el.getAttribute('data-id'), el); return true; }
        if (act === 'retry-failed') { retryFailed(); return true; }
        if (act === 'continue') { showView('shop'); return true; }
        if (act === 'rerun') { startAnalysis(false); return true; }
        if (act === 'rerun-force') { startAnalysis(true); return true; }
        return false;
    }
    function bind() {
        document.addEventListener('click', function (e) {
            if (e.target.closest('#drawer') || e.target.closest('#viewer') || e.target.closest('#grid') || e.target.closest('#report')) handleAct(e);
        });
        $('#chips').addEventListener('click', function (e) {
            var b = e.target.closest('[data-cat]'); if (!b) return;
            state.category = b.getAttribute('data-cat'); renderChips(); renderGrid();
        });
        var timer;
        $('#searchInput').addEventListener('input', function (e) {
            clearTimeout(timer); var v = e.target.value;
            timer = setTimeout(function () { state.query = v; renderGrid(); }, 120);
        });
        $('#openBasket').addEventListener('click', openDrawer);
        $('#mobileBarBtn').addEventListener('click', openDrawer);
        $('#closeDrawer').addEventListener('click', closeDrawer);
        $('#continueBtn').addEventListener('click', function () { closeDrawer(); showView('shop'); });
        $('#scrim').addEventListener('click', closeDrawer);
        $('#clearBtn').addEventListener('click', function () {
            if (!lineCount()) return;
            if (window.confirm('Remove everything from your basket?')) { state.basket = {}; saveBasket(); onBasketChanged(); toast('Basket cleared'); }
        });
        $('#analyseBtn').addEventListener('click', function () { startAnalysis(false); });
        $('#backToShop').addEventListener('click', function () { showView('shop'); });
        $('#viewerClose').addEventListener('click', closeViewer);
        $('#viewer').addEventListener('click', function (e) { if (e.target.id === 'viewer') closeViewer(); });
        $('#vPrev').addEventListener('click', function () { goTo(viewerIndex() - 1); });
        $('#vNext').addEventListener('click', function () { goTo(viewerIndex() + 1); });
        $('#vTabs').addEventListener('click', function (e) { var t = e.target.closest('.vtab'); if (t) goTo(parseInt(t.getAttribute('data-i'), 10)); });
        var raf; $('#slides').addEventListener('scroll', function () { cancelAnimationFrame(raf); raf = requestAnimationFrame(syncViewer); }, { passive: true });
        window.addEventListener('resize', function () { if (state.viewerId) { goTo(viewerIndex(), true); syncViewer(); } });
        document.addEventListener('keydown', function (e) {
            if (state.viewerId) {
                if (e.key === 'Escape') closeViewer();
                else if (e.key === 'ArrowLeft') { e.preventDefault(); goTo(viewerIndex() - 1); }
                else if (e.key === 'ArrowRight') { e.preventDefault(); goTo(viewerIndex() + 1); }
            } else if (e.key === 'Escape' && isOpen('#drawer')) closeDrawer();
        });
        window.addEventListener('storage', function (e) { if (e.key === KEY) { state.basket = loadBasket(); onBasketChanged(); } });
    }

    /* ---------- start-up ---------- */
    var bound = false;
    function init() {
        if (!bound) { bind(); bound = true; }
        $('#grid').innerHTML = '<p class="empty" style="grid-column:1/-1">Loading products\u2026</p>';
        setLoading(true);
        Promise.all([api(API.products), api(API.status).catch(function () { return null; })]).then(function (res) {
            var data = res[0]; state.status = res[1];
            state.products = data.products; state.categories = data.categories;
            data.products.forEach(function (p) { state.byId[p.id] = p; });
            state.basket = loadBasket(); saveBasket();
            renderChips(); renderGrid(); onBasketChanged();
            if (data.problems && data.problems.length) showNotice('dataset', '<b>Some catalogue entries need attention:</b> ' + esc(data.problems.slice(0, 3).join(' ')) + (data.problems.length > 3 ? ' (and more)' : ''));
            var st = state.status;
            if (st && !st.ai_configured) showNotice('ai', '<b>AI label reader is off.</b> Set the <code>GROQ_API_KEY</code> environment variable and restart for accurate results. Without it, labels are read with Tesseract OCR alone, which often cannot read them reliably.');
            if (st && !st.tesseract) showNotice('tess', '<b>Tesseract was not found.</b> Install Tesseract OCR and make sure it is on your PATH.', 'error');
        }).catch(function (e) {
            $('#grid').innerHTML = '';
            var em = $('#emptyState'); em.hidden = false; em.textContent = 'The product catalogue could not be loaded. ' + e.message;
            showNotice('load', esc(e.message), 'error', 'Try again', function () { hideNotice('load'); init(); });
        }).then(function () { setLoading(false); });
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
