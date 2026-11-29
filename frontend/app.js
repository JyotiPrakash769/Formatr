/* FORMATR front end — Windows 11 Fluent UI.
   Every tool is described once in TOOLS; category pages, Home suggestions and
   option pickers are all generated from it. */

const IS_DESKTOP = /QtWebEngine/i.test(navigator.userAgent);
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

// ---------- Tool registry ----------
const seg = (name, label, options, value) => ({ type: 'segmented', name, label, options, value: value ?? options[0][0] });
const sel = (name, label, options, value) => ({ type: 'select', name, label, options, value: value ?? options[0][0] });
const hidden = (name, value) => ({ type: 'hidden', name, value });
const ext = (file) => (file && file.name.includes('.') ? file.name.split('.').pop().toLowerCase() : '');
const opts = (...vals) => vals.map(v => [v, v.toUpperCase()]);

const TOOLS = [
    // Images
    {
        id: 'img-convert', cat: 'images', icon: 'image', title: 'Convert image',
        desc: 'Change the format of a photo or graphic, including HEIC and SVG.',
        accept: 'image/*,.heic,.heif,.svg,.tif,.tiff,.bmp,.ico', endpoint: '/api/convert/image',
        fields: [sel('target_format', 'Convert to', opts('PNG', 'JPG', 'WEBP', 'BMP', 'TIFF', 'GIF', 'ICO'))],
        smart: { convert_image: {} },
    },
    {
        id: 'img-compress', cat: 'images', icon: 'image', title: 'Compress to a size',
        desc: 'Shrink a picture until it fits under a file size. Saves as JPG.',
        accept: 'image/*,.heic,.heif,.svg', endpoint: '/api/compress/image',
        fields: [{ type: 'number', name: 'size_kb', label: 'Maximum size', value: 500, min: 1, unit: 'KB' }],
        smart: { compress_image: {} },
    },
    {
        id: 'img-resize', cat: 'images', icon: 'image', title: 'Resize',
        desc: 'Scale an image down while keeping its proportions.',
        accept: 'image/*', endpoint: '/api/resize/image', needsDims: true,
        fields: [{
            type: 'range', name: 'percentage', label: 'Scale', min: 1, max: 100, value: 50, show: v => `${v}%`,
            hint: (v, card) => card.dims
                ? `${card.dims.w} × ${card.dims.h}  →  ${Math.max(1, Math.round(card.dims.w * v / 100))} × ${Math.max(1, Math.round(card.dims.h * v / 100))} px`
                : 'Choose an image to preview the new size',
        }],
        smart: { resize_image: {} },
    },
    {
        id: 'img-to-doc', cat: 'images', icon: 'doc', title: 'Image to PDF or Word',
        desc: 'Place an image on a page as a PDF or DOCX document.',
        accept: 'image/*', endpoint: v => v.output === 'docx' ? '/api/convert/image-to-docx' : '/api/convert/image-to-pdf',
        fields: [
            seg('output', 'Create', [['pdf', 'PDF'], ['docx', 'Word (DOCX)']]),
            { type: 'range', name: 'percentage', label: 'Image scale', min: 10, max: 100, value: 100, show: v => `${v}%` },
        ],
        smart: { image_to_pdf: { output: 'pdf' }, image_to_docx: { output: 'docx' } },
    },

    // Documents
    {
        id: 'pdf-compress', cat: 'documents', icon: 'doc', title: 'Compress PDF',
        desc: 'Make a PDF smaller by recompressing the images inside it.',
        accept: '.pdf', endpoint: '/api/compress/pdf',
        fields: [seg('level', 'Optimise for', [['high', 'Smallest file'], ['medium', 'Balanced'], ['low', 'Best quality']], 'medium')],
        smart: { compress_pdf: {} },
    },
    {
        id: 'pdf-to-images', cat: 'documents', icon: 'image', title: 'PDF to images',
        desc: 'Save every page as a picture. Multi-page PDFs come out as a ZIP.',
        accept: '.pdf', endpoint: '/api/convert/pdf-to-image',
        fields: [seg('format', 'Image format', opts('png', 'jpg'))],
        smart: { pdf_to_image: {} },
    },
    {
        id: 'word-to-pdf', cat: 'documents', icon: 'doc', title: 'Word to PDF',
        desc: 'Turn a DOCX document into a PDF.',
        note: 'Needs Microsoft Word installed on this PC.',
        accept: '.docx', endpoint: '/api/convert/doc', fields: [hidden('target_format', 'pdf')],
        smart: { doc_to_pdf: {} },
    },
    {
        id: 'word-to-images', cat: 'documents', icon: 'image', title: 'Word to images',
        desc: 'Save each page of a DOCX document as a picture.',
        note: 'Needs Microsoft Word installed on this PC.',
        accept: '.docx', endpoint: '/api/convert/docx-to-image',
        fields: [seg('format', 'Image format', opts('png', 'jpg'))],
    },
    {
        id: 'extract-images', cat: 'documents', icon: 'image', title: 'Extract images',
        desc: 'Pull the pictures out of a Word file, or save PDF pages as images.',
        accept: '.pdf,.docx', endpoint: '/api/extract/images',
        smart: { extract_media_pdf: {}, extract_media_doc: {} },
    },
    {
        id: 'pptx-tools', cat: 'documents', icon: 'doc', title: 'PowerPoint tools',
        desc: 'Get the pictures, the text or a summary out of a PPTX deck.',
        accept: '.pptx',
        endpoint: v => ({ images: '/api/extract/pptx-images', text: '/api/extract/pptx-text', info: '/api/info/pptx' })[v.action],
        fields: [seg('action', 'Get', [['images', 'Images'], ['text', 'Text'], ['info', 'Summary']])],
        smart: { extract_pptx_images: { action: 'images' }, extract_pptx_text: { action: 'text' }, pptx_info: { action: 'info' } },
    },
    {
        id: 'md-to-pdf', cat: 'documents', icon: 'doc', title: 'Markdown to PDF',
        desc: 'Render a Markdown file as a clean, printable PDF.',
        accept: '.md,.markdown', endpoint: '/api/dev/md-to-pdf',
        smart: { md_to_pdf: {} },
    },
    {
        id: 'html-to-pdf', cat: 'documents', icon: 'doc', title: 'Web page to PDF',
        desc: 'Turn a saved HTML file into a PDF.',
        accept: '.html,.htm', endpoint: '/api/convert/html-to-pdf',
        smart: { html_to_pdf: {} },
    },

    // Data
    { id: 'csv-excel', cat: 'data', icon: 'table', title: 'CSV to Excel', desc: 'Open-ready XLSX with numbers kept as numbers.', accept: '.csv', endpoint: '/api/convert/csv-to-excel', smart: { csv_to_excel: {} } },
    { id: 'excel-csv', cat: 'data', icon: 'table', title: 'Excel to CSV', desc: 'Export the first sheet of an XLSX or XLS file.', accept: '.xlsx,.xls', endpoint: '/api/convert/excel-to-csv', smart: { excel_to_csv: {} } },
    { id: 'csv-json', cat: 'data', icon: 'table', title: 'CSV to JSON', desc: 'Each row becomes an object keyed by the header.', accept: '.csv', endpoint: '/api/convert/csv-to-json', smart: { csv_to_json: {} } },
    { id: 'excel-json', cat: 'data', icon: 'table', title: 'Excel to JSON', desc: 'Rows of the first sheet as a list of objects.', accept: '.xlsx,.xls', endpoint: '/api/convert/excel-to-json', smart: { excel_to_json: {} } },
    { id: 'json-csv', cat: 'data', icon: 'table', title: 'JSON to CSV', desc: 'Flatten a list of objects, like [{…}, {…}], into a table.', accept: '.json', endpoint: '/api/convert/json-to-csv', smart: { json_to_csv: {} } },
    { id: 'xls-xlsx', cat: 'data', icon: 'table', title: 'Upgrade XLS to XLSX', desc: 'Convert an old Excel 97–2003 workbook to the modern format.', accept: '.xls', endpoint: '/api/convert/xls-to-xlsx', smart: { xls_to_xlsx: {} } },

    // Developer
    {
        id: 'config-convert', cat: 'developer', icon: 'code', title: 'Convert config',
        desc: 'Switch a config file between JSON, YAML and XML.',
        accept: '.json,.yaml,.yml,.xml', endpoint: '/api/dev/convert-config',
        fields: [seg('target_format', 'Convert to', opts('json', 'yaml', 'xml'))],
        smart: { convert_config: {} },
    },
    {
        id: 'toml-convert', cat: 'developer', icon: 'code', title: 'Convert TOML',
        desc: 'Turn a TOML file into JSON or YAML.',
        accept: '.toml', endpoint: v => v.target === 'yaml' ? '/api/convert/toml-to-yaml' : '/api/convert/toml-to-json',
        fields: [seg('target', 'Convert to', opts('json', 'yaml'))],
        smart: { toml_to_json: { target: 'json' }, toml_to_yaml: { target: 'yaml' } },
    },
    {
        id: 'env-tools', cat: 'developer', icon: 'code', title: '.env tools',
        desc: 'Check a .env file, or convert it to and from JSON.',
        accept: '.env,.json,.txt',
        endpoint: v => ({ 'to-json': '/api/convert/env-to-json', validate: '/api/validate/env', 'from-json': '/api/convert/json-to-env' })[v.action],
        fields: [seg('action', 'Action', [['validate', 'Check'], ['to-json', '.env → JSON'], ['from-json', 'JSON → .env']])],
        smart: { validate_env: { action: 'validate' }, env_to_json: { action: 'to-json' } },
    },
    {
        id: 'code-format', cat: 'developer', icon: 'code', title: 'Format code',
        desc: 'Tidy up or minify JavaScript, CSS and HTML.',
        accept: '.js,.mjs,.cjs,.css,.html,.htm',
        endpoint: (v, file) => {
            const lang = { js: 'js', mjs: 'js', cjs: 'js', css: 'css', html: 'html', htm: 'html' }[ext(file)];
            if (!lang) throw new Error('Choose a .js, .css or .html file.');
            return `/api/format/${v.action}-${lang}`;
        },
        fields: [seg('action', 'Style', [['beautify', 'Beautify'], ['minify', 'Minify']])],
        smart: {
            beautify_js: { action: 'beautify' }, beautify_css: { action: 'beautify' }, beautify_html: { action: 'beautify' },
            minify_js: { action: 'minify' }, minify_css: { action: 'minify' }, minify_html: { action: 'minify' },
        },
    },
    {
        id: 'base64', cat: 'developer', icon: 'code', title: 'Base64',
        desc: 'Encode any file as Base64 text, or decode it back.',
        accept: '', endpoint: '/api/dev/base64',
        fields: [seg('action', 'Action', [['encode', 'Encode'], ['decode', 'Decode']])],
        smart: { base64_encode: { action: 'encode' }, base64_decode: { action: 'decode' } },
    },
    { id: 'translator', cat: 'developer', icon: 'code', title: 'Code translator (preview)', custom: 'translator' },

    // Audio
    {
        id: 'audio-convert', cat: 'audio', icon: 'music', title: 'Convert audio',
        desc: 'Change the format of a song, recording or voice note.',
        accept: 'audio/*,.m4a,.flac,.ogg', endpoint: '/api/convert/media',
        fields: [sel('target_format', 'Convert to', opts('mp3', 'wav', 'm4a', 'flac', 'ogg', 'aac'))],
        smart: { convert_audio: {} },
    },

    // Video
    {
        id: 'video-convert', cat: 'video', icon: 'video', title: 'Convert video',
        desc: 'Change the container or format of a video.',
        accept: 'video/*,.mkv,.mov,.avi,.flv', endpoint: '/api/convert/media',
        fields: [sel('target_format', 'Convert to', opts('mp4', 'mkv', 'webm', 'mov', 'avi'))],
        smart: { convert_video: {} },
    },
    {
        id: 'extract-audio', cat: 'video', icon: 'music', title: 'Extract audio',
        desc: 'Save just the soundtrack of a video.',
        accept: 'video/*,.mkv,.mov,.avi,.flv', endpoint: '/api/extract/audio',
        fields: [seg('format', 'Audio format', opts('mp3', 'wav', 'm4a', 'flac'))],
        smart: { extract_audio: {} },
    },
    {
        id: 'video-gif', cat: 'video', icon: 'image', title: 'Video to GIF',
        desc: 'Make a looping GIF with an optimised colour palette.',
        accept: 'video/*,.mkv,.mov,.avi,.flv', endpoint: '/api/convert/video-to-gif',
        fields: [
            seg('width', 'Width', [['320', '320 px'], ['480', '480 px'], ['640', '640 px'], ['720', '720 px']], '480'),
            { type: 'range', name: 'fps', label: 'Frames per second', min: 5, max: 30, value: 10, show: v => `${v} fps`, hint: v => v > 15 ? 'Smoother, but a much bigger file' : 'Good balance of size and smoothness' },
        ],
        smart: { video_to_gif: {} },
    },

    // Archives
    {
        id: 'archive-convert', cat: 'archives', icon: 'archive', title: 'Repack archive',
        desc: 'Switch between ZIP, TAR and TAR.GZ.',
        accept: '.zip,.tar,.gz,.tgz,.bz2,.xz', endpoint: '/api/convert/archive',
        fields: [seg('target_format', 'Convert to', [['zip', 'ZIP'], ['gztar', 'TAR.GZ'], ['tar', 'TAR']])],
        smart: { convert_archive: {} },
    },
    {
        id: '7z-zip', cat: 'archives', icon: 'archive', title: '7z to ZIP',
        desc: 'Repack a 7-Zip archive as a ZIP that opens anywhere.',
        accept: '.7z', endpoint: '/api/convert/7z-to-zip',
        smart: { '7z_to_zip': {} },
    },
];

// ---------- Helpers ----------
function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
        if (v == null || v === false) continue;
        if (k === 'class') node.className = v;
        else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
        else node.setAttribute(k, v === true ? '' : v);
    }
    for (const c of children.flat()) if (c != null) node.append(c.nodeType ? c : document.createTextNode(c));
    return node;
}

function icon(name, cls = 'ic') {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', cls);
    const use = document.createElementNS(ns, 'use');
    use.setAttribute('href', `#i-${name}`);
    svg.append(use);
    return svg;
}

function formatBytes(bytes) {
    if (!bytes) return '0 B';
    const units = ['B', 'KB', 'MB', 'GB'];
    const i = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
    return `${parseFloat((bytes / 1024 ** i).toFixed(i ? 1 : 0))} ${units[i]}`;
}

function timeAgo(ts) {
    const s = Math.round((Date.now() - ts) / 1000);
    if (s < 60) return 'Just now';
    if (s < 3600) return `${Math.floor(s / 60)} min ago`;
    if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
    return new Date(ts).toLocaleDateString();
}

function parseFilename(header) {
    if (!header) return null;
    let m = /filename\*=(?:utf-8|UTF-8)''([^;]+)/.exec(header);
    if (m) return decodeURIComponent(m[1]);
    m = /filename="?([^";]+)"?/i.exec(header);
    return m ? m[1].trim() : null;
}

