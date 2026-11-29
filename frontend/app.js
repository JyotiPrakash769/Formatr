/* FORMATR front end — Windows 11 Fluent UI.
   Every tool is described once in TOOLS; category pages, Home suggestions and
   option pickers are all generated from it. */

let IS_DESKTOP = false;      // set from /api/status: true inside the FORMATR window
let APP_VERSION = '';
let CAPS = { word: true, libreoffice: false, ffmpeg: true };
const REPO = 'JyotiPrakash769/Formatr';
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

// All API calls go through here: state-changing requests carry the header the
// server requires, which stops other websites from driving FORMATR.
function api(url, options = {}) {
    const headers = new Headers(options.headers || {});
    if ((options.method || 'GET').toUpperCase() !== 'GET') headers.set('X-Formatr', '1');
    return fetch(url, { ...options, headers });
}
const postJSON = (url, body) => api(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

// ---------- Tool registry ----------
const seg = (name, label, options, value) => ({ type: 'segmented', name, label, options, value: value ?? options[0][0] });
const sel = (name, label, options, value) => ({ type: 'select', name, label, options, value: value ?? options[0][0] });
const hidden = (name, value) => ({ type: 'hidden', name, value });
const ext = (file) => (file && file.name.includes('.') ? file.name.split('.').pop().toLowerCase() : '');
const opts = (...vals) => vals.map(v => [v, v.toUpperCase()]);

const IMG = 'image/*,.heic,.heif,.avif,.svg,.tif,.tiff,.bmp,.ico,.psd,.cr2,.cr3,.nef,.arw,.dng,.orf,.rw2,.raf,.pef,.srw';
const VID = 'video/*,.mkv,.mov,.avi,.flv,.wmv,.mpg,.3gp,.ts';
const AUD = 'audio/*,.m4a,.flac,.ogg,.opus,.wma,.aac';
const txt = (name, label, placeholder, value = '', type = 'text') => ({ type, name, label, placeholder, value });

const TOOLS = [
    // Universal
    {
        id: 'convert', cat: 'convert', icon: 'refresh', title: 'Convert to anything',
        desc: 'Drop any file and pick what it should become. FORMATR finds the route, even across several steps.',
        accept: '', custom: 'convert', long: true,
    },

    // Images
    {
        id: 'img-convert', compare: true, cat: 'images', icon: 'image', title: 'Convert image',
        desc: 'Change the format of a photo or graphic, including HEIC, AVIF, SVG, PSD and camera RAW.',
        accept: IMG, fields: [sel('target_format', 'Convert to', opts('PNG', 'JPG', 'WEBP', 'AVIF', 'BMP', 'TIFF', 'GIF', 'ICO'))],
    },
    {
        id: 'img-compress', compare: true, cat: 'images', icon: 'image', title: 'Compress to a size',
        desc: 'Shrink a picture until it fits under a file size. Saves as JPG.',
        accept: IMG, fields: [{ type: 'number', name: 'size_kb', label: 'Maximum size', value: 500, min: 1, unit: 'KB' }],
    },
    {
        id: 'img-resize', compare: true, cat: 'images', icon: 'image', title: 'Resize', needsDims: true,
        desc: 'Scale an image down while keeping its proportions.', accept: IMG,
        fields: [{
            type: 'range', name: 'percentage', label: 'Scale', min: 1, max: 100, value: 50, show: v => `${v}%`,
            hint: (v, card) => card.dims
                ? `${card.dims.w} × ${card.dims.h}  →  ${Math.max(1, Math.round(card.dims.w * v / 100))} × ${Math.max(1, Math.round(card.dims.h * v / 100))} px`
                : 'Choose an image to preview the new size',
        }],
    },
    {
        id: 'img-strip', compare: true, cat: 'images', icon: 'shield', title: 'Remove hidden photo data',
        desc: 'Delete location (GPS), camera and date details before you share a photo.', accept: IMG,
    },
    {
        id: 'img-to-doc', cat: 'images', icon: 'doc', title: 'Image to PDF or Word',
        desc: 'Place an image on a page as a PDF or DOCX document.', accept: IMG,
        fields: [
            seg('output', 'Create', [['pdf', 'PDF'], ['docx', 'Word (DOCX)']]),
            { type: 'range', name: 'percentage', label: 'Image scale', min: 10, max: 100, value: 100, show: v => `${v}%` },
        ],
    },

    // PDF toolkit
    { id: 'pdf-merge', cat: 'pdf', icon: 'doc', title: 'Merge PDFs', multi: true, verb: 'Merge', desc: 'Combine PDFs and images into one PDF, in the order you add them.', accept: '.pdf,' + IMG, fields: [txt('name', 'File name', 'merged', 'merged')] },
    {
        id: 'pdf-split', cat: 'pdf', icon: 'doc', title: 'Split PDF', desc: 'Save every page separately, or split into ranges.', accept: '.pdf',
        fields: [seg('mode', 'Split', [['every', 'Every page'], ['ranges', 'By ranges']]), txt('ranges', 'Ranges (for “By ranges”)', 'e.g. 1-3; 4-6; 7-')],
    },
    { id: 'pdf-compress', compare: true, cat: 'pdf', icon: 'doc', title: 'Compress PDF', desc: 'Make a PDF smaller by recompressing the images inside it.', accept: '.pdf',
        fields: [seg('level', 'Optimise for', [['high', 'Smallest file'], ['medium', 'Balanced'], ['low', 'Best quality']], 'medium')] },
    {
        id: 'pdf-rotate', cat: 'pdf', icon: 'refresh', title: 'Rotate pages', desc: 'Turn all pages, or just some of them.', accept: '.pdf',
        fields: [seg('angle', 'Turn', [['90', '90° right'], ['180', '180°'], ['270', '90° left']]), txt('pages', 'Pages', 'all, odd, even or e.g. 1-3, 5', 'all')],
    },
    { id: 'pdf-pages', cat: 'pdf', icon: 'doc', title: 'Reorder or delete pages', desc: 'List the pages to keep, in the order you want them.', accept: '.pdf',
        fields: [txt('pages', 'Pages to keep', 'e.g. 3, 1-2, 5-')] },
    {
        id: 'pdf-number', cat: 'pdf', icon: 'doc', title: 'Add page numbers', desc: 'Number every page, in any corner.', accept: '.pdf',
        fields: [
            sel('position', 'Position', [['bottom-center', 'Bottom centre'], ['bottom-right', 'Bottom right'], ['bottom-left', 'Bottom left'], ['top-center', 'Top centre'], ['top-right', 'Top right']]),
            seg('format', 'Style', [['{n}', '1'], ['Page {n}', 'Page 1'], ['Page {n} of {total}', 'Page 1 of 9']]),
        ],
    },
    { id: 'pdf-watermark', cat: 'pdf', icon: 'doc', title: 'Watermark', desc: 'Stamp text like CONFIDENTIAL or DRAFT across every page.', accept: '.pdf',
        fields: [txt('text', 'Text', 'CONFIDENTIAL', 'CONFIDENTIAL'), { type: 'range', name: 'opacity', label: 'Strength', min: 5, max: 60, value: 15, show: v => `${v}%` }] },
    { id: 'pdf-protect', cat: 'pdf', icon: 'key', title: 'Add a password', desc: 'Lock a PDF with strong AES-256 encryption.', accept: '.pdf',
        fields: [txt('password', 'Password', 'At least 4 characters', '', 'password')] },
    { id: 'pdf-unlock', cat: 'pdf', icon: 'key', title: 'Remove a password', desc: 'Save an unlocked copy of a PDF whose password you know.', accept: '.pdf',
        fields: [txt('password', 'Password', 'The current password', '', 'password')] },
    { id: 'pdf-to-word', cat: 'pdf', icon: 'doc', title: 'PDF to Word', desc: 'Turn a PDF into an editable DOCX.', accept: '.pdf' },
    { id: 'pdf-to-text', cat: 'pdf', icon: 'doc', title: 'PDF to text', long: true, desc: 'Get the text out of a PDF. Scanned pages are read with text recognition.', accept: '.pdf' },
    { id: 'pdf-to-images', cat: 'pdf', icon: 'image', title: 'PDF to images', desc: 'Save every page as a picture. Multi-page PDFs come out as a ZIP.', accept: '.pdf',
        fields: [seg('format', 'Image format', opts('png', 'jpg'))] },

    // Documents
    { id: 'office-to-pdf', cat: 'documents', icon: 'doc', title: 'Office to PDF', needs: 'office', desc: 'Word, Excel, PowerPoint, OpenDocument and RTF files to PDF.',
        note: 'Uses Microsoft Office, or LibreOffice if Office isn’t installed.', accept: '.docx,.doc,.rtf,.odt,.xlsx,.xls,.ods,.pptx,.ppt,.odp,.txt' },
    { id: 'ocr', cat: 'documents', icon: 'doc', title: 'Text recognition (OCR)', long: true, desc: 'Read the text in photos, screenshots and scanned PDFs, using Windows’ built-in OCR.',
        accept: '.pdf,' + IMG, fields: [seg('output', 'Create', [['txt', 'Text file'], ['pdf', 'Searchable PDF']])] },
    { id: 'ebook-to-pdf', cat: 'documents', icon: 'doc', title: 'E-book to PDF', desc: 'EPUB, MOBI, FB2, CBZ comics and XPS to PDF.', accept: '.epub,.mobi,.fb2,.cbz,.xps' },
    { id: 'word-to-images', cat: 'documents', icon: 'image', title: 'Word to images', needs: 'office', desc: 'Save each page of a document as a picture.', accept: '.docx,.doc,.rtf,.odt',
        fields: [seg('format', 'Image format', opts('png', 'jpg'))] },
    { id: 'extract-images', cat: 'documents', icon: 'image', title: 'Extract images', desc: 'Pull the pictures out of a Word file, or save PDF pages as images.', accept: '.pdf,.docx' },
    { id: 'pptx-tools', cat: 'documents', icon: 'doc', title: 'PowerPoint tools', desc: 'Get the pictures, the text or a summary out of a PPTX deck.', accept: '.pptx',
        fields: [seg('action', 'Get', [['images', 'Images'], ['text', 'Text'], ['info', 'Summary']])] },
    { id: 'md-to-pdf', cat: 'documents', icon: 'doc', title: 'Markdown to PDF', desc: 'Render a Markdown file as a clean, printable PDF.', accept: '.md,.markdown' },
    { id: 'html-to-pdf', cat: 'documents', icon: 'doc', title: 'Web page to PDF', desc: 'Turn a saved HTML file into a PDF.', accept: '.html,.htm' },

    // Data
    { id: 'csv-excel', cat: 'data', icon: 'table', title: 'CSV to Excel', desc: 'Open-ready XLSX with numbers kept as numbers.', accept: '.csv' },
    { id: 'excel-csv', cat: 'data', icon: 'table', title: 'Excel to CSV', desc: 'Export one sheet, or every sheet as separate CSVs.', accept: '.xlsx,.xls',
        fields: [seg('sheets', 'Sheets', [['first', 'First sheet'], ['all', 'All sheets']])] },
    { id: 'csv-json', cat: 'data', icon: 'table', title: 'CSV to JSON', desc: 'Each row becomes an object keyed by the header.', accept: '.csv' },
    { id: 'excel-json', cat: 'data', icon: 'table', title: 'Excel to JSON', desc: 'Rows as a list of objects, for one sheet or all of them.', accept: '.xlsx,.xls',
        fields: [seg('sheets', 'Sheets', [['first', 'First sheet'], ['all', 'All sheets']])] },
    { id: 'json-csv', cat: 'data', icon: 'table', title: 'JSON to CSV', desc: 'Flatten a list of objects, like [{…}, {…}], into a table.', accept: '.json' },
    { id: 'sqlite-export', cat: 'data', icon: 'table', title: 'Export a database', desc: 'Every table of a SQLite database to Excel (one sheet each) or CSV.', accept: '.sqlite,.sqlite3,.db,.db3',
        fields: [seg('format', 'Export to', [['xlsx', 'Excel'], ['csv', 'CSV']])] },
    { id: 'xls-xlsx', cat: 'data', icon: 'table', title: 'Upgrade XLS to XLSX', desc: 'Convert an old Excel 97–2003 workbook to the modern format.', accept: '.xls' },

    // Developer
    { id: 'config-convert', cat: 'developer', icon: 'code', title: 'Convert config', desc: 'Switch a config file between JSON, YAML and XML.', accept: '.json,.yaml,.yml,.xml',
        fields: [seg('target_format', 'Convert to', opts('json', 'yaml', 'xml'))] },
    { id: 'toml-convert', cat: 'developer', icon: 'code', title: 'Convert TOML', desc: 'Turn a TOML file into JSON or YAML.', accept: '.toml', fields: [seg('target', 'Convert to', opts('json', 'yaml'))] },
    { id: 'env-tools', cat: 'developer', icon: 'code', title: '.env tools', desc: 'Check a .env file, or convert it to and from JSON.', accept: '.env,.json,.txt',
        fields: [seg('action', 'Action', [['validate', 'Check'], ['to-json', '.env → JSON'], ['from-json', 'JSON → .env']])] },
    { id: 'code-format', cat: 'developer', icon: 'code', title: 'Format code', desc: 'Tidy up or minify JavaScript, CSS and HTML.', accept: '.js,.mjs,.cjs,.css,.html,.htm',
        fields: [seg('action', 'Style', [['beautify', 'Beautify'], ['minify', 'Minify']])] },
    { id: 'base64', cat: 'developer', icon: 'code', title: 'Base64', desc: 'Encode any file as Base64 text, or decode it back.', accept: '',
        fields: [seg('action', 'Action', [['encode', 'Encode'], ['decode', 'Decode']])] },
    { id: 'translator', cat: 'developer', icon: 'code', title: 'Code translator', custom: 'translator' },

    // Audio
    { id: 'audio-convert', cat: 'audio', icon: 'music', title: 'Convert audio', long: true, desc: 'Change the format of a song, recording or voice note.', accept: AUD,
        fields: [sel('target_format', 'Convert to', opts('mp3', 'wav', 'm4a', 'flac', 'ogg', 'opus', 'aac'))] },
    { id: 'audio-trim', cat: 'audio', icon: 'music', title: 'Trim audio', long: true, desc: 'Keep just the part you want. Leave a box empty to keep the start or end.', accept: AUD + ',' + VID,
        fields: [txt('start', 'Start', 'e.g. 0:15'), txt('end', 'End', 'e.g. 1:30')] },
    { id: 'audio-normalize', cat: 'audio', icon: 'music', title: 'Even out volume', long: true, desc: 'Make quiet or loud recordings a consistent, comfortable level (−16 LUFS).', accept: AUD + ',' + VID },
    { id: 'audio-bitrate', cat: 'audio', icon: 'music', title: 'Change audio quality', long: true, desc: 'Re-encode as MP3 at a chosen bitrate: smaller files or better sound.', accept: AUD + ',' + VID,
        fields: [seg('bitrate', 'Quality', [['64', '64 kbps · voice'], ['128', '128 kbps'], ['192', '192 kbps'], ['320', '320 kbps · best']], '128')] },
    { id: 'audio-silence', cat: 'audio', icon: 'music', title: 'Remove silence', long: true, desc: 'Cut out the quiet gaps in lectures, podcasts and voice notes.', accept: AUD,
        fields: [seg('threshold', 'Treat as silence', [['-55', 'Very quiet only'], ['-45', 'Quiet'], ['-35', 'Soft sounds too']], '-45')] },

    // Video
    { id: 'video-compress', compare: false, cat: 'video', icon: 'video', title: 'Compress video to a size', long: true, desc: 'Fit a video under a size limit for WhatsApp, Discord or email.', accept: VID,
        fields: [seg('target_mb', 'Fit under', [['10', '10 MB · Discord'], ['16', '16 MB · WhatsApp'], ['25', '25 MB · email'], ['50', '50 MB']], '16')] },
    { id: 'video-trim', cat: 'video', icon: 'video', title: 'Trim video', long: true, desc: 'Keep just the part you want. Leave a box empty to keep the start or end.', accept: VID,
        fields: [txt('start', 'Start', 'e.g. 0:05'), txt('end', 'End', 'e.g. 1:20'), seg('mode', 'Cut', [['precise', 'Exact (re-encode)'], ['fast', 'Instant (nearest keyframe)']])] },
    { id: 'video-resize', cat: 'video', icon: 'video', title: 'Change resolution', long: true, desc: 'Scale a video down to a standard size.', accept: VID,
        fields: [seg('height', 'Resolution', [['480', '480p'], ['720', '720p'], ['1080', '1080p']], '720')] },
    { id: 'video-convert', cat: 'video', icon: 'video', title: 'Convert video', long: true, desc: 'Change the container or format of a video.', accept: VID,
        fields: [sel('target_format', 'Convert to', opts('mp4', 'mkv', 'webm', 'mov', 'avi'))] },
    { id: 'extract-audio', cat: 'video', icon: 'music', title: 'Extract audio', long: true, desc: 'Save just the soundtrack of a video.', accept: VID,
        fields: [seg('format', 'Audio format', opts('mp3', 'wav', 'm4a', 'flac'))] },
    { id: 'video-gif', cat: 'video', icon: 'image', title: 'Video to GIF', long: true, desc: 'Make a looping GIF with an optimised colour palette.', accept: VID,
        fields: [
            seg('width', 'Width', [['320', '320 px'], ['480', '480 px'], ['640', '640 px'], ['720', '720 px']], '480'),
            { type: 'range', name: 'fps', label: 'Frames per second', min: 5, max: 30, value: 10, show: v => `${v} fps`, hint: v => v > 15 ? 'Smoother, but a much bigger file' : 'Good balance of size and smoothness' },
        ] },
    { id: 'video-mute', cat: 'video', icon: 'video', title: 'Remove sound', long: true, desc: 'Strip the audio track without re-encoding the picture.', accept: VID },
    { id: 'video-frames', cat: 'video', icon: 'image', title: 'Save frames as images', long: true, desc: 'Grab a still every few seconds (as a ZIP).', accept: VID,
        fields: [seg('every', 'One frame every', [['0.5', '½ s'], ['1', '1 s'], ['5', '5 s'], ['10', '10 s']], '1'), seg('format', 'Format', opts('jpg', 'png'))] },
    { id: 'subtitles', cat: 'video', icon: 'doc', title: 'Convert subtitles', desc: 'Switch subtitles between SRT and WebVTT.', accept: '.srt,.vtt',
        fields: [seg('target', 'Convert to', [['vtt', 'WebVTT (.vtt)'], ['srt', 'SubRip (.srt)']])] },

    // Archives
    { id: 'archive-create', cat: 'archives', icon: 'archive', title: 'Create an archive', multi: true, verb: 'Pack', desc: 'Pack files into a ZIP, 7z or TAR.GZ, optionally with a password.', accept: '',
        fields: [seg('format', 'Type', [['zip', 'ZIP'], ['7z', '7z'], ['tar.gz', 'TAR.GZ']]), txt('name', 'File name', 'archive'), txt('password', 'Password (optional)', 'Leave empty for none', '', 'password')] },
    { id: 'archive-extract', cat: 'archives', icon: 'archive', title: 'Extract any archive', desc: 'Open ZIP, 7z, RAR, TAR and GZ archives into a ZIP that works anywhere.', accept: '.zip,.7z,.rar,.tar,.gz,.tgz,.bz2,.xz',
        fields: [txt('password', 'Password (if it has one)', '', '', 'password')] },
    { id: 'archive-convert', cat: 'archives', icon: 'archive', title: 'Repack archive', desc: 'Switch between ZIP, TAR and TAR.GZ (RAR and 7z too).', accept: '.zip,.tar,.gz,.tgz,.bz2,.xz,.7z,.rar',
        fields: [seg('target_format', 'Convert to', [['zip', 'ZIP'], ['gztar', 'TAR.GZ'], ['tar', 'TAR']])] },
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
    if (/Expecting value|JSONDecodeError|Expecting property name|Unterminated string|Extra data/i.test(m)) return 'This file isn’t valid JSON.';
    if (/UnicodeDecodeError|codec can't decode/i.test(m)) return 'This file isn’t plain text (or isn’t UTF-8 encoded).';
    if (/Failed to fetch|NetworkError/i.test(m)) return 'Lost connection to the conversion engine. Try restarting FORMATR.';
    return m || 'Something went wrong.';
}

function toast(kind, text) {
    const t = el('div', { class: `toast ${kind}` }, icon(kind === 'error' ? 'error' : 'check'), el('div', {}, text));
    $('#toasts').append(t);
    setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 220); }, 3500);
}

async function revealFile(filename) {
    try { await postJSON('/api/reveal', { filename }); }
    catch { toast('error', 'Couldn’t open the output folder.'); }
}

async function openOutputFolder() {
    try { await api('/api/open-output-folder', { method: 'POST' }); }
    catch { toast('error', 'Couldn’t open the output folder.'); }
}

function sizeChange(before, after) {
    if (!before) return formatBytes(after);
    const pct = Math.round((after / before - 1) * 100);
    const word = pct < 0 ? `${-pct}% smaller` : pct > 0 ? `${pct}% larger` : 'same size';
    return `${formatBytes(before)} → ${formatBytes(after)} (${word})`;
}

const newJobId = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);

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
        box.append(emptyState('recent', 'No conversions yet', 'Files you convert will show up here.'));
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
    card.values[field.name] = String(field.value ?? '');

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

    if (field.type === 'text' || field.type === 'password') {
        const input = el('input', { type: field.type, value: field.value || '', placeholder: field.placeholder || '',
            'aria-label': field.label, autocomplete: 'off', spellcheck: 'false' });
        input.addEventListener('input', () => { card.values[field.name] = input.value; });
        card.syncers.push(() => { if (document.activeElement !== input) input.value = card.values[field.name] ?? ''; });
        return el('div', { class: 'field' }, el('div', { class: 'field-label' }, field.label), input);
    }
    return null;
}

