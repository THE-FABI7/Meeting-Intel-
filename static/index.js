 // ── Config & State ─────────────────────────────────────────────
 const API_BASE = '';
 let appConfig = {};
 let processResult = null;
 let currentFile = null;
 let compareFile = null;
 let selectedModels = new Set();
 let selectedFmt = 'pdf';
 let currentFileType = 'doc';       // 'doc' | 'audio'
 let compareFileType = 'doc';
 // Audio extensions (updated from API)
 let AUDIO_EXTS = new Set(['.mp3', '.mp4', '.m4a', '.wav', '.webm', '.ogg', '.mpeg', '.mpga']);
 const DOC_ACCEPT = '.pdf,.docx';
 const AUDIO_ACCEPT = '.mp3,.mp4,.m4a,.wav,.webm,.ogg,.mpeg,.mpga';
 // ── Boot ───────────────────────────────────────────────────────
 document.addEventListener('DOMContentLoaded', async () => {
     setupNav();
     setupDrawer();
     setupTabs();
     setupFmtChips();
     setupUpload('drop-zone', 'file-input', 'process');
     setupUpload('drop-zone-compare', 'file-input-compare', 'compare');
     setupDownloadButtons();
     setupHistoryPage();
     await loadConfig();
 });
 // ── Config ─────────────────────────────────────────────────────
 async function loadConfig() {
     try {
         const res = await fetch(`${API_BASE}/api/config`);
         if (!res.ok) throw new Error('offline');
         appConfig = await res.json();
         if (appConfig.audio_extensions) {
             AUDIO_EXTS = new Set(appConfig.audio_extensions);
         }
         setStatus('online', '');
         applyConfig();
     } catch {
         setStatus('offline', 'API offline');
         applyFallbackConfig();
     }
 }
 function applyConfig() {
     document.getElementById('max-size-label').textContent = appConfig.max_file_size_mb || 20;
     fillSelect('select-model', (appConfig.models || []).map(m => ({ value: m, label: m })));
     fillSelect('select-template', (appConfig.templates || []).map(t => ({ value: t.value, label: t.label })));
     fillSelect('select-storage', (appConfig.storage || []).map(s => ({ value: s.value, label: s.label })));
     buildModelCards(appConfig.models || []);
 }
 function applyFallbackConfig() {
     const models = ['GPT-4o', 'Claude 3.5 Sonnet', 'Gemini 1.5 Pro', 'Llama 3.1 70B (Groq)'];
     fillSelect('select-model', models.map(m => ({ value: m, label: m })));
     fillSelect('select-template', [
         { value: 'executive', label: 'Resumen Ejecutivo' },
         { value: 'technical', label: 'Resumen Técnico' },
         { value: 'management', label: 'Resumen de Gestión' },
     ]);
     fillSelect('select-storage', [
         { value: 'local', label: '💾 Local' },
         { value: 'google_drive', label: '☁️ Google Drive' },
         { value: 'github', label: '🐙 GitHub' },
     ]);
     buildModelCards(models);
 }
 function fillSelect(id, opts) {
     const el = document.getElementById(id);
     if (!el) return;
     el.innerHTML = opts.map(o => `<option value="${esc(o.value)}">${esc(o.label)}</option>`).join('');
 }
 function setStatus(state, text) {
     const dot = document.getElementById('status-dot');
     dot.className = 'status-dot ' + state;
     document.getElementById('status-text').textContent = text;
 }
 // ── File type toggle ────────────────────────────────────────────
 function switchFileType(type, mode = 'process') {
     if (mode === 'process') {
         currentFileType = type;
         currentFile = null;
         document.getElementById('file-input').value = '';
         document.getElementById('file-preview-area').innerHTML = '';
         document.getElementById('btn-process').disabled = true;
         const zone = document.getElementById('drop-zone');
         const input = document.getElementById('file-input');
         const notice = document.getElementById('transcription-notice');
         document.getElementById('ftype-doc').classList.toggle('active', type === 'doc');
         document.getElementById('ftype-audio').classList.toggle('active', type === 'audio');
         if (type === 'audio') {
             zone.classList.add('audio-mode');
             input.accept = AUDIO_ACCEPT;
             document.getElementById('upload-icon').textContent = '🎙️';
             document.getElementById('upload-title').textContent = 'Arrastra tu archivo de audio';
             document.getElementById('upload-hint').innerHTML =
                 'MP3, MP4, M4A, WAV, WebM, OGG — máx. <span id="max-size-label">' +
                 (appConfig.max_file_size_mb || 20) + '</span> MB';
             notice.classList.add('visible');
         } else {
             zone.classList.remove('audio-mode');
             input.accept = DOC_ACCEPT;
             document.getElementById('upload-icon').textContent = '📂';
             document.getElementById('upload-title').textContent = 'Arrastra tu archivo aquí';
             document.getElementById('upload-hint').innerHTML =
                 'O haz clic para buscar — PDF o DOCX, máx. <span id="max-size-label">' +
                 (appConfig.max_file_size_mb || 20) + '</span> MB';
             notice.classList.remove('visible');
         }
     } else {
         compareFileType = type;
         compareFile = null;
         document.getElementById('file-input-compare').value = '';
         document.getElementById('file-preview-compare').innerHTML = '';
         checkCompareReady();
         const zone = document.getElementById('drop-zone-compare');
         const input = document.getElementById('file-input-compare');
         document.getElementById('c-ftype-doc').classList.toggle('active', type === 'doc');
         document.getElementById('c-ftype-audio').classList.toggle('active', type === 'audio');
         if (type === 'audio') {
             zone.classList.add('audio-mode');
             input.accept = AUDIO_ACCEPT;
             document.getElementById('c-upload-title').textContent = 'Archivo de audio a comparar';
             document.getElementById('c-upload-hint').textContent = 'MP3, MP4, M4A, WAV, WebM, OGG';
         } else {
             zone.classList.remove('audio-mode');
             input.accept = DOC_ACCEPT;
             document.getElementById('c-upload-title').textContent = 'Archivo a comparar';
             document.getElementById('c-upload-hint').textContent = 'PDF o DOCX';
         }
     }
 }
 // ── Navigation ─────────────────────────────────────────────────
 function setupNav() {
     document.querySelectorAll('.nav-link').forEach(btn => {
         btn.addEventListener('click', () => {
             document.querySelectorAll('.nav-link').forEach(b => b.classList.remove('active'));
             btn.classList.add('active');
             document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
             document.getElementById('page-' + btn.dataset.page).classList.add('active');
             if (btn.dataset.page === 'history') loadHistory();
         });
     });
 }
 // ── Drawer ─────────────────────────────────────────────────────
 function setupDrawer() {
     const drawer = document.getElementById('settings-drawer');
     const overlay = document.getElementById('overlay');
     const close = () => { drawer.classList.remove('open'); overlay.classList.remove('active'); };
     document.getElementById('btn-open-drawer').addEventListener('click', () => {
         drawer.classList.add('open'); overlay.classList.add('active');
     });
     document.getElementById('btn-close-drawer').addEventListener('click', close);
     overlay.addEventListener('click', close);
     document.getElementById('input-temperature').addEventListener('input', e => {
         document.getElementById('temp-val').textContent = parseFloat(e.target.value).toFixed(2);
     });
 }
 // ── Tabs ────────────────────────────────────────────────────────
 function setupTabs() {
     document.querySelectorAll('.tab-btn').forEach(btn => {
         btn.addEventListener('click', () => {
             const card = btn.closest('.main-result-card');
             card.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
             btn.classList.add('active');
             card.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
             document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
         });
     });
 }
 // ── Format chips ────────────────────────────────────────────────
 function setupFmtChips() {
     document.querySelectorAll('.fmt-chip').forEach(chip => {
         chip.addEventListener('click', () => {
             document.querySelectorAll('.fmt-chip').forEach(c => c.classList.remove('active'));
             chip.classList.add('active');
             selectedFmt = chip.dataset.fmt;
         });
     });
 }
 // ── File upload ─────────────────────────────────────────────────
 function setupUpload(zoneId, inputId, mode) {
     const zone = document.getElementById(zoneId);
     const input = document.getElementById(inputId);
     zone.addEventListener('click', e => {
         if (e.target.tagName === 'BUTTON') { input.click(); return; }
         if (!e.target.closest('button')) input.click();
     });
     zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('drag-over'); });
     zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
     zone.addEventListener('drop', e => {
         e.preventDefault(); zone.classList.remove('drag-over');
         if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0], mode);
     });
     input.addEventListener('change', e => { if (e.target.files[0]) setFile(e.target.files[0], mode); });
 }
 function isAudioFile(filename) {
     const ext = '.' + filename.split('.').pop().toLowerCase();
     return AUDIO_EXTS.has(ext);
 }
 function setFile(file, mode) {
     if (mode === 'process') {
         currentFile = file;
         document.getElementById('file-preview-area').innerHTML = fileBadgeHTML(file, 'process');
         document.getElementById('btn-process').disabled = false;
         // If user drops an audio file while in doc mode, auto-switch
         if (isAudioFile(file.name) && currentFileType === 'doc') {
             switchFileType('audio', 'process');
             currentFile = file;
             document.getElementById('file-preview-area').innerHTML = fileBadgeHTML(file, 'process');
             document.getElementById('btn-process').disabled = false;
         }
     } else {
         compareFile = file;
         document.getElementById('file-preview-compare').innerHTML = fileBadgeHTML(file, 'compare');
         if (isAudioFile(file.name) && compareFileType === 'doc') {
             switchFileType('audio', 'compare');
             compareFile = file;
             document.getElementById('file-preview-compare').innerHTML = fileBadgeHTML(file, 'compare');
         }
         checkCompareReady();
     }
 }
 function fileBadgeHTML(file, mode) {
     const icon = isAudioFile(file.name) ? '🎙️' : '📄';
     return `<div class="file-badge">
 ${icon} <span>${esc(file.name)}</span>
 <span style="color:var(--text-secondary)">${(file.size / 1024).toFixed(1)} KB</span>
 <button onclick="clearFile('${mode}')" title="Quitar">✕</button>
iv>`;
 }
 function clearFile(mode) {
     if (mode === 'process') {
         currentFile = null;
         document.getElementById('file-input').value = '';
         document.getElementById('file-preview-area').innerHTML = '';
         document.getElementById('btn-process').disabled = true;
     } else {
         compareFile = null;
         document.getElementById('file-input-compare').value = '';
         document.getElementById('file-preview-compare').innerHTML = '';
         checkCompareReady();
     }
 }
 // ── PROCESS ────────────────────────────────────────────────────
 document.getElementById('btn-process').addEventListener('click', runProcess);
 async function runProcess() {
     if (!currentFile) return;
     const isAudio = isAudioFile(currentFile.name);
     const btn = document.getElementById('btn-process');
     btn.disabled = true;
     btn.textContent = isAudio ? 'Transcribiendo y analizando…' : 'Procesando…';
     hideError('process-error');
     document.getElementById('results-container').style.display = 'none';
     // Adapt progress labels for audio
     if (isAudio) {
         document.getElementById('step-1-label').textContent = 'Transcribiendo audio con Whisper…';
         document.getElementById('step-2-label').textContent = 'Enviando transcripción al modelo de IA…';
         document.getElementById('progress-fill').classList.add('audio');
     } else {
         document.getElementById('step-1-label').textContent = 'Validando y extrayendo texto del documento';
         document.getElementById('step-2-label').textContent = 'Enviando al modelo de IA para análisis';
         document.getElementById('progress-fill').classList.remove('audio');
     }
     showProgress(true);
     setStepState(1, 'active'); setProgress(15);
     const fd = new FormData();
     fd.append('file', currentFile);
     fd.append('model', document.getElementById('select-model').value);
     fd.append('template', document.getElementById('select-template').value);
     fd.append('storage', document.getElementById('select-storage').value);
     fd.append('custom_prompt', document.getElementById('input-custom-prompt').value.trim());
     fd.append('temperature', document.getElementById('input-temperature').value);
     fd.append('max_tokens', document.getElementById('select-tokens').value);
     fd.append('audio_language', document.getElementById('select-audio-language').value);
     // Audio transcription takes longer — slower fake ticks
     const delay1 = isAudio ? 4000 : 1400;
     const delay2 = isAudio ? 9000 : 3000;
     const t1 = setTimeout(() => { setStepState(1, 'done'); setStepState(2, 'active'); setProgress(45); }, delay1);
     const t2 = setTimeout(() => setProgress(65), delay2);
     try {
         const res = await fetch(`${API_BASE}/api/process`, { method: 'POST', body: fd });
         const data = await res.json();
         clearTimeout(t1); clearTimeout(t2);
         setStepState(2, 'done'); setStepState(3, 'active'); setProgress(85);
         await sleep(350);
         setStepState(3, 'done'); setProgress(100);
         await sleep(300);
         if (!data.success) throw new Error(data.error || 'Error desconocido');
         processResult = data;
         renderProcessResults(data);
     } catch (err) {
         clearTimeout(t1); clearTimeout(t2);
         showError('process-error', 'process-error-msg', err.message);
     } finally {
         showProgress(false);
         btn.disabled = false;
         btn.textContent = 'Generar Resumen';
     }
 }
 function renderProcessResults(data) {
     const m = data.metrics;
     const isAudio = data.is_audio;
     document.getElementById('met-time').textContent = m.latency != null ? m.latency + 's' : '—';
     document.getElementById('met-tokens').textContent = m.tokens != null ? m.tokens.toLocaleString() : '—';
     document.getElementById('met-actions').textContent = m.actions != null ? m.actions : '—';
     document.getElementById('met-words').textContent = m.word_count != null ? m.word_count.toLocaleString() : '—';
     // Audio: change "Palabras" label to "Palabras transcritas"
     document.getElementById('mc-words-label').textContent = isAudio ? '🎙️ Palabras transcritas' : '📄 Palabras';
     // Audio badge on result card
     document.getElementById('badge-audio').style.display = isAudio ? '' : 'none';
     // Badge de plantilla
     const tmplLabel = (appConfig.templates || []).find(t => t.value === document.getElementById('select-template').value);
     document.getElementById('badge-template').textContent = tmplLabel ? tmplLabel.label : '';
     // Markdown
     document.getElementById('summary-markdown').innerHTML = marked.parse(data.summary_markdown || '');
     // Actions
     const ac = document.getElementById('actions-container');
     if (!data.action_items.length) {
         ac.innerHTML = '<div class="empty-state"><p>📋</p>No se identificaron tareas específicas.</div>';
     } else {
         ac.innerHTML = data.action_items.map((t, i) => {
             const cls = ({ Alta: 'high', Media: 'medium', Baja: 'low' })[t.priority] || '';
             return `<div class="action-card ${cls}">
         <div class="action-task">#${i + 1} — ${esc(t.task)}</div>
         <div class="action-meta">
             <span>👤 ${esc(t.owner || 'Sin asignar')}</span>
             <span>🎯 ${esc(t.priority)}</span>
             ${t.due_date ? `<span>📅 ${esc(t.due_date)}</span>` : ''}
         </div>
     </div>`;
         }).join('');
     }
     // JSON
     document.getElementById('json-code').textContent = JSON.stringify(JSON.parse(data.json_content), null, 2);
     hljs.highlightAll();
     // Storage
     const sr = data.storage;
     const sc = document.getElementById('storage-card');
     sc.style.display = 'block';
     document.getElementById('storage-info').innerHTML = sr.success
         ? `<div class="storage-ok">✓ Guardado</div>
    <div class="sc-row"><div class="sc-label">Destino</div><div class="sc-val">${esc(sr.target)}</div></div>
    <div class="sc-row"><div class="sc-label">Ruta</div><div class="sc-val">${esc(sr.location)}</div></div>
    ${sr.url ? `<div class="sc-row"><a href="${esc(sr.url)}" target="_blank" style="color:var(--accent-color);font-size:0.8rem;">Ver archivo ↗</a></div>` : ''}`
         : `<div class="storage-err">⚠ Error al guardar</div><div style="font-size:0.8rem;color:var(--text-secondary);">${esc(sr.error || '')}</div>`;
     document.getElementById('results-container').style.display = 'block';
     document.getElementById('results-container').scrollIntoView({ behavior: 'smooth', block: 'start' });
 }
 // ── Download ────────────────────────────────────────────────────
 function setupDownloadButtons() {
     document.getElementById('btn-download').addEventListener('click', downloadExport);
     document.getElementById('btn-download-json').addEventListener('click', () => {
         if (!processResult) return;
         downloadBlob(processResult.json_content, `${processResult.filename_base}.json`, 'application/json');
     });
 }
 async function downloadExport() {
     if (!processResult) return;
     const btn = document.getElementById('btn-download');
     btn.disabled = true; btn.textContent = '…';
     try {
         const res = await fetch(`${API_BASE}/api/export`, {
             method: 'POST',
             headers: { 'Content-Type': 'application/json' },
             body: JSON.stringify({
                 format: selectedFmt,
                 summary_markdown: processResult.summary_markdown,
                 filename_base: processResult.filename_base,
                 source_filename: processResult.source_filename,
                 json_content: processResult.json_content,
                 template: document.getElementById('select-template').value,
             }),
         });
         if (!res.ok) throw new Error(await res.text());
         const blob = await res.blob();
         const ext = { pdf: 'pdf', markdown: 'md', docx: 'docx' }[selectedFmt];
         downloadBlob(blob, `${processResult.filename_base}.${ext}`);
     } catch (err) {
         alert('Error al exportar: ' + err.message);
     } finally {
         btn.disabled = false; btn.textContent = '↓ Descargar';
     }
 }
 function downloadBlob(data, filename, mime) {
     const blob = data instanceof Blob ? data : new Blob([data], { type: mime || 'application/octet-stream' });
     const url = URL.createObjectURL(blob);
     const a = document.createElement('a');
     a.href = url; a.download = filename; a.click();
     URL.revokeObjectURL(url);
 }
 // ── COMPARE ────────────────────────────────────────────────────
 function buildModelCards(models) {
     const grid = document.getElementById('model-selector-grid');
     grid.innerHTML = '';
     models.forEach(m => {
         const card = document.createElement('div');
         card.className = 'model-card';
         card.dataset.model = m;
         const provider = m.includes('GPT') ? 'OpenAI'
             : m.includes('Claude') ? 'Anthropic'
                 : m.includes('Gemini') ? 'Google'
                     : m.includes('Groq') ? 'Groq'
                         : m.includes('Local') ? 'Ollama' : '';
         card.innerHTML = `<h4>${esc(m)}</h4>${provider ? `<p>${provider}</p>` : ''}`;
         card.addEventListener('click', () => {
             if (selectedModels.has(m)) { selectedModels.delete(m); card.classList.remove('selected'); }
             else { selectedModels.add(m); card.classList.add('selected'); }
             checkCompareReady();
         });
         grid.appendChild(card);
     });
 }
 function checkCompareReady() {
     document.getElementById('btn-compare').disabled = !(compareFile && selectedModels.size >= 2);
 }
 document.getElementById('btn-compare').addEventListener('click', runComparison);
 async function runComparison() {
     if (!compareFile || selectedModels.size < 2) return;
     const btn = document.getElementById('btn-compare');
     btn.disabled = true;
     btn.textContent = `Comparando ${selectedModels.size} modelos…`;
     hideError('compare-error');
     const container = document.getElementById('comparison-results');
     container.style.display = 'grid';
     container.innerHTML = '';
     selectedModels.forEach(m => {
         const card = document.createElement('div');
         card.className = 'compare-result-card';
         card.id = `cr-${CSS.escape(m)}`;
         card.innerHTML = `
     <div class="compare-header"><h3>${esc(m)}</h3><div class="compare-metrics"><span>⏳ Procesando…</span></div></div>
     <div class="compare-body compare-placeholder"><div class="spinner"></div><span>Generando análisis…</span></div>`;
         container.appendChild(card);
     });
     const fd = new FormData();
     fd.append('file', compareFile);
     fd.append('models', JSON.stringify([...selectedModels]));
     fd.append('template', document.getElementById('select-template').value);
     fd.append('custom_prompt', document.getElementById('input-custom-prompt').value.trim());
     fd.append('audio_language', document.getElementById('select-audio-language').value);
     try {
         const res = await fetch(`${API_BASE}/api/compare`, { method: 'POST', body: fd });
         const data = await res.json();
         if (!data.success) throw new Error(data.error || 'Error desconocido');
         Object.entries(data.results).forEach(([label, r]) => {
             const card = document.getElementById(`cr-${CSS.escape(label)}`);
             if (!card) return;
             card.innerHTML = `
         <div class="compare-header">
             <h3>${esc(label)}</h3>
             <div class="compare-metrics">
                 ${r.latency != null ? `<span>⏱ ${r.latency}s</span>` : ''}
                 ${r.tokens != null ? `<span>🔢 ${r.tokens.toLocaleString()}</span>` : ''}
                 <span>📋 ${r.action_items} tareas</span>
             </div>
         </div>
         <div class="compare-body markdown-body">${marked.parse(r.summary_markdown || '')}</div>`;
         });
     } catch (err) {
         showError('compare-error', 'compare-error-msg', err.message);
         container.style.display = 'none';
     } finally {
         btn.disabled = false; btn.textContent = 'Comparar Modelos';
     }
 }
 // ── HISTORY ────────────────────────────────────────────────────
 function setupHistoryPage() {
     document.getElementById('btn-refresh-history').addEventListener('click', loadHistory);
     document.getElementById('hist-filter').addEventListener('change', renderHistoryRows);
 }
 let historyRecords = [];
 async function loadHistory() {
     try {
         const res = await fetch(`${API_BASE}/api/history`);
         const data = await res.json();
         historyRecords = (data.records || []).reverse();
         updateHistoryStats();
         buildHistoryFilter();
         renderHistoryRows();
     } catch {
         document.getElementById('history-list').innerHTML =
             '<div class="empty-state"><p>⚠️</p>No se pudo cargar el historial. ¿Está la API activa?</div>';
     }
 }
 function updateHistoryStats() {
     const recs = historyRecords;
     if (!recs.length) return;
     const totalTokens = recs.reduce((a, r) => a + (r.tokens_total || 0), 0);
     const avgLatency = recs.reduce((a, r) => a + (r.latency_seconds || 0), 0) / recs.length;
     const uniqueModels = new Set(recs.map(r => r.model_id)).size;
     document.getElementById('h-total').textContent = recs.length;
     document.getElementById('h-tokens').textContent = totalTokens.toLocaleString();
     document.getElementById('h-latency').textContent = avgLatency.toFixed(1) + 's';
     document.getElementById('h-models').textContent = uniqueModels;
 }
 function buildHistoryFilter() {
     const models = ['', ...new Set(historyRecords.map(r => r.model_id))];
     document.getElementById('hist-filter').innerHTML = models.map(m =>
         `<option value="${esc(m)}">${m ? esc(m) : 'Todos los modelos'}</option>`
     ).join('');
 }
 function renderHistoryRows() {
     const filter = document.getElementById('hist-filter').value;
     const rows = filter ? historyRecords.filter(r => r.model_id === filter) : historyRecords;
     const list = document.getElementById('history-list');
     if (!rows.length) {
         list.innerHTML = '<div class="empty-state"><p>📂</p>No hay registros para este filtro.</div>';
         return;
     }
     list.innerHTML = rows.map(r => {
         const date = new Date(r.executed_at).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
         const tmpl = r.template ? r.template.charAt(0).toUpperCase() + r.template.slice(1) : '—';
         const icon = isAudioFile(r.filename) ? '🎙️ ' : '';
         return `<div class="history-row" title="${esc(r.summary_snippet || '')}">
     <div class="h-filename">${icon}${esc(r.filename)}</div>
     <div class="h-model">${esc(r.model_id)}</div>
     <div><span class="badge badge-teal">${esc(tmpl)}</span></div>
     <div class="h-num">${(r.tokens_total || 0).toLocaleString()}</div>
     <div class="h-num">${(r.latency_seconds || 0).toFixed(1)}s</div>
     <div class="h-date">${date}</div>
 </div>`;
     }).join('');
 }
 // ── Progress helpers ────────────────────────────────────────────
 function showProgress(visible) {
     const el = document.getElementById('progress-section');
     el.classList.toggle('visible', visible);
     if (visible) {
         ['step-1', 'step-2', 'step-3'].forEach(id => { document.getElementById(id).className = 'step-item'; });
         ['sn-1', 'sn-2', 'sn-3'].forEach((id, i) => { document.getElementById(id).textContent = i + 1; });
         setProgress(0);
     }
 }
 function setProgress(pct) { document.getElementById('progress-fill').style.width = pct + '%'; }
 function setStepState(n, state) {
     const step = document.getElementById(`step-${n}`);
     const num = document.getElementById(`sn-${n}`);
     step.className = `step-item ${state}`;
     if (state === 'done') num.textContent = '✓';
 }
 // ── Error helpers ───────────────────────────────────────────────
 function showError(bannerId, msgId, msg) {
     document.getElementById(msgId).textContent = msg;
     document.getElementById(bannerId).classList.add('visible');
 }
 function hideError(bannerId) { document.getElementById(bannerId).classList.remove('visible'); }
 // ── Utils ───────────────────────────────────────────────────────
 function esc(s) {
     return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
 }
 function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }



