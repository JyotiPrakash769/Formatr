/* FORMATR visual layer: Windows icons, search, pinned tools, previews/compare,
   drop-anywhere, welcome tour, empty states, accent colour and the desktop bridge.
   Loaded before app.js; app.js calls into these at runtime. */

// ---------- Icons: Windows 11's own icon font, with drawn SVGs as fallback ----------
const GLYPHS = {
    home: '', image: '', doc: '', table: '', code: '', music: '',
    video: '', archive: '', settings: '', upload: '', folder: '',
    check: '', error: '', warning: '', close: '', file: '', sparkle: '',
    menu: '', clock: '', shield: '', search: '', star: '', starfill: '',
    compare: '', back: '', key: '', refresh: '', palette: '',
};

const ICON_FONT = (() => {
    // A font is present if the private-use glyph measures differently from the fallback font
    const ctx = document.createElement('canvas').getContext('2d');
    const width = font => { ctx.font = `32px ${font}`; return ctx.measureText('').width; };
    const base = width('monospace');
    if (width('"Segoe Fluent Icons", monospace') !== base) return '"Segoe Fluent Icons"';
    if (width('"Segoe MDL2 Assets", monospace') !== base) return '"Segoe MDL2 Assets"';
    return null;
})();
if (ICON_FONT) document.documentElement.style.setProperty('--icon-font', ICON_FONT);

function icon(name, cls = 'ic') {
    if (ICON_FONT && GLYPHS[name]) {
        const span = document.createElement('span');
        span.className = `${cls} fi`;
        span.setAttribute('aria-hidden', 'true');
        span.dataset.icon = name;
        span.textContent = GLYPHS[name];
        return span;
    }
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', cls);
    svg.setAttribute('aria-hidden', 'true');
    svg.dataset.icon = name;
    const use = document.createElementNS(ns, 'use');
    use.setAttribute('href', `#i-${name}`);
    svg.append(use);
    return svg;
}

function setIcon(node, name) {
    if (!node || node.dataset.icon === name) return;
    node.replaceWith(Object.assign(icon(name, node.getAttribute('class').replace(/\bfi\b/, '').trim()), {}));
}

// Swap the static <svg><use href="#i-x"> icons in index.html for font glyphs
function upgradeStaticIcons() {
    if (!ICON_FONT) return;
    document.querySelectorAll('svg.ic > use, svg.ic-lg > use').forEach(use => {
        const svg = use.parentNode;
        const name = (use.getAttribute('href') || '').replace('#i-', '');
        if (GLYPHS[name]) svg.replaceWith(icon(name, svg.getAttribute('class')));
    });
}

// ---------- Categories ----------
const CATEGORIES = {
    convert: { name: 'Convert anything', icon: 'refresh' },
    images: { name: 'Images', icon: 'image' },
    pdf: { name: 'PDF', icon: 'doc' },
    documents: { name: 'Documents', icon: 'doc' },
    data: { name: 'Data', icon: 'table' },
    developer: { name: 'Developer', icon: 'code' },
    audio: { name: 'Audio', icon: 'music' },
    video: { name: 'Video', icon: 'video' },
    archives: { name: 'Archives', icon: 'archive' },
};

// ---------- Desktop bridge (pywebview) ----------
const desk = () => (window.pywebview && window.pywebview.api) || null;
const deskCall = (fn, ...args) => { const d = desk(); if (d && d[fn]) return d[fn](...args).catch(() => null); return Promise.resolve(null); };

// ---------- Accent colour ----------
let ACCENT = null;  // Windows palette from /api/status
const ACCENT_KEY = 'formatr-accent';
const useAccent = () => localStorage.getItem(ACCENT_KEY) !== 'off';

function applyAccent() {
    const root = document.documentElement.style;
    const props = ['--accent', '--accent-hover', '--accent-press', '--accent-text', '--accent-text-on-bg', '--accent-soft'];
    if (!ACCENT || !useAccent()) { props.forEach(p => root.removeProperty(p)); return; }
    const dark = document.documentElement.dataset.theme === 'dark';
    // WinUI mapping: light theme uses the darker shades, dark theme the lighter ones
    const fill = dark ? ACCENT.light2 : ACCENT.dark1;
    root.setProperty('--accent', fill);
    root.setProperty('--accent-hover', `color-mix(in srgb, ${fill} 90%, ${dark ? '#000' : '#fff'})`);
    root.setProperty('--accent-press', `color-mix(in srgb, ${fill} 80%, ${dark ? '#000' : '#fff'})`);
    root.setProperty('--accent-text', dark ? '#000000' : '#ffffff');
    root.setProperty('--accent-text-on-bg', dark ? ACCENT.light3 : ACCENT.dark2);
    root.setProperty('--accent-soft', `color-mix(in srgb, ${fill} 12%, transparent)`);
}