function buildPicker(tool, card) {
    const input = el('input', { type: 'file', hidden: true, multiple: !tool.single, accept: tool.accept || null });
    const thumb = el('img', { class: 'picker-thumb', alt: '', hidden: true });
    const main = el('div', { class: 'picker-main' }, 'Choose files');
    const sub = el('div', { class: 'picker-sub' }, 'or drop them here');
    const clear = el('button', { type: 'button', class: 'btn btn-subtle btn-icon', title: 'Remove files', 'aria-label': 'Remove files', hidden: true }, icon('close'));
    let glyph = icon('upload');
    const picker = el('div', { class: 'picker', tabindex: 0, role: 'button', 'aria-label': `Choose files for ${tool.title}` },
        input, glyph, thumb, el('div', { class: 'picker-text' }, main, sub), clear);

    const choose = async () => {
        if (card.busy) return;
        const native = await pickNativeFiles(!tool.single, tool.accept);  // desktop: files used in place
        if (native === null) input.click();
        else if (native.length) card.setFiles(native);
    };
    picker.addEventListener('click', e => { if (!clear.contains(e.target)) choose(); });
    picker.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); } });
    input.addEventListener('change', () => input.files.length && card.setFiles([...input.files]));
    clear.addEventListener('click', () => { input.value = ''; card.setFiles([]); });
    picker.addEventListener('dragover', e => { e.preventDefault(); picker.classList.add('drag'); });
    picker.addEventListener('dragleave', () => picker.classList.remove('drag'));
    picker.addEventListener('drop', e => {
        e.preventDefault();
        e.formatrHandled = true;
        picker.classList.remove('drag');
        if (e.dataTransfer.files.length && !card.busy) withRealPaths([...e.dataTransfer.files]).then(card.setFiles);
    });

    let thumbUrl = null;
    card.syncers.push(() => {
        const files = card.files;
        const n = files.length;
        picker.classList.toggle('has-file', n > 0);
        const want = n ? 'file' : 'upload';
        if (glyph.dataset.icon !== want) { const g = icon(want); glyph.replaceWith(g); glyph = g; }
        main.textContent = n === 0 ? 'Choose files' : n === 1 ? files[0].name : `${n} files`;
        main.title = files.map(f => f.name).join('\n');
        sub.textContent = n === 0 ? 'or drop them here'
            : n === 1 ? formatBytes(files[0].size) + (card.dims ? ` · ${card.dims.w} × ${card.dims.h} px` : '')
            : `${formatBytes(files.reduce((s, f) => s + f.size, 0))} in total`;
        clear.hidden = n === 0;
        // Thumbnail preview for a single image
        const f0 = files[0];
        const showThumb = n === 1 && isImageFile(f0);
        const key = f0 ? (f0.path || f0.name) + f0.size : '';
        if (thumbUrl && (!showThumb || thumb.dataset.for !== key)) { URL.revokeObjectURL(thumbUrl); thumbUrl = null; thumb.removeAttribute('src'); }
        if (showThumb && !thumbUrl) {
            thumb.dataset.for = key;
            thumbUrl = 'pending';
            fileThumbUrl(f0).then(u => { if (thumb.dataset.for === key && u) { thumbUrl = u; thumb.src = u; } });
        }
        thumb.hidden = !showThumb;
        glyph.style.display = showThumb ? 'none' : '';
    });
    return picker;
}

