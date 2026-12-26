/* Sexton Localizer page logic: recordings (library, new localization), one recording (calls + evidence), live. */
(function () {
  'use strict';
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const esc = s => String(s === null || s === undefined ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const store = {
    get(k, d) { try { const v = localStorage.getItem('sexton.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem('sexton.' + k, JSON.stringify(v)); } catch (e) { /* private window */ } }
  };
  async function api(path, body) {
    const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const t = await r.text();
    let j; try { j = JSON.parse(t); } catch (e) { j = { error: t || ('HTTP ' + r.status) }; }
    if (!r.ok && !j.error) j.error = 'HTTP ' + r.status;
    return j;
  }
  function seg(groupSel, attr, onPick) {
    $$(groupSel + ' button[' + attr + ']').forEach(b => b.addEventListener('click', () => {
      $$(groupSel + ' button[' + attr + ']').forEach(x => x.setAttribute('aria-pressed', x === b ? 'true' : 'false'));
      onPick(b.getAttribute(attr), b);
    }));
  }
  function setSeg(groupSel, attr, val) {
    $$(groupSel + ' button[' + attr + ']').forEach(x => x.setAttribute('aria-pressed', x.getAttribute(attr) === String(val) ? 'true' : 'false'));
  }
  const fmtUm = v => (v === null || v === undefined) ? 'not found' : Math.round(v) + ' um';

  /* ------------------------------------------------------------------ theme and tabs */
  function applyTheme(t) { document.documentElement.dataset.theme = t; setSeg('.banner', 'data-theme-set', t); store.set('theme', t); }
  seg('.banner', 'data-theme-set', t => { applyTheme(t); if (STATE.loc) drawRecording(); });
  applyTheme(new URLSearchParams(location.search).get('theme') || store.get('theme', 'dark'));
  function showTab(name) {
    $$('.tab').forEach(t => t.setAttribute('aria-selected', t.dataset.tab === name ? 'true' : 'false'));
    $$('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
    if (name === 'recording') $('#tabRecording').hidden = false;
    store.set('tab', name === 'recording' ? 'recordings' : name);
    if (name === 'live') liveTick(true);
  }
  $$('.tab').forEach(t => t.addEventListener('click', () => showTab(t.dataset.tab)));

  const STATE = { status: null, inspect: null, loc: null, callMode: 'path', jobTimer: null, bundle: null, src: 'replay' };

  async function loadStatus() {
    const s = await api('/api/status');
    STATE.status = s;
    const b = (s.bundles || []).find(x => x.name === s.default_bundle);
    $('#modelChip').textContent = b ? b.title : 'no model bundle found';
    const sel = $('#liveBundle');
    sel.innerHTML = (s.bundles || []).map(x => '<option value="' + esc(x.name) + '"' + (x.name === s.stream_bundle ? ' selected' : '') + '>' + esc(x.title) + '</option>').join('');
    if (s.lucidify && s.lucidify.found && !$('#livePath').value) {
      $('#livePath').placeholder = 'A recording to play as if it were arriving (Lucidify replays ' + (s.lucidify.replay_folder || '-') + ')';
    }
    return s;
  }

  /* ------------------------------------------------------------------ new localization */
  const drop = $('#drop');
  ['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', async e => {
    const items = Array.from(e.dataTransfer.items || []);
    const files = Array.from(e.dataTransfer.files || []);
    let name = files.length ? files[0].name : '';
    let entries = [];
    const it = items.find(i => i.webkitGetAsEntry && i.webkitGetAsEntry());
    if (it) {
      const ent = it.webkitGetAsEntry();
      name = ent.name;
      if (ent.isDirectory) {
        entries = await new Promise(res => ent.createReader().readEntries(es => res(es), () => res([])));
      }
    }
    const listed = await Promise.all(entries.slice(0, 80).filter(x => x.isFile).map(x => new Promise(res => x.file(f => res({ name: f.name, size: f.size }), () => res(null)))));
    showInspect('<p class="muted">Finding "' + esc(name) + '" on this computer...</p>');
    const r = await api('/api/locate', { name: name, files: listed.filter(Boolean), is_dir: entries.length > 0 });
    if (r.path) { $('#path').value = r.path; inspect(r.path); }
    else showInspect('<p>' + esc(r.error || 'The browser does not say where a dropped folder lives, and a folder named "' + name + '" with those files was not found in the usual places.') + ' Use <b>Choose a folder</b> instead.</p>');
  });
  $('#pickFolder').addEventListener('click', async () => { const r = await api('/api/pick', { kind: 'folder', start: $('#path').value }); if (r.path) { $('#path').value = r.path; inspect(r.path); } });
  $('#pickFile').addEventListener('click', async () => { const r = await api('/api/pick', { kind: 'file', start: $('#path').value }); if (r.path) { $('#path').value = r.path; inspect(r.path); } });
  $('#checkPath').addEventListener('click', () => inspect($('#path').value));
  $('#path').addEventListener('keydown', e => { if (e.key === 'Enter') inspect($('#path').value); });

  function showInspect(html) { const el = $('#inspect'); el.hidden = false; el.innerHTML = html; }

  async function inspect(path) {
    if (!path) return;
    showInspect('<p class="muted">Reading the recording\'s headers and a short stretch from the middle...</p>');
    const r = await api('/api/inspect', { path: path });
    STATE.inspect = r;
    if (r.error) { showInspect('<p class="chip err">' + esc(r.error) + '</p>'); return; }
    const d = r.detected || {};
    if (!r.guard) { showInspect('<p>' + esc(d.text || 'Not readable.') + '</p>'); return; }
    const g = r.guard;
    const gcls = g.status === 'listed-mutant' ? 'err' : (g.status === 'unlisted' || g.status === 'no-list') ? '' : 'ok';
    const pr = r.probe || {};
    const sugg = r.bad_suggestions || [];
    const badSet = new Set((pr.bad_channels || []).map(Number).concat(sugg.map(s => s.channel)));
    const n = d.n_channels || pr.n_channels || 0;
    const chips = [];
    for (let c = 1; c <= n; c++) {
      const s = sugg.find(x => x.channel === c);
      if (badSet.has(c) || s) chips.push('<span class="chip" data-ch="' + c + '" aria-pressed="' + (badSet.has(c) ? 'true' : 'false') + '" title="' + esc(s ? s.why : 'set as bad') + '">' + c + (s ? ': ' + esc(s.why) : '') + '</span>');
    }
    const bundles = (STATE.status && STATE.status.bundles) || [];
    showInspect(
      '<p>' + esc(d.text) + '</p>' +
      '<p><span class="chip ' + gcls + '">' + esc(g.text) + '</span></p>' +
      '<div class="kv">' +
      '<span class="k">Name</span><input id="locName" type="text" value="' + esc((d.path || '').split(/[\\/]/).filter(Boolean).slice(-2).join(' ')) + '">' +
      '<span class="k">Contacts</span><span>' + n + ', <input id="pitch" type="number" step="0.5" value="' + (pr.pitch_um || 20) + '" style="width:80px"> um apart</span>' +
      '<span class="k">Contact 1 is</span><div class="seg" id="topSeg"><button data-top="1" aria-pressed="' + (pr.csc1_at_top !== false) + '">at the top</button><button data-top="0" aria-pressed="' + (pr.csc1_at_top === false) + '">at the tip</button></div>' +
      '<span class="k">Bad contacts</span><div><div class="bads" id="bads">' + (chips.join('') || '<span class="muted">none found</span>') + '</div>' +
      '<div class="row gap mt"><input id="addBad" type="text" placeholder="add, e.g. 59, 12" style="width:150px"><span class="muted">Pressed = left out. The suggestions come from 10 s in the middle of the recording.</span></div></div>' +
      '<span class="k">Reading</span><div class="seg" id="modeSeg"><button data-mode="full" aria-pressed="true">Full (20 min, every fold model)</button><button data-mode="quick" aria-pressed="false">Quick look (5 min, one model)</button></div>' +
      '<span class="k">Model</span><select id="bundleSel">' + bundles.map(b => '<option value="' + esc(b.name) + '"' + (b.name === STATE.status.default_bundle ? ' selected' : '') + '>' + esc(b.title) + '</option>').join('') + '</select>' +
      '<span class="k">State</span><div class="seg" id="awakeSeg"><button data-awake="0" aria-pressed="true">Awake throughout</button><button data-awake="1" aria-pressed="false">Find awake stretches</button></div>' +
      '</div>' +
      '<div class="row gap"><button id="go" class="btn"' + (g.status === 'listed-mutant' ? ' disabled' : '') + '>Localize</button>' +
      (g.status === 'listed-mutant' ? '<span class="muted">Refused by the lab rule above.</span>' : '<span class="muted">The result is saved and listed on the right.</span>') + '</div>');
    $$('#bads .chip').forEach(c => c.addEventListener('click', () => c.setAttribute('aria-pressed', c.getAttribute('aria-pressed') === 'true' ? 'false' : 'true')));
    seg('#topSeg', 'data-top', () => { }); seg('#modeSeg', 'data-mode', () => { }); seg('#awakeSeg', 'data-awake', () => { });
    $('#go').addEventListener('click', startJob);
  }

  async function startJob() {
    const r = STATE.inspect;
    const bad = $$('#bads .chip').filter(c => c.getAttribute('aria-pressed') === 'true').map(c => +c.dataset.ch);
    ($('#addBad').value || '').split(/[ ,;]+/).filter(Boolean).forEach(x => { if (!isNaN(+x)) bad.push(+x); });
    const probe = Object.assign({}, r.probe, {
      pitch_um: +$('#pitch').value, bad_channels: Array.from(new Set(bad)).sort((a, b) => a - b),
      csc1_at_top: $('#topSeg button[aria-pressed="true"]').dataset.top === '1'
    });
    const options = {
      mode: $('#modeSeg button[aria-pressed="true"]').dataset.mode, bundle: $('#bundleSel').value,
      find_awake: $('#awakeSeg button[aria-pressed="true"]').dataset.awake === '1'
    };
    const j = await api('/api/localize', { path: r.detected.path, name: $('#locName').value, probe: probe, options: options });
    if (j.error) { $('#job').hidden = false; $('#job').innerHTML = '<p class="chip err">' + esc(j.error) + '</p>'; return; }
    pollJob(j.job);
  }

  const STEPS = [['read', 'Read'], ['features', 'Markers'], ['model', 'Models'], ['evidence', 'Evidence'], ['done', 'Saved']];
  function pollJob(id) {
    clearInterval(STATE.jobTimer);
    const el = $('#job'); el.hidden = false;
    STATE.jobTimer = setInterval(async () => {
      const s = await api('/api/job?id=' + encodeURIComponent(id));
      const k = STEPS.findIndex(x => x[0] === s.stage);
      el.innerHTML = '<div class="steps">' + STEPS.map((x, i) => '<div class="step ' + (i < k || s.stage === 'done' ? 'done' : i === k ? 'on' : '') + '">' + x[1] + '</div>').join('') + '</div>' +
        '<div class="bar"><i style="width:' + Math.round(100 * ((Math.max(0, k) + (s.frac || 0)) / STEPS.length)) + '%"></i></div>' +
        '<p class="mt">' + esc(s.msg || '') + ' <span class="muted">(' + (s.elapsed_s || 0) + ' s)</span></p>' +
        (s.error ? '<p class="chip err mt">' + esc(s.error) + '</p>' : '') +
        '<div class="log">' + (s.log || []).map(l => esc(l[0] + ' s  ' + l[2])).join('\n') + '</div>' +
        (!s.done ? '<button class="btn ghost mt" id="stopJob">Stop</button>' : '');
      const sb = $('#stopJob'); if (sb) sb.onclick = () => api('/api/job/stop', { id: id });
      if (s.done) {
        clearInterval(STATE.jobTimer);
        await loadLibrary();
        if (s.result) openLoc(s.result);
      }
    }, 900);
  }

  /* ------------------------------------------------------------------ library */
  async function loadLibrary() {
    const L = await api('/api/library');
    STATE.library = Array.isArray(L) ? L : [];
    renderLibrary();
  }
  function renderLibrary() {
    const q = ($('#libSearch').value || '').toLowerCase();
    const L = (STATE.library || []).filter(x => !q || JSON.stringify(x).toLowerCase().includes(q));
    const el = $('#library');
    if (!L.length) { el.innerHTML = '<div class="empty">No localizations yet. Drop a recording on the left.</div>'; return; }
    el.innerHTML = L.map((x, i) =>
      '<div class="item" data-id="' + esc(x.id) + '"><canvas data-i="' + i + '"></canvas><div>' +
      '<div class="t">' + esc(x.name) + '</div><div class="s">' + esc(x.sentence || '') + '</div>' +
      '<div class="m">' + esc(x.created || '') + ' | ' + esc(x.model || '') + (x.review && x.review.last ? ' | reviewed: ' + esc(x.review.last.verdict || '') : '') + '</div></div></div>').join('');
    $$('#library .item').forEach(it => it.addEventListener('click', () => openLoc(it.dataset.id)));
    $$('#library canvas').forEach(cv => {
      const x = L[+cv.dataset.i];
      const g = Plot.hidpi(cv, 26, 92);
      const n = x.n_rows || 1;
      (x.band_rows || []).forEach(b => {
        g.fillStyle = Plot.COLOR[b.cls] || '#888';
        g.fillRect(0, 92 * b.first / n, 26, 92 * (b.last - b.first + 1) / n + 0.5);
      });
    });
  }
  $('#libSearch').addEventListener('input', renderLibrary);

  /* ------------------------------------------------------------------ one recording */
  async function openLoc(id) {
    const L = await api('/api/loc?id=' + encodeURIComponent(id));
    if (L.error) { alert(L.error); return; }
    STATE.loc = L;
    $('#tabRecording').hidden = false;
    showTab('recording');
    $('#recName').textContent = L.name;
    const m = L.model || {};
    $('#recMeta').textContent = (L.source_path || '') + ' | ' + (m.title || m.bundle || '') + ' (' + (m.members || []).length + ' model' + ((m.members || []).length === 1 ? '' : 's') + ') | ' + (L.created || '') + (L.timing && L.timing.total_s ? ' | ' + L.timing.total_s + ' s' : '');
    $('#recSentence').textContent = (L.result || {}).sentence || '';
    $('#recCsv').href = '/api/loc/csv?id=' + encodeURIComponent(L.id);
    $('#rereadSel').innerHTML = ((STATE.status && STATE.status.bundles) || []).map(b => '<option value="' + esc(b.name) + '"' + (b.name === (L.model || {}).bundle ? ' selected' : '') + '>' + esc(b.title) + '</option>').join('');
    $('#reread').disabled = !L.shard;
    $('#callDs').hidden = !(L.ds && L.ds.call);
    if ($('#callDs').hidden && STATE.callMode === 'ds') { STATE.callMode = 'path'; setSeg('.figbar', 'data-callmode', 'path'); }
    drawRecording();
    renderWhy();
    renderReview();
    renderAtlas(L);
  }

  async function renderAtlas(L) {
    const el = $('#atlas');
    el.innerHTML = '<p class="muted">Matching the localization to the atlas (the first time takes a few seconds)...</p>';
    const A = await api('/api/atlas?id=' + encodeURIComponent(L.id));
    if (STATE.loc !== L) return;
    if (A.error) { el.innerHTML = '<p class="muted">' + esc(A.error) + '</p>'; return; }
    const m = A.match, ext = A.extent;
    el.innerHTML = '<div><canvas id="cvAtlas"></canvas></div><div class="facts">' +
      '<h2>Where in the brain</h2>' +
      '<p>Best atlas track: <b>AP ' + m.ap_mm.toFixed(2) + ' mm, ML ' + m.ml_mm.toFixed(2) + ' mm</b> from bregma (vertical).</p>' +
      '<p>Top contact <b>' + Math.round(m.top_below_surface_um) + ' um</b> below the brain surface (90% range ' + (m.top_below_surface_90[0] === null ? '-' : Math.round(m.top_below_surface_90[0]) + '-' + Math.round(m.top_below_surface_90[1])) + ' um); tip ' + Math.round(m.tip_below_surface_um) + ' um.</p>' +
      '<p>' + Math.round(100 * m.agree_with_call) + '% of good contacts are called the layer the atlas has there along this track (stretch ' + m.stretch.toFixed(2) + ').</p>' +
      '<p class="note muted">' + esc(m.note) + '. The line: the most likely probe, contact 1 to the tip. Blue haze: other tracks and depths that also fit, fading as they get less likely (summed over AP). Beside the line, from the recording itself: triangles = dentate-spike sinks, circle = their source. The map answers where the probe sat; the dentate spikes answer whether both blades show in the signal; the two can disagree.</p></div>';
    const img = new Image();
    img.onload = () => {
      const cv = $('#cvAtlas'); if (!cv) return;
      const w = cv.clientWidth || 480, h = Math.round(w * img.height / img.width);
      const g = Plot.hidpi(cv, w, h);
      g.drawImage(img, 0, 0, w, h);
      const X = ml => (ml - ext.ml_mm[0]) / (ext.ml_mm[1] - ext.ml_mm[0]) * w;
      const Y = dv => (dv - ext.dv_um[0]) / (ext.dv_um[1] - ext.dv_um[0]) * h;
      const rows = L.probe.rows;
      const span = rows[rows.length - 1].depth_um;
      // the haze: every candidate probe that also fits, weighted, rasterized and blurred (12-18, the user: "a clean
      // line with a confidence blue shade around it", as the PTEN maps draw it)
      const tr = m.tracks || [];
      if (tr.length) {
        const W = Math.max(1, Math.round(w)), H = Math.max(1, Math.round(h));
        const D = new Float32Array(W * H);
        const half = Math.max(1, Math.round(Math.abs(X(ext.ml_mm[0] + (m.ml_step_mm || 0.15) / 2) - X(ext.ml_mm[0]))));
        tr.forEach(t => {
          const x = Math.round(X(t[0])), y0 = Math.max(0, Math.round(Y(t[1]))), y1 = Math.min(H - 1, Math.round(Y(t[1] + t[2] * span)));
          for (let xx = Math.max(0, x - half); xx <= Math.min(W - 1, x + half); xx++)
            for (let yy = y0; yy <= y1; yy++) D[yy * W + xx] += t[3];
        });
        const blur = (A, r) => {  // separable box blur, two passes each way, from running sums
          const B = new Float32Array(A.length), P = new Float64Array(Math.max(W, H) + 1);
          for (let pass = 0; pass < 2; pass++) {
            for (let y = 0; y < H; y++) {
              P[0] = 0; for (let x = 0; x < W; x++) P[x + 1] = P[x] + A[y * W + x];
              for (let x = 0; x < W; x++) B[y * W + x] = (P[Math.min(W, x + r + 1)] - P[Math.max(0, x - r)]) / (2 * r + 1);
            }
            for (let x = 0; x < W; x++) {
              P[0] = 0; for (let y = 0; y < H; y++) P[y + 1] = P[y] + B[y * W + x];
              for (let y = 0; y < H; y++) A[y * W + x] = (P[Math.min(H, y + r + 1)] - P[Math.max(0, y - r)]) / (2 * r + 1);
            }
          }
          return A;
        };
        blur(D, Math.max(3, half));  // the ML grid is coarse (0.15 mm): blur over a grid step so the haze has no hard edges
        let mx = 0; for (let i = 0; i < D.length; i++) mx = Math.max(mx, D[i]);
        const off = document.createElement('canvas'); off.width = W; off.height = H;
        const og = off.getContext('2d'), im = og.createImageData(W, H);
        for (let i = 0; i < D.length; i++) {
          const a = mx > 0 ? Math.pow(D[i] / mx, 0.6) : 0;
          im.data[4 * i] = 42; im.data[4 * i + 1] = 120; im.data[4 * i + 2] = 214; im.data[4 * i + 3] = Math.round(255 * 0.8 * a);
        }
        og.putImageData(im, 0, 0);
        g.drawImage(off, 0, 0, w, h);
      }
      // the most likely probe: a thin shank from the brain surface, then the 64 contacts as one clean line
      const x = X(m.ml_mm), yt = Y(m.top_dv_um), yb = Y(m.top_dv_um + m.stretch * span);
      g.lineCap = 'round';
      g.strokeStyle = 'rgba(255,255,255,.55)'; g.lineWidth = 1; g.beginPath(); g.moveTo(x, Y(Math.max(ext.dv_um[0], m.surface_dv_um))); g.lineTo(x, yt); g.stroke();
      // one clean line, in the page's text colour on a halo of its background, so it reads in either theme
      const ink = Plot.css('--text') || '#e9f2ed', halo = Plot.css('--bg') || '#0a1310';
      g.strokeStyle = halo; g.lineWidth = 6; g.beginPath(); g.moveTo(x, yt); g.lineTo(x, yb); g.stroke();
      g.strokeStyle = ink; g.lineWidth = 2.6; g.beginPath(); g.moveTo(x, yt); g.lineTo(x, yb); g.stroke();
      g.fillStyle = ink; g.font = '11px ' + Plot.css('--sans');
      g.fillText('contact 1', x + 7, yt + 4); g.fillText('contact ' + rows.length, x + 7, yb + 4);
      // the recording's own dentate spikes on the same line (12-18): a map can put the probe through both blades while the
      // DSs show one; drawing both lets the two answers be compared (triangles: DS sinks, circle: DS source)
      const ds = L.ds || {}, mc = ds.miss_check || {};
      const at = row => Y(m.top_dv_um + m.stretch * rows[Math.max(0, Math.min(rows.length - 1, row))].depth_um);
      const mark = (row, kind) => {
        if (row === null || row === undefined) return;
        const yy = at(row), xx = x - 12;
        g.beginPath();
        if (kind === 'source') g.arc(xx, yy, 4.5, 0, 2 * Math.PI);
        else if (kind === 'up') { g.moveTo(xx - 5, yy - 4); g.lineTo(xx + 5, yy - 4); g.lineTo(xx, yy + 4); }
        else { g.moveTo(xx - 5, yy + 4); g.lineTo(xx + 5, yy + 4); g.lineTo(xx, yy - 4); }
        g.closePath();
        g.fillStyle = kind === 'source' ? '#c0392b' : '#2a5cb8'; g.fill();
        g.strokeStyle = halo; g.lineWidth = 1.2; g.stroke();
      };
      const src = mc.source !== undefined ? mc.source : ds.source;
      mark(mc.sink_up !== undefined ? mc.sink_up : ds.sink_up, 'up');
      mark(src, 'source');
      mark(mc.sink_lo !== undefined ? mc.sink_lo : ds.sink_lo, 'lo');
      g.fillText('AP ' + m.ap_mm.toFixed(2) + ' mm (coronal), right hemisphere', 8, 16);
    };
    img.src = A.image;
  }
  seg('.figbar', 'data-callmode', v => { STATE.callMode = v; drawRecording(); });
  $('#reread').addEventListener('click', async () => {
    const j = await api('/api/loc/reread', { id: STATE.loc.id, bundle: $('#rereadSel').value });
    if (j.error) { alert(j.error); return; }
    showTab('recordings');
    pollJob(j.job);
  });
  $('#recRename').addEventListener('click', async () => {
    const n = prompt('Name for this localization', STATE.loc.name); if (!n) return;
    await api('/api/loc/rename', { id: STATE.loc.id, name: n }); STATE.loc.name = n; $('#recName').textContent = n; loadLibrary();
  });
  $('#recRemove').addEventListener('click', async () => {
    if (!confirm('Remove this localization from the list? It is moved to localizations/_removed, not deleted.')) return;
    await api('/api/loc/remove', { id: STATE.loc.id }); STATE.loc = null; await loadLibrary(); showTab('recordings');
  });

  function layoutRows(depth, top, H) {
    const pitch = depth.length > 1 ? Math.abs(depth[1] - depth[0]) || 20 : 20;
    const d0 = depth[0] - pitch / 2, d1 = depth[depth.length - 1] + pitch / 2;
    const y = d => top + (d - d0) / (d1 - d0) * H;
    return depth.map(d => ({ y0: y(d - pitch / 2), y1: y(d + pitch / 2), d: d }));
  }

  function drawRecording() {
    const L = STATE.loc; if (!L) return;
    const res = L.result, ev = L.evidence || {}, rowsMeta = L.probe.rows;
    const depth = rowsMeta.map(r => r.depth_um);
    const R = depth.length;
    const H = Math.max(480, Math.min(980, R * 11));
    const TOP = 6;
    const rows = layoutRows(depth, TOP, H);
    const dsCall = (L.ds && L.ds.call) || null;
    const mode = (STATE.callMode === 'ds' && !dsCall) ? 'path' : STATE.callMode;
    const names = res.classes, cls = mode === 'path' ? res.path : mode === 'ds' ? dsCall.path : res.argmax;
    const bandsShown = mode === 'ds' ? dsCall.bands : res.bands;
    const fig = $('#fig');
    fig.innerHTML = '';
    const wrap = document.createElement('div'); wrap.className = 'figcols'; fig.appendChild(wrap);
    const textCol = Plot.css('--text-2');
    function col(cap, w, draw) {
      const c = document.createElement('div'); c.className = 'fcol';
      c.innerHTML = '<div class="cap">' + cap + '</div>';
      const cv = document.createElement('canvas'); c.appendChild(cv); wrap.appendChild(c);
      const g = Plot.hidpi(cv, w, H + TOP * 2);
      draw(g, w);
      cv.addEventListener('mousemove', e => hover(e, cv, rows));
      cv.addEventListener('mouseleave', () => { $('#tip').hidden = true; $$('.hline').forEach(x => x.remove()); });
      return cv;
    }
    // contacts and depth
    col('Contact<br>depth (um)', 64, g => {
      g.font = '11px ' + Plot.css('--mono'); g.fillStyle = textCol; g.textBaseline = 'middle';
      const every = Math.max(1, Math.round(R / 32));
      rowsMeta.forEach((r, i) => {
        if (r.bad) { g.fillStyle = Plot.css('--err'); g.fillRect(0, rows[i].y0, 4, rows[i].y1 - rows[i].y0); g.fillStyle = textCol; }
        if (i % every === 0) { g.textAlign = 'left'; g.fillText(String(r.channel), 7, (rows[i].y0 + rows[i].y1) / 2); g.textAlign = 'right'; g.fillText(String(Math.round(r.depth_um)), 62, (rows[i].y0 + rows[i].y1) / 2); }
      });
    });
    col('Layer<br>' + (mode === 'path' ? '(order)' : mode === 'ds' ? '(DS prior)' : '(alone)'), 54, (g, w) => Plot.rail(g, cls, rows, 0, w, names, res.short));
    col('Probability<br>of each layer', 84, (g, w) => Plot.probStack(g, res.P, rows, 0, w, names));
    col(((L.model || {}).members || []).length > 1 ? 'Models<br>agree' : 'Alone =<br>order', 26, (g, w) => {
      res.agree.forEach((a, i) => { g.fillStyle = a >= 0.99 ? Plot.css('--ok') : a >= 0.6 ? Plot.css('--warn') : Plot.css('--err'); g.globalAlpha = 0.35 + 0.65 * a; g.fillRect(0, rows[i].y0, w * a, rows[i].y1 - rows[i].y0); });
      g.globalAlpha = 1;
    });
    const tcsd = ev.theta_csd;
    if (tcsd) {
      col('Theta CSD, cycle average<br>(' + tcsd.n_troughs + ' troughs)', 190, (g, w) => {
        Plot.heat(g, tcsd.csd, rows, 0, w, tcsd.scale);
        const A = tcsd.lfp, mx = Math.max(1e-9, ...A.flat().filter(x => x !== null).map(Math.abs));
        const pitchPx = (rows[0].y1 - rows[0].y0);
        g.strokeStyle = document.documentElement.dataset.theme === 'light' ? 'rgba(0,0,0,.55)' : 'rgba(255,255,255,.55)'; g.lineWidth = 0.7;
        A.forEach((row, i) => { g.beginPath(); row.forEach((v, j) => { const x = j / (row.length - 1) * w, y = (rows[i].y0 + rows[i].y1) / 2 - (v || 0) / mx * pitchPx * 1.5; j ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke(); });
        g.strokeStyle = textCol; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(w / 2, TOP); g.lineTo(w / 2, H + TOP); g.stroke(); g.setLineDash([]);
        borderLines(g, w);
      });
    }
    const sw = ev.sharp_wave;
    if (sw) {
      col('Sharp-wave CSD<br>(' + sw.n_events + ' ripples)', 150, (g, w) => { Plot.heat(g, sw.csd, rows, 0, w, sw.scale); borderLines(g, w); });
    }
    const C = ev.curves || {};
    const curves = [['theta', 'Theta power<br>(walking)', '#0D9488'], ['ripple', 'Ripple power<br>(still)', '#C2410C'],
      [C.mua ? 'mua' : 'hf', C.mua ? 'Multiunit<br>(600-6,000 Hz)' : '200-400 Hz<br>(spiking proxy)', '#8B8B8B'],
      ['slow_gamma', 'Slow gamma<br>(25-45 Hz)', '#7C3AED'], ['mid_gamma', 'Mid gamma<br>(60-100 Hz)', '#DB2777'],
      ['theta_phase', 'Theta phase<br>(deg)', '#2563EB']];
    curves.forEach(([k, cap, colr]) => {
      if (!C[k]) return;
      col(cap, 92, (g, w) => {
        g.strokeStyle = Plot.css('--line-soft'); g.lineWidth = 1; g.strokeRect(0.5, TOP, w - 1, H);
        Plot.curve(g, C[k], rows, 0, w, colr);
        borderLines(g, w);
      });
    });
    col('Physiology<br>markers', 150, (g, w) => {
      g.font = '11px ' + Plot.css('--sans'); g.textBaseline = 'middle'; g.textAlign = 'left';
      (ev.landmarks || []).forEach(m => {
        const i = m.row; if (!rows[i]) return;
        const y = (rows[i].y0 + rows[i].y1) / 2;
        g.fillStyle = '#C2410C'; g.fillRect(0, y - 1, 14, 3);
        g.fillStyle = Plot.css('--text'); g.fillText(m.text, 18, y);
      });
    });
    function borderLines(g, w) {
      const b = bandsShown || [];
      g.strokeStyle = 'rgba(13,148,136,.85)'; g.lineWidth = 1;
      for (let k = 1; k < b.length; k++) { const y = rows[b[k].first].y0; g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
    }
    // legend
    const used = Array.from(new Set(cls)).sort((a, b) => a - b);
    $('#legend').innerHTML = used.map(k => '<span><i style="background:' + (Plot.COLOR[names[k]] || '#888') + '"></i>' + esc(res.names[names[k]] || names[k]) + '</span>').join('') +
      '<span><i style="background:rgba(13,148,136,.85)"></i>borders of the call, drawn across the evidence</span>';
  }

  function hover(e, cv, rows) {
    const L = STATE.loc; if (!L) return;
    const r = cv.getBoundingClientRect(), y = e.clientY - r.top;
    let i = rows.findIndex(x => y >= x.y0 && y < x.y1);
    if (i < 0) return;
    const res = L.result, names = res.classes, m = L.probe.rows[i];
    const top = res.P[i].map((p, k) => [p, k]).sort((a, b) => b[0] - a[0]).slice(0, 3);
    const C = (L.evidence || {}).curves || {};
    const fmt = (k, d) => C[k] && C[k][i] !== null && C[k][i] !== undefined ? (+C[k][i]).toFixed(d) : '-';
    const tip = $('#tip');
    tip.hidden = false;
    tip.innerHTML = '<b>Contact ' + m.channel + '</b>, ' + Math.round(m.depth_um) + ' um from the top' + (m.bad ? ' <span class="chip err">bad</span>' : '') +
      '<br>Call: <b>' + esc(res.names[names[res.path[i]]]) + '</b>' +
      '<br>' + top.map(([p, k]) => esc(res.short[names[k]] || names[k]) + ' ' + Math.round(100 * p) + '%').join(', ') +
      '<br>Models agreeing: ' + Math.round(100 * res.agree[i]) + '%' +
      '<br>Theta ' + fmt('theta', 1) + ', ripple ' + fmt('ripple', 2) + (C.mua ? ', multiunit ' + fmt('mua', 1) : ', 200-400 Hz ' + fmt('hf', 2)) + ', theta phase ' + fmt('theta_phase', 0);
    tip.style.left = Math.min(window.innerWidth - 360, e.clientX + 16) + 'px';
    tip.style.top = Math.min(window.innerHeight - 140, e.clientY + 12) + 'px';
    $$('.hline').forEach(x => x.remove());
    const wrap = $('#fig .figcols'), wr = wrap.getBoundingClientRect();
    const line = document.createElement('div'); line.className = 'hline';
    line.style.cssText = 'position:absolute;left:0;height:1px;pointer-events:none;background:' + Plot.css('--accent') + ';width:' + wrap.scrollWidth + 'px;top:' + (r.top - wr.top + (rows[i].y0 + rows[i].y1) / 2) + 'px';
    wrap.style.position = 'relative'; wrap.appendChild(line);
  }

  const GROUPS = [
    ['CA1 pyramidal layer', 'sp_centre', ['A01', 'A02', 'A03', 'A06', 'A14'], 'ca1sp'],
    ['Hippocampal fissure', 'fissure', ['A04', 'A07', 'A09', 'A10'], 'ca1slm'],
    ['Dentate granule layer', 'gcl_centre', ['A11', 'A15'], 'gcl'],
    ['Hilus', 'hilus_centre', ['A12'], 'hil']];

  function renderWhy() {
    const L = STATE.loc, res = L.result, ev = L.evidence || {}, rowsMeta = L.probe.rows;
    const depth = rowsMeta.map(r => r.depth_um);
    const contactAt = um => { if (um === null || um === undefined) return null; let b = 0; depth.forEach((d, i) => { if (Math.abs(d - um) < Math.abs(depth[b] - um)) b = i; }); return rowsMeta[b].channel; };
    const ag = L.agreement || [];
    const C = ev.curves || {};
    const peak = k => { const v = C[k]; if (!v) return null; let b = -1; v.forEach((x, i) => { if (x !== null && (b < 0 || x > v[b])) b = i; }); return b < 0 ? null : b; };
    const facts = [];
    const pt = peak('theta'), pr = peak('ripple'), pm = peak(C.mua ? 'mua' : 'hf');
    if (pr !== null) facts.push('Ripple power peaks at contact ' + rowsMeta[pr].channel + ' (' + Math.round(depth[pr]) + ' um)');
    if (pt !== null) facts.push('Theta power peaks at contact ' + rowsMeta[pt].channel + ' (' + Math.round(depth[pt]) + ' um)');
    if (pm !== null) facts.push((C.mua ? 'Multiunit activity' : '200-400 Hz power') + ' peaks at contact ' + rowsMeta[pm].channel + ' (' + Math.round(depth[pm]) + ' um)');
    let html = '';
    GROUPS.forEach(([title, key, ids, cls]) => {
      const v = res.borders[key];
      const k = res.classes.indexOf(cls);
      const band = (res.bands || []).filter(b => b.cls === cls).sort((a, b) => (b.last - b.first) - (a.last - a.first))[0];
      const items = ag.filter(a => ids.includes(a.anchor));
      html += '<div class="layer"><div class="lt"><b>' + title + '</b><span class="mono">' + (v === null || v === undefined ? '<span class="chip">not on this probe</span>' : Math.round(v) + ' um, contact ' + contactAt(v)) + '</span></div>';
      if (band) {
        const agr = res.agree.slice(band.first, band.last + 1);
        html += '<div class="note">Model: ' + Math.round(100 * band.mean_p) + '% probability across its contacts; fold models agree on ' + Math.round(100 * agr.reduce((a, b) => a + b, 0) / agr.length) + '% of them.</div>';
      }
      if (items.length) {
        html += '<ul>' + items.map(a => '<li><span class="chip ' + (a.verdict === 'agrees' ? 'ok' : a.verdict === 'close' ? 'warn' : 'err') + '">' + a.verdict + '</span> ' +
          esc(a.marker) + ' at ' + Math.round(a.marker_um) + ' um puts the ' + esc(a.what) + ' at ' + Math.round(a.expected_um) + ' um (literature: offset ' + a.offset_um + ' +- ' + a.spread_um + ' um); the call puts it at ' + Math.round(a.model_um) + ' um (' + (a.diff_um > 0 ? '+' : '') + Math.round(a.diff_um) + ' um).' +
          (a.in_training_loss ? ' <span class="muted">(this marker was in the model\'s training loss)</span>' : '') + '</li>').join('') + '</ul>';
      } else if (v !== null && v !== undefined) {
        html += '<div class="note">No physiological marker of this layer was detected on this probe.</div>';
      }
      html += '</div>';
    });
    html += dsBlock(L.ds, rowsMeta);
    const notes = [];
    if (facts.length) notes.push('<b>Seen on this probe:</b> ' + facts.map(esc).join('; ') + '.');
    if ((L.model || {}).family_note) notes.push(esc(L.model.family_note) + '.');
    if ((L.model || {}).lab_note) notes.push(esc(L.model.lab_note));
    if ((L.model || {}).what) notes.push('Model: ' + esc(L.model.what) + '.');
    if (L.guard) notes.push(esc(L.guard.text));
    if (ev.theta_csd && ev.theta_csd.excluded_rows && ev.theta_csd.excluded_rows.length) notes.push('Left out of the CSD maps (each made an isolated CSD spike with opposite-signed neighbours, the mark of a contact with its own gain): contacts ' + ev.theta_csd.excluded_rows.map(i => rowsMeta[i].channel).join(', ') + '.');
    html += '<div class="layer"><div class="note">' + notes.join('<br>') + '</div></div>';
    $('#why').innerHTML = html;
  }

  // The dentate-spike reading: the DS-triggered CSD down the probe (sinks left, blue), its sinks marked, and the call
  // again with the reading as a prior.
  function dsBlock(ds, rowsMeta) {
    if (!ds) return '';
    let h = '<div class="layer"><div class="lt"><b>Dentate spikes</b><span class="mono">' +
      (ds.ok ? (ds.two_blades ? '<span class="chip">sinks on both sides</span>' : (ds.sink_up === null || ds.sink_up === undefined) ? '<span class="chip">no claim</span>' : '<span class="chip">upper blade</span>') : '<span class="chip">no reading</span>') + '</span></div>';
    h += '<div class="note">' + esc(ds.text || ds.why || '') + '</div>';
    const mc = ds.miss_check;
    if (mc && mc.verdict)
      h += '<div class="note"><b>For dentate-spike work:</b> <span class="chip ' + (mc.verdict === 'Miss' ? 'err' : mc.weak ? 'warn' : 'ok') + '">' +
        (mc.verdict === 'Miss' ? 'Miss' : mc.weak ? 'Hit, borderline' : 'Hit') + '</span> ' + esc(mc.why) +
        (mc.verdict === 'Miss' && ds.two_blades ? '<br><span class="muted">The reading above counts any sink on each side of the source; this check does not count sinks within two contacts of it (any peaked potential puts a sink there) or sinks that are not part of the event.</span>' : '') +
        '<br><span class="muted">Checked against the lab sheet\'s PTEN Hits and Misses (README, "Hit or Miss"); a borderline recording can change with the minutes read.</span></div>';
    if (ds.ok && ds.profile) {
      const p = ds.profile, n = p.length, W = 220, H = Math.max(160, n * 3.4), x0 = W / 2;
      const y = i => 4 + (H - 8) * i / Math.max(1, n - 1);
      const pts = p.map((v, i) => (x0 + v * (W / 2 - 6)).toFixed(1) + ',' + y(i).toFixed(1)).join(' ');
      const mark = (i, lab) => i === null || i === undefined ? '' : '<line x1="0" x2="' + W + '" y1="' + y(i) + '" y2="' + y(i) + '" class="dsmark"/><text x="' + (W - 3) + '" y="' + (y(i) - 3) + '" text-anchor="end" class="dslab">' + lab + ' (contact ' + rowsMeta[i].channel + ')</text>';
      h += '<svg class="dsprof" viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Dentate-spike CSD down the probe">' +
        '<line x1="' + x0 + '" x2="' + x0 + '" y1="0" y2="' + H + '" class="dsaxis"/><polyline points="' + pts + '" class="dsline"/>' +
        mark(ds.sink_up, 'upper sink') + mark(ds.sink_lo, 'lower sink') + '</svg>';
      h += '<div class="note muted">DS-triggered CSD, contact 1 at the top; sinks to the left.</div>';
    }
    if (ds.ok && ds.sink_up !== null && ds.sink_up !== undefined)
      h += '<div class="note muted">Tentative DS1 / DS2 split by how far out each sink sits: ' + (ds.ds1 ? ds.ds1 + ' / ' + ds.ds2 : 'one population (all DS2)') + '. Not validated: on the PTEN controls it does not reproduce the curated split.</div>';
    if (ds.call) h += '<div class="note"><b>With the dentate spikes as a prior:</b> ' + esc(ds.call.sentence) + '</div>';
    return h + '</div>';
  }

  function renderReview() {
    const L = STATE.loc, rv = (L.review || {}).last;
    const b = L.result.borders || {};
    $('#review').innerHTML = '<div class="review">' +
      (rv ? '<p class="note">Last review ' + esc(rv.when) + ': <b>' + esc(rv.verdict) + '</b>' + (rv.note ? ', "' + esc(rv.note) + '"' : '') + '</p>' : '') +
      '<div class="seg mt" id="rvSeg"><button data-rv="looks right" aria-pressed="true">Looks right</button><button data-rv="needs a correction" aria-pressed="false">Needs a correction</button></div>' +
      '<div class="kv mt"><span class="k">CA1 pyramidal centre</span><input id="rvSp" type="number" value="' + (b.sp_centre === null || b.sp_centre === undefined ? '' : Math.round(b.sp_centre)) + '">' +
      '<span class="k">Fissure</span><input id="rvFis" type="number" value="' + (b.fissure === null || b.fissure === undefined ? '' : Math.round(b.fissure)) + '">' +
      '<span class="k">Granule layer centre</span><input id="rvGcl" type="number" value="' + (b.gcl_centre === null || b.gcl_centre === undefined ? '' : Math.round(b.gcl_centre)) + '"></div>' +
      '<textarea id="rvNote" class="mt" placeholder="What you see (saved with the time)"></textarea>' +
      '<button id="rvSave" class="btn mt">Save review</button>' +
      '<p class="note">Saved beside this localization (um from the top contact). Reviews are notes for the lab; they train nothing unless the lab decides so.</p></div>';
    seg('#rvSeg', 'data-rv', () => { });
    $('#rvSave').addEventListener('click', async () => {
      const num = s => { const v = $(s).value; return v === '' ? null : +v; };
      const r = await api('/api/loc/review', { id: L.id, verdict: $('#rvSeg button[aria-pressed="true"]').dataset.rv, note: $('#rvNote').value,
        borders_um: { sp_centre: num('#rvSp'), fissure: num('#rvFis'), gcl_centre: num('#rvGcl') } });
      if (r.ok) { L.review = r.review; renderReview(); loadLibrary(); }
    });
  }

  /* ------------------------------------------------------------------ live */
  seg('.livebar', 'data-src', v => { STATE.src = v; $('#livePath').disabled = v === 'rig'; $('#livePick').disabled = v === 'rig'; });
  $('#livePick').addEventListener('click', async () => { const r = await api('/api/pick', { kind: 'folder', start: $('#livePath').value }); if (r.path) $('#livePath').value = r.path; });
  $('#liveStart').addEventListener('click', async () => {
    const speed = +($('.livebar button[data-speed][aria-pressed="true"]') || { dataset: { speed: 1 } }).dataset.speed;
    const mode = ($('.livebar button[data-mode][aria-pressed="true"]') || { dataset: { mode: 'held' } }).dataset.mode;
    const r = await api('/api/stream/start', { source: STATE.src, path: $('#livePath').value, speed: speed, mode: mode, bundle: $('#liveBundle').value, loop: true });
    if (r.error) { $('#liveStatus').innerHTML = '<span class="chip err">' + esc(r.error) + '</span>'; return; }
    $('#liveStop').disabled = false;
    liveTick(true);
  });
  $('#liveStop').addEventListener('click', async () => { await api('/api/stream/control', { action: 'stop' }); $('#liveStop').disabled = true; });
  seg('.livebar', 'data-play', v => api('/api/stream/control', { action: v === 'pause' ? 'pause' : 'play' }));
  seg('.livebar', 'data-speed', v => api('/api/stream/control', { action: 'speed', value: +v }));
  seg('.livebar', 'data-mode', v => api('/api/stream/control', { action: 'mode', value: v }));
  $('#seek').addEventListener('change', () => {
    const s = STATE.live && STATE.live.summary; if (!s || !s.duration_s) return;
    api('/api/stream/control', { action: 'seek', value: s.duration_s * $('#seek').value / 1000 });
  });
  $('#cpMark').addEventListener('click', async () => {
    const d = $('#cpDepth').value; if (d === '') return;
    await api('/api/stream/checkpoint', { depth_um: +d, note: $('#cpNote').value }); $('#cpNote').value = '';
  });
  $('#liveSave').addEventListener('click', async () => {
    const r = await api('/api/stream/save', { name: null });
    if (r.error) { alert(r.error); return; }
    await loadLibrary(); openLoc(r.id);
  });

  const mmss = s => { s = Math.max(0, Math.round(s || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
  let liveTimer = null, viewBusy = false;
  async function liveTick(start) {
    if (start && !liveTimer) liveTimer = setInterval(() => liveTick(false), 1000);
    if (!$('#view-live').classList.contains('active')) return;
    const st = await api('/api/stream/state');
    STATE.live = st;
    if (!st.running) { $('#liveStatus').textContent = 'Not streaming. Choose a recording to replay (or the rig) and press Start.'; $('#liveStop').disabled = true; return; }
    $('#liveStop').disabled = false;
    const s = st.summary;
    const first = s.first_at_s;
    $('#liveStatus').innerHTML = esc(s.bundle) + ' | ' + (s.connected ? 'receiving' : '<span class="chip warn">not connected</span>') + ' | ' +
      mmss(s.t_data) + ' of data, ' + s.windows + ' windows' + (s.t_data < first ? ' | first localization at ' + first + ' s (' + Math.ceil(first - s.t_data) + ' s to go)' : '') +
      (s.error ? ' | <span class="chip err">' + esc(s.error) + '</span>' : '') + ' | ' + esc(s.guard ? s.guard.text : '') + (s.lab_note ? ' | ' + esc(s.lab_note) : '');
    if (s.duration_s) { $('#seek').value = Math.round(1000 * s.position_s / s.duration_s); $('#seekText').textContent = mmss(s.position_s) + ' / ' + mmss(s.duration_s); }
    setSeg('.livebar', 'data-play', s.paused ? 'pause' : 'play');
    setSeg('.livebar', 'data-speed', s.speed);
    setSeg('.livebar', 'data-mode', s.mode);
    drawTrack(st);
    drawLiveRail(st);
    const dsb = st.latest && st.latest.ds_borders;
    const um = v => (v === null || v === undefined) ? 'not on this probe' : Math.round(v) + ' um';
    const dsLine = dsb ? '<br>With the dentate spikes as a prior: CA1 pyramidal centre ' + um(dsb.sp_centre) + ', fissure ' + um(dsb.fissure) +
      ', granule layer centre ' + um(dsb.gcl_centre) + ', hilus ' + um(dsb.hilus_centre) + '.' : '';
    $('#liveNotes').innerHTML = (st.ds ? '<b>' + esc(st.ds.text || '') + '</b>' + dsLine + '<br>' : '') + (st.notes || []).map(n => esc(n.t + '  ' + n.text)).join('<br>');
    if (!viewBusy) { viewBusy = true; drawRasters().finally(() => { viewBusy = false; }); }
  }

  async function drawRasters() {
    const r = await fetch('/api/stream_view?s=4&cols=500');
    if (r.status !== 200) return;
    const buf = await r.arrayBuffer();
    const hl = new DataView(buf).getUint32(0, true);
    const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, hl)));
    const f = new Float32Array(buf.slice(4 + hl));
    const n = head.n_ch, c = head.cols;
    const tr = f.subarray(0, n * c * 2), c1 = f.subarray(n * c * 2, n * c * 2 + n * c), c2 = f.subarray(n * c * 3, n * c * 4);
    const cvT = $('#cvTraces'), w = cvT.clientWidth, h = cvT.clientHeight;
    let g = Plot.hidpi(cvT, w, h);
    const rowH = h / n;
    g.strokeStyle = Plot.css('--text-2'); g.lineWidth = 0.7;
    const sc = head.scale_traces || 1;
    for (let i = 0; i < n; i++) {
      const y0 = (i + 0.5) * rowH; g.beginPath();
      for (let j = 0; j < c; j++) {
        const lo = tr[(i * c + j) * 2], hi = tr[(i * c + j) * 2 + 1], x = j / c * w;
        g.moveTo(x, y0 - hi / sc * rowH * 1.2); g.lineTo(x, y0 - lo / sc * rowH * 1.2);
      }
      g.stroke();
    }
    [[$('#cvCsd'), c1, head.scale_csd], [$('#cvTheta'), c2, head.scale_theta]].forEach(([cv, M, scale]) => {
      const ww = cv.clientWidth, hh = cv.clientHeight; const gg = Plot.hidpi(cv, ww, hh);
      const rows = Array.from({ length: n }, (_, i) => ({ y0: i * hh / n, y1: (i + 1) * hh / n }));
      const mat = Array.from({ length: n }, (_, i) => Array.from(M.subarray(i * c, (i + 1) * c)));
      Plot.heat(gg, mat, rows, 0, ww, scale);
    });
    $('#rasterNote').textContent = 'last ' + head.seconds.toFixed(1) + ' s';
  }

  function drawLiveRail(st) {
    const cv = $('#cvLiveRail'), w = cv.clientWidth, h = cv.clientHeight;
    const g = Plot.hidpi(cv, w, h);
    const L = st.latest; if (!L) { g.fillStyle = Plot.css('--text-3'); g.font = '11px ' + Plot.css('--sans'); g.fillText('waiting', 6, 16); return; }
    const n = L.path.length;
    const rows = Array.from({ length: n }, (_, i) => ({ y0: i * h / n, y1: (i + 1) * h / n }));
    Plot.rail(g, L.path, rows, 0, w * 0.7, st.classes, st.short);
    L.conf.forEach((p, i) => { g.fillStyle = Plot.css('--accent'); g.globalAlpha = 0.8; g.fillRect(w * 0.72, rows[i].y0, w * 0.28 * p, rows[i].y1 - rows[i].y0); });
    g.globalAlpha = 1;
  }

  const TRACK = [['sp_centre', 'CA1 pyramidal', '#2171B5'], ['fissure', 'Fissure', '#41B6C4'], ['gcl_centre', 'Granule layer', '#D94801'], ['hilus_centre', 'Hilus', '#C9A227']];
  function drawTrack(st) {
    const cv = $('#cvTrack'), w = cv.clientWidth, h = cv.clientHeight;
    const g = Plot.hidpi(cv, w, h);
    const H = st.history || [];
    const depthMax = st.rows && st.rows.length ? st.rows[st.rows.length - 1].depth_um : 1260;
    const tMax = Math.max(60, ...H.map(x => x.t_data));
    const L = 54, Rr = 10, T = 10, B = 26;
    const X = t => L + (w - L - Rr) * t / tMax, Y = d => T + (h - T - B) * d / depthMax;
    g.strokeStyle = Plot.css('--line-soft'); g.fillStyle = Plot.css('--text-3'); g.font = '11px ' + Plot.css('--mono');
    for (let d = 0; d <= depthMax; d += 200) { g.beginPath(); g.moveTo(L, Y(d)); g.lineTo(w - Rr, Y(d)); g.stroke(); g.fillText(d + ' um', 4, Y(d) + 4); }
    for (let t = 0; t <= tMax; t += (tMax > 300 ? 60 : 30)) g.fillText(mmss(t), X(t) - 10, h - 8);
    g.strokeStyle = Plot.css('--accent'); g.setLineDash([4, 4]); g.beginPath(); g.moveTo(X(st.summary.first_at_s), T); g.lineTo(X(st.summary.first_at_s), h - B); g.stroke(); g.setLineDash([]);
    TRACK.forEach(([k, label, col]) => {
      const pts = H.filter(x => x.kalman && x.kalman[k]).map(x => [x.t_data, x.kalman[k].um, x.kalman[k].sd_um]);
      if (!pts.length) return;
      g.fillStyle = col; g.globalAlpha = 0.18; g.beginPath();
      pts.forEach((p, i) => { const x = X(p[0]), y = Y(p[1] - p[2]); i ? g.lineTo(x, y) : g.moveTo(x, y); });
      for (let i = pts.length - 1; i >= 0; i--) g.lineTo(X(pts[i][0]), Y(pts[i][1] + pts[i][2]));
      g.fill(); g.globalAlpha = 1;
      g.strokeStyle = col; g.lineWidth = 2; g.beginPath();
      pts.forEach((p, i) => { const x = X(p[0]), y = Y(p[1]); i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke();
      const last = pts[pts.length - 1]; g.fillStyle = col; g.font = '12px ' + Plot.css('--sans'); g.fillText(label, Math.min(w - 110, X(last[0]) + 6), Y(last[1]) - 6);
      // the size-L readings, as open diamonds where they land
      (st.slow_history || []).forEach(h => {
        const v = h.borders ? h.borders[k] : null; if (v === null || v === undefined) return;
        const x = X(h.t_data), y = Y(v);
        g.strokeStyle = col; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, y - 6); g.lineTo(x + 6, y); g.lineTo(x, y + 6); g.lineTo(x - 6, y); g.closePath(); g.stroke();
      });
    });
    const latest = st.latest, slow = st.slow;
    $('#liveBorders').innerHTML = TRACK.map(([k, label, col]) => {
      const kk = latest && latest.kalman ? latest.kalman[k] : null;
      return '<div class="b"><div class="muted" style="color:' + col + '">' + label + '</div><div class="v">' + (kk ? Math.round(kk.um) + ' um' : '-') + '</div><div class="muted" title="How much the estimate still moves from window to window. It is not the error against the anatomy: on held-out recordings like ours, about one contact in four is called more than one contact off.">' + (kk ? 'steady to +- ' + Math.round(kk.sd_um) + ' um' : 'not yet') + '</div>' +
        '<div class="muted" title="The size-L model on the newest windows, every 60 s of data (open diamonds on the plot)">' + (slow && slow.borders && slow.borders[k] !== null && slow.borders[k] !== undefined ? 'size L: ' + Math.round(slow.borders[k]) + ' um at ' + mmss(slow.t_data) : (slow ? 'size L: not found' : 'size L: after 40 s')) + '</div></div>';
    }).join('');
  }

  /* ------------------------------------------------------------------ start */
  (async function init() {
    await loadStatus();
    await loadLibrary();
    const h = decodeURIComponent(location.hash || '');
    if (h.startsWith('#loc=')) { openLoc(h.slice(5)); }
    else if (h === '#live') { showTab('live'); }
    else { const t = store.get('tab', 'recordings'); showTab(t === 'live' ? 'live' : 'recordings'); }
    setInterval(loadStatus, 15000);
  })();
})();
