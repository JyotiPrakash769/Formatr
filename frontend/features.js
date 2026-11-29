/* FORMATR 2.3: native files (no copies), "Convert to anything", presets, history, watched
   folders, Explorer integration and one-click updates. Loaded after ui.js, before app.js. */

// ---------- Files: in the desktop app, use the user's files in place ----------
const IMAGE_EXT_RE = /\.(png|jpe?g|webp|gif|bmp|svg|heic|heif|avif|tiff?|ico|psd|cr2|cr3|nef|arw|dng|orf|rw2|raf|pef|srw)$/i;
const BROWSER_THUMB_RE = /^image\/(png|jpe?g|webp|gif|bmp|svg\+xml)$/;

const isImageFile = f => !!f && (BROWSER_THUMB_RE.test(f.type || '') || (f.path && IMAGE_EXT_RE.test(f.name)));

async function fileThumbUrl(f) {
    if (!f.path) return URL.createObjectURL(f);
    try {
        const res = await postJSON('/api/preview-path', { path: f.path, size: 120 });
        return res.ok ? URL.createObjectURL(await res.blob()) : null;
    } catch { return null; }
}

/** Native Open dialog in the app (returns [] when cancelled), or null in a browser. */
async function pickNativeFiles(multiple, accept) {
    const d = desk();
    if (!d || !d.open_files) return null;
    try { return (await d.open_files(!!multiple, accept || '')) || []; } catch { return null; }
}

/** After a drop in the app, swap browser File objects for their real paths (no upload/copy). */
async function withRealPaths(files) {
    const d = desk();
    if (!d || !d.take_dropped || !files.length || files[0].path) return files;
    await new Promise(r => setTimeout(r, 60));  // let pywebview record the drop
    let dropped = [];
    try { dropped = (await d.take_dropped()) || []; } catch { return files; }
    return files.map(f => {
        const hit = dropped.find(x => x.name === f.name && x.size === f.size && x.path);
        return hit ? { name: f.name, size: f.size, path: hit.path, type: f.type } : f;
    });
}

// ---------- Format detection ----------
async function detectFormat(file) {
    try {
        let body;
        if (file.path) body = { name: file.name, path: file.path };
        else {
            const buf = new Uint8Array(await file.slice(0, 4096).arrayBuffer());
            let bin = '';
            buf.forEach(b => { bin += String.fromCharCode(b); });
            body = { name: file.name, head: btoa(bin) };
        }
        const res = await postJSON('/api/formats', body);
        return res.ok ? await res.json() : null;
    } catch { return null; }
}

const FORMAT_KINDS = {
    image: ['png', 'jpg', 'webp', 'gif', 'bmp', 'tiff', 'ico', 'heic', 'avif', 'psd', 'svg', 'cr2', 'cr3', 'nef', 'arw', 'dng', 'orf', 'rw2', 'raf', 'pef', 'srw'],
    video: ['mp4', 'mkv', 'webm', 'mov', 'avi', 'flv', 'wmv', 'mpg', '3gp', 'ts'],
    audio: ['mp3', 'wav', 'm4a', 'flac', 'ogg', 'aac', 'opus', 'wma'],
};
const formatKind = fmt => Object.keys(FORMAT_KINDS).find(k => FORMAT_KINDS[k].includes(fmt)) || '';

/** Does this tool take files of this format? (from its accept list) */
function toolAccepts(tool, fmt) {
    if (!tool.accept) return false;
    const parts = tool.accept.toLowerCase().split(',').map(s => s.trim());
    const kind = formatKind(fmt);
    return parts.some(p => p === '.' + fmt || (p === '.jpeg' && fmt === 'jpg') || (p === '.tif' && fmt === 'tiff')
        || (p === '.htm' && fmt === 'html') || (p === '.yml' && fmt === 'yaml')
        || (p.endsWith('/*') && p.startsWith(kind) && kind));
}