function buildToolCard(tool, { files = [], preset = {} } = {}) {
    if (tool.custom === 'translator') return buildTranslatorCard(tool);
    if (tool.custom === 'convert') return buildConvertCard(tool, { files, preset });

    const card = { tool, files: [], dims: null, values: {}, syncers: [], busy: false, abort: null };
    card.sync = () => card.syncers.forEach(fn => fn());
    card.set = (name, value) => { card.values[name] = String(value); card.sync(); };
    card.setFiles = list => {
        card.files = list;
        card.dims = null;
        status.replaceChildren();
        updateRunState();
        const f = list[0];
        if (list.length === 1 && !f.path && (f.type || '').startsWith('image/')) {
            const img = new Image();
            img.onload = () => { card.dims = { w: img.naturalWidth, h: img.naturalHeight }; URL.revokeObjectURL(img.src); card.sync(); };
            img.src = URL.createObjectURL(f);
        }
        card.sync();
    };

    const fields = (tool.fields || []).map(f => buildField(f, card)).filter(Boolean);
    const status = el('div', { class: 'tool-status', 'aria-live': 'polite' });
    const run = el('button', { type: 'button', class: 'btn btn-accent' }, 'Convert');
    const cancel = el('button', { type: 'button', class: 'btn', hidden: true }, 'Cancel');
    run.addEventListener('click', () => runTool(card, run, cancel, status));
    cancel.addEventListener('click', () => card.abort && card.abort());

    // Office tools: explain up front when neither Office nor LibreOffice is installed
    const missing = tool.needs === 'office' && !CAPS.word && !CAPS.libreoffice;
    const updateRunState = () => {
        run.disabled = card.busy || !card.files.length || missing;
        const verb = card.tool.verb || 'Convert';
        run.textContent = card.files.length > 1 ? `${verb} ${card.files.length} files` : verb;
    };

    const node = el('article', { class: 'card tool', 'data-tool': tool.id, 'data-cat': tool.cat },
        el('div', { class: 'tool-head' },
            el('span', { class: 'tool-icon' }, icon(tool.icon)),
            el('div', { class: 'tool-head-text' }, el('div', { class: 'tool-title' }, tool.title), el('div', { class: 'tool-desc' }, tool.desc)),
            pinButton(tool.id)),
        buildPicker(tool, card),
        fields,
        missing
            ? el('div', { class: 'infobar warning' }, icon('error'), el('div', { class: 'infobar-body' },
                el('div', { class: 'infobar-title' }, 'Microsoft Office or LibreOffice needed'),
                el('div', { class: 'infobar-msg' }, 'Install either one, then restart FORMATR to use this tool.')))
            : tool.note ? el('div', { class: 'tool-note' }, tool.note) : null,
        status,
        el('div', { class: 'tool-actions' }, presetControl(card), cancel, run),
    );

    Object.entries(preset).forEach(([k, v]) => { card.values[k] = String(v); });
    card.updateRunState = updateRunState;
    card.sync();
    if (files.length) card.setFiles(files);
    updateRunState();
    return node;
}