// ---------- Pinned tools ----------
const PIN_KEY = 'formatr-pins';
const getPins = () => { try { return JSON.parse(localStorage.getItem(PIN_KEY)) || []; } catch { return []; } };
const isPinned = id => getPins().includes(id);

function togglePin(id) {
    const pins = getPins();
    const next = pins.includes(id) ? pins.filter(p => p !== id) : [...pins, id];
    localStorage.setItem(PIN_KEY, JSON.stringify(next));
    document.querySelectorAll(`[data-tool="${id}"] .pin-btn`).forEach(b => syncPinButton(b, id));
    renderPinned();
    toast('success', next.includes(id) ? 'Pinned to Home' : 'Removed from Home');
}

function pinButton(id) {
    const b = el('button', { type: 'button', class: 'btn btn-subtle btn-icon pin-btn' });
    b.addEventListener('click', e => { e.stopPropagation(); togglePin(id); });
    syncPinButton(b, id);
    return b;
}

function syncPinButton(b, id) {
    const on = isPinned(id);
    b.replaceChildren(icon(on ? 'starfill' : 'star'));
    b.title = on ? 'Unpin from Home' : 'Pin to Home';
    b.setAttribute('aria-label', b.title);
    b.setAttribute('aria-pressed', on);
    b.classList.toggle('on', on);
}

function renderPinned() {
    const grid = document.querySelector('#pinned-grid');
    if (!grid) return;
    const pins = getPins().map(id => TOOLS.find(t => t.id === id)).filter(Boolean);
    // Keep cards that are mid-conversion; rebuild the rest
    const existing = new Map([...grid.querySelectorAll('[data-tool]')].map(n => [n.dataset.tool, n]));
    if (!pins.length) {
        grid.replaceChildren(emptyState('pin', 'Pin the tools you use most', 'Select the star on any tool and it shows up here.'));
        return;
    }
    grid.replaceChildren(...pins.map(t => existing.get(t.id) || buildToolCard(t)));
}

// ---------- Empty states ----------
const ILLUSTRATIONS = {
    recent: `<svg viewBox="0 0 120 84" aria-hidden="true"><rect x="22" y="14" width="56" height="64" rx="6" class="il-card"/><rect x="38" y="6" width="56" height="64" rx="6" class="il-card il-front"/><path d="M50 26h32M50 36h24M50 46h28" class="il-line"/><circle cx="92" cy="62" r="16" class="il-accent"/><path d="M92 54v8l6 4" class="il-on-accent"/></svg>`,
    pin: `<svg viewBox="0 0 120 84" aria-hidden="true"><rect x="14" y="18" width="40" height="52" rx="6" class="il-card"/><rect x="66" y="18" width="40" height="52" rx="6" class="il-card"/><path d="M60 8l5.6 11.4 12.6 1.8-9.1 8.9 2.2 12.5L60 36.7l-11.3 5.9 2.2-12.5-9.1-8.9 12.6-1.8z" class="il-accent"/><path d="M24 50h20M24 58h14M76 50h20M76 58h14" class="il-line"/></svg>`,
    none: `<svg viewBox="0 0 120 84" aria-hidden="true"><rect x="32" y="10" width="56" height="66" rx="6" class="il-card il-front"/><path d="M46 30h28M46 40h20" class="il-line"/><circle cx="60" cy="58" r="10" class="il-accent"/><path d="M56 54l8 8M64 54l-8 8" class="il-on-accent"/></svg>`,
};

function emptyState(kind, title, text) {
    const box = el('div', { class: 'empty-state' });
    box.innerHTML = ILLUSTRATIONS[kind] || '';
    box.append(el('div', { class: 'empty-title' }, title), el('div', { class: 'empty-text' }, text));
    return box;
}