function friendlyError(msg) {
    const m = String(msg || '');
    if (/ffmpeg/i.test(m)) return 'FFmpeg was not found, so audio and video can’t be converted.';
    if (/soffice|docx2pdf|word\.application|com_error|Invalid class string/i.test(m)) return 'This needs Microsoft Word (or LibreOffice) installed on this PC.';
    if (/Failed to fetch|NetworkError/i.test(m)) return 'Lost connection to the conversion engine. Try restarting FORMATR.';
    return m || 'Something went wrong.';
}

function toast(kind, text) {
    const t = el('div', { class: `toast ${kind}` }, icon(kind === 'error' ? 'error' : 'check'), el('div', {}, text));
    $('#toasts').append(t);
    setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 220); }, 3500);
}

async function revealFile(filename) {
    try {
        await fetch('/api/reveal', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ filename }),
        });
    } catch { toast('error', 'Couldn’t open the output folder.'); }
}

async function openOutputFolder() {
    try { await fetch('/api/open-output-folder', { method: 'POST' }); }
    catch { toast('error', 'Couldn’t open the output folder.'); }
}

function setRangeFill(input) {
    const pct = ((input.value - input.min) / (input.max - input.min)) * 100;
    input.style.setProperty('--fill', `${pct}%`);
}

// ---------- Recent conversions ----------
const RECENT_KEY = 'formatr-recent';
const getRecent = () => { try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch { return []; } };