async function convertOne(card, files, onProgress, signal) {
    const { tool } = card;
    const list = Array.isArray(files) ? files : [files];
    const form = new FormData();
    const paths = list.filter(f => f.path).map(f => f.path);
    if (paths.length) form.append('paths', JSON.stringify(paths));
    list.filter(f => !f.path).forEach(f => form.append('file', f));
    for (const [k, v] of Object.entries(card.values)) form.append(k, v);

    const jobId = (tool.long || tool.longRunning) ? newJobId() : null;
    let poller = null;
    if (jobId) {
        form.append('job_id', jobId);
        poller = setInterval(async () => {
            try {
                const p = await (await api(`/api/progress/${jobId}`)).json();
                if (p.progress != null) onProgress(p.progress);
            } catch { /* keep polling */ }
        }, 500);
        signal.addEventListener('abort', () => api(`/api/cancel/${jobId}`, { method: 'POST' }).catch(() => {}), { once: true });
    }

    try {
        const res = await api(`/api/op/${tool.op || tool.id}`, { method: 'POST', body: form, signal });
        const body = await res.json().catch(() => ({}));
        if (!res.ok) {
            if (body.cancelled) throw new DOMException('Cancelled', 'AbortError');
            throw new Error(body.error || (Array.isArray(body.detail) ? body.detail.map(d => d.msg).join(', ') : body.detail) || `Request failed (${res.status})`);
        }
        if (!body.outputs || !body.outputs.length) return { data: body.data };
        const out = body.outputs[0];
        if (!IS_DESKTOP) {
            const a = el('a', { href: `/api/output/${encodeURIComponent(out.name)}`, download: out.name });
            document.body.append(a);
            a.click();
            a.remove();
        }
        addRecent(out.name, tool.title);
        return { name: out.name, size: out.size, path: out.path };
    } finally {
        if (poller) clearInterval(poller);
    }
}

async function runTool(card, run, cancel, status) {
    const { tool } = card;
    const files = [...card.files];
    if (!files.length) return;
    if (tool.multi && files.length < 2 && tool.id === 'pdf-merge') {
        showResult(status, 'error', 'Add at least two files to merge.');
        return;
    }

    const controller = new AbortController();
    card.abort = () => controller.abort();
    card.busy = true;
    card.updateRunState();
    run.textContent = 'Converting…';
    run.classList.add('busy');
    cancel.hidden = false;

    const bar = el('div', { class: 'progress determinate', role: 'progressbar', 'aria-label': 'Converting', 'aria-valuemin': 0, 'aria-valuemax': 100 });
    const label = el('div', { class: 'hint' });
    status.replaceChildren(bar, label);
    const setBar = (fraction) => {
        if (fraction == null) { bar.classList.remove('determinate'); bar.style.removeProperty('--value'); return; }
        bar.classList.add('determinate');
        bar.style.setProperty('--value', `${Math.round(fraction * 100)}%`);
        bar.setAttribute('aria-valuenow', Math.round(fraction * 100));
        deskCall('set_progress', fraction);
    };
    deskCall('set_progress', 0);

    const done = [], failed = [];
    let cancelled = false;
    const isLong = tool.long || tool.longRunning;

    if (tool.multi) {
        // One run with every file (merge, create archive)
        label.textContent = `${files.length} files`;
        setBar(null);
        try {
            const r = await convertOne(card, files, p => setBar(p), controller.signal);
            done.push({ file: { name: files[0].name, size: files.reduce((t, f) => t + f.size, 0) }, ...r });
        } catch (e) {
            if (e.name === 'AbortError') cancelled = true;
            else failed.push({ file: files[0], error: friendlyError(e.message) });
        }
    } else {
        // Several files at once (FFmpeg/OCR jobs one at a time: they already use every core)
        const workers = isLong ? 1 : Math.max(1, Math.min(4, navigator.hardwareConcurrency || 4, files.length));
        let next = 0, finished = 0;
        const progress = new Map();
        const update = () => setBar((finished + [...progress.values()].reduce((a, b) => a + b, 0)) / files.length);
        setBar(files.length > 1 || isLong ? 0 : null);
        const worker = async () => {
            while (next < files.length && !cancelled) {
                const i = next++;
                const file = files[i];
                label.textContent = files.length > 1 ? `${Math.min(finished + 1, files.length)} of ${files.length}: ${file.name}` : file.name;
                try {
                    const r = await convertOne(card, file, p => { progress.set(i, p); update(); }, controller.signal);
                    done.push({ file, ...r });
                } catch (e) {
                    if (e.name === 'AbortError') { cancelled = true; return; }
                    failed.push({ file, error: friendlyError(e.message) });
                }
                progress.delete(i);
                finished++;
                if (files.length > 1 || isLong) update();
            }
        };
        await Promise.all(Array.from({ length: workers }, worker));
    }

    card.busy = false;
    run.classList.remove('busy');
    card.abort = null;
    cancel.hidden = true;
    card.updateRunState();
    renderOutcome(card, status, { done, failed, cancelled, total: tool.multi ? 1 : files.length });
    notifyDesktop(tool, { done, failed, cancelled, total: tool.multi ? 1 : files.length });
    if (typeof refreshHistoryIfVisible === 'function') refreshHistoryIfVisible();
}

