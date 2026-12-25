/* ==========================================================================
   results.js -- the Results catalog.

   Everything Jarvis saves is listed here automatically: figures from the
   builder, single-window exports, and any image or table a pipeline stage
   drops into a session folder. Nothing has to be filed by hand -- the catalog
   is rebuilt by scanning, so a colleague's committed figure shows up after a
   pull.

   From here a result can be tagged, starred, previewed at full size, revealed
   on disk, or dropped straight onto a storyboard slide.
   ========================================================================== */
'use strict';

BARRY.views.results = (function () {
  let items = [];
  let facets = { tags: [], sessions: [] };
  let meta = {};
  let query = '';
  let typeFilter = '';
  let tagFilter = '';
  let sessionFilter = '';
  let starredOnly = false;
  let selected = new Set();
  let view = 'grid';          // 'grid' | 'list' | 'compare'
  let sortBy = 'created';     // 'created' | 'title' | 'session' | 'bytes'
  /* Which headings the list is broken into. Remembered, because it is a
     way of working rather than a one-off: somebody who thinks by animal
     thinks by animal every time they open this. */
  let groupBy = '';           // '' | 'animal' | 'tool' | 'day' | 'run'
  let collections = [];       // saved searches, synced through preferences
  /* Files, or Artifacts (artifacts.js). Two kinds of thing a run leaves: a
     file to look at, and a versioned object a later stage reads. Not
     remembered: arriving in Results means files unless somebody opened an
     artifact to get here. */
  let mode = 'files';         // 'files' | 'artifacts'

  /* Folders, which are not the same thing as tags and not the same thing as
     collections. A tag is something a result is about and it can have five;
     a collection is a saved search, so its contents change when the results
     do; a folder is where a result lives, and it lives in one.

     Filing is Jarvis's, not the disk's: the files stay where the run wrote
     them, because a run record points at a path and moving the file behind
     it would break the rebuild of every figure made before the move. */
  let folders = [];
  let unfiled = 0;
  let folderFilter = '';      // '' = everything, '~unfiled' = never filed

  /* `mine` -- this re-read is the consequence of something the person just
     did here: starred a selection, moved files into a folder, deleted some.

     Two reads back to back, and with `refresh` the first one rescans the
     output directory on disk as well. Blanking a populated list for that is
     wrong, which is what the empty-only gate below is for; but showing
     nothing at all while the grid still displays the twelve files you just
     deleted is worse, and that is what it did. Dim it instead. */
  async function load(refresh, mine) {
    const q = new URLSearchParams();
    if (refresh) q.set('refresh', '1');
    const host = $('#resultsBody');
    const bones = items.length
      ? (mine ? BARRY.skeleton.stale(host) : null)
      : BARRY.skeleton.into(host, 'card', 5);
    try {
      const res = await api('/api/results?' + q.toString());
      items = res.results || [];
      facets = { tags: res.tags || [], sessions: res.sessions || [] };
      meta = res;
      const tree = await api('/api/results/folders');
      folders = tree.folders || [];
      unfiled = tree.unfiled || 0;
    } catch (e) {
      toast('Could not read the catalog: ' + e.message, 'err');
      items = [];
    } finally {
      if (bones) bones();
    }
    collections = BARRY.prefs.get('result_collections', []) || [];
    groupBy = BARRY.prefs.get('result_group', groupBy) || '';
    render();
  }

  /* ---------- filtering ---------- */
  function visible() {
    const q = query.trim().toLowerCase();
    return items.filter((r) => {
      if (typeFilter && r.type !== typeFilter) return false;
      if (tagFilter && !(r.tags || []).includes(tagFilter)) return false;
      if (folderFilter) {
        // The real directory under Results/. Filing moves the file, so what
        // this filters on is what you would see in Explorer.
        const f = (r.folder || '').trim();
        if (folderFilter === '~unfiled') {
          if (f) return false;
        } else if (!(f === folderFilter
                     || f.startsWith(folderFilter + '/'))) {
          // A folder means it and everything under it. Clicking "Figure 3"
          // and seeing nothing because it all sits in "Figure 3/Panels" is
          // not an answer.
          return false;
        }
      }
      if (sessionFilter && r.session_key !== sessionFilter) return false;
      if (starredOnly && !r.starred) return false;
      return matches(r, q);
    }).sort(sorter);
  }

  /* ======================================================================
     Searching by a field, not just by any text anywhere

     `mouse:306` used to match a figure of m3060, a figure whose notes said
     "306 windows", and a file saved at 13:06. One substring over everything
     is the right default and the wrong only option -- it cannot express the
     question people actually have, which is nearly always about one field.

         panorama m306            both, as text, as before
         tool:panorama mouse:306  the tool and the animal, exactly
         project:PTEN on:2023-08  every PTEN recording made that month
         tag:figure3 by:rain      hers, tagged that

     Terms are ANDed. An unrecognised prefix is left as plain text on
     purpose: a Windows path is full of colons and typing one should search
     for it, not silently match nothing.
     ====================================================================== */
  const FIELDS = {
    project: (r) => r.project,
    mouse: (r) => (r.mouse == null ? null : 'm' + r.mouse),
    session: (r) => (r.session_no == null ? null : 's' + r.session_no),
    on: (r) => r.recorded_on || (r.created || '').slice(0, 10),
    tool: (r) => r.script || r.kind,
    kind: (r) => r.kind,
    type: (r) => r.type,
    by: (r) => r.author,
    machine: (r) => r.machine,
    tag: (r) => (r.tags || []).join(' '),
    run: (r) => r.run_id,
    gid: (r) => r.gid,
    title: (r) => r.title || r.name,
  };

  /* Quoted phrases hold together; everything else splits on spaces. */
  function terms(q) {
    const out = [];
    const re = /(?:([a-z_]+):)?(?:"([^"]*)"|(\S+))/gi;
    let m;
    while ((m = re.exec(q))) {
      const key = (m[1] || '').toLowerCase();
      const val = (m[2] !== undefined ? m[2] : m[3] || '').toLowerCase();
      if (!val) continue;
      out.push(FIELDS[key] ? { key, val } : { key: null, val: m[0].toLowerCase() });
    }
    return out;
  }

  function matches(r, q) {
    if (!q) return true;
    const hay = [r.title, r.name, r.session_label, r.author, r.notes,
                 r.script, r.machine, r.project, r.rel,
                 (r.tags || []).join(' ')].join(' ').toLowerCase();
    for (const t of terms(q)) {
      if (!t.key) {
        if (!hay.includes(t.val)) return false;
        continue;
      }
      const got = String(FIELDS[t.key](r) || '').toLowerCase();
      if (!got) return false;
      if (t.key === 'mouse' || t.key === 'session') {
        /* Anchored, because these are the ones that bite: `mouse:306`
           matching m3060 is a wrong answer that looks like a right one.
           The leading letter is optional on both sides, so 306 and m306
           are the same question. */
        if (got.replace(/^[ms]/, '') !== t.val.replace(/^[ms]/, '')) return false;
      } else if (!got.includes(t.val)) {
        /* Everything else is a prefix or substring on purpose: `on:2023-08`
           should give you the month, and `tool:pan` should find Panorama. */
        return false;
      }
    }
    return true;
  }

  function sorter(a, b) {
    switch (sortBy) {
      case 'title':
        return BARRY.ui.natCompare(a.title || a.name, b.title || b.name);
      case 'session':
        return BARRY.ui.natCompare(a.session_label || '', b.session_label || '')
               || String(b.created || '').localeCompare(String(a.created || ''));
      case 'bytes':
        return (b.bytes || 0) - (a.bytes || 0);
      default:
        return String(b.created || '').localeCompare(String(a.created || ''));
    }
  }

  const fileUrl = (r, dl) =>
    '/api/results/file?id=' + encodeURIComponent(r.id) + (dl ? '&download=1' : '');

  /* The card and the compare cell use this; the full-size preview does
     not. Serving the original as its own thumbnail meant a grid of
     thirty figures was some forty-five megabytes, every one of them
     decoded at full resolution to be drawn at 150 pixels. */
  const thumbUrl = (r) =>
    '/api/results/thumb?id=' + encodeURIComponent(r.id);

  /* ---------- rendering ---------- */
  function render() {
    const host = $('#resultsBody');
    host.innerHTML = '';
    host.appendChild(modeSwitch());
    if (mode === 'figures' && BARRY.figure && BARRY.figure.paintList) {
      $('#resultsSub').textContent = 'Figures from the figure builder: the '
        + 'drafts you grabbed, and every exported version.';
      const pane = el('div', { class: 'fx-list-host' });
      host.appendChild(pane);
      BARRY.figure.paintList(pane);
      return;
    }
    if (mode === 'artifacts' && BARRY.artifacts) {
      $('#resultsSub').textContent = 'Versioned things a stage made for a '
        + 'later one to read — circuits and drifts.';
      const pane = el('div', { class: 'art-host' });
      host.appendChild(pane);
      BARRY.artifacts.paint(pane);
      return;
    }
    const list = visible();

    $('#resultsSub').textContent = list.length + ' of ' + items.length
      + ' result(s)' + (meta.outputs_dir ? '  ·  ' + meta.outputs_dir : '');

    host.appendChild(toolbar(list));
    host.appendChild(folderRow());
    const coll = collectionRow();
    if (coll) host.appendChild(coll);
    if (selected.size) host.appendChild(bulkBar(list));

    if (!items.length) {
      host.appendChild(el('div', { class: 'empty-state' }, [
        el('svg', { viewBox: '0 0 24 24',
          html: '<rect x="3" y="3" width="18" height="18" rx="2"/>'
              + '<path d="M3 15l4-4 3 3 4-5 7 7"/><circle cx="8.5" cy="8.5" r="1.5"/>' }),
        el('p', { text: 'Nothing here yet. Everything the GUI saves — figures, '
                      + 'deck exports, manifests — is cataloged here '
                      + 'automatically, and lives in the Results folder in '
                      + 'the repo.' }),
      ]));
      return;
    }
    if (!list.length) {
      host.appendChild(el('div', { class: 'tree-empty', text: 'Nothing matches those filters.' }));
      return;
    }

    host.appendChild(view === 'compare' ? compareGrid(list)
                     : (view === 'grid' ? grid(list) : table(list)));
  }

  function modeSwitch() {
    const pick = (m) => () => {
      if (mode === m) return;
      mode = m;
      // Every visit to Artifacts reads them again: a circuit made in another
      // view a minute ago has to be here without a Rescan.
      if (m === 'artifacts' && BARRY.artifacts) BARRY.artifacts.reload();
      render();
    };
    return el('div', { class: 'seg res-mode' }, [
      el('button', { class: mode === 'files' ? 'active' : '', text: 'Files',
                     'data-mode': 'files', onclick: pick('files') }),
      /* Figures in progress live here (2026-10-22): a grab is a draft with
         no file yet, so the Files list cannot show it. */
      BARRY.figure && BARRY.figure.paintList
        ? el('button', { class: mode === 'figures' ? 'active' : '', text: 'Figures',
                         'data-mode': 'figures',
                         title: 'Drafts and versions from the figure builder',
                         onclick: pick('figures') })
        : null,
      el('button', { class: mode === 'artifacts' ? 'active' : '', text: 'Artifacts',
                     'data-mode': 'artifacts',
                     title: 'Circuits and drifts: versioned, citable, restorable',
                     onclick: pick('artifacts') }),
    ]);
  }

  /* ======================================================================
     Feature 1 -- Compare mode
     Two figures from different sessions, or the same figure before and after
     a filter change, side by side at full width. The comparison people
     otherwise make by opening two image viewers.
     ====================================================================== */
  function compareGrid(list) {
    const chosen = selected.size
      ? list.filter((r) => selected.has(r.id))
      : list.slice(0, 4);
    if (!chosen.length) {
      return el('div', { class: 'tree-empty',
        text: 'Select two or more results to compare them.' });
    }
    return el('div', { class: 'cmp-grid' }, chosen.map((r) =>
      el('div', { class: 'cmp-cell' }, [
        el('div', { class: 'im', onclick: () => preview(r) }, [
          r.type === 'image'
            ? el('img', { src: thumbUrl(r), alt: '', loading: 'lazy' })
            : el('span', { class: 'noimg',
                text: (r.ext || '').replace('.', '').toUpperCase() || 'FILE' }),
        ]),
        el('div', { class: 'cap' }, [
          el('b', { text: r.title || r.name }),
          el('span', { text: [r.session_label, r.author,
                              (r.created || '').slice(0, 10)]
                              .filter(Boolean).join('  ·  ') }),
          r.notes ? el('div', { style: 'margin-top:4px;color:var(--text-3)',
                                text: r.notes }) : null,
        ]),
      ])));
  }

  /* ======================================================================
     Feature 2 -- Bulk actions
     Tagging thirty figures one dialog at a time is why nobody tags figures.
     ====================================================================== */
  function bulkBar(list) {
    const chosen = () => items.filter((r) => selected.has(r.id));
    return el('div', { class: 'bulk-bar' }, [
      el('span', { class: 'n', text: selected.size + ' selected' }),
      el('button', {
        class: 'btn sm', text: 'Add to storyboard →',
        onclick: () => {
          const pick = chosen();
          selected.clear();
          setView('storyboard');
          BARRY.views.storyboard.addResults(pick);
        },
      }),
      el('button', {
        class: 'btn ghost sm', text: 'Compare',
        onclick: () => { view = 'compare'; render(); },
      }),
      el('button', {
        class: 'btn ghost sm', text: 'Tag all…',
        onclick: bulkTag,
      }),
      moveMenu(),
      el('button', {
        class: 'btn ghost sm', text: 'Star all',
        onclick: () => bulk({ starred: true }),
      }),
      el('button', {
        class: 'btn ghost sm', text: 'Unstar all',
        onclick: () => bulk({ starred: false }),
      }),
      el('button', {
        class: 'btn ghost sm', text: 'Export manifest',
        onclick: () => {
          BARRY.download('/api/results/manifest',
                         { ids: Array.from(selected) },
                         'results-manifest.csv');
        },
      }),
      el('button', {
        class: 'btn ghost sm danger', text: 'Delete…',
        onclick: bulkDelete,
      }),
      el('div', { style: 'flex:1' }),
      el('button', {
        class: 'btn ghost sm', text: 'Select all shown',
        onclick: () => { for (const r of list) selected.add(r.id); render(); },
      }),
      el('button', {
        class: 'btn ghost sm', text: 'Clear',
        onclick: () => { selected.clear(); render(); },
      }),
    ]);
  }

  async function bulk(patch) {
    const ids = Array.from(selected);
    if (!ids.length) return;
    try {
      const res = await apiPost('/api/results/bulk',
                                Object.assign({ ids }, patch));
      toast('Updated ' + res.touched + ' result(s)', 'ok');
      await load(true, true);
    } catch (e) { toast(e.message, 'err'); }
  }

  function bulkTag() {
    const add = el('input', { type: 'text',
      placeholder: 'comma separated, e.g. figure 3, KCNT1' });
    const remove = el('input', { type: 'text',
      placeholder: 'tags to take off these results' });
    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: 'Tag ' + selected.size + ' result(s)' }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x', onclick: closeModal,
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
      ]),
      el('div', { class: 'mb' }, [
        el('div', { class: 'field' }, [el('label', { text: 'Add tags' }), add]),
        el('div', { class: 'field' }, [
          el('label', { text: 'Remove tags' }), remove,
        ]),
        facets.tags.length
          ? el('div', { class: 'coll-row' }, facets.tags.map(([t]) =>
              el('span', { class: 'coll-chip', text: t,
                onclick: () => {
                  add.value = add.value ? add.value + ', ' + t : t;
                } })))
          : null,
      ]),
      el('div', { class: 'mf' }, [
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn ghost', text: 'Cancel', onclick: closeModal }),
        el('button', {
          class: 'btn', text: 'Apply',
          onclick: () => {
            const split = (v) => v.split(',').map((x) => x.trim()).filter(Boolean);
            closeModal();
            bulk({ add_tags: split(add.value), remove_tags: split(remove.value) });
          },
        }),
      ]),
    ]));
  }


  /* ==================================================================
     Folders

     These are real directories under Results/, not labels. Moving a result
     into one moves the file, so what this shows and what you see when you
     open the folder are the same thing -- which is the point, because most
     of the time people are looking for a figure outside BARRY.

     Shown as a row of chips rather than a side tree: the depth is rarely
     more than two and a permanent rail would cost width the thumbnails
     want. Nesting reads from the indent marker rather than from position.
     ================================================================== */
  function folderRow() {
    const bar = el('div', { class: 'res-folders' });
    const chip = (id, label, n, extra) => el('button', {
      class: 'folder-chip' + (folderFilter === id ? ' on' : '')
           + (extra || ''),
      onclick: () => {
        folderFilter = folderFilter === id ? '' : id;
        render();
      },
    }, [
      el('span', { text: label }),
      n != null ? el('span', { class: 'n', text: String(n) }) : null,
    ].filter(Boolean));

    bar.appendChild(el('span', { class: 'res-folders-label', text: 'Folders' }));
    bar.appendChild(chip('', 'All', items.length));
    for (const f of BARRY.ui.natSort(folders.slice(), (x) => x.path.split('/'))) {
      bar.appendChild(chip(
        f.path,
        (f.depth ? '\u00b7 '.repeat(f.depth) : '') + f.name,
        f.n || 0));
    }
    if (unfiled) bar.appendChild(chip('~unfiled', 'Unfiled', unfiled, ' dim'));

    bar.appendChild(el('div', { class: 'spacer' }));
    if (folderFilter && folderFilter !== '~unfiled') {
      bar.appendChild(el('button', {
        class: 'btn ghost sm', text: 'Rename\u2026',
        title: 'Renames this folder and everything under it',
        onclick: () => renameFolder(folderFilter),
      }));
    }
    bar.appendChild(el('button', {
      class: 'btn ghost sm', text: 'New folder\u2026',
      title: 'Make a folder by filing something into it',
      onclick: () => newFolder(),
    }));
    return bar;
  }

  async function newFolder() {
    const name = await askPath('Name the folder',
                               'Figure 3, or Figure 3/Panels for a subfolder');
    if (!name) return;
    try {
      // A real directory, made whether or not anything goes in it yet --
      // which is how people work: you make "Figure 3", then decide.
      const res = await apiPost('/api/results/folders/new', { name });
      folders = res.folders || folders;
      if (selected.size) await moveTo(res.folder);
      else { toast('Made Results/' + res.folder + '.', 'ok'); await load(false, true); }
    } catch (e) { toast(e.message, 'err', 8000); }
  }

  async function moveTo(folder) {
    const ids = [...selected];
    try {
      const res = await apiPost('/api/results/bulk', { ids, folder });
      folders = res.folders || folders;
      const n = res.moved != null ? res.moved : res.touched;
      toast('Moved ' + n + ' file' + (n === 1 ? '' : 's')
            + (folder ? ' into Results/' + folder : ' back to the top of '
               + 'Results') + '.', 'ok');
      for (const f of (res.failed || [])) toast(f, 'err', 8000);
      BARRY.activity.log('result.folder.move', { n: res.touched, folder });
      selected.clear();
      await load(false, true);
    } catch (e) { toast(e.message, 'err', 8000); }
  }

  async function renameFolder(from) {
    const to = await askPath('Rename "' + from + '" to', from);
    if (!to || to === from) return;
    try {
      const res = await apiPost('/api/results/folders/rename', { from, to });
      toast('Renamed, and moved ' + res.touched + ' result'
            + (res.touched === 1 ? '' : 's') + '.', 'ok');
      folderFilter = to;
      await load(false, true);
    } catch (e) { toast(e.message, 'err', 8000); }
  }

  /* The move menu in the bulk bar: existing folders, plus somewhere new. */
  function moveMenu() {
    const sel = el('select', {
      class: 'res-move',
      onchange: async (e) => {
        const v = e.target.value;
        e.target.selectedIndex = 0;
        if (v === '__new') {
          const name = await askPath('Name the folder',
                                     'Figure 3, or Figure 3/Panels');
          if (name) await moveTo(name);
        } else if (v === '__none') {
          await moveTo('');
        } else if (v) {
          await moveTo(v);
        }
      },
    }, [
      el('option', { value: '', text: 'Move to\u2026' }),
      ...BARRY.ui.natSort(folders.slice(), (x) => x.path.split('/')).map((f) => el('option', {
        value: f.path,
        text: (f.depth ? '\u00a0\u00a0'.repeat(f.depth) : '') + f.name,
      })),
      el('option', { value: '__new', text: 'A new folder\u2026' }),
      el('option', { value: '__none', text: 'Out of any folder' }),
    ]);
    return sel;
  }

  async function bulkDelete() {
    const chosen = items.filter((r) => selected.has(r.id));
    const out = (meta.outputs_dir || '').toLowerCase();
    const inside = chosen.filter(
      (r) => String(r.path || '').toLowerCase().startsWith(out));
    const outside = chosen.length - inside.length;

    await BARRY.confirm(
      'Delete ' + inside.length + ' file(s)?',
      el('div', {}, [
        el('p', { class: 'confirm-msg',
          text: 'These files are removed from disk. This cannot be undone.' }),
        outside ? el('p', { class: 'confirm-msg',
          text: outside + ' of the selected result(s) live outside the Output '
              + 'folder and will be left alone \u2014 Jarvis only deletes what '
              + 'it filed itself.' }) : null,
        el('div', { class: 'source-box' }, [
          el('pre', { text: inside.map((r) => r.name).join('\n') || '(nothing)' }),
        ]),
      ]),
      'Delete them', true,
      !inside.length ? null : async () => {
        const res = await apiPost('/api/results/delete',
                                  { ids: inside.map((r) => r.id) });
        selected.clear();
        toast('Deleted ' + res.removed.length + ' file(s)', 'ok');
        for (const f of (res.refused || [])) toast(f.error, 'err', 7000);
        /* Not awaited. The reload rescans the output directory on disk, and
           holding the dialog open for a disk walk -- after the files are
           already gone -- is making the person wait to be told about work
           that is not theirs. The grid dims itself while it runs. */
        load(true, true);
      });
  }

  /* ======================================================================
     Feature 3 -- Smart collections
     A named filter set. "Figure 3 candidates" is a search, not a folder, so
     a newly exported figure joins it on its own.
     ====================================================================== */
  function currentFilter() {
    return { query, typeFilter, tagFilter, sessionFilter, starredOnly, sortBy };
  }

  function collectionRow() {
    const cur = JSON.stringify(currentFilter());
    const chips = collections.map((c) => el('span', {
      class: 'coll-chip' + (JSON.stringify(c.filter) === cur ? ' on' : ''),
      title: describeFilter(c.filter),
      onclick: () => applyCollection(c),
    }, [
      el('span', { text: c.name }),
      el('span', {
        class: 'x', text: '\u00d7', title: 'Forget this collection',
        onclick: (e) => {
          e.stopPropagation();
          collections = collections.filter((x) => x.id !== c.id);
          BARRY.prefs.set('result_collections', collections);
          render();
        },
      }),
    ]));

    const dirty = query || typeFilter || tagFilter || sessionFilter || starredOnly;
    chips.push(el('button', {
      class: 'btn ghost sm', text: 'Save this search…',
      disabled: dirty ? null : 'disabled',
      title: dirty ? 'Name the current filters'
                   : 'Set some filters first',
      onclick: async () => {
        const name = await askPath('Name this collection',
                                   'e.g. Figure 3 candidates');
        if (!name) return;
        collections = collections.concat([{
          id: 'c' + Date.now().toString(36),
          name, filter: currentFilter(),
        }]);
        BARRY.prefs.set('result_collections', collections);
        render();
        toast('Saved "' + name + '"', 'ok');
        BARRY.activity.log('result.collection.save', { name });
      },
    }));
    if (dirty) {
      chips.push(el('button', {
        class: 'btn ghost sm', text: 'Clear filters',
        onclick: () => {
          query = ''; typeFilter = ''; tagFilter = '';
          sessionFilter = ''; starredOnly = false;
          render();
        },
      }));
    }
    /* With no saved collections and no filters set, this row held one
       disabled button and 11px of margin -- a whole bar of chrome above the
       figures that could not be used for anything. It appears when there is
       something in it. */
    if (!collections.length && !dirty) return null;
    return el('div', { class: 'coll-row', style: 'margin-bottom:7px' }, chips);
  }

  function applyCollection(c) {
    const f = c.filter || {};
    query = f.query || '';
    typeFilter = f.typeFilter || '';
    tagFilter = f.tagFilter || '';
    sessionFilter = f.sessionFilter || '';
    starredOnly = !!f.starredOnly;
    sortBy = f.sortBy || 'created';
    render();
    BARRY.activity.log('result.collection.apply', { name: c.name });
  }

  function describeFilter(f) {
    const bits = [];
    if (f.query) bits.push('"' + f.query + '"');
    if (f.typeFilter) bits.push(f.typeFilter);
    if (f.tagFilter) bits.push('tag: ' + f.tagFilter);
    if (f.sessionFilter) bits.push('one session');
    if (f.starredOnly) bits.push('starred');
    return bits.join(', ') || 'everything';
  }

  function toolbar(list) {
    const bar = el('div', { class: 'res-toolbar' });

    bar.appendChild(BARRY.ui.searchField({
      value: query,
      placeholder: 'Search, or mouse:306  tool:panorama  project:PTEN…',
      title: 'Plain words search everything. A prefix searches one field:'
           + '\n  project:  mouse:  session:  on:  tool:  kind:  type:'
           + '\n  by:  machine:  tag:  run:  gid:  title:'
           + '\nTerms are combined. Use "quotes" for a phrase.',
      oninput: (e) => { query = e.target.value; keepFocus(render); },
    }));

    const pills = el('div', { class: 'filter-row' });
    const pill = (label, active, fn) => el('button', {
      class: 'pill' + (active ? ' active' : ''), text: label, onclick: fn,
    });
    pills.appendChild(pill('All', !typeFilter, () => { typeFilter = ''; render(); }));
    for (const [t, label] of [['image', 'Images'], ['pdf', 'PDFs'], ['table', 'Tables']]) {
      pills.appendChild(pill(label, typeFilter === t,
        () => { typeFilter = typeFilter === t ? '' : t; render(); }));
    }
    pills.appendChild(pill('★ Starred', starredOnly,
      () => { starredOnly = !starredOnly; render(); }));
    bar.appendChild(pills);

    if (facets.sessions.length) {
      bar.appendChild(el('select', {
        title: 'Filter by session',
        onchange: (e) => { sessionFilter = e.target.value; render(); },
      }, [el('option', { value: '', text: 'All sessions' })].concat(
        BARRY.ui.natSort(facets.sessions.slice(), (s) => s[1]).map(([key, label]) => el('option', {
          value: key, text: label, selected: sessionFilter === key ? 'selected' : null,
        })))));
    }

    if (facets.tags.length) {
      bar.appendChild(el('select', {
        title: 'Filter by tag',
        onchange: (e) => { tagFilter = e.target.value; render(); },
      }, [el('option', { value: '', text: 'All tags' })].concat(
        facets.tags.map(([t, n]) => el('option', {
          value: t, text: t + ' (' + n + ')',
          selected: tagFilter === t ? 'selected' : null,
        })))));
    }

    bar.appendChild(el('div', { style: 'flex:1' }));

    bar.appendChild(el('select', {
      title: 'Sort order',
      onchange: (e) => { sortBy = e.target.value; render(); },
    }, [['created', 'Newest first'], ['title', 'By title'],
        ['session', 'By session'], ['bytes', 'Largest first']]
      .map(([v, t]) => el('option', {
        value: v, text: t, selected: sortBy === v ? 'selected' : null,
      }))));

    bar.appendChild(el('select', {
      title: 'Break the list into rooms',
      onchange: (e) => {
        groupBy = e.target.value;
        BARRY.prefs.set('result_group', groupBy);
        BARRY.activity.log('result.group', { by: groupBy || 'none' });
        render();
      },
    }, GROUPINGS.map((g) => el('option', {
      value: g.id, text: g.name,
      selected: groupBy === g.id ? 'selected' : null,
    }))));

    bar.appendChild(el('div', { class: 'seg' }, [
      el('button', { class: view === 'grid' ? 'active' : '', text: 'Grid',
                     onclick: () => { view = 'grid'; render(); } }),
      el('button', { class: view === 'list' ? 'active' : '', text: 'List',
                     onclick: () => { view = 'list'; render(); } }),
      el('button', { class: view === 'compare' ? 'active' : '', text: 'Compare',
                     title: 'Show the selected results side by side',
                     onclick: () => { view = 'compare'; render(); } }),
    ]));
    return bar;
  }

  /* ======================================================================
     Rooms

     Four hundred results in one flat grid, newest first, is a pile. It is
     browsable for the twenty minutes after you made something and useless
     after that, because the only question it answers is "what did I just
     do" -- and the question people actually have is "what do we have on
     m306", or "what has Panorama produced", or "what came out of Tuesday".

     So the list gets headings. Which headings is a choice, because those
     three questions want different ones, and none of them is the default
     more often than the others.

     Grouping is not filtering. Everything still shown, just in rooms.
     ====================================================================== */
  const GROUPINGS = [
    { id: '', name: 'Ungrouped', of: () => null },
    {
      id: 'animal', name: 'By animal',
      of: (r) => (r.project || r.mouse)
        ? [r.project || 'Unfiled',
           r.mouse != null ? 'm' + r.mouse : 'unknown mouse',
           r.session_no != null
             ? 's' + r.session_no + (r.recorded_on ? '  ' + r.recorded_on : '')
             : (r.session_label || '')].filter(Boolean).join('  ›  ')
        : null,
    },
    {
      id: 'tool', name: 'By tool',
      of: (r) => r.script || TOOL_NAMES[r.kind] || TOOL_NAMES[r.type] || 'Other',
    },
    {
      id: 'day', name: 'By day',
      of: (r) => (r.created || '').slice(0, 10) || null,
    },
    {
      id: 'run', name: 'By run',
      of: (r) => r.run_id ? (r.title || r.run_id) : null,
    },
  ];

  const TOOL_NAMES = {
    figure: 'Figure builder', panorama: 'Panorama', toolkit: 'ToolKit',
    deck: 'Storyboard', install: 'Install', file: 'Filed by hand',
  };

  const groupingOf = (id) => GROUPINGS.find((g) => g.id === id) || GROUPINGS[0];

  /* Everything that falls outside the grouping goes in one room at the end
     rather than each getting a heading of its own. A lab-wide bad-channel
     export genuinely belongs to no animal, and forty headings reading
     "unknown mouse" is not an answer -- it is the pile again, with chrome. */
  function inRooms(list) {
    const g = groupingOf(groupBy);
    if (!g.id) return [{ name: null, rows: list }];
    const rooms = new Map();
    const rest = [];
    for (const r of list) {
      const k = g.of(r);
      if (!k) { rest.push(r); continue; }
      if (!rooms.has(k)) rooms.set(k, []);
      rooms.get(k).push(r);
    }
    const out = Array.from(rooms, ([name, rows]) => ({ name, rows }));
    BARRY.ui.natSort(out, (r) => r.name);
    if (rest.length) {
      out.push({ name: g.id === 'animal' ? 'Not about one animal' : 'Everything else',
                 rows: rest, aside: true });
    }
    return out;
  }

  function grid(list) {
    const rooms = inRooms(list);
    if (rooms.length === 1 && !rooms[0].name) {
      const g = el('div', { class: 'res-grid' });
      for (const r of list) g.appendChild(card(r));
      return g;
    }
    const wrap = el('div', { class: 'res-rooms' });
    for (const room of rooms) {
      wrap.appendChild(roomHead(room));
      const g = el('div', { class: 'res-grid' });
      for (const r of room.rows) g.appendChild(card(r));
      wrap.appendChild(g);
    }
    return wrap;
  }

  /* The heading doubles as a way to take the whole room: selecting eleven
     figures to compare or to tag is the thing you came to a room to do. */
  function roomHead(room) {
    const ids = room.rows.map((r) => r.id);
    const all = ids.length && ids.every((i) => selected.has(i));
    return el('div', { class: 'room-head' + (room.aside ? ' aside' : '') }, [
      el('h3', { text: room.name }),
      el('span', { class: 'room-n',
                   text: room.rows.length + (room.rows.length === 1
                                             ? ' result' : ' results') }),
      el('div', { class: 'spacer' }),
      el('button', {
        class: 'btn ghost sm',
        text: all ? 'Clear' : 'Select all',
        onclick: () => {
          for (const i of ids) { if (all) selected.delete(i); else selected.add(i); }
          render();
        },
      }),
    ]);
  }

  function card(r) {
    const isSel = selected.has(r.id);
    return el('div', { class: 'res-card' + (isSel ? ' sel' : '') }, [
      el('button', {
        class: 'res-pick' + (isSel ? ' on' : ''),
        text: isSel ? '✓' : '+',
        title: isSel ? 'Remove from selection' : 'Select for a storyboard',
        onclick: () => {
          if (isSel) selected.delete(r.id); else selected.add(r.id);
          render();
        },
      }),
      el('button', {
        class: 'res-star' + (r.starred ? ' on' : ''),
        text: r.starred ? '★' : '☆',
        title: r.starred ? 'Unstar' : 'Star this result',
        onclick: () => curate(r, { starred: !r.starred }),
      }),
      el('div', {
        class: 'res-thumb', title: 'Open full size',
        onclick: () => preview(r),
      }, [
        r.type === 'image'
          ? el('img', { src: thumbUrl(r), alt: '', loading: 'lazy' })
          : el('span', { class: 'noimg',
              text: (r.ext || '').replace('.', '').toUpperCase() || 'FILE' }),
      ]),
      el('div', { class: 'res-meta' }, [
        el('div', { class: 'res-title', text: r.title || r.name, title: r.path }),
        el('div', { class: 'res-sub', text: [
          r.session_label, r.author, fmtBytes(r.bytes),
        ].filter(Boolean).join('  ·  ') }),
        // When it was made, and whether it is on GitHub and in the shared
        // database (syncchip.js). The chip keeps itself current; the card
        // is not redrawn for it.
        el('div', { class: 'res-sub', title: BARRY.whenRaw(r.created),
                    text: BARRY.when(r.created, 'minute') }, [
          BARRY.syncstate && r.id
            ? BARRY.syncstate.chipFor('results', r.id) : null,
        ]),
        (r.tags || []).length ? el('div', { class: 'res-tags' },
          r.tags.map((t) => el('span', {
            class: 'flagchip', text: t,
            onclick: () => { tagFilter = t; render(); },
          }))) : null,
      ]),
      el('div', { class: 'res-acts' }, [
        el('button', { class: 'mini', text: 'Open', onclick: () => preview(r) }),
        rebuildBtn(r),
        el('button', { class: 'mini', text: 'Tag', onclick: () => editTags(r) }),
        el('button', { class: 'mini', text: 'Reveal',
          onclick: () => apiPost('/api/results/reveal', { id: r.id }).catch(() => {}) }),
        r.session_path ? el('button', {
          class: 'mini', text: 'Session',
          title: 'Open the recording this came from',
          onclick: () => { setView('xplore'); BARRY.views.xplore.open(r.session_path, { browse: true }); },
        }) : null,
        r.run_id ? el('button', {
          class: 'mini', text: 'Run',
          title: 'Show the run that produced this: ' + r.run_id,
          onclick: () => {
            setView('history');
            if (BARRY.views.history.show) BARRY.views.history.show(r.run_id);
            else BARRY.views.history.reload();
          },
        }) : null,
      ]),
    ]);
  }

  /* A figure exported by the GUI carries the run that made it, and that run
     carries enough to make it again. Anything else in Results -- a plot from
     a script, a file dropped in by hand -- has no recipe, so it gets no
     button rather than a button that cannot work. */
  /* What the registry can do about this result, if anything.
   *
   * This was `r.kind !== 'figure'`, which hid the button on everything else
   * rather than showing an empty one -- and rebuild.py was good enough that
   * hiding it was the loss. The backend registry now says which kinds have a
   * plan, and this asks it instead of asking whether the word "figure"
   * appears. Kinds it has never heard of still get nothing, which is right:
   * a manifest CSV has no meaningful "make this again".
   */
  const REBUILDABLE = {
    figure: { label: 'Walk through', why: 'Check what this figure needs, put '
                                          + 'it back on screen, and compare' },
    panorama: { label: 'Re-open', why: 'Open Panorama on the numbers this '
                                       + 'was drawn from' },
    toolkit: { label: 'Ask again', why: 'Run the same query and say whether '
                                        + 'the answer has moved' },
    deck: { label: 'Re-export', why: 'Check the deck and its slides are '
                                     + 'still here' },
  };

  function rebuildBtn(r) {
    const can = r.run_id && REBUILDABLE[r.kind];
    if (!can) return null;
    /* A figure keeps its own dialog -- figrebuild.js audits, walks the steps
       and hands over the builder, and none of that is worth replacing with
       something generic. The rest open the plan. */
    if (r.kind === 'figure') {
      if (!BARRY.figrebuild) return null;
      /* Two acts on a figure (2026-10-22): open it in the builder to work
         on it -- a new version, the old one untouched -- or walk it through
         to prove it still comes out the same (figreplay.js). */
      return el('span', { class: 'res-figacts' }, [
        BARRY.figure && BARRY.figure.openRun ? el('button', {
          class: 'mini', text: 'Open',
          title: 'Open this figure in the figure builder. Exporting makes '
               + 'its next version; this one stays as it is.',
          onclick: (e) => { e.stopPropagation(); BARRY.figure.openRun(r.run_id); },
        }) : null,
        el('button', {
          class: 'mini', text: can.label, title: can.why,
          onclick: (e) => { e.stopPropagation(); BARRY.figrebuild.start(r.run_id); },
        }),
      ].filter(Boolean));
    }
    return el('button', {
      class: 'mini', text: can.label, title: can.why,
      onclick: (e) => { e.stopPropagation(); showPlan(r); },
    });
  }

  /* The plan for a non-figure result: what it would take, what stands in the
     way, and -- where the tool kept its answers -- whether it still comes out
     the same. Read before anything is done, so a missing drive is a sentence
     here rather than a failure partway through. */
  async function showPlan(r) {
    const body = el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: r.title || r.name }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x', onclick: closeModal,
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
      ]),
      /* Built here rather than borrowed: eventimport.js has a
         loadingBody() that does exactly this and it is private to that
         module's closure, so calling it would throw. */
      el('div', { class: 'mb' }, [
        el('div', { style: 'display:flex;align-items:center;gap:12px;'
                         + 'padding:22px' }, [
          el('span', { class: 'spin' }),
          el('span', { text: 'Reading what it would take…' }),
        ]),
      ]),
    ]);
    showModal(body);
    let plan;
    try {
      plan = await api('/api/recipe/' + encodeURIComponent(r.run_id));
    } catch (e) {
      body.querySelector('.mb').replaceChildren(
        el('p', { class: 'confirm-err', text: e.message }));
      return;
    }
    const steps = el('div', { class: 'rb-steps' }, (plan.steps || []).map((s) =>
      el('div', { class: 'rb-step', 'data-state': s.status }, [
        el('span', { class: 'rb-dot ' + s.status }),
        el('div', { class: 'rb-title' }, [
          el('span', { text: s.title }),
          el('span', { class: 'rb-did', text: s.what || '' }),
        ]),
      ])));
    const mb = body.querySelector('.mb');
    mb.replaceChildren(steps);
    if ((plan.offer || {}).can_verify) {
      const out = el('p', { class: 'hint' });
      mb.appendChild(el('div', { class: 'coll-row' }, [
        el('button', {
          class: 'btn', text: 'Does it still come out the same?',
          onclick: async (e) => {
            const b = e.target;
            b.disabled = 'disabled';
            b.textContent = 'Asking again…';
            try {
              const got = await apiPost('/api/recipe/'
                + encodeURIComponent(r.run_id) + '/verify', {});
              out.textContent = got.note || '';
              out.className = 'hint' + (got.same ? '' : ' warn');
            } catch (err) {
              out.textContent = err.message;
              out.className = 'confirm-err';
            }
            b.disabled = null;
            b.textContent = 'Ask again';
          },
        }),
      ]));
      mb.appendChild(out);
    }
  }

  function table(list) {
    const rowOf = (r) => el('tr', {}, [
      el('td', {}, [el('button', {
        class: 'res-pick' + (selected.has(r.id) ? ' on' : ''),
        style: 'position:static',
        text: selected.has(r.id) ? '\u2713' : '+',
        title: 'Select',
        onclick: () => {
          if (selected.has(r.id)) selected.delete(r.id); else selected.add(r.id);
          render();
        },
      })]),
      el('td', {}, [el('button', {
        class: 'res-star' + (r.starred ? ' on' : ''),
        style: 'position:static',
        text: r.starred ? '\u2605' : '\u2606',
        onclick: () => curate(r, { starred: !r.starred }),
      })]),
      el('td', { class: 'nm' }, [el('a', {
        href: '#', text: r.title || r.name,
        onclick: (e) => { e.preventDefault(); preview(r); },
      })]),
      el('td', { text: r.type }),
      el('td', { text: r.session_label || '' }),
      el('td', { text: r.author || '' }),
      el('td', { title: BARRY.whenRaw(r.created),
                 text: BARRY.when(r.created, 'minute') }),
      el('td', { text: fmtBytes(r.bytes) }),
      el('td', { text: (r.tags || []).join(', ') }),
    ]);

    /* The rooms are rows in the same table rather than a table each, so the
       columns stay lined up down the whole page. A heading that only lines up
       with the rows directly under it is four tables pretending to be one. */
    const body = [];
    for (const room of inRooms(list)) {
      if (room.name) {
        body.push(el('tr', { class: 'room-row' + (room.aside ? ' aside' : '') }, [
          el('td', { colspan: '9' }, [
            el('strong', { text: room.name }),
            el('span', { class: 'room-n', text: room.rows.length }),
          ]),
        ]));
      }
      for (const r of room.rows) body.push(rowOf(r));
    }
    return el('div', { class: 'res-table-wrap' }, [
      el('table', { class: 'res-table' }, [
        el('thead', {}, [el('tr', {}, ['', '', 'Title', 'Type', 'Session', 'By',
                                       'Created', 'Size', 'Tags']
          .map((h) => el('th', { text: h })))]),
        el('tbody', {}, body),
      ]),
    ]);
  }

  /* ---------- actions ---------- */
  async function curate(r, patch) {
    Object.assign(r, patch);
    render();
    try {
      await apiPost('/api/results/curate', Object.assign({ id: r.id }, patch));
      BARRY.refreshSync();
    } catch (e) {
      toast(e.message, 'err');
    }
  }

  function editTags(r) {
    const tagInput = el('input', {
      type: 'text', value: (r.tags || []).join(', '),
      placeholder: 'comma separated, e.g. figure 2, CNO, propagation',
    });
    const titleInput = el('input', { type: 'text', value: r.title || r.name });
    const notesArea = el('textarea', { rows: '4', value: r.notes || '',
      placeholder: 'What does this show? Why does it matter?' });

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: 'Describe this result' }),
        el('span', { class: 'sub', text: r.name }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x',
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>',
          onclick: closeModal }),
      ]),
      el('div', { class: 'mb' }, [
        el('div', { class: 'field' }, [el('label', { text: 'Title' }), titleInput]),
        el('div', { class: 'field' }, [
          el('label', { text: 'Tags' }), tagInput,
          el('span', { class: 'hint', text: 'Tags become filters in this view.' }),
        ]),
        el('div', { class: 'field' }, [el('label', { text: 'Notes' }), notesArea]),
        el('div', { class: 'section-label', text: 'Provenance' }),
        provenance(r),
      ]),
      el('div', { class: 'mf' }, [
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn ghost', text: 'Cancel', onclick: closeModal }),
        el('button', {
          class: 'btn', text: 'Save',
          onclick: () => {
            const tags = tagInput.value.split(',').map((t) => t.trim()).filter(Boolean);
            closeModal();
            curate(r, { title: titleInput.value.trim() || r.name,
                        tags, notes: notesArea.value });
          },
        }),
      ]),
    ]));
  }

  /* ======================================================================
     The placard

     This was a definition list ending in JSON.stringify(parameters), which is
     the shape of an answer without being one. "Which recording is this of"
     was a label you could read and not follow; "what else came out of that
     run" was unanswerable; and the settings -- the part somebody is actually
     here for six months later -- arrived as one unbroken line of braces.

     So: every fact that points at something is a way of getting there, and
     the settings are a table.
     ====================================================================== */
  function provenance(r) {
    const box = el('div', { class: 'prov' });
    const kv = el('dl', { class: 'kv' });
    const add = (k, v, go) => {
      if (v === null || v === undefined || v === '') return;
      kv.appendChild(el('dt', { text: k }));
      kv.appendChild(el('dd', {}, [
        go ? el('a', { href: '#', text: String(v),
                       onclick: (e) => { e.preventDefault(); go(); } })
           : el('span', { text: String(v) }),
      ]));
    };

    /* The recording first, because that is the question -- and clicking it
       opens the recording rather than naming it and leaving you to go and
       find it. */
    if (r.session_label) {
      add('Recording', r.session_label, r.session_path
        ? () => { closeModal(); setView('xplore');
                  BARRY.views.xplore.open(r.session_path, { browse: true }); }
        : null);
    }
    if (r.project || r.mouse != null) {
      const who = [r.project, r.mouse != null ? 'm' + r.mouse : null,
                   r.session_no != null ? 's' + r.session_no : null,
                   r.recorded_on].filter(Boolean).join('  ');
      add('Animal', who, () => {
        closeModal();
        const q = [r.project ? 'project:' + r.project : '',
                   r.mouse != null ? 'mouse:' + r.mouse : ''].filter(Boolean);
        query = q.join(' ');
        view = 'grid';
        render();
      });
    }
    add('Made by', r.author);
    add('On', r.machine);
    add('When', r.created ? BARRY.whenRaw(r.created) : null);
    // Which code, which is the half that used to be unanswerable.
    if (r.app_version || r.commit) {
      add('Version', [r.app_version, r.commit && '(' + r.commit + ')']
        .filter(Boolean).join(' '));
    }
    add('Tool', r.script);
    if (r.run_id) {
      add('Run', r.run_id, () => {
        closeModal();
        setView('history');
        if (BARRY.views.history.show) BARRY.views.history.show(r.run_id);
        else BARRY.views.history.reload();
      });
    }
    add('File', r.rel || r.path);
    box.appendChild(kv);

    /* Everything else from the same run. The four CSVs beside a Panorama
       figure are one piece of work, and the catalogue lists them as five
       unrelated rows. */
    if (r.run_id) {
      const kin = items.filter((x) => x.run_id === r.run_id && x.id !== r.id);
      if (kin.length) {
        box.appendChild(el('div', { class: 'section-label',
                                    text: 'Saved with it' }));
        box.appendChild(el('div', { class: 'prov-kin' }, kin.map((x) =>
          el('button', {
            class: 'pill', text: x.name, title: 'Open ' + x.name,
            onclick: () => { closeModal(); preview(x); },
          }))));
      }
    }

    /* The settings, as a table. This is what a rebuild reads back, and what
       tells two figures of the same recording apart. */
    const p = r.parameters || {};
    const keys = BARRY.ui.natSort(Object.keys(p));
    if (keys.length) {
      box.appendChild(el('div', { class: 'section-label', text: 'Settings' }));
      box.appendChild(el('table', { class: 'prov-params' }, [
        el('tbody', {}, keys.map((k) => el('tr', {}, [
          el('td', { text: k }),
          el('td', { text: Array.isArray(p[k]) ? p[k].join(', ')
                           : (p[k] && typeof p[k] === 'object')
                             ? JSON.stringify(p[k]) : String(p[k]) }),
        ]))),
      ]));
    }
    if ((r.panels || []).length) {
      box.appendChild(el('div', { class: 'section-label', text: 'Panels' }));
      box.appendChild(el('div', { class: 'prov-kin' },
        r.panels.map((pl) => el('span', { class: 'pill',
                                          text: pl.title || pl.panel }))));
    }
    return box;
  }

  function preview(r) {
    const body = r.type === 'image'
      ? el('img', { src: fileUrl(r), alt: '', class: 'res-full' })
      : (r.type === 'pdf'
          ? el('iframe', { src: fileUrl(r), class: 'res-frame' })
          : el('div', { class: 'tree-empty',
              text: 'No inline preview for ' + r.ext + '. Open or reveal it instead.' }));

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: r.title || r.name }),
        el('span', { class: 'sub', text: [r.session_label, r.author].filter(Boolean).join('  ·  ') }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x',
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>',
          onclick: closeModal }),
      ]),
      el('div', { class: 'mb res-preview' }, [body]),
      el('div', { class: 'mf' }, [
        el('button', { class: 'btn ghost sm', text: 'Tag / describe',
          onclick: () => { closeModal(); editTags(r); } }),
        el('button', { class: 'btn ghost sm', text: 'Reveal',
          onclick: () => apiPost('/api/results/reveal', { id: r.id }).catch(() => {}) }),
        el('button', { class: 'btn ghost sm', text: 'Download',
          onclick: () => window.open(fileUrl(r, true), '_blank') }),
        r.run_id && r.kind === 'figure' && BARRY.figure && BARRY.figure.openRun
          ? el('button', {
              class: 'btn ghost sm', text: 'Open in the builder',
              title: 'Work on this figure. Exporting makes its next version.',
              onclick: () => { closeModal(); BARRY.figure.openRun(r.run_id); },
            })
          : null,
        r.run_id && r.kind === 'figure' && BARRY.figrebuild
          ? el('button', {
              class: 'btn ghost sm', text: 'Walk through…',
              title: 'Check what this figure needs, put it back on screen, '
                   + 'and compare',
              onclick: () => { closeModal(); BARRY.figrebuild.start(r.run_id); },
            })
          : null,
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn', text: 'Add to storyboard',
          onclick: () => {
            closeModal();
            setView('storyboard');
            BARRY.views.storyboard.addResults([r]);
          } }),
      ]),
    ]));
  }

  /* ---------- init ---------- */
  function init() {
    $('#resRefresh').addEventListener('click', () => load(true));
    $('#resOpenDir').addEventListener('click', () => {
      if (meta.outputs_dir) apiPost('/api/reveal', { path: meta.outputs_dir }).catch(() => {});
    });
    $('#resGithub').addEventListener('click', () => {
      if (meta.github) window.open(meta.github, '_blank');
      else toast('No GitHub remote is configured for this repo.', 'err');
    });
    $('#resManifest').addEventListener('click', () => {
      BARRY.download('/api/results/manifest',
                     { ids: Array.from(selected) }, 'results-manifest.csv');
    });

    document.addEventListener('keydown', (e) => {
      if (BARRY.state.view !== 'results') return;
      if (isTyping(e)) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'a') {
        e.preventDefault();
        for (const r of visible()) selected.add(r.id);
        render();
      } else if (e.key === 'Escape' && selected.size) {
        selected.clear();
        render();
      }
    });
  }

  return {
    init,
    onShow: () => load(false),
    reload: () => load(true, true),
    all: () => items,
    urlFor: fileUrl,
    /* Jump here with a search already applied -- used by History's
       "show in Results". */
    search: (q) => { query = q || ''; view = 'grid'; render(); },
    /* Driving the view from outside it. The harness needs these, and so does
       anything that wants to hand somebody a room rather than a search --
       "show me what we have on m306" is a grouping and a filter, not a
       string to match. */
    groupBy: (by) => {
      if (by === undefined) return groupBy;
      groupBy = groupingOf(by).id;
      BARRY.prefs.set('result_group', groupBy);
      render();
      return groupBy;
    },
    setView: (v) => { view = v || 'grid'; render(); return view; },
    /* 'files' or 'artifacts'. BARRY.artifacts.open() lands here. */
    mode: (m) => {
      if (m === undefined) return mode;
      mode = m === 'artifacts' ? 'artifacts' : 'files';
      render();
      return mode;
    },
    selectedCount: () => selected.size,
    /* How many the current search and filters leave, as against how many
       there are. `all()` is the catalogue; this is what is on screen. */
    shownCount: () => visible().length,
    /* Open one result's placard by id, without having to find its card and
       click it first. */
    describe: (id) => {
      const r = items.find((x) => x.id === id);
      if (r) editTags(r);
      return !!r;
    },
  };
})();