function addRecent(name, toolTitle) {
    const list = getRecent().filter(r => r.name !== name);
    list.unshift({ name, tool: toolTitle, at: Date.now() });
    localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, 8)));
    renderRecent();
}

function renderRecent() {
    const box = $('#recent-list');
    const list = getRecent();
    box.replaceChildren();
    if (!list.length) {
        box.append(el('div', { class: 'empty' }, 'Files you convert will show up here.'));
        return;
    }
    for (const r of list) {
        box.append(el('div', { class: 'list-row' },
            icon('file'),
            el('div', { class: 'list-row-text' },
                el('div', { class: 'list-row-title', title: r.name }, r.name),
                el('div', { class: 'list-row-meta' }, `${r.tool} · ${timeAgo(r.at)}`)),
            IS_DESKTOP ? el('button', { class: 'btn btn-subtle', onclick: () => revealFile(r.name) }, icon('folder'), 'Show in folder') : null,
        ));
    }
}

// ---------- Tool cards ----------
function buildField(field, card) {
    if (field.type === 'hidden') { card.values[field.name] = field.value; return null; }
    card.values[field.name] = String(field.value);

    if (field.type === 'segmented') {
        const group = el('div', { class: 'segmented', role: 'radiogroup', 'aria-label': field.label });
        for (const [value, label] of field.options) {
            const b = el('button', { type: 'button', role: 'radio', 'data-value': value }, label);
            b.addEventListener('click', () => card.set(field.name, value));
            group.append(b);
        }
        card.syncers.push(() => $$('button', group).forEach(b => {
            const on = b.dataset.value === card.values[field.name];
            b.classList.toggle('on', on);
            b.setAttribute('aria-checked', on);
        }));
        return el('div', { class: 'field' }, el('div', { class: 'field-label' }, field.label), group);
    }

    if (field.type === 'select') {
        const s = el('select', { 'aria-label': field.label },
            field.options.map(([value, label]) => el('option', { value }, label)));
        s.addEventListener('change', () => card.set(field.name, s.value));
        card.syncers.push(() => { s.value = card.values[field.name]; });
        return el('div', { class: 'field' }, el('div', { class: 'field-label' }, field.label), el('div', { class: 'select-wrap' }, s));
    }

    if (field.type === 'number') {
        const input = el('input', { type: 'number', min: field.min, max: field.max, value: field.value, 'aria-label': field.label });
        input.addEventListener('input', () => { card.values[field.name] = input.value; });
        card.syncers.push(() => { input.value = card.values[field.name]; });
        return el('div', { class: 'field' }, el('div', { class: 'field-label' }, field.label),
            el('div', { class: 'number-wrap' }, input, field.unit ? el('span', {}, field.unit) : null));
    }

    if (field.type === 'range') {
        const out = el('output');
        const input = el('input', { type: 'range', min: field.min, max: field.max, step: field.step || 1, value: field.value, 'aria-label': field.label });
        const hint = field.hint ? el('div', { class: 'hint' }) : null;
        const sync = () => {
            input.value = card.values[field.name];
            out.textContent = field.show ? field.show(+input.value) : input.value;
            if (hint) hint.textContent = field.hint(+input.value, card);
            setRangeFill(input);
        };
        input.addEventListener('input', () => { card.values[field.name] = input.value; sync(); });
        card.syncers.push(sync);
        return el('div', { class: 'field' }, el('div', { class: 'field-label' }, field.label, out), input, hint);
    }
    return null;
}