function renderOutcome(card, status, { done, failed, cancelled, total }) {
    const { tool } = card;
    const showFolder = (name) => IS_DESKTOP
        ? el('button', { class: 'btn', onclick: () => name ? revealFile(name) : openOutputFolder() }, icon('folder'), 'Show in folder')
        : null;

    if (total === 1 && done.length === 1) {
        const r = done[0];
        if (!r.name) {
            showResult(status, 'success', 'Done', r.data ? el('pre', { class: 'hint mono', style: 'white-space:pre-wrap;margin:4px 0 0' }, JSON.stringify(r.data, null, 2)) : null);
            return;
        }
        const actions = el('div', { class: 'result-actions' }, showFolder(r.name),
            tool.compare && PREVIEWABLE.test(r.name)
                ? el('button', { class: 'btn', onclick: () => openCompare(r.file, r) }, icon('compare'), 'Compare')
                : null);
        const sizes = tool.compare || /compress|strip/.test(tool.id) ? sizeChange(r.file.size, r.size) : formatBytes(r.size);
        showResult(status, 'success', `Saved ${r.name}`, `${sizes} · in your output folder`,
            previewThumb(r.name), actions.childElementCount ? actions : null);
        toast('success', `${tool.title}: saved ${r.name}`);
        return;
    }
    if (total === 1 && failed.length === 1) {
        showResult(status, 'error', 'Couldn’t convert this file', failed[0].error);
        return;
    }
    if (cancelled && !done.length) {
        showResult(status, 'warning', 'Cancelled', 'Nothing was converted.');
        return;
    }

    const lines = [
        ...done.filter(r => r.name).map(r => el('div', { class: 'batch-row ok' }, icon('check'), el('span', {}, r.name), el('span', { class: 'hint' }, sizeChange(r.file.size, r.size)))),
        ...failed.map(r => el('div', { class: 'batch-row bad' }, icon('error'), el('span', {}, r.file.name), el('span', { class: 'hint' }, r.error))),
    ];
    const kind = failed.length && !done.length ? 'error' : failed.length || cancelled ? 'warning' : 'success';
    const title = `Converted ${done.length} of ${total} files` + (cancelled ? ' (cancelled)' : '');
    showResult(status, kind, title, el('div', { class: 'batch-list' }, lines), done.length ? showFolder(null) : null);
    toast(kind === 'success' ? 'success' : 'error', `${tool.title}: ${title.toLowerCase()}`);
}

function showResult(status, kind, title, ...extra) {
    status.replaceChildren(el('div', { class: `infobar ${kind}`, role: kind === 'error' ? 'alert' : 'status' },
        icon(kind === 'success' ? 'check' : 'error'),
        el('div', { class: 'infobar-body' },
            el('div', { class: 'infobar-title' }, title),
            ...extra.filter(Boolean).map(x => typeof x === 'string' ? el('div', { class: 'infobar-msg' }, x) : x))));
}

function buildTranslatorCard(tool) {
    const langs = [['java', 'Java'], ['python', 'Python'], ['javascript', 'JavaScript'], ['typescript', 'TypeScript'],
        ['cpp', 'C++'], ['csharp', 'C#'], ['go', 'Go'], ['rust', 'Rust']];
    const from = el('select', { 'aria-label': 'From language' }, langs.map(([v, l]) => el('option', { value: v }, l)));
    const to = el('select', { 'aria-label': 'To language' }, langs.map(([v, l]) => el('option', { value: v }, l)));
    to.value = 'python';
    const input = el('textarea', { placeholder: 'Paste code here', 'aria-label': 'Source code', spellcheck: 'false' });
    const output = el('textarea', { readonly: true, placeholder: 'Result', 'aria-label': 'Translated code', spellcheck: 'false' });
    const run = el('button', { type: 'button', class: 'btn btn-accent' }, 'Translate');
    const copy = el('button', { type: 'button', class: 'btn', hidden: true }, 'Copy result');
    const status = el('div', { class: 'tool-status' });
    const keyHint = el('div', { class: 'infobar warning', hidden: true }, icon('error'), el('div', { class: 'infobar-body' },
        el('div', { class: 'infobar-title' }, 'Add your Anthropic API key to use this'),
        el('div', { class: 'infobar-msg' }, 'The translator uses Claude. Add a key in Settings; your code is sent to Anthropic only when you press Translate.'),
        el('button', { class: 'btn', onclick: () => { location.hash = 'settings'; } }, 'Open Settings')));
    card_refreshKeyHint = () => { keyHint.hidden = SETTINGS.has_api_key; };

    run.addEventListener('click', async () => {
        if (!input.value.trim()) { toast('error', 'Paste some code first.'); return; }
        run.disabled = true;
        run.textContent = 'Translating…';
        run.classList.add('busy');
        copy.hidden = true;
        status.replaceChildren(el('div', { class: 'progress' }));
        try {
            const res = await postJSON('/api/dev/translate', { source_lang: from.value, target_lang: to.value, code: input.value });
            const data = await res.json();
            if (res.ok) { output.value = data.result; copy.hidden = false; status.replaceChildren(); }
            else showResult(status, 'error', 'Couldn’t translate', data.error);
        } catch (e) {
            showResult(status, 'error', 'Couldn’t translate', friendlyError(e.message));
        } finally { run.disabled = false; run.textContent = 'Translate'; run.classList.remove('busy'); }
    });
    copy.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(output.value); toast('success', 'Copied'); }
        catch { output.select(); document.execCommand('copy'); toast('success', 'Copied'); }
    });

    return el('article', { class: 'card tool', 'data-tool': tool.id, 'data-cat': tool.cat, style: 'grid-column: 1 / -1' },
        el('div', { class: 'tool-head' },
            el('span', { class: 'tool-icon' }, icon(tool.icon)),
            el('div', { class: 'tool-head-text' },
                el('div', { class: 'tool-title' }, tool.title),
                el('div', { class: 'tool-desc' }, 'Rewrites code in another language with Claude (Anthropic). Needs your own API key and an internet connection.')),
            pinButton(tool.id)),
        keyHint,
        el('div', { style: 'display:flex;gap:8px;align-items:center' },
            el('div', { class: 'select-wrap', style: 'flex:1' }, from), el('span', { class: 'hint' }, '→'), el('div', { class: 'select-wrap', style: 'flex:1' }, to)),
        el('div', { class: 'translator-panes' }, input, output),
        status,
        el('div', { class: 'tool-actions' }, copy, run));
}