// ---------- Search (Ctrl+K) ----------
function searchTools(query) {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    const words = q.split(/\s+/);
    const scored = [];
    for (const t of TOOLS) {
        const cat = CATEGORIES[t.cat]?.name || '';
        const exts = (t.accept || '').toLowerCase();
        const hay = `${t.title} ${t.desc || ''} ${cat} ${exts} ${Object.keys(t.smart || {}).join(' ').replace(/_/g, ' ')}`.toLowerCase();
        if (!words.every(w => hay.includes(w))) continue;
        const title = t.title.toLowerCase();
        let score = 0;
        if (title.startsWith(q)) score += 100;
        else if (title.includes(q)) score += 60;
        words.forEach(w => { if (title.includes(w)) score += 10; if (exts.includes('.' + w)) score += 8; });
        scored.push({ t, score });
    }
    return scored.sort((a, b) => b.score - a.score).slice(0, 8).map(s => s.t);
}

function goToTool(id) {
    const tool = TOOLS.find(t => t.id === id);
    if (!tool) return;
    location.hash = tool.cat;
    requestAnimationFrame(() => setTimeout(() => {
        const card = document.querySelector(`#page-${tool.cat} [data-tool="${id}"]`);
        if (!card) return;
        card.scrollIntoView({ behavior: 'smooth', block: 'center' });
        card.classList.remove('spotlight');
        void card.offsetWidth;
        card.classList.add('spotlight');
        card.querySelector('.picker')?.focus({ preventScroll: true });
    }, 60));
}

function initSearch() {
    const input = document.querySelector('#search');
    const box = document.querySelector('#search-results');
    let items = [], active = 0;

    const close = () => { box.hidden = true; input.setAttribute('aria-expanded', 'false'); };
    const render = () => {
        items = searchTools(input.value);
        active = 0;
        if (!input.value.trim()) { close(); return; }
        box.replaceChildren(...(items.length ? items.map((t, i) => {
            const row = el('div', { class: 'search-item', role: 'option', id: `sr-${t.id}`, 'data-cat': t.cat, 'aria-selected': i === 0 },
                el('span', { class: 'tool-icon small' }, icon(t.icon)),
                el('div', { class: 'search-text' }, el('div', {}, t.title), el('div', { class: 'hint' }, CATEGORIES[t.cat]?.name || '')));
            row.addEventListener('mousedown', e => { e.preventDefault(); pick(i); });
            row.addEventListener('mousemove', () => highlight(i));
            return row;
        }) : [el('div', { class: 'search-empty' }, `No tools match “${input.value.trim()}”`)]));
        box.hidden = false;
        input.setAttribute('aria-expanded', 'true');
        highlight(0);
    };
    const highlight = i => {
        active = i;
        [...box.querySelectorAll('.search-item')].forEach((r, j) => r.setAttribute('aria-selected', j === i));
        if (items[i]) input.setAttribute('aria-activedescendant', `sr-${items[i].id}`);
    };
    const pick = i => {
        if (!items[i]) return;
        goToTool(items[i].id);
        input.value = '';
        close();
        input.blur();
    };

    input.addEventListener('input', render);
    input.addEventListener('focus', () => input.value && render());
    input.addEventListener('blur', () => setTimeout(close, 120));
    input.addEventListener('keydown', e => {
        if (e.key === 'ArrowDown') { e.preventDefault(); highlight(Math.min(items.length - 1, active + 1)); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); highlight(Math.max(0, active - 1)); }
        else if (e.key === 'Enter') { e.preventDefault(); pick(active); }
        else if (e.key === 'Escape') { input.value = ''; close(); input.blur(); }
    });
    document.querySelector('#search-button').addEventListener('click', () => {
        document.querySelector('#app').classList.remove('nav-collapsed');
        input.focus();
    });
    window.addEventListener('keydown', e => {
        const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || '');
        if ((e.ctrlKey && (e.key === 'k' || e.key === 'f')) || (e.key === '/' && !typing)) {
            e.preventDefault();
            document.querySelector('#app').classList.remove('nav-collapsed');
            input.focus();
            input.select();
        }
    });
}

// ---------- Previews and before/after compare ----------
const BROWSER_IMAGE = /^image\/(png|jpe?g|webp|gif|bmp|svg\+xml)$/;
const PREVIEWABLE = /\.(png|jpe?g|webp|bmp|gif|tiff?|ico|heic|heif|svg|pdf)$/i;