function buildPicker(tool, card) {
    const input = el('input', { type: 'file', hidden: true, accept: tool.accept || null });
    const main = el('div', { class: 'picker-main' }, 'Choose a file');
    const sub = el('div', { class: 'picker-sub' }, 'or drop it here');
    const clear = el('button', { type: 'button', class: 'btn btn-subtle btn-icon', title: 'Remove file', 'aria-label': 'Remove file', hidden: true }, icon('close'));
    const picker = el('div', { class: 'picker', tabindex: 0, role: 'button', 'aria-label': `Choose a file for ${tool.title}` },
        input, icon('upload'), el('div', { class: 'picker-text' }, main, sub), clear);

    picker.addEventListener('click', e => { if (!clear.contains(e.target)) input.click(); });
    picker.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    input.addEventListener('change', () => input.files[0] && card.setFile(input.files[0]));
    clear.addEventListener('click', () => { input.value = ''; card.setFile(null); });
    picker.addEventListener('dragover', e => { e.preventDefault(); picker.classList.add('drag'); });
    picker.addEventListener('dragleave', () => picker.classList.remove('drag'));
    picker.addEventListener('drop', e => {
        e.preventDefault();
        picker.classList.remove('drag');
        if (e.dataTransfer.files[0]) card.setFile(e.dataTransfer.files[0]);
    });

    card.syncers.push(() => {
        const f = card.file;
        picker.classList.toggle('has-file', !!f);
        picker.querySelector('use').setAttribute('href', f ? '#i-file' : '#i-upload');
        main.textContent = f ? f.name : 'Choose a file';
        main.title = f ? f.name : '';
        sub.textContent = f ? formatBytes(f.size) : 'or drop it here';
        clear.hidden = !f;
    });
    return picker;
}