// ---------- Pages & navigation ----------
const PAGES = ['home', 'convert', 'images', 'pdf', 'documents', 'data', 'developer', 'audio', 'video', 'archives', 'history', 'settings'];

function showPage(page) {
    if (!PAGES.includes(page)) page = 'home';
    $$('.page').forEach(p => { p.hidden = p.id !== `page-${page}`; });
    $$('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.page === page));
    $('#content').scrollTop = 0;
    if (page === 'home') renderRecent();
    if (page === 'history') renderHistory();
}

function renderCategoryPages() {
    for (const grid of $$('.tool-grid[data-category]')) {
        grid.replaceChildren(...TOOLS.filter(t => t.cat === grid.dataset.category).map(t => buildToolCard(t)));
    }
}

// ---------- Home: analyze dropped files ----------
async function analyzeHomeFiles(files) {
    if (!files.length) return;
    files = await withRealPaths(files);
    const first = files[0];
    const sameType = files.filter(f => ext(f) === ext(first));
    const skipped = files.length - sameType.length;

    $('#home-file-name').textContent = sameType.length > 1 ? `${sameType.length} ${ext(first).toUpperCase() || 'similar'} files` : first.name;
    $('#home-file-meta').textContent = formatBytes(sameType.reduce((s, f) => s + f.size, 0))
        + (skipped ? ` · ${skipped} file${skipped > 1 ? 's' : ''} of another type left out` : '');
    $('#home-drop').hidden = true;
    $('#home-detected').hidden = false;
    const grid = $('#home-tools');
    grid.replaceChildren(el('div', { class: 'progress' }));

    const info = await detectFormat(first);
    const fmt = info ? info.format : ext(first);
    if (info && sameType.length === 1) {
        const kind = formatKind(fmt);
        $('#home-file-meta').textContent = `${formatBytes(first.size)} · ${fmt.toUpperCase()}${kind ? ' ' + kind : ''}`
            + (ext(first) && ext(first) !== fmt && !(ext(first) === 'jpeg' && fmt === 'jpg') ? ` (named .${ext(first)})` : '');
    }

    const cards = [];
    if (info && info.groups && info.groups.length) {
        cards.push(buildToolCard(TOOLS.find(t => t.id === 'convert'), { files: sameType, formats: info }));
    }
    for (const tool of TOOLS) {
        if (tool.custom || !toolAccepts(tool, fmt)) continue;
        cards.push(buildToolCard(tool, { files: sameType }));
        if (cards.length >= 9) break;
    }
    grid.replaceChildren(...(cards.length ? cards
        : [Object.assign(emptyState('none', 'No tools for this file type yet', 'Try a different file, or search for a tool with Ctrl+K.'), { style: 'grid-column:1/-1' })]));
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
    input.multiple = true;
    drop.addEventListener('click', () => input.click());
    drop.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    input.addEventListener('change', () => input.files.length && analyzeHomeFiles([...input.files]));
    drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('drag'); });
    drop.addEventListener('dragleave', () => drop.classList.remove('drag'));
    drop.addEventListener('drop', e => {
        e.preventDefault();
        e.formatrHandled = true;
        drop.classList.remove('drag');
        if (e.dataTransfer.files.length) analyzeHomeFiles([...e.dataTransfer.files]);
    });
    $('#home-reset').addEventListener('click', resetHome);
}

// Opened from Explorer ("Convert with FORMATR"): load that file onto Home
async function loadStartupFile() {
    try {
        const info = await (await api('/api/startup-file')).json();
        if (!info.file) return;
        const blob = await (await api('/api/startup-file/content')).blob();
        location.hash = 'home';
        analyzeHomeFiles([new File([blob], info.file.name, { type: blob.type })]);
    } catch { /* nothing to open */ }
}

// Stop files dropped outside a drop target from navigating the window away
window.addEventListener('dragover', e => e.preventDefault());

// ---------- Theme ----------
const THEME_KEY = 'formatr-theme';
const darkQuery = window.matchMedia('(prefers-color-scheme: dark)');

function applyTheme() {
    const choice = localStorage.getItem(THEME_KEY) || 'system';
    const dark = choice === 'dark' || (choice === 'system' && darkQuery.matches);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    applyAccent();
    deskCall('set_theme', dark);
    $$('#theme-picker button').forEach(b => {
        const on = b.dataset.value === choice;
        b.classList.toggle('on', on);
        b.setAttribute('aria-checked', on);
    });
}

// ---------- Settings ----------
let SETTINGS = { output_dir: '', check_updates: true, has_api_key: false };
let card_refreshKeyHint = () => {};

function renderSettings() {
    $('#output-dir').textContent = SETTINGS.output_dir;
    $('#output-dir-input').value = SETTINGS.output_dir;
    $('#check-updates').checked = SETTINGS.check_updates;
    $('#use-accent').checked = useAccent();
    $('#api-key-state').textContent = SETTINGS.has_api_key ? 'A key is saved on this PC.' : 'No key saved.';
    $('#api-key-remove').hidden = !SETTINGS.has_api_key;
    $('#browse-folder').hidden = !(window.pywebview && window.pywebview.api && window.pywebview.api.choose_folder);
    card_refreshKeyHint();
}

async function saveSettings(changes, okMessage) {
    try {
        const res = await postJSON('/api/settings', changes);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Couldn’t save');
        SETTINGS = data;
        renderSettings();
        if (okMessage) toast('success', okMessage);
        return true;
    } catch (e) {
        toast('error', e.message);
        return false;
    }
}