function previewThumb(name) {
    if (!PREVIEWABLE.test(name)) return null;
    const img = el('img', { class: 'result-thumb', alt: `Preview of ${name}`, loading: 'lazy', src: `/api/preview/${encodeURIComponent(name)}?size=360&t=${Date.now()}` });
    img.addEventListener('error', () => img.remove());
    return img;
}

async function beforeUrl(file) {
    if (file.path) {  // a file used in place (desktop app): render it from disk
        const res = await postJSON('/api/preview-path', { path: file.path, size: 1400 });
        if (!res.ok) throw new Error('No preview');
        return URL.createObjectURL(await res.blob());
    }
    if (BROWSER_IMAGE.test(file.type)) return URL.createObjectURL(file);
    const form = new FormData();
    form.append('file', file);
    form.append('size', '1400');
    const res = await api('/api/preview', { method: 'POST', body: form });
    if (!res.ok) throw new Error('No preview');
    return URL.createObjectURL(await res.blob());
}

async function openCompare(file, result) {
    const dialog = openDialog('Compare before and after');
    const body = dialog.body;
    body.append(el('div', { class: 'progress' }));
    let before, after;
    try {
        before = await beforeUrl(file);
        after = result.blob && BROWSER_IMAGE.test(result.blob.type)
            ? URL.createObjectURL(result.blob)
            : `/api/preview/${encodeURIComponent(result.name)}?size=1400&t=${Date.now()}`;
    } catch {
        body.replaceChildren(el('div', { class: 'hint' }, 'A preview isn’t available for this file.'));
        return;
    }

    const imgBefore = el('img', { src: before, alt: 'Before', draggable: 'false' });
    const imgAfter = el('img', { src: after, alt: 'After', draggable: 'false' });
    const divider = el('div', { class: 'compare-divider' }, el('span', { class: 'compare-handle' }, icon('compare')));
    const stage = el('div', { class: 'compare-stage' }, imgBefore, el('div', { class: 'compare-after' }, imgAfter), divider,
        el('span', { class: 'compare-label left' }, `Before · ${formatBytes(file.size)}`),
        el('span', { class: 'compare-label right' }, `After · ${formatBytes(result.size)}`));
    const slider = el('input', { type: 'range', min: 0, max: 100, value: 50, 'aria-label': 'Before/after position' });
    const zoom = el('div', { class: 'segmented' },
        ...[['fit', 'Fit'], ['2', '200%'], ['4', '400%']].map(([v, l]) => {
            const b = el('button', { type: 'button', 'data-value': v }, l);
            b.addEventListener('click', () => setZoom(v));
            return b;
        }));
    const viewport = el('div', { class: 'compare-viewport' }, stage);
    const setPos = v => {
        stage.style.setProperty('--pos', `${v}%`);
        slider.value = v;
        setRangeFill(slider);
    };
    const setZoom = v => {
        stage.style.width = v === 'fit' ? '' : `${parseFloat(v) * 100}%`;
        stage.classList.toggle('zoomed', v !== 'fit');
        zoom.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.value === v));
        if (v !== 'fit') requestAnimationFrame(() => {
            viewport.scrollLeft = (viewport.scrollWidth - viewport.clientWidth) / 2;
            viewport.scrollTop = (viewport.scrollHeight - viewport.clientHeight) / 2;
        });
    };
    slider.addEventListener('input', () => setPos(slider.value));
    // Drag directly on the image
    let dragging = false;
    const fromPointer = e => {
        const r = stage.getBoundingClientRect();
        setPos(Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * 100));
    };
    stage.addEventListener('pointerdown', e => { dragging = true; stage.setPointerCapture(e.pointerId); fromPointer(e); });
    stage.addEventListener('pointermove', e => dragging && fromPointer(e));
    stage.addEventListener('pointerup', () => { dragging = false; });

    body.replaceChildren(viewport, el('div', { class: 'compare-controls' }, slider, zoom));
    setPos(50);
    setZoom('fit');
    dialog.onClose = () => { [before, after].forEach(u => u.startsWith('blob:') && URL.revokeObjectURL(u)); };
}