function buildToolCard(tool, { file = null, preset = {} } = {}) {
    if (tool.custom === 'translator') return buildTranslatorCard(tool);

    const card = { tool, file: null, dims: null, values: {}, syncers: [] };
    card.sync = () => card.syncers.forEach(fn => fn());
    card.set = (name, value) => { card.values[name] = String(value); card.sync(); };
    card.setFile = f => {
        card.file = f;
        card.dims = null;
        status.replaceChildren();
        run.disabled = !f;
        if (f && tool.needsDims && f.type.startsWith('image/')) {
            const img = new Image();
            img.onload = () => { card.dims = { w: img.naturalWidth, h: img.naturalHeight }; URL.revokeObjectURL(img.src); card.sync(); };
            img.src = URL.createObjectURL(f);
        }
        card.sync();
    };

    const fields = (tool.fields || []).map(f => buildField(f, card)).filter(Boolean);
    const status = el('div', { class: 'tool-status', 'aria-live': 'polite' });
    const run = el('button', { type: 'button', class: 'btn btn-accent', disabled: true }, 'Convert');
    run.addEventListener('click', () => runTool(card, run, status));

    const node = el('article', { class: 'card tool', 'data-tool': tool.id },
        el('div', { class: 'tool-head' },
            el('span', { class: 'tool-icon' }, icon(tool.icon)),
            el('div', {}, el('div', { class: 'tool-title' }, tool.title), el('div', { class: 'tool-desc' }, tool.desc))),
        buildPicker(tool, card),
        fields,
        tool.note ? el('div', { class: 'tool-note' }, tool.note) : null,
        status,
        el('div', { class: 'tool-actions' }, run),
    );

    Object.entries(preset).forEach(([k, v]) => { card.values[k] = String(v); });
    card.sync();
    if (file) card.setFile(file);
    return node;
}

async function runTool(card, run, status) {
    const { tool, file } = card;
    if (!file) return;

    let url;
    try {
        url = typeof tool.endpoint === 'function' ? tool.endpoint(card.values, file) : tool.endpoint;
    } catch (e) {
        showResult(status, 'error', e.message);
        return;
    }

    const form = new FormData();
    form.append('file', file);
    for (const [k, v] of Object.entries(card.values)) form.append(k, v);

    run.disabled = true;
    run.textContent = 'Converting…';
    status.replaceChildren(el('div', { class: 'progress', role: 'progressbar', 'aria-label': 'Converting' }));

    try {
        const res = await fetch(url, { method: 'POST', body: form });
        if (!res.ok) {
            let msg = `Request failed (${res.status})`;
            try {
                const err = await res.json();
                msg = err.error || (Array.isArray(err.detail) ? err.detail.map(d => d.msg).join(', ') : err.detail) || msg;
            } catch { /* not JSON */ }
            throw new Error(msg);
        }

        const name = parseFilename(res.headers.get('content-disposition'));
        if (!name) {
            // Endpoints like "Check .env" or "PowerPoint summary" answer with data, not a file
            const data = await res.json().catch(() => null);
            showResult(status, 'success', 'Done', data ? el('pre', { class: 'hint mono', style: 'white-space:pre-wrap;margin:4px 0 0' }, JSON.stringify(data, null, 2)) : null);
            return;
        }

        const blob = await res.blob();
        if (!IS_DESKTOP) {
            const a = el('a', { href: URL.createObjectURL(blob), download: name });
            document.body.append(a);
            a.click();
            a.remove();
        }
        addRecent(name, tool.title);
        showResult(status, 'success', `Saved ${name}`, `${formatBytes(blob.size)} · in your FORMATR_Output folder`,
            IS_DESKTOP ? el('button', { class: 'btn', onclick: () => revealFile(name) }, icon('folder'), 'Show in folder') : null);
        toast('success', `${tool.title}: saved ${name}`);
    } catch (e) {
        showResult(status, 'error', 'Couldn’t convert this file', friendlyError(e.message));
    } finally {
        run.disabled = !card.file;
        run.textContent = 'Convert';
    }
}