function initSettings() {
    $('#settings-open-folder').addEventListener('click', openOutputFolder);
    $('#settings-clear-recent').addEventListener('click', () => {
        localStorage.removeItem(RECENT_KEY);
        renderRecent();
        toast('success', 'Recent list cleared');
    });
    $('#output-dir-save').addEventListener('click', () => {
        const value = $('#output-dir-input').value.trim();
        if (value) saveSettings({ output_dir: value }, 'Output folder changed');
    });
    $('#browse-folder').addEventListener('click', async () => {
        const folder = await window.pywebview.api.choose_folder(SETTINGS.output_dir);
        if (folder) saveSettings({ output_dir: folder }, 'Output folder changed');
    });
    $('#check-updates').addEventListener('change', e => {
        saveSettings({ check_updates: e.target.checked });
        if (e.target.checked) checkForUpdates(true);
    });
    $('#api-key-save').addEventListener('click', async () => {
        const input = $('#api-key-input');
        if (!input.value.trim()) return;
        if (await saveSettings({ anthropic_api_key: input.value.trim() }, 'API key saved')) input.value = '';
    });
    $('#api-key-remove').addEventListener('click', () => saveSettings({ anthropic_api_key: '' }, 'API key removed'));
    $('#use-accent').addEventListener('change', e => { localStorage.setItem(ACCENT_KEY, e.target.checked ? 'on' : 'off'); applyAccent(); });
    $('#show-welcome').addEventListener('click', () => maybeShowWelcome(true));
    // pywebview injects its API after the page loads
    window.addEventListener('pywebviewready', renderSettings);
}

// ---------- Update check ----------
function newerVersion(latest, current) {
    const parse = v => String(v).replace(/^v/i, '').split('.').map(n => parseInt(n, 10) || 0);
    const a = parse(latest), b = parse(current);
    for (let i = 0; i < Math.max(a.length, b.length); i++) {
        if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) > (b[i] || 0);
    }
    return false;
}

async function checkForUpdates(manual = false) {
    const box = $('#update-status');
    if (!SETTINGS.check_updates && !manual) return;
    try {
        // Only request leaving the PC: GitHub's public "latest release" endpoint
        const res = await fetch(`https://api.github.com/repos/${REPO}/releases/latest`, { headers: { Accept: 'application/vnd.github+json' } });
        if (!res.ok) throw new Error(res.status);
        const rel = await res.json();
        if (APP_VERSION && newerVersion(rel.tag_name, APP_VERSION)) {
            const link = () => {
                const notes = el('a', { class: 'btn' + (IS_DESKTOP ? '' : ' btn-accent'), href: rel.html_url, target: '_blank', rel: 'noopener' }, IS_DESKTOP ? 'What’s new' : 'Get the update');
                if (!IS_DESKTOP) return notes;
                const now = el('button', { type: 'button', class: 'btn btn-accent' }, 'Update now');
                now.addEventListener('click', () => installUpdate(now));
                return el('div', { class: 'result-actions' }, now, notes);
            };
            box.replaceChildren(el('div', { class: 'infobar success' }, icon('sparkle'), el('div', { class: 'infobar-body' },
                el('div', { class: 'infobar-title' }, `${rel.name || rel.tag_name} is available`),
                el('div', { class: 'infobar-msg' }, `You have ${APP_VERSION}.`), link())));
            $('#home-update').replaceChildren(el('div', { class: 'infobar success' }, icon('sparkle'), el('div', { class: 'infobar-body' },
                el('div', { class: 'infobar-title' }, `Update available: ${rel.name || rel.tag_name}`), link())));
            $('#home-update').hidden = false;
            document.querySelector('.nav-item[data-page="settings"]').classList.add('has-badge');
        } else if (manual) {
            box.replaceChildren(el('div', { class: 'hint' }, `You’re up to date (${APP_VERSION}).`));
        }
    } catch {
        if (manual) box.replaceChildren(el('div', { class: 'hint' }, 'Couldn’t check for updates. Are you online?'));
    }
}

// ---------- Engine status ----------
async function checkHealth() {
    const box = $('#engine-status');
    try {
        const data = await (await api('/api/status')).json();
        box.className = 'engine-status online';
        box.querySelector('.label').textContent = 'Engine online';
        IS_DESKTOP = !!data.desktop;
        APP_VERSION = data.version || APP_VERSION;
        if (JSON.stringify(data.accent) !== JSON.stringify(ACCENT)) { ACCENT = data.accent; applyAccent(); }
        $('#app-version').textContent = APP_VERSION;
        return true;
    } catch {
        box.className = 'engine-status offline';
        box.querySelector('.label').textContent = 'Engine offline';
        return false;
    }
}

// ---------- Init ----------
async function init() {
    upgradeStaticIcons();
    applyTheme();
    initSearch();
    initDropAnywhere();
    initHome();
    initSettings();

    $$('.nav-item').forEach(b => b.addEventListener('click', () => { location.hash = b.dataset.page; }));
    window.addEventListener('hashchange', () => showPage(location.hash.slice(1)));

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

    // Learn about this PC before building the tool cards (desktop mode, Word/LibreOffice)
    await checkHealth();
    try { CAPS = await (await api('/api/capabilities')).json(); } catch { /* keep defaults */ }
    try { SETTINGS = await (await api('/api/settings')).json(); } catch { /* keep defaults */ }
    await loadPresets();

    renderCategoryPages();
    renderPinned();
    renderSettings();
    initFeatureSettings();
    showPage(location.hash.slice(1) || 'home');
    renderRecent();
    setInterval(checkHealth, 5000);
    $('#check-now').addEventListener('click', () => checkForUpdates(true));
    loadStartupFile();
    checkForUpdates();
    maybeShowWelcome();
}

// Desktop window: real Mica, title bar theme, taskbar + notifications
window.addEventListener('pywebviewready', async () => {
    const info = await deskCall('window_info');
    document.documentElement.classList.toggle('native-mica', !!(info && info.mica));
    applyTheme();
});

function notifyDesktop(tool, { done, failed, cancelled, total }) {
    if (!desk()) return;
    const allFailed = failed.length && !done.length;
    if (allFailed) deskCall('set_error');
    setTimeout(() => deskCall('set_progress', null), allFailed ? 2500 : 600);
    if (cancelled || !done.length) return;
    const first = done.find(r => r.name);
    const body = total === 1 && first ? `Saved ${first.name}` : `Converted ${done.length} of ${total} files`;
    deskCall('finished', tool.title, body, total === 1 && first ? first.name : '');
}

init();