// ---------- "Convert to anything" ----------
function buildConvertCard(tool, { files = [], formats = null } = {}) {
    const card = { tool, files: [], dims: null, values: { target: '' }, syncers: [], busy: false, abort: null };
    card.sync = () => card.syncers.forEach(fn => fn());
    card.set = (name, value) => { card.values[name] = String(value); card.sync(); };

    const targetsBox = el('div', { class: 'targets' }, el('div', { class: 'hint' }, 'Choose a file to see what it can become.'));
    const status = el('div', { class: 'tool-status', 'aria-live': 'polite' });
    const run = el('button', { type: 'button', class: 'btn btn-accent', disabled: true }, 'Convert');
    const cancel = el('button', { type: 'button', class: 'btn', hidden: true }, 'Cancel');
    run.addEventListener('click', () => runTool(card, run, cancel, status));
    cancel.addEventListener('click', () => card.abort && card.abort());

    const updateRunState = () => {
        run.disabled = card.busy || !card.files.length || !card.values.target;
        const target = card.values.target ? ` to ${card.values.target.toUpperCase()}` : '';
        run.textContent = card.files.length > 1 ? `Convert ${card.files.length} files${target}` : `Convert${target}`;
    };
    card.updateRunState = updateRunState;

    const renderTargets = (info) => {
        if (!info || !info.groups || !info.groups.length) {
            targetsBox.replaceChildren(el('div', { class: 'hint' }, info ? `FORMATR can’t convert ${info.format.toUpperCase()} files yet.` : 'Choose a file to see what it can become.'));
            return;
        }
        targetsBox.replaceChildren(
            el('div', { class: 'field-label' }, `This is a ${info.format.toUpperCase()} file. Convert to:`),
            ...info.groups.map(g => el('div', { class: 'target-group' },
                el('div', { class: 'target-group-name' }, g.group),
                el('div', { class: 'target-chips' }, ...g.targets.map(t => {
                    const b = el('button', { type: 'button', class: 'chip', 'data-value': t.format,
                        title: t.steps.length > 1 ? `Route: ${t.steps.join(' → ')}` : t.steps[0] }, t.label);
                    b.addEventListener('click', () => card.set('target', t.format));
                    return b;
                })))));
        card.sync();
    };
    card.syncers.push(() => {
        targetsBox.querySelectorAll('.chip').forEach(c => c.classList.toggle('on', c.dataset.value === card.values.target));
        const chosen = targetsBox.querySelector('.chip.on');
        let route = targetsBox.querySelector('.route-hint');
        if (chosen && chosen.title.startsWith('Route:')) {
            if (!route) targetsBox.append(route = el('div', { class: 'hint route-hint' }));
            route.textContent = chosen.title.replace('Route:', 'FORMATR will go:');
        } else if (route) route.remove();
        updateRunState();
    });

    card.setFiles = async list => {
        card.files = list;
        status.replaceChildren();
        card.values.target = '';
        card.sync();
        if (!list.length) { renderTargets(null); return; }
        targetsBox.replaceChildren(el('div', { class: 'progress' }));
        renderTargets(await detectFormat(list[0]));
    };

    const node = el('article', { class: 'card tool convert-card', 'data-tool': tool.id, 'data-cat': 'convert' },
        el('div', { class: 'tool-head' },
            el('span', { class: 'tool-icon' }, icon(tool.icon)),
            el('div', { class: 'tool-head-text' }, el('div', { class: 'tool-title' }, tool.title), el('div', { class: 'tool-desc' }, tool.desc)),
            pinButton(tool.id)),
        buildPicker(tool, card), targetsBox, status,
        el('div', { class: 'tool-actions' }, cancel, run));

    card.sync();
    if (files.length) {
        card.files = files;
        card.sync();
        if (formats) renderTargets(formats); else card.setFiles(files);
    }
    updateRunState();
    return node;
}

// ---------- Presets ----------
let PRESETS = [];

async function loadPresets() {
    try { PRESETS = await (await api('/api/presets')).json(); } catch { PRESETS = []; }
}

function presetControl(card) {
    const opId = card.tool.op || card.tool.id;
    const box = el('div', { class: 'preset-control' });
    const render = () => {
        const mine = PRESETS.filter(p => p.op === opId);
        const select = el('select', { 'aria-label': 'Presets', class: 'preset-select' },
            el('option', { value: '' }, 'Presets…'),
            ...mine.map(p => el('option', { value: p.id }, p.name)),
            el('option', { value: '__save' }, 'Save current settings…'));
        select.addEventListener('change', async () => {
            const v = select.value;
            select.value = '';
            if (v === '__save') return savePresetDialog(card, render);
            const p = PRESETS.find(x => x.id === v);
            if (p) {
                Object.entries(p.params || {}).forEach(([k, val]) => { card.values[k] = String(val); });
                card.sync();
                toast('success', `Using “${p.name}”`);
            }
        });
        box.replaceChildren(el('div', { class: 'select-wrap small' }, select));
    };
    render();
    card.renderPresets = render;
    return (card.tool.fields || []).length ? box : null;
}