// ---------- Dialog (Fluent ContentDialog) ----------
function openDialog(title, { wide = true } = {}) {
    const close = () => {
        overlay.classList.add('out');
        setTimeout(() => overlay.remove(), 160);
        document.removeEventListener('keydown', onKey);
        api_.onClose && api_.onClose();
        lastFocus?.focus?.();
    };
    const onKey = e => { if (e.key === 'Escape') close(); };
    const lastFocus = document.activeElement;
    const body = el('div', { class: 'dialog-body' });
    const closeBtn = el('button', { type: 'button', class: 'btn btn-subtle btn-icon', 'aria-label': 'Close' }, icon('close'));
    const footer = el('div', { class: 'dialog-footer' });
    const box = el('div', { class: `dialog ${wide ? 'wide' : ''}`, role: 'dialog', 'aria-modal': 'true', 'aria-label': title },
        el('div', { class: 'dialog-head' }, el('h2', {}, title), closeBtn), body, footer);
    const overlay = el('div', { class: 'dialog-overlay' }, box);
    overlay.addEventListener('mousedown', e => { if (e.target === overlay) close(); });
    closeBtn.addEventListener('click', close);
    document.addEventListener('keydown', onKey);
    document.body.append(overlay);
    closeBtn.focus();
    const api_ = { body, footer, box, close, onClose: null };
    return api_;
}

// ---------- Drop anywhere ----------
function initDropAnywhere() {
    const overlay = document.querySelector('#drop-overlay');
    let depth = 0;
    const hasFiles = e => [...(e.dataTransfer?.types || [])].includes('Files');
    window.addEventListener('dragenter', e => { if (!hasFiles(e)) return; depth++; overlay.hidden = false; document.body.classList.add('dragging'); });
    window.addEventListener('dragleave', () => { depth = Math.max(0, depth - 1); if (!depth) { overlay.hidden = true; document.body.classList.remove('dragging'); } });
    const reset = () => { depth = 0; overlay.hidden = true; document.body.classList.remove('dragging'); };
    window.addEventListener('drop', reset, true);
    window.addEventListener('dragend', reset, true);
    // Files dropped anywhere that isn't a tool's drop area: show suggestions on Home
    window.addEventListener('drop', e => {
        e.preventDefault();
        if (e.formatrHandled || !e.dataTransfer?.files?.length) return;
        location.hash = 'home';
        analyzeHomeFiles([...e.dataTransfer.files]);
    });
}

// ---------- Welcome tour (first launch) ----------
const WELCOME_KEY = 'formatr-welcomed';

function maybeShowWelcome(force = false) {
    if (!force && localStorage.getItem(WELCOME_KEY)) return;
    const steps = [
        { icon: 'upload', title: 'Drop files, get suggestions', text: 'Drop one file or a whole batch on Home, or anywhere in the window. FORMATR shows the tools that fit, with your files already filled in.' },
        { icon: 'file', title: 'Convert straight from Explorer', text: 'Right-click a file and choose “Convert with FORMATR” (on Windows 11, under “Show more options”). Search tools any time with Ctrl+K, and pin your favourites to Home.' },
        { icon: 'shield', title: 'Your files stay on this PC', text: 'Everything is converted locally. Results go to your output folder, which you can change in Settings.' },
    ];
    let i = 0;
    const dialog = openDialog('Welcome to FORMATR', { wide: false });
    dialog.box.classList.add('welcome');
    const next = el('button', { type: 'button', class: 'btn btn-accent' });
    const skip = el('button', { type: 'button', class: 'btn' }, 'Skip');
    const dots = el('div', { class: 'welcome-dots' }, ...steps.map(() => el('span')));
    const show = () => {
        const s = steps[i];
        dialog.body.replaceChildren(el('div', { class: 'welcome-step' },
            el('span', { class: 'welcome-icon' }, icon(s.icon, 'ic ic-lg')),
            el('h3', {}, s.title), el('p', {}, s.text)));
        dots.querySelectorAll('span').forEach((d, j) => d.classList.toggle('on', j === i));
        next.textContent = i === steps.length - 1 ? 'Get started' : 'Next';
        skip.hidden = i === steps.length - 1;
    };
    next.addEventListener('click', () => { if (i < steps.length - 1) { i++; show(); } else dialog.close(); });
    skip.addEventListener('click', () => dialog.close());
    dialog.footer.append(dots, skip, next);
    dialog.onClose = () => localStorage.setItem(WELCOME_KEY, '1');
    show();
    next.focus();
}