function showResult(status, kind, title, ...extra) {
    status.replaceChildren(el('div', { class: `infobar ${kind}`, role: kind === 'error' ? 'alert' : 'status' },
        icon(kind === 'error' ? 'error' : 'check'),
        el('div', { class: 'infobar-body' },
            el('div', { class: 'infobar-title' }, title),
            ...extra.filter(Boolean).map(x => typeof x === 'string' ? el('div', { class: 'infobar-msg' }, x) : x))));
}

function buildTranslatorCard(tool) {
    const langs = [['java', 'Java'], ['python', 'Python'], ['javascript', 'JavaScript'], ['cpp', 'C++']];
    const from = el('select', { 'aria-label': 'From language' }, langs.map(([v, l]) => el('option', { value: v }, l)));
    const to = el('select', { 'aria-label': 'To language' }, langs.map(([v, l]) => el('option', { value: v }, l)));
    to.value = 'python';
    const input = el('textarea', { placeholder: 'Paste code here', 'aria-label': 'Source code', spellcheck: 'false' });
    const output = el('textarea', { readonly: true, placeholder: 'Result', 'aria-label': 'Translated code', spellcheck: 'false' });
    const run = el('button', { type: 'button', class: 'btn btn-accent' }, 'Translate');

    run.addEventListener('click', async () => {
        if (!input.value.trim()) { toast('error', 'Paste some code first.'); return; }
        run.disabled = true;
        try {
            const res = await fetch('/api/dev/translate', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ source_lang: from.value, target_lang: to.value, code: input.value }),
            });
            const data = await res.json();
            output.value = res.ok ? data.result : `Error: ${data.error}`;
        } catch (e) {
            output.value = friendlyError(e.message);
        } finally { run.disabled = false; }
    });

    return el('article', { class: 'card tool', 'data-tool': tool.id, style: 'grid-column: 1 / -1' },
        el('div', { class: 'tool-head' },
            el('span', { class: 'tool-icon' }, icon(tool.icon)),
            el('div', {},
                el('div', { class: 'tool-title' }, tool.title),
                el('div', { class: 'tool-desc' }, 'Swaps a few common keywords, such as print statements, between languages. It does not truly translate programs yet.'))),
        el('div', { style: 'display:flex;gap:8px;align-items:center' },
            el('div', { class: 'select-wrap', style: 'flex:1' }, from), el('span', { class: 'hint' }, '→'), el('div', { class: 'select-wrap', style: 'flex:1' }, to)),
        el('div', { style: 'display:grid;grid-template-columns:1fr 1fr;gap:8px' }, input, output),
        el('div', { class: 'tool-actions' }, run));
}

// ---------- Pages & navigation ----------
const PAGES = ['home', 'images', 'documents', 'data', 'developer', 'audio', 'video', 'archives', 'settings'];