function savePresetDialog(card, after) {
    const dialog = openDialog('Save as preset', { wide: false });
    const input = el('input', { type: 'text', placeholder: 'e.g. Instagram photo', 'aria-label': 'Preset name' });
    const summary = Object.entries(card.values).filter(([k, v]) => v && k !== 'password').map(([k, v]) => `${k}: ${v}`).join(' · ');
    dialog.body.append(
        el('p', { class: 'hint', style: 'margin:0 0 10px' }, `${card.tool.title} with ${summary || 'its current settings'}. Presets also appear in watched folders and the command line.`),
        input);
    const save = el('button', { type: 'button', class: 'btn btn-accent' }, 'Save');
    const cancel = el('button', { type: 'button', class: 'btn' }, 'Cancel');
    const params = Object.fromEntries(Object.entries(card.values).filter(([k]) => k !== 'password'));
    save.addEventListener('click', async () => {
        const res = await postJSON('/api/presets', { name: input.value, op: card.tool.op || card.tool.id, params });
        const data = await res.json();
        if (!res.ok) { toast('error', data.error || 'Couldn’t save'); return; }
        await loadPresets();
        after && after();
        renderPresetSettings();
        dialog.close();
        toast('success', `Saved preset “${data.name}”`);
    });
    cancel.addEventListener('click', () => dialog.close());
    input.addEventListener('keydown', e => { if (e.key === 'Enter') save.click(); });
    dialog.footer.append(cancel, save);
    setTimeout(() => input.focus(), 50);
}

// ---------- History ----------
function refreshHistoryIfVisible() {
    if (!$('#page-history').hidden) renderHistory();
}

async function renderHistory() {
    const box = $('#history-list');
    let items = [];
    try { items = await (await api('/api/history')).json(); } catch { /* offline */ }
    if (!items.length) {
        box.replaceChildren(emptyState('recent', 'No history yet', 'Everything you convert is listed here, so you can find it or run it again.'));
        return;
    }
    const tool = id => TOOLS.find(t => t.id === id);
    box.replaceChildren(...items.slice(0, 100).map(it => {
        const t = tool(it.op);
        const ins = it.inputs.map(i => i.name).join(', ');
        const outs = (it.outputs || []).map(o => o.name).join(', ');
        const when = timeAgo(it.time * 1000);
        const actions = el('div', { class: 'history-actions' });
        const out = (it.outputs || []).find(o => o.exists);
        if (IS_DESKTOP && out) actions.append(el('button', { class: 'btn btn-subtle', onclick: () => revealFile(out.name) }, icon('folder'), 'Show'));
        if (IS_DESKTOP && it.can_rerun) {
            const again = el('button', { class: 'btn btn-subtle' }, icon('refresh'), 'Convert again');
            again.addEventListener('click', async () => {
                again.disabled = true;
                const res = await api(`/api/history/${it.id}/rerun`, { method: 'POST' });
                const data = await res.json().catch(() => ({}));
                again.disabled = false;
                if (res.ok) { toast('success', `Saved ${(data.outputs || [])[0]?.name || 'result'}`); renderHistory(); }
                else toast('error', data.error || 'Couldn’t run it again');
            });
            actions.append(again);
        }
        return el('div', { class: `list-row history-row ${it.ok ? '' : 'failed'}`, 'data-cat': t ? t.cat : '' },
            el('span', { class: 'tool-icon small' }, icon(it.ok ? (t ? t.icon : 'file') : 'error')),
            el('div', { class: 'list-row-text' },
                el('div', { class: 'list-row-title', title: `${ins} → ${outs}` }, it.ok ? `${ins} → ${outs || 'done'}` : ins),
                el('div', { class: 'list-row-meta' }, `${it.title}${it.source && it.source !== 'upload' && it.source !== 'path' && it.source !== 'app' ? ' · ' + ({ cli: 'command line', watch: 'watched folder', test: 'test' }[it.source] || it.source) : ''} · ${when}${it.ok ? '' : ' · ' + (it.error || 'failed')}`)),
            actions);
    }));
}

// ---------- Settings: Explorer, Word, watched folders, presets, updates ----------
let INTEGRATION = null;

async function initFeatureSettings() {
    $('#history-clear').addEventListener('click', async () => {
        await api('/api/history/clear', { method: 'POST' });
        renderHistory();
        toast('success', 'History cleared');
    });
    $('#context-menu').addEventListener('change', e => setIntegration({ context_menu: e.target.checked }));
    $('#word-pdf').addEventListener('change', e => setIntegration({ word_pdf: e.target.checked }));
    $('#watch-browse').addEventListener('click', async () => {
        const d = desk();
        const folder = d && d.choose_folder ? await d.choose_folder('') : null;
        if (folder) $('#watch-folder').value = folder;
    });
    $('#watch-add').addEventListener('click', async () => {
        const res = await postJSON('/api/watches', { folder: $('#watch-folder').value, preset: $('#watch-preset').value });
        const data = await res.json();
        if (!res.ok) { toast('error', data.error || 'Couldn’t add the folder'); return; }
        $('#watch-folder').value = '';
        renderWatches();
        toast('success', 'Watching folder');
    });
    $('#watch-browse').hidden = !(desk() && desk().choose_folder);
    window.addEventListener('pywebviewready', () => { $('#watch-browse').hidden = false; loadIntegration(); });
    await loadIntegration();
    renderWatches();
    renderPresetSettings();
}

async function loadIntegration() {
    try { INTEGRATION = await (await api('/api/integration')).json(); } catch { return; }
    $('#context-menu').checked = INTEGRATION.context_menu;
    $('#context-menu').disabled = !INTEGRATION.context_menu_available;
    $('#context-menu-note').textContent = INTEGRATION.context_menu_available
        ? 'Right-click any file › FORMATR (on Windows 11, under “Show more options”) to convert it without opening the app.'
        : 'Available in the installed app.';
    $('#word-pdf-card').hidden = !INTEGRATION.word_available;
    $('#word-pdf').checked = INTEGRATION.word_pdf;
}

async function setIntegration(change) {
    const res = await postJSON('/api/integration', change);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) toast('error', data.error || 'Couldn’t change that setting');
    else toast('success', 'Saved');
    loadIntegration();
}

async function renderWatches() {
    const sel = $('#watch-preset');
    sel.replaceChildren(...PRESETS.map(p => el('option', { value: p.id }, p.name)));
    let data = { watches: [] };
    try { data = await (await api('/api/watches')).json(); } catch { /* ignore */ }
    const box = $('#watch-list');
    box.replaceChildren(...(data.watches.length ? data.watches.map(w => {
        const p = PRESETS.find(x => x.id === w.preset);
        const del = el('button', { class: 'btn btn-subtle', 'aria-label': 'Stop watching' }, icon('close'), 'Stop');
        del.addEventListener('click', async () => { await api(`/api/watches/${w.id}/delete`, { method: 'POST' }); renderWatches(); });
        return el('div', { class: 'list-row' }, icon('folder'),
            el('div', { class: 'list-row-text' }, el('div', { class: 'list-row-title mono', title: w.folder }, w.folder),
                el('div', { class: 'list-row-meta' }, p ? p.name : w.preset)), del);
    }) : [el('div', { class: 'empty' }, IS_DESKTOP ? 'No watched folders.' : 'Watched folders run inside the FORMATR app.')]));
}

function renderPresetSettings() {
    const box = $('#preset-list');
    if (!box) return;
    const mine = PRESETS.filter(p => !p.builtin);
    box.replaceChildren(...(mine.length ? mine.map(p => {
        const t = TOOLS.find(x => x.id === p.op);
        const del = el('button', { class: 'btn btn-subtle' }, icon('close'), 'Delete');
        del.addEventListener('click', async () => {
            await api(`/api/presets/${p.id}/delete`, { method: 'POST' });
            await loadPresets();
            renderPresetSettings();
            renderWatches();
        });
        return el('div', { class: 'list-row' }, icon('star'),
            el('div', { class: 'list-row-text' }, el('div', { class: 'list-row-title' }, p.name),
                el('div', { class: 'list-row-meta' }, t ? t.title : p.op)), del);
    }) : [el('div', { class: 'empty' }, 'Use “Presets… › Save current settings” on any tool to add your own.')]));
}

/** "Update now" for the installed app: download the installer with progress, then it restarts FORMATR. */
async function installUpdate(button) {
    const jobId = newJobId();
    button.disabled = true;
    const bar = el('div', { class: 'progress determinate' });
    button.after(bar);
    const poll = setInterval(async () => {
        try {
            const p = await (await api(`/api/progress/${jobId}`)).json();
            if (p.progress != null) bar.style.setProperty('--value', `${Math.round(p.progress * 100)}%`);
        } catch { /* keep polling */ }
    }, 400);
    const res = await postJSON('/api/update/install', { job_id: jobId });
    clearInterval(poll);
    const data = await res.json().catch(() => ({}));
    if (res.ok) { button.textContent = 'Installing… FORMATR will restart'; }
    else { button.disabled = false; bar.remove(); toast('error', data.error || 'Update failed'); }
}