function showPage(page) {
    if (!PAGES.includes(page)) page = 'home';
    $$('.page').forEach(p => { p.hidden = p.id !== `page-${page}`; });
    $$('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.page === page));
    $('#content').scrollTop = 0;
    if (page === 'home') renderRecent();
}

function renderCategoryPages() {
    for (const grid of $$('.tool-grid[data-category]')) {
        grid.replaceChildren(...TOOLS.filter(t => t.cat === grid.dataset.category).map(t => buildToolCard(t)));
    }
}

// ---------- Home: analyze a dropped file ----------
async function analyzeHomeFile(file) {
    $('#home-file-name').textContent = file.name;
    $('#home-file-meta').textContent = formatBytes(file.size);
    $('#home-drop').hidden = true;
    $('#home-detected').hidden = false;
    const grid = $('#home-tools');
    grid.replaceChildren(el('div', { class: 'progress' }));

    let actions = [];
    try {
        const res = await fetch('/api/analyze', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ filename: file.name }),
        });
        const data = await res.json();
        actions = data.actions || [];
        if (data.category) $('#home-file-meta').textContent = `${formatBytes(file.size)} · ${data.category}`;
    } catch { /* falls through to "no tools" */ }

    const seen = new Set();
    const cards = [];
    for (const a of actions) {
        const tool = TOOLS.find(t => t.smart && a.id in t.smart);
        if (!tool || seen.has(tool.id)) continue;
        seen.add(tool.id);
        cards.push(buildToolCard(tool, { file, preset: tool.smart[a.id] }));
    }
    grid.replaceChildren(...(cards.length ? cards
        : [el('div', { class: 'card empty', style: 'grid-column:1/-1' }, 'FORMATR doesn’t have a tool for this kind of file yet.')]));
}

function resetHome() {
    $('#home-file').value = '';
    $('#home-drop').hidden = false;
    $('#home-detected').hidden = true;
    $('#home-tools').replaceChildren();
}

function initHome() {
    const drop = $('#home-drop');
    const input = $('#home-file');
    drop.addEventListener('click', () => input.click());
    drop.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    input.addEventListener('change', () => input.files[0] && analyzeHomeFile(input.files[0]));
    drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('drag'); });
    drop.addEventListener('dragleave', () => drop.classList.remove('drag'));
    drop.addEventListener('drop', e => {
        e.preventDefault();
        drop.classList.remove('drag');
        if (e.dataTransfer.files[0]) analyzeHomeFile(e.dataTransfer.files[0]);
    });
    $('#home-reset').addEventListener('click', resetHome);
}

// Stop files dropped outside a drop target from navigating the window away
window.addEventListener('dragover', e => e.preventDefault());
window.addEventListener('drop', e => e.preventDefault());

// ---------- Theme ----------
const THEME_KEY = 'formatr-theme';
const darkQuery = window.matchMedia('(prefers-color-scheme: dark)');

function applyTheme() {
    const choice = localStorage.getItem(THEME_KEY) || 'system';
    const dark = choice === 'dark' || (choice === 'system' && darkQuery.matches);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    $$('#theme-picker button').forEach(b => {
        const on = b.dataset.value === choice;
        b.classList.toggle('on', on);
        b.setAttribute('aria-checked', on);
    });
}

// ---------- Engine status ----------
async function checkHealth() {
    const box = $('#engine-status');
    try {
        const data = await (await fetch('/api/status')).json();
        box.className = 'engine-status online';
        box.querySelector('.label').textContent = 'Engine online';
        if (data.output_dir) $('#output-dir').textContent = data.output_dir;
        if (data.version) $('#app-version').textContent = data.version;
    } catch {
        box.className = 'engine-status offline';
        box.querySelector('.label').textContent = 'Engine offline';
    }
}

// ---------- Init ----------
function init() {
    renderCategoryPages();
    initHome();

    $$('.nav-item').forEach(b => b.addEventListener('click', () => { location.hash = b.dataset.page; }));
    window.addEventListener('hashchange', () => showPage(location.hash.slice(1)));
    showPage(location.hash.slice(1) || 'home');

    const app = $('#app');
    app.classList.toggle('nav-collapsed', localStorage.getItem('formatr-nav') === 'collapsed');
    $('#nav-toggle').addEventListener('click', () => {
        const collapsed = app.classList.toggle('nav-collapsed');
        localStorage.setItem('formatr-nav', collapsed ? 'collapsed' : 'open');
    });

    $$('#theme-picker button').forEach(b => b.addEventListener('click', () => {
        localStorage.setItem(THEME_KEY, b.dataset.value);
        applyTheme();
    }));
    darkQuery.addEventListener('change', applyTheme);
    applyTheme();

    $('#settings-open-folder').addEventListener('click', openOutputFolder);
    $('#settings-clear-recent').addEventListener('click', () => {
        localStorage.removeItem(RECENT_KEY);
        renderRecent();
        toast('success', 'Recent list cleared');
    });

    renderRecent();
    checkHealth();
    setInterval(checkHealth, 5000);
}

init();
