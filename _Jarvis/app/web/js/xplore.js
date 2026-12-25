/* ==========================================================================
   xplore.js -- Xplorefinder 2.0

   Several sessions open at once (tabs), shown through 1, 2 or 4 panes.

   View state lives on the SESSION, not the pane, so two panes onto the same
   recording -- traces above, CSD below -- share one time window for free.
   "Link time" extends that sharing across different sessions, which is what
   you want when comparing baseline against CNO.

   A pane renders one of: stacked traces (canvas, vector), an analysis raster
   (server-rendered image), the session video, or position tracking.
   ========================================================================== */
'use strict';

BARRY.views.xplore = (function () {

  const XF = {
    sessions: {},        // id -> session state
    order: [],           // tab order
    active: null,
    panes: [],           // [{sessionId, panel, channel, cmap, ...}]
    nPanes: 1,
    // What is put away. Kept on the workspace rather than per pane: hiding
    // the channel column on one pane and not the other looks like a bug.
    chrome: { channels: true, strip: true, heads: true, tabs: true,
              overview: true },
    // Pane sizes, as fractions of the grid. null means "share it evenly",
    // which is what a fresh layout should do.
    split: { col: null, row: null, colB: null },
    /* How the panes are arranged, per count (2026-10-20): two side by side
       or stacked; three across, one large on top, or one large below; four
       with the bottom row's widths tied to the top's or set apart. */
    shape: (function () {
      const d = { 2: 'cols', 3: 'cols', 4: 'linked' };
      try {
        const got = JSON.parse(localStorage.getItem('barry.xfShape') || '{}');
        for (const k of Object.keys(d)) if (got[k]) d[k] = got[k];
      } catch (e) { /* the defaults */ }
      return d;
    })(),
    zoomed: null,               // index of the pane filling the workspace
    /* The pane a single shared control strip speaks for, or -1 for none.
       Set by renderMasterStrip before the panes are built, because each one
       asks whether it still needs a strip of its own. */
    master: -1,
    linkMode: 'session',   // 'none' | 'session' | 'all'
    focused: 0,
    presets: { filters: [], imports: [] },
    panelDefs: [],
    colormaps: [],
    seq: 0,
    measure: false,          // measure tool armed
    placing: false,          // waiting for a click to place a bookmark
  };

  const DEFAULT_PANEL = 'traces';

  /* The most panes a probe layout may open.
   *
   * Set by the widest montage in the lab: the DEWEY headstage's twelve
   * regions. It was six -- an H10-D's columns -- and a twelve-region
   * template laid out against that cap came up showing the first six and
   * dropping the rest without a word. */
  const MAX_PANES = 12;

  /* ==================================================================
     Session lifecycle
     ================================================================== */
  /* One read per recording at a time.

     Opening is a request that takes seconds, and the recording is only in
     `XF.order` once it has answered -- so a double click, or a tab from the
     catalogue while the same open was in flight, made two sessions of one
     recording, two tabs, and panes split between them. A second ask for a
     path already being opened waits for the first. */
  const OPENING = new Map();

  function openSession(path, opts) {
    if (!path) return Promise.resolve(null);
    const o = opts || {};
    if (o.duplicate || o.replace) return openSessionNow(path, o);
    if (OPENING.has(path)) return OPENING.get(path);
    const p = openSessionNow(path, o)
      .finally(() => { OPENING.delete(path); });
    OPENING.set(path, p);
    return p;
  }

  async function openSessionNow(path, opts) {
    if (!path) return null;
    opts = opts || {};

    if (opts.replace) {
      // A re-read of the same recording: drop the old entry so we do not end
      // up with two tabs for one session.
      delete XF.sessions[opts.replace];
      XF.order = XF.order.filter((x) => x !== opts.replace);
    }

    const existing = XF.order.find((id) => XF.sessions[id].path === path);
    if (existing && !opts.duplicate) {
      /* A tool asking for a recording somebody is browsing gets every
         channel, as it always did: the even-channel start below is a
         person's first look, not a choice about what Checkup or Spotter
         should draw. */
      const widened = !opts.browse && undoBrowseChannels(XF.sessions[existing]);
      showSession(existing);
      if (widened) refreshSession(XF.sessions[existing]);
      return XF.sessions[existing];
    }

    let info;
    try {
      info = await apiPost('/api/csc/open', {
        path,
        invert: opts.invert !== false,
      });
    } catch (e) {
      toast(e.message, 'err', 8000);
      return null;
    }

    const id = 's' + (++XF.seq);
    const dur = info.duration_s || 10;
    const sess = {
      id, path, info,
      identity: info.identity || {},
      stored: info.stored || null,
      media: info.media || { videos: [], tracking: [] },
      sel: new Set(info.channels.map((c) => c.index)),
      bad: new Set((info.bad_channels || []).map(Number)),
      events: [], eventsMeta: null,
      t0: 0, span: Math.min(10, Math.max(0.05, dur)),
      gain: 1, hp: 0, lp: 0, notch: 0,
      normalize: 'shared',
      nCscFiles: info.n_csc_files || null,
      invert: opts.invert !== false,
      spacing: 50,
      win: null, reqId: 0,
      ylim: null,              // pinned trace amplitude (uV), null = auto
      climBy: null,            // pinned colour scale, by kind of panel
      bookmarks: (info.bookmarks || []),
      spikeSets: (info.spike_sets || []),
      spikeDraft: null,        // detected but not yet committed
      nev: info.nev || [],
      overview: null,          // whole-recording amplitude profile
      overviewReq: false,
      /* What the line on the overview strip is. Amplitude answers "how big
         is the signal here"; band power answers "is there theta here", and
         they are different questions -- a loud stretch of delta and a loud
         stretch of theta draw the same amplitude line. The band is settable
         because "theta" is 4-12 in some labs, 6-10 in others, and the point
         of the control is to be able to narrow it and watch what happens. */
      stripMode: 'amp',        // 'amp' | 'band'
      stripBand: { lo: 4, hi: 12 },
      stripMeasure: 'abs',     // 'abs' | 'rel' | 'ratio'
      stripChans: null,        // channels the band line reads; null = the
                               // first selected one, as it always was
      stripNames: false,       // write each line's channel on the strip
      overviewBands: {},       // channel -> band profile, once asked for
      bandReq: {},             // channel -> the request in flight
      bandErrKey: {},          // channel -> the request that failed
      overviewBandErr: null,
      color: BARRY.hues(XF.order.length),
    };

    // Everything is saved by default, so a reopened session comes back the way
    // it was left rather than at defaults.
    const vs = info.view_state || {};
    for (const k of ['gain', 'hp', 'lp', 'notch', 'normalize', 'spacing',
                     'ylim', 'clim', 't0', 'span']) {
      if (vs[k] !== undefined && vs[k] !== null) sess[k] = vs[k];
    }
    /* The probe belongs to the recording, so the server decides it -- from
       the registry first, then from where the choice used to live in this
       window's own view state, then from the channel count. Reading
       `vs.probe` here as well would let a stale window state win over what
       somebody actually recorded about the animal. */
    sess.probe = info.probe || vs.probe || 'h3';
    sess.probeSource = info.probe_source || null;
    if (vs.fdefault) sess.fdefault = vs.fdefault;
    if (vs.flock !== undefined && vs.flock !== null) sess.flock = !!vs.flock;
    if (vs.stft_mode) sess.stftMode = vs.stft_mode;
    if (vs.marks_view) sess.marksView = vs.marks_view;
    if (Number(vs.marks_fade) > 0) sess.marksFade = Number(vs.marks_fade);
    if (Array.isArray(vs.channels) && vs.channels.length) {
      sess.sel = new Set(vs.channels.filter((i) => i < info.channels.length));
    }
    /* A person opening a recording to look at it starts on the even
       channels (2026-12-18: "have the default be 32 channels (all even)").
       Half the channels is half the read, and a CSD wants one line of
       contacts anyway. A selection somebody saved stands; a saved "all"
       is what every recording held before this, so it is no choice. */
    if (opts.browse) browseChannels(sess);
    XF.sessions[id] = sess;
    XF.order.push(id);
    XF.active = id;

    // First session fills pane 0; later ones take the next free pane if the
    // layout has room, so opening a second session in 2-up just works.
    /* A re-read keeps the panes it was in, columns and all. They still
       named the old id, so they drew nothing, and the new copy went into
       the focused pane on top of them. */
    const rebound = opts.replace
      ? XF.panes.filter((p) => p && p.sessionId === opts.replace) : [];
    rebound.forEach((p) => { p.sessionId = id; });
    /* Into a probe layout -- this one's or another recording's -- the
       layout is decided below, by `showSession`. Putting the new recording
       into the focused pane first left it beside a column of the old one. */
    const relayout = !rebound.length
      && (probeSplits(sess) || XF.panes.some((p) => p && p.colTag != null));
    /* Opened by a person, into panes already showing another recording
       (2026-12-18). It used to drop into a free pane beside that one, or
       into the focused pane of a CSD-and-traces pair -- the other
       recording's CSD beside this one's traces, with nothing saying so.
       Now it becomes what the panes show, and a free pane next to another
       recording is asked about rather than filled. */
    const onScreen = liveRecordings(id);
    let placeBy = null;
    if (opts.browse && !rebound.length && !relayout && onScreen.size) {
      const free = XF.panes.findIndex((p, i) => i < XF.nPanes
        && (!p || !p.sessionId || !XF.sessions[p.sessionId]));
      // A batch (several picked in Sessions) is asked once, by fillPanes.
      placeBy = onScreen.size > 1 ? 'show'
        : (free >= 0 && !opts.batch
           && (await askBeside(sess, onScreen)) === 'beside')
          ? free : 'show';
    }
    if (rebound.length || relayout) {
      /* placed */
    } else if (placeBy === 'show') {
      /* showSession, below: the whole view, or the focused pane of a
         comparison somebody already set up. */
    } else if (typeof placeBy === 'number') {
      XF.panes[placeBy] = { sessionId: id, panel: DEFAULT_PANEL };
      XF.focused = placeBy;
    } else if (!XF.panes.length) {
      XF.panes = [{ sessionId: id, panel: DEFAULT_PANEL }];
    } else {
      const free = XF.panes.findIndex((p) => !p || !p.sessionId
                                             || !XF.sessions[p.sessionId]);
      if (free >= 0) XF.panes[free] = { sessionId: id, panel: DEFAULT_PANEL };
      else if (XF.panes.length < XF.nPanes) XF.panes.push({ sessionId: id, panel: DEFAULT_PANEL });
      else XF.panes[XF.focused] = { sessionId: id, panel: DEFAULT_PANEL };
    }

    $('#xfDrop').classList.add('hidden');
    $('#paneGrid').classList.remove('hidden');

    const notes = [];
    /* Said on the way in, not discovered from a slow scrub.

       'staged' and 'native' are different promises and the weaker one is
       named: a scratch copy is purged without notice, so a recording that
       opened this morning can stop opening this afternoon with nothing
       having gone wrong. */
    if (info.source === 'vacc') {
      const w = BARRY.vacc && BARRY.vacc.words(info.remote_state);
      notes.push('read off ' + (w ? w.note : 'the cluster'));
    }
    if (sess.bad.size) notes.push(sess.bad.size + ' bad channel(s)');
    if (Object.keys(info.view_state || {}).length) notes.push('view restored');
    toast('Opened ' + (sess.identity.label || info.name)
          + (notes.length ? ' · ' + notes.join(' · ') : ''), 'ok');

    BARRY.activity.log('session.open', {
      path, channels: info.channels.length, fs: info.fs,
      duration_s: info.duration_s, restored: notes,
    }, sess);

    if (relayout || placeBy === 'show') showSession(id);
    else { render(); refreshAll(); }
    if (sess.chanDefault) chanPrompt(sess);
    /* If the recording says which probe it is, lay it out that way now.

       The control said "Dual array" the moment the recording opened and the
       panes were a single array until somebody changed it to something else
       and back -- so the label was right, the layout was wrong, and the two
       disagreed with no way to tell which one the CSD had used. It is the
       layout that carries the meaning: a pane per line of contacts is the
       whole reason these templates exist.

       That now happens above, in `showSession`, for every recording that
       opens and not only the first: a second recording opened with a dual
       implant's panes up used to land in one of them and leave the other
       showing half of the first. */
    syncProbeControl();
    autoImportNev(sess);
    return sess;
  }

  /* Does this recording's probe divide the array into separate lines of
     contacts. `h3` does not, and neither does a template the server has not
     sent us -- `XF.probes` arrives asynchronously, so this is asked again
     once it does rather than assumed at boot. */
  function probeSplits(sess) {
    const def = probeDef(sess && sess.probe);
    return !!(def && def.columns && def.columns.length > 1);
  }

  /* Are the panes this recording's probe layout, a pane per column, in
     the template's order. Asked rather than remembered: a flag saying
     "this is a probe layout" is one more thing that can disagree with the
     panes, and that disagreement was the bug. */
  function isProbeLayoutOf(sess) {
    const cols = probeSplits(sess) ? probeColumns(sess) : null;
    if (!cols || !cols.length) return false;
    const live = XF.panes.slice(0, XF.nPanes);
    return live.length === Math.min(MAX_PANES, cols.length)
      && live.every((p, i) => p && p.sessionId === sess.id
                              && p.colTag === cols[i].id);
  }

  /* A pane's column override, all of it. Dropping `channels` and `colTag`
     and leaving `colLabel` behind kept a pane titled "Array 2" in a
     layout that no longer had arrays. */
  function dropColumns(p) {
    if (!p) return;
    delete p.channels; delete p.colTag; delete p.colShank; delete p.colLabel;
  }

  /* Put a recording on screen, in the layout its probe calls for.

     Opening, switching tabs and closing all come through here. Each used to
     do its own part of this: a tab click only moved `XF.active`, so the
     probe control followed the recording and the panes did not. A dual
     implant's two panes stayed up under an H3's tab, and the only way to
     make them agree was to pick H3 and then pick the probe back. The rule is
     now one place:

       - a probe that divides the array gets a pane per column, its own;
       - anything else leaving a probe layout gets one pane;
       - otherwise the arrangement is the person's: a recording already in a
         pane is focused there, and one that is not takes the focused pane. */
  function showSession(id) {
    const sess = XF.sessions[id];
    if (!sess) return;
    XF.active = id;
    if (probeSplits(sess)) {
      if (isProbeLayoutOf(sess)) { render(); return; }
      XF.zoomed = null;
      if (layoutProbe(sess, panelNow(sess))) return;
    }
    if (XF.panes.some((p) => p && p.colTag != null)) {
      XF.zoomed = null;
      BARRY.views.xplore.setPanes([{ sessionId: id, panel: panelNow(sess) }],
                                  { col: 0.5, row: 0.5 });
      return;
    }
    const at = XF.panes.findIndex((p) => p && p.sessionId === id);
    if (at >= 0 && at < XF.nPanes) {
      XF.focused = at;
      if (XF.zoomed != null) XF.zoomed = at;
      render();
      return;
    }
    /* The panes are one recording's view -- traces and its CSD, say -- so a
       tab is a different recording in the same view (2026-12-18). Swapping
       only the focused pane left one recording's CSD beside another's
       traces, which is what "with a lot of tabs open things get weird"
       was. Every pane moves to this recording and keeps what it shows.

       Two exceptions keep the old swap. A comparison somebody set up (two
       recordings already side by side) keeps its other half. And a mode
       -- Checkup, Spotter -- arranges its own panes. */
    const showing = liveRecordings(id);
    const inMode = !!(BARRY.modes && BARRY.modes.active().length);
    if (showing.size === 1 && !inMode) {
      for (let i = 0; i < XF.nPanes; i++) {
        const p = XF.panes[i];
        if (!p || !showing.has(p.sessionId)) continue;
        disposePane(i);
        XF.panes[i] = paneFor(id, p);
      }
      if (XF.panes[XF.focused] == null
          || XF.panes[XF.focused].sessionId !== id) {
        XF.focused = Math.max(0, XF.panes.findIndex(
          (p) => p && p.sessionId === id));
      }
      if (XF.zoomed != null) XF.zoomed = XF.focused;
      render();
      refreshAll();
      return;
    }
    const into = Math.max(0, Math.min(XF.focused || 0, XF.nPanes - 1));
    disposePane(into);
    XF.panes[into] = { sessionId: id, panel: DEFAULT_PANEL };
    XF.focused = into;
    if (XF.zoomed != null) XF.zoomed = into;
    render();
    refreshPane(into);
  }

  /* Every pane showing this recording. */
  function panesOf(sess) {
    const out = [];
    for (let i = 0; i < XF.nPanes; i++) {
      const p = XF.panes[i];
      if (p && sess && p.sessionId === sess.id) out.push(i);
    }
    return out;
  }

  /* The recordings on screen, other than `exceptId` (and pane `skip`). */
  function liveRecordings(exceptId, skip) {
    const out = new Set();
    for (let i = 0; i < XF.nPanes; i++) {
      if (i === skip) continue;
      const p = XF.panes[i];
      if (p && p.sessionId && XF.sessions[p.sessionId]
          && p.sessionId !== exceptId) out.add(p.sessionId);
    }
    return out;
  }

  /* Can this recording show this panel. Video and tracking need a file. */
  function panelAvailable(sess, id) {
    if (!sess) return false;
    if (id === 'video') return !!((sess.media || {}).videos || []).length;
    if (id === 'tracking') return !!((sess.media || {}).tracking || []).length;
    return true;
  }

  /* A pane for recording `sid`, carrying over what the pane it replaces
     was showing and how -- so dropping a second recording into a CSD pane
     gives its CSD, not traces again. A panel the recording cannot show
     (a video it has none of) falls back to the traces. */
  function paneFor(sid, prev, panel) {
    const s = XF.sessions[sid];
    let want = panel || (prev && prev.panel) || DEFAULT_PANEL;
    if (s && !panelAvailable(s, want)) want = DEFAULT_PANEL;
    const out = { sessionId: sid, panel: want };
    if (prev) {
      for (const k of ['cmap', 'fmin', 'fmax', 'tfMode', 'gain']) {
        if (prev[k] != null) out[k] = prev[k];
      }
      if (prev.filt) out.filt = Object.assign({}, prev.filt);
    }
    return out;
  }

  /* Two different recordings side by side, asked first (2026-12-18).

     One recording two ways -- traces and its CSD -- is the usual layout and
     needs no question. Two recordings is a comparison, and arriving at one
     by accident (a tab dropped on the wrong pane, a recording opened into a
     free one) was a screen where one pane's window meant something
     different from the other's with nothing saying so.

     Resolves 'beside', 'instead' (show the new one in place of the other)
     or null for neither. A dialog closed from outside -- leaving the view
     dismisses every modal -- answers null rather than leaving an open
     waiting for ever. */
  function askBeside(sess, onScreen) {
    const name = (s) => (s && ((s.identity && s.identity.label)
                               || (s.info && s.info.name))) || 'this recording';
    const othersSaid = Array.from(onScreen || [])
      .map((id) => name(XF.sessions[id]));
    const other = { identity: { label: othersSaid.length > 1
      ? othersSaid.slice(0, -1).join(', ') + ' and ' + othersSaid[othersSaid.length - 1]
      : othersSaid[0] } };
    return new Promise((resolve) => {
      let done = false;
      let watch = null;
      const finish = (v) => {
        if (done) return;
        done = true;
        if (watch) watch.disconnect();
        if (body.isConnected) closeModal();
        BARRY.activity.log('pane.beside', { answer: v || 'cancel' }, sess);
        resolve(v);
      };
      const body = el('div', { class: 'xf-beside' }, [
        el('div', { class: 'mh' }, [
          el('h3', { text: 'Two recordings side by side?' }),
          el('div', { class: 'spacer' }),
          el('button', { class: 'close-x', onclick: () => finish(null),
            html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
        ]),
        el('div', { class: 'mb' }, [
          el('p', { class: 'confirm-msg' }, [
            el('strong', { text: name(sess) }),
            document.createTextNode(' would sit beside '),
            el('strong', { text: name(other) }),
            document.createTextNode('.'),
          ]),
          el('p', { class: 'confirm-msg xf-beside-note',
            text: 'Each keeps its own time window unless Link time is set '
                + 'to every session. To see one recording two ways, such as '
                + 'its traces beside its CSD, keep one recording and change '
                + 'what the pane shows.' }),
        ]),
        el('div', { class: 'mf' }, [
          el('div', { class: 'spacer' }),
          el('button', { class: 'btn ghost', text: 'Cancel',
                         onclick: () => finish(null) }),
          el('button', { class: 'btn ghost', text: 'Show it instead',
                         title: 'Every pane moves to ' + name(sess)
                              + ' and keeps what it shows',
                         onclick: () => finish('instead') }),
          el('button', { class: 'btn', text: 'Side by side',
                         onclick: () => finish('beside') }),
        ]),
      ]);
      showModal(body);
      const box = document.getElementById('bigModalBox');
      if (box && typeof MutationObserver === 'function') {
        watch = new MutationObserver(() => {
          if (!body.isConnected) finish(null);
        });
        watch.observe(box, { childList: true });
      }
    });
  }

  /* ---------- the even channels first, and the rest on offer ----------

     2026-12-18: "When a recording is opened... have the default be 32
     channels (all even) with a transient pop up that asks if we want the
     whole recording to render... which goes away after a few seconds,
     near the Ch button."

     Only for a person opening a recording to look at it (`browse`), never
     for a tool: Checkup, Spotter and the rest draw whatever their own
     layout asks for, and a tool handed half the channels by a default it
     never chose would hide the event it opened to show.

     The start is remembered as the list it set, not as a flag: the moment
     the selection differs from it, somebody chose, and that choice is
     saved and shared like any other. While it still matches, it is saved
     as every channel -- so a tool opening the recording later, and the
     bad-channel report reading the saved count, see what they always saw. */
  const CHANTIP_MS = 6500;
  const selKey = (sess) => Array.from(sess.sel).sort((a, b) => a - b).join(',');

  function chanUntouched(sess) {
    return !!(sess && sess.chanDefault && sess.chanDefault === selKey(sess));
  }

  function browseChannels(sess) {
    const all = sess.info.channels || [];
    // Nothing worth saving below this, and a probe laid out a pane per
    // column draws each column whole (layoutProbe).
    if (all.length <= 32 || probeSplits(sess)) return;
    const even = all.filter((c) => Number(c.number) % 2 === 0)
      .map((c) => c.index);
    if (!even.length || even.length === all.length) return;
    const isAll = all.every((c) => sess.sel.has(c.index));
    const isEven = sess.sel.size === even.length
      && even.every((i) => sess.sel.has(i));
    if (!isAll && !isEven) return;           // somebody's own selection
    sess.sel = new Set(even);
    Object.assign(pickState(sess), { parity: 'even', half: null, good: false });
    sess.chanDefault = selKey(sess);
  }

  /* Back to every channel, if the even start is still untouched. True when
     it changed something, so the caller knows to read again. */
  function undoBrowseChannels(sess) {
    if (!sess || !sess.chanDefault) return false;
    const was = chanUntouched(sess);
    sess.chanDefault = null;
    if (chanTip && chanTip.sessId === sess.id) closeChanPrompt();
    if (!was) return false;
    quickSelect(sess, 'all');
    return true;
  }

  function showAllChannels(sess) {
    if (!sess || !XF.sessions[sess.id]) return;
    sess.chanDefault = null;
    quickSelect(sess, 'all');
    BARRY.activity.log('channels.change',
      { preset: 'all', via: 'open offer', n: sess.sel.size }, sess);
    render(); refreshSession(sess);
    queueSaveState(sess);
    publishLink(sess.t0, sess.span, sess);
  }

  let chanTip = null;   // { sessId, node, timer, left, since }

  function closeChanPrompt() {
    if (!chanTip) return;
    clearTimeout(chanTip.timer);
    const node = chanTip.node;
    chanTip = null;
    node.classList.add('going');
    setTimeout(() => node.remove(), 220);
  }

  /* The offer, against the Ch button of a pane showing this recording. */
  function chanPrompt(sess) {
    closeChanPrompt();
    if (!chanUntouched(sess)) return;
    if (BARRY.state && BARRY.state.view && BARRY.state.view !== 'xplore') return;
    const n = (sess.info.channels || []).length;
    const node = el('div', { class: 'xf-chantip', role: 'status',
                             'aria-live': 'polite' }, [
      el('div', { class: 'xf-chantip-text' }, [
        el('strong', { text: sess.sel.size + ' of ' + n + ' channels' }),
        document.createTextNode(
          ' — the even ones, so the recording draws faster. '
          + 'Draw the whole array?'),
      ]),
      el('div', { class: 'xf-chantip-row' }, [
        el('button', { class: 'btn sm', text: 'Show all ' + n,
                       onclick: () => { closeChanPrompt(); showAllChannels(sess); } }),
        el('button', { class: 'btn ghost sm', text: 'Keep ' + sess.sel.size,
                       onclick: () => closeChanPrompt() }),
      ]),
      el('div', { class: 'xf-chantip-life',
                  style: 'animation-duration:' + CHANTIP_MS + 'ms' }),
    ]);
    document.body.appendChild(node);
    sess._chanOffered = true;
    const tip = { sessId: sess.id, node, timer: null,
                  left: CHANTIP_MS, since: Date.now() };
    chanTip = tip;
    const arm = () => {
      clearTimeout(tip.timer);
      tip.since = Date.now();
      tip.timer = setTimeout(() => { if (chanTip === tip) closeChanPrompt(); },
                             tip.left);
    };
    // Held while the pointer is on it: reading it should not make it go.
    node.addEventListener('mouseenter', () => {
      clearTimeout(tip.timer);
      tip.left = Math.max(800, tip.left - (Date.now() - tip.since));
      node.classList.add('held');
    });
    node.addEventListener('mouseleave', () => {
      node.classList.remove('held');
      arm();
    });
    arm();
    placeChanPrompt();
  }

  /* Where the offer sits: under the Ch button it is about. Asked again
     after every rebuild of the panes, because the strip it points at is a
     new node each time. Gone when its recording is, when somebody has
     changed the channels, or when nothing on screen can anchor it. */
  function placeChanPrompt() {
    if (!chanTip) return;
    const sess = XF.sessions[chanTip.sessId];
    if (!sess || !chanUntouched(sess)
        || (BARRY.state && BARRY.state.view && BARRY.state.view !== 'xplore')) {
      closeChanPrompt();
      return;
    }
    const node = chanTip.node;
    let anchor = null;
    for (const i of panesOf(sess)) {
      const b = document.querySelector('.ctl-menu[data-menu="Ch"][data-pane="'
                                       + i + '"]');
      if (b && b.offsetParent !== null) { anchor = b; break; }
    }
    if (!anchor) {
      const at = panesOf(sess)[0];
      const box = at == null ? null : paneBox(at);
      anchor = box && box.querySelector('.pane-head');
    }
    if (!anchor) { closeChanPrompt(); return; }
    const r = anchor.getBoundingClientRect();
    const w = node.offsetWidth || 300;
    const left = Math.max(8, Math.min(r.left - 12, window.innerWidth - w - 8));
    node.style.left = left + 'px';
    node.style.top = (r.bottom + 9) + 'px';
    node.style.setProperty('--tip-x',
      Math.max(12, Math.min(w - 12, r.left + r.width / 2 - left)) + 'px');
  }

  /* The samples a trace pane draws.

     Its own window, or the session's last one -- but never the session's
     for a pane showing one column of a probe. `sess.win` is whichever pane
     answered last, so a column waiting for its own read drew the OTHER
     column's channels until it arrived. */
  function paneWin(pane, sess) {
    if (!pane) return null;
    if (pane._win) return pane._win;
    return (pane.channels && pane.channels.length) ? null
                                                   : (sess && sess.win) || null;
  }

  /* The automatic amplitude, one for the recording.

     Each read comes back with a 99.5th percentile of its own channels, and
     each pane used to draw to its own -- so with no scale pinned the two
     arrays of a dual implant were drawn at different scales, side by side,
     while the strip above them showed a number that belonged to one. The
     largest of them is the one every pane can be drawn at without clipping
     the other. */
  function sessAuto(sess, key) {
    let best = 0;
    for (const i of panesOf(sess)) {
      const p = XF.panes[i];
      if (p.filt) continue;     // its own filter, its own amplitude
      const w = p.panel === 'traces' ? paneWin(p, sess) : null;
      const v = w && Number(w[key || 'robust_auto']);
      if (v && isFinite(v) && v > best) best = v;
    }
    if (!best && sess && sess.win) best = Number(sess.win[key || 'robust_auto']) || 0;
    return best || null;
  }

  /* Session tab colors come from BARRY.hues, which reads the theme, so a
     single open recording is marked in the current accent rather than always
     in the UVM gold. */

  /* Colors for event classes. Fixed on purpose, unlike the theme ramp: these
     are drawn over a jet raster and are saved with the session, so a class
     must not change color when the theme does. Chosen to stay apart from each
     other and from the trace, which rules out anything too blue or too green
     in the middle of the ramp. */
  const EVENT_COLORS = [
    '#FF6B6B', '#FFB81C', '#4DD4C4', '#8ec5ff', '#c9a6ff',
    '#f59fb4', '#9ee37d', '#ffd08a', '#ff9de2', '#7fd4ff',
  ];

  /* An "event class" groups events that share a label -- TTL 1, "solid",
     a Toothy DS, a manual mark -- so they can be named, colored, hidden and
     counted as a set. The mapping lives on the session and is saved with it. */
  function eventClasses(sess) {
    if (!sess._eventClasses) sess._eventClasses = {};
    return sess._eventClasses;
  }

  function classKeyOf(ev) {
    return String((ev && ev.label) || 'event');
  }

  function ensureClasses(sess) {
    const classes = eventClasses(sess);
    let next = Object.keys(classes).length;
    for (const ev of (sess.events || [])) {
      const key = classKeyOf(ev);
      if (!classes[key]) {
        classes[key] = {
          key,
          name: key,
          color: EVENT_COLORS[next % EVENT_COLORS.length],
          visible: true,
        };
        next += 1;
      }
    }
    // Keep a live count so the manager can show how many of each there are.
    for (const c of Object.values(classes)) c.n = 0;
    for (const ev of (sess.events || [])) {
      const c = classes[classKeyOf(ev)];
      if (c) c.n += 1;
    }
    return classes;
  }

  /* The session is passed in rather than hung off the event.

      Events used to carry a `_sess` back-pointer so this could find their
      class. That made every event part of a reference cycle
      (session -> events -> event -> session), and JSON.stringify refuses to
      walk a cycle -- so the moment a recording had any events loaded, saving
      a figure layout and previewing a figure both died with "Converting
      circular structure to JSON". Every caller already knows the session. */
  /* The decision, if this event is one of the candidates being curated.

     The imported events and the curation candidates are the same times --
     the set was made from the detections -- so while a set is open every
     tick has a decision, and showing it in the detector's red says nothing
     about the work that has been done to it. Matched on time, within a
     millisecond, which is far tighter than the gap between two candidates.

     Returns null when nothing is being curated or this time is not one of
     them, so the ordinary colour applies. */
  function curationLabelAt(sess, t) {
    const m = curationMarks(sess);
    if (!m || !isFinite(t)) return null;
    const evs = m.events || [];
    // Binary search: this runs per tick, and a set can hold twelve hundred.
    let lo = 0, hi = evs.length - 1;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      const d = evs[mid].start - t;
      if (Math.abs(d) <= 0.001) return evs[mid].label || 'unspecified';
      if (d < 0) lo = mid + 1; else hi = mid - 1;
    }
    return null;
  }

  function eventColor(sess, ev, P) {
    /* A curated decision wins over the class colour. Otherwise a whole
       recording of sorted candidates still shows as undifferentiated red
       ticks, which is the opposite of what the sorting was for. */
    const lab = curationLabelAt(sess, ev && ev.start);
    if (lab) {
      const m = curationMarks(sess);
      if (lab === 'unspecified') return (P && P.text3) || '#7593a2';
      return curationColor(m, lab, P);
    }
    const cls = sess ? eventClasses(sess)[classKeyOf(ev)] : null;
    return (cls && cls.color) || (P ? P.event : '#FF6B6B');
  }

  function eventVisible(sess, ev) {
    const cls = eventClasses(sess)[classKeyOf(ev)];
    return !cls || cls.visible !== false;
  }

  function closeSession(id) {
    // Its pending view save goes now, not 1.2 s after the tab has gone.
    flushSaves(false);
    if (chanTip && chanTip.sessId === id) closeChanPrompt();
    stopPlayback(XF.sessions[id], true);
    delete XF.sessions[id];
    XF.order = XF.order.filter((x) => x !== id);
    // Tear the pane down before dropping the reference, or renderPanes has
    // nothing left to tear down and its listeners outlive the session.
    XF.panes.forEach((p, i) => {
      if (p && p.sessionId === id) { disposePane(i); XF.panes[i] = null; }
    });
    if (XF.zoomed != null && !XF.panes[XF.zoomed]) XF.zoomed = null;
    if (!XF.order.length) {
      for (let i = 0; i < XF.panes.length; i++) disposePane(i);
      XF.panes = [];
      XF.active = null;
      XF.focused = 0;
      XF.zoomed = null;
      $('#xfDrop').classList.remove('hidden');
      $('#paneGrid').classList.add('hidden');
      render();
      return;
    }
    /* What is left goes back on screen in its own layout. Closing the
       recording a dual implant's panes belonged to used to leave two empty
       panes, and the next recording's probe control saying one thing while
       the grid said another. */
    const next = XF.active !== id && XF.sessions[XF.active]
      ? XF.active
      : (XF.panes.find((p) => p && XF.sessions[p.sessionId]) || {}).sessionId
        || XF.order[0];
    if (!XF.panes[XF.focused]) {
      const at = XF.panes.findIndex((p) => p && p.sessionId === next);
      XF.focused = at >= 0 ? at : 0;
    }
    const empty = !XF.panes.some((p) => p && XF.sessions[p.sessionId]);
    if (empty && !probeSplits(XF.sessions[next])) {
      XF.active = next;
      BARRY.views.xplore.setPanes([{ sessionId: next, panel: DEFAULT_PANEL }],
                                  { col: 0.5, row: 0.5 });
    } else if (empty || XF.panes.some((p) => p && p.colTag != null)
               || probeSplits(XF.sessions[next])) {
      showSession(next);
    } else {
      XF.active = next;
      render();
    }
  }

  /* The frequency band a pane is analysing.
     ------------------------------------------------------------------------
     Three places it can come from, in order: the pane, the recording, and
     the built-in default. The middle one is what makes the setting stick --
     it is saved with the rest of the session state, so it survives a reopen,
     a layout change and a different recording being dropped into the pane.

     With the lock on, the pane level is skipped entirely and every panel on
     the recording reads the same band. */
  const F_DEFAULT = { fmin: 20, fmax: 1000 };

  /* Which channels a pane is showing.

     Normally the recording's selection, so ticking a channel off affects
     every pane at once -- which is what you want when the panes are four
     views of one array. A pane with `channels` of its own overrides that,
     which is what H10 mode uses to put one probe column in each pane.

     Intersected with the selection, so unticking a bad channel still takes
     it out of every column rather than only the ones without an override. */
  /* ==================================================================
     Probe geometry
     ==================================================================
     An H3 is a single line of contacts: channel order is depth order, so a
     CSD runs straight down the selection and one pane shows the whole array.

     An H10-D is two shanks of three interleaved columns. CSC 1, 2 and 3 are
     three different columns at the same depth, so a CSD over the channel
     order is a second spatial derivative across contacts that are not
     neighbours -- it produces numbers, and they mean nothing. In H10 mode
     each column gets its own pane and its own CSD.

     The map is served from backend/probes.py, which was read off
     Probes/probe_config_H10D_journey.png. ================================== */
  XF.probes = [];

  function probeDef(id) {
    return XF.probes.find((p) => p.id === (id || 'h3')) || null;
  }

  /* The column split for a recording, as channel indices into its own
     channel list -- a recording that does not have all 64 simply has shorter
     columns rather than a wrong mapping. */
  function probeColumns(sess) {
    const def = probeDef(sess && sess.probe);
    /* A template groups its channels one of two ways, and both end up here
       as the same shape.
     *
     * `columns` is a line of contacts -- an H10-D's six, a dual implant's
     * two -- and the grouping exists so a CSD runs down one line at a time.
     *
     * `regions` is a montage with no line at all: the DEWEY headstage puts
     * two to four wires in each of twelve structures, and channels 4 and 5
     * are on opposite sides of the brain. The grouping exists so a pane can
     * be one region.
     *
     * They are read together because everything downstream wants the same
     * answer -- which channel indices belong together, and what to call the
     * group. Only asking for `columns` is what made picking the DEWEY probe
     * fail with "that probe has no column map to lay out", which was true
     * and not the point. */
    const groups = (def && (def.columns || def.regions)) || null;
    if (!groups || !groups.length) return null;
    const byNumber = new Map();
    (sess.info.channels || []).forEach((c, i) => byNumber.set(Number(c.number), i));
    return groups.map((col) => {
      const indices = [];
      const csc = [];
      col.csc.forEach((num) => {
        const i = byNumber.get(Number(num));
        if (i !== undefined) { indices.push(i); csc.push(num); }
      });
      return Object.assign({}, col, {
        indices, csc_present: csc, missing: col.csc.length - indices.length,
        /* A region has no shank and no depth, and the layout sorts on
           those. Naming it here keeps the sort from comparing undefined. */
        shank: col.shank || col.hemisphere || '',
        label: col.label || col.region || col.id,
      });
    });
  }

  /* Six panes, one per column, in the order the probe figure draws them:
     back shank across the top, front shank across the bottom. */
  /* The panel type the panes are showing, for a switch that should not
     change what you are looking at. The focused pane first -- it is the one
     whose type you last chose -- then any pane of this session, then the
     default. */
  function panelNow(sess) {
    const mine = (p) => p && (!sess || p.sessionId === sess.id) && p.panel;
    const f = XF.panes[XF.focused];
    if (mine(f)) return f.panel;
    const any = XF.panes.find(mine);
    return (any && any.panel) || DEFAULT_PANEL;
  }

  /* Gain belongs to the RECORDING, not to a pane.
   *
   * Every pane showing one recording draws the same traces at the same
   * scale, so turning the gain up has to redraw all of them -- and it did
   * not. `sess.gain` was set, which is right, and then a single
   * `drawPane(index)` redrew the pane whose control had been touched. On a
   * single-pane H3 that is every pane there is and the bug is invisible;
   * on a probe layout it meant the gain control changed one pane of six
   * and the other five kept a canvas drawn at the old scale until
   * something unrelated redrew them.
   *
   * No refetch: gain is applied at draw time (`lane * .44 * sess.gain`),
   * so the samples already in hand are the right samples.
   */
  function setGain(sess, value) {
    if (!sess) return;
    sess.gain = clamp(isFinite(value) ? value : 1, .02, 200);
    XF.panes.forEach((p, i) => {
      if (p && p.sessionId === sess.id) { drawPane(i); refreshControls(i); }
    });
    queueSaveState(sess);
  }

  function layoutProbe(sess, panel) {
    const want = panel || panelNow(sess);
    /* One camera is one pane. A pane per column exists because a probe's
       columns are a fact about CHANNELS -- and video and tracking have
       none. Six video panes is one that plays and five that sit empty. */
    if (!isChannelPanel(want)) {
      BARRY.views.xplore.setPanes([{ panel: want }], { col: 0.5, row: 0.5 });
      toast('One pane: there is a single camera, so a probe layout has '
            + 'nothing to spread it across. Switch back to traces or CSD '
            + 'for the columns.', null, 6000);
      BARRY.activity.log('probe.layout',
                         { probe: sess.probe, panel: want, columns: 1,
                           why: 'not a channel panel' }, sess);
      return true;
    }
    /* However many columns the template has, not six.
       An H10-D has six and a dual implant has two, and the reason for one
       pane each is the same in both cases: a CSD is only meaningful down a
       line of contacts, and these templates exist precisely because the
       channel order is not one. */
    /* A pane per column draws every contact of its column. The even-channel
       start is for one line of contacts; on an H10-D's interleaved columns
       it would take a different share out of each. */
    undoBrowseChannels(sess);
    const cols = probeColumns(sess);
    const def = probeDef(sess.probe);
    if (!cols || !cols.length) {
      toast('The ' + ((def && def.name) || sess.probe) + ' template does '
            + 'not group its channels, so there is nothing to spread '
            + 'across panes. A single linear array is already one line.',
            'err', 7000);
      return false;
    }
    const short = cols.filter((c) => !c.indices.length);
    if (short.length === cols.length) {
      toast('None of the ' + ((def && def.name) || sess.probe) + ' channel '
            + 'numbers are in this recording. Is it really one?', 'err', 8000);
      return false;
    }
    BARRY.views.xplore.setPanes(cols.map((c) => ({
      panel: want,
      channels: c.indices,
      colTag: c.id,
      colShank: c.shank,
      colLabel: c.label,
    })), { col: 0.5, row: 0.5 });
    if (short.length) {
      toast(short.length + ' of the ' + cols.length + ' columns have no '
            + 'channels in this recording.', null, 6000);
    }
    BARRY.activity.log('probe.layout', {
      probe: sess.probe, panel: want,
      columns: cols.map((c) => c.indices.length),
    }, sess);
    return true;
  }

  /* How visible marks are: shown, faded, or gone. */
  function marksView(sess) {
    const got = sess && sess.marksView;
    return (got === 'dim' || got === 'hide') ? got : 'show';
  }

  /* How faint Faded is (2026-10-22: "when faded is clicked allow the user to
     select the opacity on a sliding bar from 0.1 to 0.9, no numbers"). Kept
     per recording (`sess.marksFade`, saved with its view and shared with its
     other windows), and the last level chosen is this person's default for
     a recording that has none. Always between the two ends, so Faded never
     reads as Hidden or as Show. */
  const MARKS_FADE_MIN = 0.1, MARKS_FADE_MAX = 0.9, MARKS_FADE_DEFAULT = 0.2;
  const clampFade = (v) => Math.max(MARKS_FADE_MIN, Math.min(MARKS_FADE_MAX, v));
  function marksFade(sess) {
    const own = Number(sess && sess.marksFade);
    if (own > 0) return clampFade(own);
    let kept = MARKS_FADE_DEFAULT;
    // A check page starts from the default (core.js BARRY.inCheckPage).
    if (!BARRY.inCheckPage) {
      try { kept = Number(BARRY.prefs.get('marks_fade', MARKS_FADE_DEFAULT)); }
      catch (e) { kept = MARKS_FADE_DEFAULT; }
    }
    return clampFade(kept > 0 ? kept : MARKS_FADE_DEFAULT);
  }

  function marksAlpha(sess) {
    const v = marksView(sess);
    return v === 'hide' ? 0 : (v === 'dim' ? marksFade(sess) : 1);
  }

  /* Every channel this pane draws: the ones that are selected.

     There was briefly a mode that also drew the unselected ones faintly, so
     the request had to ask for every channel -- and then every derived
     number was computed over channels somebody had explicitly excluded. The
     colour scale came out twice as wide. Unchecking means not read, not
     drawn, and not in any sum.

     `pane.channels` is the probe-column override and still wins: a column
     this pane is not showing belongs to another pane. */
  function paneChans(pane, sess) {
    if (!sess) return [];
    const base = Array.from(sess.sel).sort((a, b) => a - b);
    if (!pane || !pane.channels || !pane.channels.length) return base;
    const want = new Set(pane.channels);
    /* Nothing in common is an empty pane, and it says so (colEmptyWords).
       It used to fall back to the whole column, which drew channels
       somebody had just unchecked: "1st half" on a dual implant left the
       second array on screen in full. */
    return base.filter((i) => want.has(i));
  }

  /* What a probe-column pane says when none of its channels are selected,
     or null when that is not why it is empty. */
  function colEmptyWords(pane, sess) {
    if (!pane || !pane.channels || !pane.channels.length || !sess) return null;
    if (paneChans(pane, sess).length) return null;
    return 'None of ' + (pane.colLabel || 'this column') + '\u2019s '
           + pane.channels.length + ' channels are selected.';
  }

  function fLocked(sess) {
    return !sess || sess.flock !== false;      // on unless turned off
  }

  function fBand(pane, sess) {
    const d = (sess && sess.fdefault) || {};
    if (fLocked(sess)) {
      return {
        fmin: d.fmin != null ? d.fmin : F_DEFAULT.fmin,
        fmax: d.fmax != null ? d.fmax : F_DEFAULT.fmax,
        fviewMin: d.fviewMin, fviewMax: d.fviewMax,
      };
    }
    return {
      fmin: pane && pane.fmin != null ? pane.fmin
            : (d.fmin != null ? d.fmin : F_DEFAULT.fmin),
      fmax: pane && pane.fmax != null ? pane.fmax
            : (d.fmax != null ? d.fmax : F_DEFAULT.fmax),
      fviewMin: pane && pane.fviewMin != null ? pane.fviewMin : d.fviewMin,
      fviewMax: pane && pane.fviewMax != null ? pane.fviewMax : d.fviewMax,
    };
  }

  /* Write a band value. Locked, it goes on the recording and every panel
     follows; unlocked, on the pane and the recording's default both -- the
     default so the next pane opened starts where you left off rather than
     at 20, which is the whole complaint. */
  function setBand(pane, sess, key, value) {
    if (!sess) return;
    sess.fdefault = Object.assign({}, sess.fdefault || {});
    sess.fdefault[key] = value;
    if (!fLocked(sess) && pane) pane[key] = value;
    queueSaveState(sess);
  }

  /* Repaint every panel that reads the band. Locked, that is all of them on
     this recording; unlocked, only the one that changed. */
  function refreshBand(index, sess) {
    if (fLocked(sess)) refreshSession(sess);
    else refreshPane(index);
  }

  /* ==================================================================
     Channel lines -- a horizontal mark across a chosen channel
     ==================================================================
     Published by whoever cares (Incisor, today) rather than owned here:
     this module knows where a channel is drawn and nothing about why it
     matters. Each entry is {key, label, colour, number, onmove}, and
     `number` is a CSC number rather than a lane, because a lane is a fact
     about the current pane -- which may be showing every fourth channel --
     and a channel is a fact about the probe.
     ================================================================== */
  let chanLines = [];
  let dragLine = null;

  function setChannelLines(sess, lines) {
    chanLines = (lines || []).slice();
    repaintTraces();
  }

  function channelLines() { return chanLines.slice(); }

  /* Not only the traces, whatever the name says.

     `drawChannelLines` is called from the raster overlay as well -- a
     laminar landmark is easiest to read against the CSD bands, which is
     where somebody checking one actually looks -- so repainting only the
     traces panes left a dragged line at its old position on a CSD until
     something else happened to redraw it. Both kinds are repainted from
     data already in hand; nothing is re-requested. */
  function repaintTraces() {
    XF.panes.forEach((p, i) => {
      if (!p) return;
      try {
        if (p.panel === 'traces') drawPane(i);
        else if (p._panelData) drawRasterGrid(p, p._panelData);
      } catch (e) { /* one pane that cannot draw must not stop the others */ }
    });
  }

  /* Which lane a CSC number is on, or -1 if this pane is not showing it.

     Takes the rows rather than a window, so the traces pane and the rasters
     can both ask -- `win.series` and a raster's `rows` are the same thing
     under different names, and both carry `number`. A lookup rather than
     arithmetic: the pane may be showing every fourth channel. */
  function laneOfNumber(rows, number) {
    if (!rows || !rows.length) return -1;
    for (let i = 0; i < rows.length; i += 1) {
      if (Number(rows[i].number) === Number(number)) return i;
    }
    return -1;
  }

  /* Drawn after the traces so it sits on top, and labelled at the left
     where the channel names are, so the mark and the name read as one
     thing.

     Solid and heavy, with a dark halo under it. The first version was a
     2 px dash at 80% alpha over traces of the same weight and was reported
     as hard to read -- and dashes were wrong anyway: they read as
     provisional when this is the most definite thing on the pane, and they
     break the horizontal continuity that makes a line findable at a glance
     across a wide plot. */
  /* `fade` is the pane's Marks setting (1 shown, faded, 0 hidden). A line
     that says it is a mark (`followsMarks` -- Root Canal's max-amp line,
     2026-10-21) fades and hides with the rest of them; a landmark somebody
     drags does not. */
  function drawChannelLines(ctx, rows, padL, plotW, padTop, plotH, fade) {
    if (!chanLines.length || !rows || !rows.length) return;
    const lane = plotH / rows.length;
    ctx.save();
    for (const line of chanLines) {
      if (line.number == null) continue;
      const A = line.followsMarks && fade != null ? Number(fade) : 1;
      if (A <= 0) continue;
      const i = laneOfNumber(rows, line.number);
      if (i < 0) {
        drawHiddenMark(ctx, rows, line, padL, plotW, padTop, plotH, A);
        continue;
      }
      const y = Math.round(padTop + lane * (i + 0.5)) + 0.5;
      const on = dragLine === line;
      const col = line.colour || '#e5484d';

      /* A MARK, not a landmark. Incisor's lines are things you take hold
         of and drag to where the hilus is, so they are heavy on purpose:
         halo, grips, a pill. A line that only says "this channel took part"
         is the opposite job -- it has to sit UNDER the trace you are
         reading, not on top of it -- so it is a tinted lane, at whatever
         strength the caller asks for, with no grips, no pill and no label
         beside the row's own (which is how "CSC37  CSC37" happened). */
      if (line.style === 'mark') {
        // A lane is a mark: it fades and hides with the marks (2026-10-22).
        const a = (line.alpha == null ? 0.18 : Number(line.alpha))
                  * (fade != null ? Number(fade) : 1);
        if (a <= 0) continue;
        ctx.globalAlpha = a;
        ctx.fillStyle = col;
        ctx.fillRect(padL, y - lane / 2, plotW, lane);
        // A thin tick in the gutter, so the lane is findable at a glance
        // even when the tint is faint.
        ctx.globalAlpha = Math.min(1, a * 4);
        ctx.fillRect(padL - 4, y - Math.max(2, lane * 0.35), 3,
                     Math.max(4, lane * 0.7));
        ctx.globalAlpha = 1;
        continue;
      }

      // A dark halo first, so the line holds against a bright trace
      // without having to be a colour that fights the palette.
      ctx.globalAlpha = 0.55 * A;
      ctx.strokeStyle = 'rgba(0,0,0,0.85)';
      ctx.lineWidth = on ? 7 : 5.5;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();

      ctx.globalAlpha = A;
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.lineWidth = on ? 4 : 3;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();

      // A grip at each end: the line is a thing you can take hold of, and
      // at this width the right-hand end alone is easy to miss.
      ctx.fillRect(padL, y - 7, 5, 14);
      ctx.fillRect(padL + plotW - 5, y - 7, 5, 14);

      // The label in a filled pill, so it is legible over anything.
      const label = line.label + '  ' + (rows[i].label || '');
      ctx.font = '700 11px ui-sans-serif, system-ui, sans-serif';
      ctx.textAlign = 'left';
      const w = ctx.measureText(label).width + 14;
      const ly = y - 17;
      ctx.beginPath();
      if (ctx.roundRect) ctx.roundRect(padL + 8, ly, w, 17, 8);
      else ctx.rect(padL + 8, ly, w, 17);
      ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.fillText(label, padL + 15, ly + 12.5);
    }
    ctx.restore();
  }

  /* A channel that was chosen but is not on screen.

     The pane may be showing every fourth channel, or the even ones only, and
     the chosen one is then simply absent -- no line, no label, nothing. That
     reads as "the choice did not take". So it is marked at the edge nearest
     where it would sit, named, and said to be hidden. */
  function drawHiddenMark(ctx, rows, line, padL, plotW, padTop, plotH, fade) {
    const A = fade == null ? 1 : Number(fade);
    const nums = rows.map((x) => Number(x.number));
    const want = Number(line.number);
    const above = nums.every((n) => n > want);
    const below = nums.every((n) => n < want);
    // Between two shown channels, or past one end: either way it is placed
    // where the probe says it belongs.
    let frac = 0.5;
    if (above) frac = 0;
    else if (below) frac = 1;
    else {
      let k = 0;
      while (k < nums.length - 1 && nums[k + 1] < want) k += 1;
      frac = (k + 1) / rows.length;
    }
    const y = Math.round(padTop + Math.max(10, Math.min(plotH - 10,
                                                        frac * plotH))) + 0.5;
    const col = line.colour || '#e5484d';
    const label = line.label + '  ' + (line.numberLabel || ('CSC' + want))
                + '  \u2014 hidden';
    ctx.save();
    ctx.globalAlpha = A;
    ctx.fillStyle = col;
    ctx.font = '700 11px ui-sans-serif, system-ui, sans-serif';
    ctx.textAlign = 'left';
    const w = ctx.measureText(label).width + 26;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(padL + 8, y - 9, w, 18, 9);
    else ctx.rect(padL + 8, y - 9, w, 18);
    ctx.globalAlpha = 0.9 * A;
    ctx.fill();
    ctx.globalAlpha = A;
    // A short dashed stub, because this one IS provisional: it says where
    // the channel would be, not where it is.
    ctx.strokeStyle = col;
    ctx.lineWidth = 2;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(padL + 8 + w + 4, y);
    ctx.lineTo(padL + plotW, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = '#fff';
    ctx.fillText(label, padL + 18, y + 4);
    // An eye-off dot, so the word is not the only thing carrying it.
    ctx.beginPath();
    ctx.arc(padL + 14, y, 2.6, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  /* Picked up within a fraction of a lane of the line; let go over whatever
     lane the pointer is on, and the CSC NUMBER of that lane is what gets
     reported -- never an index, which means something different in a pane
     showing a subset. */
  function channelLineAt(pane, x, y) {
    const win = pane && pane._win;
    const geom = pane && pane._geom;
    if (!win || !geom || !chanLines.length) return null;
    const padL = PAD_TRACES_L;
    if (x < padL) return null;
    for (const line of chanLines) {
      if (line.number == null) continue;
      // A mark cannot be picked up: it records what the detector found,
      // and dragging it would be editing the evidence.
      if (line.style === 'mark') continue;
      const i = laneOfNumber(win.series, line.number);
      if (i < 0) continue;
      const ly = geom.top + geom.lane * (i + 0.5);
      if (Math.abs(y - ly) <= Math.max(5, geom.lane * 0.35)) return line;
    }
    return null;
  }

  function channelLineDrop(pane, y) {
    const win = pane && pane._win;
    const geom = pane && pane._geom;
    if (!win || !geom || !dragLine) { dragLine = null; return; }
    // The same clamp the readout uses, for the same reason.
    const i = clamp(Math.floor((y - geom.top) / geom.lane), 0,
                    win.series.length - 1);
    const number = Number(win.series[i].number);
    const line = dragLine;
    dragLine = null;
    if (Number(line.number) !== number) {
      line.number = number;
      if (typeof line.onmove === 'function') line.onmove(number);
    }
    repaintTraces();
  }

  /* ==================================================================
     Curation marks
     ==================================================================
     The candidate being decided, and its neighbours, drawn on every panel
     that has a time axis -- traces, the image panels, and the overview
     strip. They used to exist only on the traces, and only in the window
     that was running the curation.

     `sess.curationMarks` is the shared form: {kind, index, at, labels,
     events:[{start,label}]}. The window doing the curating fills it in
     directly; any other window fills it from the server when the live
     channel says curation is running. Everything that draws reads this and
     does not care which. ================================================= */
  function curationMarks(sess) {
    return (sess && sess.curationMarks) || null;
  }

  function curationColor(marks, labelId, P) {
    if (!labelId) return (P && P.accent) || '#FFB81C';
    const l = ((marks && marks.labels) || []).find((x) => x.id === labelId);
    return (l && l.color) || (P && P.text3) || '#7593a2';
  }

  /* Draw the candidates over a time axis.

     `edge` is what makes the mark unloseable: when the current candidate is
     outside the span being drawn -- a stale frame, or a window someone has
     panned away from -- it is drawn as an arrow on the edge it lies beyond
     rather than not at all. You always know where it is. */
  function drawCurationMarks(ctx, sess, t0, t1, x0, plotW, y0, plotH, P,
                             opts) {
    const marks = curationMarks(sess);
    if (!marks || !(marks.events || []).length) return;
    /* Braces draws its own. Each of its stamps is TWO marks that mean
       different things, and the pair being decided has to stand out from
       the forty others on screen -- none of which this painter can express,
       because it is built for one mark per candidate coloured by its
       decision. `BARRY.braces.draw` is called from the same three places
       this is. */
    if (marks.kind === 'braces') return;
    /* And so does Panning: a pooled event is drawn in the colour of the
       detector that found it, and an event both found is two stamps joined
       -- one mark per candidate coloured by its decision cannot say either.
       `BARRY.panning.draw` is called from the same places this is. */
    if (BARRY.ui.kindBase(marks.kind) === 'pooled') return;
    const span = t1 - t0;
    if (!(span > 0)) return;
    const small = (opts && opts.small) || false;
    /* How solid to draw them.

       Every globalAlpha below is an absolute assignment, so a caller cannot
       just set ctx.globalAlpha and wrap this -- the first stroke would
       overwrite it. Hence a multiplier carried in, applied at each one. */
    const A = (opts && opts.alpha != null) ? opts.alpha : 1;
    if (A <= 0) return;
    const X = (t) => x0 + ((t - t0) / span) * plotW;

    ctx.save();
    ctx.lineCap = 'butt';

    /* A line that survives whatever is under it.

       On the traces a coloured stroke is enough. On a CSD or a raster it is
       not: jet runs blue to red, so amber vanishes into the warm end and
       green into the midband. A dark line and a light line laid side by side
       always leave one of the two with contrast -- the same trick the time
       gridlines use -- and the label colour rides on top of that pair, so
       the decision is still readable. */
    const stroke = (x, top, bottom, colour, wide, dashed) => {
      ctx.setLineDash(dashed ? [4, 3] : []);
      ctx.lineWidth = wide ? 1.5 : 1;
      ctx.globalAlpha = 0.55 * A;
      ctx.strokeStyle = 'rgba(0,0,0,0.9)';
      ctx.beginPath(); ctx.moveTo(x - 1, top); ctx.lineTo(x - 1, bottom);
      ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,0.9)';
      ctx.beginPath(); ctx.moveTo(x + 1, top); ctx.lineTo(x + 1, bottom);
      ctx.stroke();
      ctx.globalAlpha = A;
      ctx.strokeStyle = colour;
      ctx.lineWidth = wide ? 2.5 : 1.6;
      ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, bottom);
      ctx.stroke();
    };

    const evs = marks.events;
    for (let i = 0; i < evs.length; i++) {
      const e = evs[i];
      const isNow = i === marks.index;
      if (e.start < t0 || e.start > t1) continue;
      const x = Math.round(X(e.start)) + 0.5;
      const c = curationColor(marks, e.label, P);
      // The neighbours are ticks from the bottom; the one being decided runs
      // the full height so it cannot be confused with them.
      const top = isNow ? y0 : y0 + plotH * (small ? 0.62 : 0.82);
      ctx.globalAlpha = (isNow ? 1 : (e.label ? 0.85 : 0.6)) * A;
      stroke(x, top, y0 + plotH, c, isNow, !isNow && !e.label);
      ctx.globalAlpha = A;

      if (isNow) {
        /* Carets at both ends, outlined. On a busy raster the line alone can
           still be read as part of the data; a marker on the frame cannot. */
        ctx.setLineDash([]);
        ctx.globalAlpha = A;
        const caret = (yTip, dir) => {
          ctx.beginPath();
          ctx.moveTo(x, yTip);
          ctx.lineTo(x - 5, yTip + dir * 7);
          ctx.lineTo(x + 5, yTip + dir * 7);
          ctx.closePath();
          ctx.fillStyle = c;
          ctx.fill();
          ctx.lineWidth = 1;
          ctx.strokeStyle = 'rgba(0,0,0,0.85)';
          ctx.stroke();
        };
        caret(y0 + 1, 1);
        caret(y0 + plotH - 1, -1);
      }
    }

    // The current candidate, if it is not on screen at all.
    const cur = evs[marks.index];
    if (cur && (cur.start < t0 || cur.start > t1)) {
      const before = cur.start < t0;
      const c = curationColor(marks, cur.label, P);
      const x = before ? x0 + 9 : x0 + plotW - 9;
      const y = y0 + plotH / 2;
      ctx.setLineDash([]);
      ctx.globalAlpha = 0.9 * A;
      ctx.fillStyle = c;
      ctx.beginPath();
      ctx.moveTo(before ? x - 7 : x + 7, y);
      ctx.lineTo(before ? x + 5 : x - 5, y - 7);
      ctx.lineTo(before ? x + 5 : x - 5, y + 7);
      ctx.closePath();
      ctx.fill();
      if (!small) {
        ctx.font = '9px ' + MONO;
        ctx.textAlign = before ? 'left' : 'right';
        ctx.fillText(Math.abs(cur.start - (before ? t0 : t1)).toFixed(2)
                     + ' s ' + (before ? 'back' : 'on'),
                     before ? x + 10 : x - 10, y + 3);
      }
    }
    ctx.restore();
  }

  const active = () => XF.sessions[XF.active] || null;
  const sessionOf = (pane) => (pane && XF.sessions[pane.sessionId]) || null;

  /* ==================================================================
     Pane assignment -- drag a tab onto a pane, or clear a pane
     ================================================================== */
  async function assignPane(index, sessionId, panel) {
    /* Beside a different recording: asked (askBeside). Already a
       comparison -- two recordings up -- is somebody who has said yes. */
    const others = liveRecordings(sessionId, index);
    if (others.size === 1) {
      const said = await askBeside(XF.sessions[sessionId], others);
      if (!said) return;
      if (said === 'instead') {
        if (panel && XF.panes[index] && XF.panes[index].sessionId) {
          XF.panes[index].panel = panel;
        } else if (panel) {
          XF.panes[index] = { sessionId: Array.from(others)[0], panel };
        }
        showSession(sessionId);
        return;
      }
      if (!XF.sessions[sessionId]) return;      // closed while asking
    }
    const prev = XF.panes[index];
    disposePane(index);
    // Keep whatever view the pane was showing, so dropping a second
    // recording into a CSD pane gives you its CSD, not traces again.
    XF.panes[index] = paneFor(sessionId, prev, panel);
    XF.focused = index;
    XF.active = sessionId;
    BARRY.activity.log('pane.assign', {
      pane: index, panel: XF.panes[index].panel,
    }, XF.sessions[sessionId]);
    render();
    refreshPane(index);
  }

  function clearPane(index) {
    disposePane(index);
    const pane = XF.panes[index];
    const sess = sessionOf(pane);
    XF.panes[index] = null;
    if (sess) {
      BARRY.activity.log('pane.clear', { pane: index }, sess);
    }
    render();
  }

  function makeDropTarget(node, index) {
    const stop = (e) => { e.preventDefault(); e.stopPropagation(); };
    node.addEventListener('dragover', (e) => {
      if (!Array.from(e.dataTransfer.types).includes('text/barry-session')) return;
      stop(e);
      e.dataTransfer.dropEffect = 'copy';
      node.classList.add('pane-drop');
    });
    node.addEventListener('dragleave', (e) => {
      if (e.target === node) node.classList.remove('pane-drop');
    });
    node.addEventListener('drop', (e) => {
      const sid = e.dataTransfer.getData('text/barry-session');
      node.classList.remove('pane-drop');
      if (!sid || !XF.sessions[sid]) return;
      stop(e);
      assignPane(index, sid);
    });
  }

  /* ==================================================================
     Rendering
     ================================================================== */
  function render() {
    renderTabs();
    renderPanes();
    syncProbeControl();
  }

  /* The probe belongs to the recording, so the control has to follow which
     recording is active rather than staying wherever it was last set. */
  function syncProbeControl() {
    const sel = document.getElementById('xfProbe');
    if (!sel) return;
    const sess = active();
    const want = (sess && sess.probe) || 'h3';
    if (sel.value !== want) sel.value = want;
    sel.disabled = !sess;
  }

  function renderTabs() {
    const host = $('#xfTabs');
    host.innerHTML = '';
    // The tabs fold too, and the arrow sits with them rather than in a
    // menu -- same rule as every other bar.
    // The top row's arrow is the header's own now (applyChrome).
    for (const id of XF.order) {
      const s = XF.sessions[id];
      /* A recording read off the cluster is marked on its tab.

         Because it is not a property of the recording, it is a property of
         this window's connection to it -- the same recording opens off a
         drive when the drive is there -- and somebody reading a trace is
         owed the difference. A window that takes a moment to arrive is a
         network, not a bug; a recording that stops answering when the VPN
         drops has an explanation sitting on its tab. */
      const remote = s.info && s.info.source === 'vacc' ? s.info : null;
      host.appendChild(el('div', {
        class: 'xf-tab' + (id === XF.active ? ' active' : ''),
        /* Where the samples come from, in the words `vacc.js` keeps.
           This used to spell out "a copy in VACC scratch" itself, which is
           a third place saying what the state means -- and the one nobody
           would think to reword. */
        title: (remote
                ? ('Read off ' + ((BARRY.vacc
                                   && BARRY.vacc.words(remote.remote_state)
                                   || {}).note || 'the cluster')
                   + '\n' + (remote.remote || ''))
                : s.path)
               + '\n\nDrag onto a pane to show it there.',
        draggable: 'true',
        ondragstart: (e) => {
          e.dataTransfer.setData('text/barry-session', id);
          e.dataTransfer.effectAllowed = 'copy';
          document.body.classList.add('dragging-session');
        },
        ondragend: () => document.body.classList.remove('dragging-session'),
        // On screen, not only chosen: see showSession.
        onclick: () => showSession(id),
      }, [
        el('span', { class: 'dot', style: 'background:' + s.color }),
        el('span', { class: 'nm', text: s.identity.label || s.info.name }),
        /* THE cluster mark, built by the module that owns what it means
           -- not a copy of it with this view's own wording.

           `compact`, because a session card says "VACC copy" with a row to
           itself and this sits in a 230px tab beside a name already
           competing for the room. `from`, because this session was opened
           off the cluster and carries the answer from that open: asking
           `knows` instead would be a second source that could disagree with
           the read actually happening. */
        remote && BARRY.vacc
          ? BARRY.vacc.mark(null, {
              compact: true,
              from: { state: remote.remote_state || 'native',
                      remote: remote.remote },
            })
          : null,
        el('span', {
          class: 'x', text: '×', title: 'Close',
          onclick: (e) => { e.stopPropagation(); closeSession(id); },
        }),
      ]));
    }
    placeTabs();
  }

  /* Where the tabs sit (2026-12-18). In the header while they fit there;
     on a row of their own under it, wrapping, when they do not.

     The header's slot is what the probe, link and layout controls leave --
     about two tabs at 1600 px -- and the rest sat off the end of a scroller
     with its scrollbar hidden. Measured with ten open: nine tabs out of
     sight, the active one among them, and the second cut through its name.
     Asked in the header every time, so the row goes again when tabs close. */
  function placeTabs() {
    const tabs = document.getElementById('xfTabs');
    const row = document.getElementById('xfTabRow');
    const head = document.querySelector('#view-xplore .xf-head');
    if (!tabs || !row || !head) return;
    if (tabs.parentNode !== head) head.appendChild(tabs);
    // One tab counts too: the 3-pane shape buttons left a lone tab 10 px.
    const wide = tabs.children.length > 0
      && tabs.scrollWidth > tabs.clientWidth + 1;
    if (wide) row.appendChild(tabs);
    row.hidden = !wide;
    document.getElementById('view-xplore').classList.toggle('tabs-wide', wide);
  }

  /* Every pane registers its window-level listeners and observers here, and
     they are all torn down before the pane is rebuilt.

     This matters more than it looks. Nearly every interaction rebuilds the
     panes -- changing panel, pinning a scale, adding a session, toggling the
     measure tool -- and each trace pane hangs two mousemove/mouseup handlers
     and a ResizeObserver off the window. Without teardown those accumulate on
     detached nodes and keep running on every mouse move, so the viewer gets
     progressively heavier the longer it is open. */
  function disposePane(index) {
    const pane = XF.panes[index];
    if (!pane) return;
    for (const off of (pane._teardown || [])) {
      try { off(); } catch (e) { /* a dead node is fine to ignore */ }
    }
    pane._teardown = [];
    /* A read still in flight for a pane that is going away was holding a
       connection and a server thread for an answer nobody would draw. */
    if (pane._abort) { try { pane._abort.abort(); } catch (e) { /* gone */ } }
    pane._abort = null;
    clearTimeout(pane._climTimer);
    pane._climTimer = null;
    pane._canvas = pane._overlay = pane._readout = null;
    pane._loading = pane._mini = pane._img = pane._grid = null;
    pane._hud = pane._ghost = pane._inputLine = pane._playhead = null;
  }

  function onPane(pane, target, type, fn, opts) {
    target.addEventListener(type, fn, opts);
    (pane._teardown = pane._teardown || [])
      .push(() => target.removeEventListener(type, fn, opts));
  }

  /* Which pane a single master strip would speak for, or null.

     Everything on the strip except the panel settings belongs to the
     session; the panel settings belong to a panel type. So one strip can
     stand in for the lot exactly when every occupied pane shares both. That
     is a probe layout, and a 2x2 of one recording in one panel type. It is
     not two recordings side by side, where `t0` means something different in
     each -- those keep a strip each, which is the right answer there. */
  function masterPane() {
    if (XF.nPanes < 2 || XF.zoomed != null) return -1;
    let first = -1;
    for (let i = 0; i < XF.nPanes; i++) {
      const p = XF.panes[i];
      if (!p || !sessionOf(p)) continue;
      if (first < 0) { first = i; continue; }
      const a = XF.panes[first];
      if (p.sessionId !== a.sessionId || p.panel !== a.panel) return -1;
    }
    // One occupied pane in a multi-pane layout does not need a master strip;
    // its own is already full width enough.
    let n = 0;
    for (let i = 0; i < XF.nPanes; i++) {
      if (XF.panes[i] && sessionOf(XF.panes[i])) n += 1;
    }
    return n >= 2 ? first : -1;
  }

  /* The strip above the grid, or nothing. Its own row in #xfBody, so the
     grid keeps every pixel it had when there is no master strip. */
  function renderMasterStrip() {
    const body = document.getElementById('xfBody');
    /* Just removed. `paneControls` registers its listeners against the pane
       it was built for, so `disposePane` above has already taken them; the
       only thing on the node itself is the wheel handler, which goes with
       it. */
    const had = document.getElementById('xfMaster');
    if (had) had.remove();
    const at = masterPane();
    XF.master = at;
    if (at < 0) return;

    const pane = XF.panes[at];
    const sess = sessionOf(pane);
    /* No label. It used to carry "6 panes . one set of controls", which
       explained something the layout already says -- the strip sits across
       the top of the grid -- and spent a row of height doing it. The
       explanation lives on the strip's tooltip now, where it costs
       nothing. */
    const host = el('div', { class: 'xf-master', id: 'xfMaster' });
    const strip = paneControls(at, pane, sess);
    strip.classList.add('is-master');
    strip.title = 'Every pane here is the same recording in the same kind '
                + 'of panel, so these controls set all of them at once.';
    host.appendChild(strip);
    const grid = document.getElementById('paneGrid');
    body.insertBefore(host, grid);
    wireStripScroll(strip);
  }

  /* Where this pane's control strip actually lives.

     Its own box normally, and the master strip when there is one. Both
     `refreshControls` and `relabelMenu` used to look only in the pane, so
     with a master strip they found nothing and did nothing -- the Filter
     button went on saying "off" after a filter had been set. */
  function stripHost(index) {
    if (XF.master >= 0) return document.getElementById('xfMaster');
    const box = paneBox(index);
    return (box && box.classList.contains('pane')) ? box : null;
  }

  /* A pane's node, by the index it was built for. Not `grid.children[i]`:
     a zoomed grid holds only the one pane, so child 0 is pane 3 and
     child 3 is nothing. */
  function paneBox(index) {
    const grid = document.getElementById('paneGrid');
    return grid ? grid.querySelector(':scope > [data-pane-at="' + index + '"]')
                : null;
  }

  function renderPanes() {
    const grid = $('#paneGrid');
    grid.className = 'pane-grid panes-' + XF.nPanes
                   + (XF.zoomed != null ? ' zoomed' : '');
    applySplit(grid);
    for (let i = 0; i < XF.panes.length; i++) disposePane(i);
    grid.innerHTML = '';

    while (XF.panes.length < XF.nPanes) XF.panes.push(null);
    XF.panes.length = Math.max(XF.nPanes, 1);

    // Before the panes, because each one asks whether it needs its own.
    renderMasterStrip();

    for (let i = 0; i < XF.nPanes; i++) {
      // One pane filling the workspace is just the others not being built.
      // Simpler than a CSS overlay, and the hidden panes stop fetching.
      if (XF.zoomed != null && i !== XF.zoomed) continue;
      grid.appendChild(buildPane(i));
    }
    if (XF.zoomed == null) addSplitters(grid);
    // Now the panes exist, each can be placed in the arrangement.
    applySplit(grid);
    paintShape();
    placeGlobalStrip();
    if (!grid._stripWired) {
      grid._stripWired = true;
      // A click into another pane moves the strip to it, once the pane's
      // own handler has made it the focused one.
      grid.addEventListener('mousedown', () => setTimeout(placeGlobalStrip, 0),
                            true);
    }

    // Rebuilding the panes can change their height (the control strip wraps
    // differently), and a canvas keeps whatever size it was last drawn at. So
    // redraw once the new layout has actually settled, or the traces end up
    // stretched relative to everything positioned in DOM pixels.
    requestAnimationFrame(() => {
      for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
      // The Ch offer points at a strip that is a new node now.
      placeChanPrompt();
    });
    // After paintShape: its buttons take room from the header's tab slot.
    placeTabs();
    placeChanPrompt();
  }

  function buildPane(index) {
    const pane = XF.panes[index];
    const sess = sessionOf(pane);

    if (!sess) {
      const empty = el('div', { class: 'pane empty',
                                'data-pane-at': String(index) },
                       [XF.order.length ? emptyChooser(index)
                         : el('div', { class: 'xf-empty' }, [
                             el('div', { text: 'Empty pane' }),
                             el('button', { class: 'btn ghost sm',
                                            text: 'Open a session…',
                                            onclick: pickFolder }),
                           ])]);
      makeDropTarget(empty, index);
      return empty;
    }

    const box = el('div', {
      class: 'pane' + (index === XF.focused ? ' focused' : ''),
      'data-pane-at': String(index),
      /* The probe control follows the recording, so a click into another
         recording's pane has to move it too -- renderTabs alone left it
         naming the last one. */
      onmousedown: () => { XF.focused = index; XF.active = pane.sessionId;
                           renderTabs(); syncProbeControl(); },
    });
    makeDropTarget(box, index);

    box.appendChild(paneHead(index, pane, sess));
    /* No strip of its own when one above speaks for it. Six copies of the
       same controls, each a third of the width, is what this replaces. */
    if (XF.master < 0) {
      const strip = paneControls(index, pane, sess);
      box.appendChild(strip);
      wireStripScroll(strip);
    }

    /* No side column any more. A trace pane draws its channel list inside
       the plot, where it lines up with the lanes; every other channel panel
       used to get a column of its own on the left instead, which put the
       same control in a different place and a different shape depending on
       the panel, and took width off the data in every pane that had one.

       It lives on the control strip for all of them now -- the `Ch` menu,
       next to Filter and Marks -- with the per-channel list inside it. */
    const main = el('div', { class: 'pane-main no-channels' });
    main.appendChild(panePlot(index, pane, sess));
    box.appendChild(main);
    return box;
  }

  /* The grid's own proportions. Dragging a splitter writes a fraction here
     and nothing else changes -- the panes are still grid children, so the
     canvases resize through the ResizeObserver that is already watching. */
  /* Where each pane sits, for the count and the arrangement: [column
     start, column end, row start, row end] per pane, and the grid's tracks.
     Four with the widths apart is three column tracks -- the top row's
     split and the bottom row's -- with each pane spanning the ones its row
     needs, so the top two can stay even while the bottom left is wider. */
  function layoutOf() {
    const n = XF.nPanes, s = XF.split, shape = XF.shape[n];
    const pct = (f) => (f * 100).toFixed(3) + '%';
    const c = s.col == null ? 0.5 : s.col, r = s.row == null ? 0.5 : s.row;
    const two = pct(c) + ' ' + pct(1 - c), rows2 = pct(r) + ' ' + pct(1 - r);
    /* Rows and widths in percent, as Profile › Support panel preferences
       drew them (2026-10-21): each row its own height, each panel in a row
       its own width. The column tracks are every boundary any row has, and
       each panel spans the tracks between its own two. */
    const cl = XF.customLayout;
    if (cl && cl.n === n && Array.isArray(cl.rows)) {
      const rows = cl.rows.filter((r) => r && Array.isArray(r.cols) && r.cols.length);
      const count = rows.reduce((k, r) => k + r.cols.length, 0);
      if (count === n) {
        const hs = rows.map((r) => Math.max(1, Number(r.h) || 1));
        const hsum = hs.reduce((a, b) => a + b, 0);
        const bounds = new Set([0, 1]);
        const rowEdges = rows.map((r) => {
          const ws = r.cols.map((w) => Math.max(1, Number(w) || 1));
          const wsum = ws.reduce((a, b) => a + b, 0);
          let acc = 0;
          const edges = [0];
          for (const w of ws) { acc += w / wsum; edges.push(Math.round(acc * 1e4) / 1e4); }
          edges[edges.length - 1] = 1;
          edges.forEach((x) => bounds.add(x));
          return edges;
        });
        const B = Array.from(bounds).sort((a, b) => a - b);
        const cols = B.slice(1).map((x, i) => pct(x - B[i])).join(' ');
        const at = [];
        rowEdges.forEach((edges, ri) => {
          for (let k = 0; k < edges.length - 1; k++) {
            at.push([B.indexOf(edges[k]) + 1, B.indexOf(edges[k + 1]) + 1,
                     ri + 1, ri + 2]);
          }
        });
        return { cols, rows: hs.map((h) => pct(h / hsum)).join(' '), at,
                 custom: true };
      }
    }
    // Stacked, any count; and four across (a support window's choices).
    if (n >= 3 && shape === 'rows') {
      return { cols: '1fr', rows: 'repeat(' + n + ', minmax(0, 1fr))',
               at: Array.from({ length: n }, (x, i) => [1, 2, i + 1, i + 2]) };
    }
    if (n === 4 && shape === 'cols') {
      return { cols: 'repeat(4, minmax(0, 1fr))', rows: '1fr',
               at: Array.from({ length: 4 }, (x, i) => [i + 1, i + 2, 1, 2]) };
    }
    if (n === 2) {
      return shape === 'rows'
        ? { cols: '1fr', rows: rows2, at: [[1, 2, 1, 2], [1, 2, 2, 3]] }
        : { cols: two, rows: '1fr', at: [[1, 2, 1, 2], [2, 3, 1, 2]] };
    }
    if (n === 3) {
      if (shape === 'top1') {
        return { cols: two, rows: rows2,
                 at: [[1, 3, 1, 2], [1, 2, 2, 3], [2, 3, 2, 3]] };
      }
      if (shape === 'top2') {
        return { cols: two, rows: rows2,
                 at: [[1, 2, 1, 2], [2, 3, 1, 2], [1, 3, 2, 3]] };
      }
      return { cols: 'repeat(3, minmax(0, 1fr))', rows: '1fr',
               at: [[1, 2, 1, 2], [2, 3, 1, 2], [3, 4, 1, 2]] };
    }
    // Four.
    const b = shape === 'apart' && s.colB != null ? s.colB : c;
    if (Math.abs(b - c) < 1e-4) {
      return { cols: two, rows: rows2, colB: b,
               at: [[1, 2, 1, 2], [2, 3, 1, 2], [1, 2, 2, 3], [2, 3, 2, 3]] };
    }
    const lo = Math.min(b, c), hi = Math.max(b, c);
    const span = (x) => (x === lo ? [[1, 2], [2, 4]] : [[1, 3], [3, 4]]);
    const t = span(c), u = span(b);
    return { cols: pct(lo) + ' ' + pct(hi - lo) + ' ' + pct(1 - hi),
             rows: rows2, colB: b,
             at: [[t[0][0], t[0][1], 1, 2], [t[1][0], t[1][1], 1, 2],
                  [u[0][0], u[0][1], 2, 3], [u[1][0], u[1][1], 2, 3]] };
  }

  /* One overview strip, not one per pane (2026-10-21: "when we have two or
     more panes, it doesn't copy that for each pane. There should be a global
     one just at the bottom.") Each pane still builds its strip; with two or
     more up, the others are hidden (app.css .one-strip) and the focused
     pane's own is moved into #xfStrip across the bottom of the workspace,
     listeners and all. A click into another pane brings that pane's. */
  function placeGlobalStrip() {
    const host = $('#xfStrip'), grid = $('#paneGrid');
    if (!host || !grid) return;
    const many = XF.nPanes > 1 && XF.zoomed == null && XF.order.length > 0
                 && !grid.classList.contains('hidden');
    grid.classList.toggle('one-strip', many);
    // Bars from a previous build go home, or away with their pane.
    const goHome = (bar) => {
      if (bar._home && bar._home.isConnected) bar._home.appendChild(bar);
      else bar.remove();
    };
    if (!many) {
      Array.from(host.querySelectorAll(':scope > .pane-timebar')).forEach(goHome);
      host.hidden = true;
      return;
    }
    let i = XF.panes[XF.focused] ? XF.focused : XF.panes.findIndex(Boolean);
    const pane = XF.panes[i];
    const bar = pane && pane._mini && pane._mini.parentNode;
    // Put away for this window: the panes' own stay hidden too (.one-strip).
    if (!XF.chrome.overview) { host.hidden = true; return; }
    if (!bar || !bar.classList.contains('pane-timebar')) {
      host.hidden = true;
      return;
    }
    host.hidden = false;
    if (bar.parentNode === host) return;
    Array.from(host.querySelectorAll(':scope > .pane-timebar')).forEach(goHome);
    bar._home = bar._home || bar.parentNode;
    host.appendChild(bar);
    /* Which pane it is speaking for, when the panes are not all one
       recording: otherwise there is only one answer. */
    const sess = sessionOf(pane);
    const mixed = new Set(XF.panes.filter(Boolean).map((p) => p.sessionId)).size > 1;
    let tag = host.querySelector('.xf-strip-tag');
    if (!tag) { tag = el('span', { class: 'xf-strip-tag' }); host.appendChild(tag); }
    tag.textContent = mixed && sess
      ? 'Overview · pane ' + (i + 1) + ' · ' + (sess.name || baseName(sess.path || ''))
      : '';
    tag.hidden = !mixed;
    requestAnimationFrame(() => drawMini(i, pane, sessionOf(pane)));
  }

  function applySplit(grid) {
    const c = XF.split.col, r = XF.split.row;
    const pct = (f) => (f * 100).toFixed(3) + '%';
    const unplace = () => {
      for (const bx of grid.querySelectorAll(':scope > [data-pane-at]')) {
        bx.style.gridColumn = ''; bx.style.gridRow = '';
      }
    };
    // A drawn layout (Profile › Support panel preferences) places any count.
    const drawn = XF.customLayout && XF.customLayout.n === XF.nPanes
                  && XF.nPanes > 1;
    if (XF.zoomed != null || XF.nPanes === 1 || (XF.nPanes > 4 && !drawn)) {
      // Fixed 3x2 for six. The split handles are for comparing two to four
      // views of the same thing; six probe columns are peers and dragging
      // one boundary would just make the others lie about the geometry.
      grid.style.gridTemplateColumns = '';
      grid.style.gridTemplateRows = '';
      unplace();
      return;
    }
    const L = layoutOf();
    grid.style.gridTemplateColumns = L.cols;
    grid.style.gridTemplateRows = L.rows;
    for (let i = 0; i < XF.nPanes; i++) {
      const bx = paneBox(i);
      const a = L.at[i];
      if (!bx || !a) continue;
      bx.style.gridColumn = a[0] + ' / ' + a[1];
      bx.style.gridRow = a[2] + ' / ' + a[3];
    }
    // The divider has to follow the split it controls. Written as custom
    // properties so the CSS owns the hit-area geometry and this owns only
    // where the line is.
    grid.style.setProperty('--split-col', pct(c == null ? 0.5 : c));
    grid.style.setProperty('--split-row', pct(r == null ? 0.5 : r));
    grid.style.setProperty('--split-colb',
                           pct(L.colB == null ? (c == null ? 0.5 : c) : L.colB));
  }

  /* The arrangement control beside 1 / 2 / 3 / 4: only for the counts that
     have more than one way to lay out. Remembered on this computer. */
  const SHAPES = {
    2: [['cols', 'Side by side', 'The two panes next to each other'],
        ['rows', 'Stacked', 'One pane above the other']],
    3: [['cols', 'Three across', 'Three panes side by side'],
        ['top1', 'One on top', 'One large pane on top, two smaller below'],
        ['top2', 'One below', 'Two smaller panes on top, one large below']],
    4: [['linked', 'Widths together', 'The bottom row splits where the top does'],
        ['apart', 'Widths apart', 'The top row and the bottom row each have '
                                 + 'their own split -- drag either one']],
  };

  function paintShape() {
    const host = document.getElementById('xfShapeSeg');
    if (!host) return;
    const opts = XF.zoomed == null ? SHAPES[XF.nPanes] : null;
    host.hidden = !opts;
    host.innerHTML = '';
    if (!opts) return;
    const cur = XF.shape[XF.nPanes];
    for (const [id, label, tip] of opts) {
      host.appendChild(el('button', {
        class: id === cur ? 'active' : '', text: label, title: tip,
        onclick: () => setShape(XF.nPanes, id),
      }));
    }
  }

  function setShape(n, id) {
    if (XF.shape[n] === id) return;
    XF.shape[n] = id;
    try { localStorage.setItem('barry.xfShape', JSON.stringify(XF.shape)); }
    catch (e) { /* this session only */ }
    // Apart starts where the top row is, so nothing jumps.
    if (n === 4 && id === 'apart' && XF.split.colB == null) {
      XF.split.colB = XF.split.col;
    }
    BARRY.activity.log('panes.shape', { n: n, shape: id });
    render();
    refreshAll();
  }

  /* Draggable dividers, laid over the gaps between panes.

     They are absolutely positioned rather than being grid items: a grid item
     would have to be woven into the pane order. Panes are found by their
     `data-pane-at`, through paneBox. */
  function addSplitters(grid) {
    // Nothing to drag on the six-up: see applySplit.
    if (XF.nPanes < 2 || XF.nPanes > 4) return;
    const n = XF.nPanes, shape = XF.shape[n];
    // A layout drawn in Profile has its sizes; there is nothing to drag.
    if (XF.customLayout && XF.customLayout.n === n) return;
    // Three or four across, or three or four stacked, have no handle:
    // peers, and one boundary would lie about the others.
    if ((n === 3 && shape === 'cols') || (n >= 3 && shape === 'rows')
        || (n === 4 && shape === 'cols')) return;
    const drag = (kind) => (e) => {
      e.preventDefault();
      const r = grid.getBoundingClientRect();
      const move = (ev) => {
        const f = kind !== 'row'
          ? (ev.clientX - r.left) / r.width
          : (ev.clientY - r.top) / r.height;
        // Never let a pane be dragged away to nothing -- a 0px pane cannot
        // be grabbed back.
        XF.split[kind] = Math.max(0.15, Math.min(0.85, f));
        applySplit(grid);
      };
      const up = () => {
        window.removeEventListener('mousemove', move);
        window.removeEventListener('mouseup', up);
        document.body.classList.remove('splitting');
        for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
        BARRY.activity.log('panes.resize', { [kind]: XF.split[kind] });
      };
      window.addEventListener('mousemove', move);
      window.addEventListener('mouseup', up);
      document.body.classList.add('splitting');
    };

    const even = (kind) => () => {
      XF.split[kind] = null;
      if (kind === 'col' && n === 4 && shape === 'apart') XF.split.colB = null;
      applySplit(grid);
      for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
    };
    const handle = (kind, cls) => grid.appendChild(el('div', {
      class: 'pane-split ' + cls,
      title: 'Drag to resize \u00b7 double-click to even up',
      onmousedown: drag(kind), ondblclick: even(kind),
    }));
    const stacked = n === 2 && shape === 'rows';
    // Columns: the whole height, or the half of it that has two panes.
    if (!stacked) {
      if (n === 3 && shape === 'top1') handle('col', 'col lower');
      else if (n === 3 && shape === 'top2') handle('col', 'col upper');
      else if (n === 4 && shape === 'apart') {
        handle('col', 'col upper');
        handle('colB', 'col lower colb');
      } else handle('col', 'col');
    }
    // Rows: anything with two rows.
    if (stacked || n === 4 || (n === 3 && shape !== 'cols')) handle('row', 'row');
  }

  /* One pane fills the workspace, and comes back. */
  function zoomPane(index) {
    XF.zoomed = XF.zoomed === index ? null : index;
    BARRY.activity.log('panes.zoom',
                       { pane: index, on: XF.zoomed != null });
    render();
    refreshAll();
  }

  /* The arrow that puts one bar away.

     Deliberately tiny and unlabelled: it sits on a bar that is already busy,
     and the only thing it has to communicate is "this folds". The tooltip
     carries the rest. */
  function collapseArrow(what, where) {
    const bits = CHROME_BITS.find((b) => b[0] === what) || [];
    return el('button', {
      class: 'fold-btn fold-' + (where || 'up'),
      title: 'Hide the ' + (bits[1] || what).toLowerCase()
           + '. A sliver stays, to bring it back.',
      'aria-label': 'Hide the ' + (bits[1] || what),
      onclick: (e) => { e.preventDefault(); e.stopPropagation();
                        toggleChrome(what); },
      html: '<svg viewBox="0 0 12 12"><path d="M2 7.5L6 3.5l4 4"/></svg>',
    });
  }

  /* And the way back. One per hidden bar, inside the pane it belongs to, so
     it is obvious what it will restore. */
  function unfoldStrip(what) {
    const bits = CHROME_BITS.find((b) => b[0] === what) || [];
    return el('button', {
      class: 'unfold unfold-' + what,
      title: 'Show the ' + (bits[1] || what).toLowerCase() + ' again',
      onclick: (e) => { e.preventDefault(); e.stopPropagation();
                        toggleChrome(what); },
      html: '<svg viewBox="0 0 12 12"><path d="M2 4.5L6 8.5l4-4"/></svg>',
    });
  }

  /* Put a piece of chrome away, or bring it back. */
  function toggleChrome(what) {
    XF.chrome[what] = !XF.chrome[what];
    BARRY.activity.log('panes.chrome', { what, on: XF.chrome[what] });
    /* The channel column is remembered on this computer (a support window,
       which is opened with it folded, does not write it). */
    if (what === 'channels' && !document.body.classList.contains('aid-window')) {
      try {
        BARRY.prefs.set('xf_chan_column', XF.chrome.channels ? 'full' : 'folded');
      } catch (e) { /* this session only */ }
    }
    /* The overview strip, remembered per kind of window: the main one, and
       the support windows the add-ons open (2026-10-22). */
    if (what === 'overview') {
      try {
        BARRY.prefs.set(document.body.classList.contains('aid-window')
                          ? 'xf_overview_aid' : 'xf_overview_main',
                        XF.chrome.overview ? 'shown' : 'hidden');
      } catch (e) { /* this session only */ }
    }
    applyChrome();
    render();
    // The plot got bigger or smaller, so the canvases have to be remeasured.
    requestAnimationFrame(() => {
      for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
    });
  }

  function applyChrome() {
    PAD_TRACES_L = XF.chrome.channels ? PAD_TRACES_FULL : PAD_TRACES_SLIM;
    const v = document.getElementById('view-xplore');
    if (!v) return;
    for (const k of ['channels', 'strip', 'heads', 'tabs', 'overview']) {
      v.classList.toggle('hide-' + k, !XF.chrome[k]);
    }
    /* The top row's fold arrow, beside the title (2026-10-22). It lived in
       the tab strip, which a support window hides -- so a support window's
       header, once shown, had no way to fold away again. Here it is the
       header's own, in every window. Once, however often this runs. */
    const xh = v.querySelector(':scope > .view-head .xf-head');
    if (xh && !xh.querySelector(':scope > .fold-tabs')) {
      const arrow = collapseArrow('tabs');
      arrow.classList.add('fold-tabs');
      xh.insertBefore(arrow, xh.querySelector('#xfTabs'));
    }
    /* The header's arrow folds the WHOLE top row away (2026-10-20: "should
       collapse the entire top row rather than just what recordings are
       available") -- the open recordings, the layout, the probe, Link time,
       View and the figure builder -- so the way back is a sliver of its own
       at the very top of the view, built once and shown only when needed. */
    let back = v.querySelector(':scope > .unfold-row.unfold-top');
    if (!XF.chrome.tabs && !back) {
      back = el('div', { class: 'unfold-row unfold-top' }, [unfoldStrip('tabs')]);
      v.insertBefore(back, v.firstChild);
    } else if (XF.chrome.tabs && back) {
      back.remove();
    }
  }

  /* Real full screen, for the pane and for a popped-out window.

     A popped-out pane is its own browser window, and the thing people want
     from one is the whole monitor with nothing else on it. That needs the
     Fullscreen API rather than a CSS class -- a maximised browser window
     still has its own chrome above the page. */
  async function goFullscreen(node) {
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen();
        return false;
      }
      await (node || document.documentElement).requestFullscreen();
      return true;
    } catch (e) {
      toast('This browser would not go full screen: ' + e.message, 'err', 6000);
      return false;
    }
  }

  /* Full screen with several panes up should leave the panes, and nothing
     else. Asking for the whole monitor and then getting three rows of
     buttons on it is not what anybody meant.

     Saved and restored rather than just cleared: coming out of full screen
     and finding your channel list gone would be its own small betrayal. */
  let chromeBeforeFullscreen = null;

  function onFullscreenChange() {
    const inside = !!document.fullscreenElement;
    if (inside && !chromeBeforeFullscreen) {
      chromeBeforeFullscreen = Object.assign({}, XF.chrome);
      const rail = (typeof railState === 'function') ? railState() : 'full';
      chromeBeforeFullscreen._rail = rail;
      for (const [k] of CHROME_BITS) XF.chrome[k] = false;
      if (typeof setRail === 'function') setRail('away', false);
    } else if (!inside && chromeBeforeFullscreen) {
      const rail = chromeBeforeFullscreen._rail;
      delete chromeBeforeFullscreen._rail;
      Object.assign(XF.chrome, chromeBeforeFullscreen);
      chromeBeforeFullscreen = null;
      if (typeof setRail === 'function') setRail(rail || 'full', false);
    } else {
      return;
    }
    applyChrome();
    render();
    requestAnimationFrame(() => {
      for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
    });
  }

  document.addEventListener('fullscreenchange', onFullscreenChange);

  /* What can be put away, and how to say it. */
  const CHROME_BITS = [
    ['channels', 'Channel column',
     'Beside the traces: each channel\u2019s checkbox, number and ok/bad '
     + 'button. Folded away, the traces get the room and a channel\u2019s '
     + 'number shows when you hover its trace'],
    ['strip', 'Control strip',
     'The window, scale and menu row above each pane'],
    ['heads', 'Pane headers',
     'The name, panel picker and pane buttons'],
    ['tabs', 'Top row',
     'The open recordings, the layout, the probe, Link time, View and the '
     + 'figure builder'],
    ['overview', 'Overview strip',
     'The line through the whole recording: under the pane, or one across '
     + 'the bottom with two or more'],
  ];

  function viewMenu() {
    const box = el('div', { class: 'ctl-pop-body' });
    box.appendChild(el('div', { class: 'ctl-pop-title', text: 'Show' }));
    for (const [key, name, why] of CHROME_BITS) {
      box.appendChild(el('label', {
        class: 'toggle' + (XF.chrome[key] ? ' on' : ''), title: why,
      }, [
        el('input', {
          type: 'checkbox', checked: XF.chrome[key] ? 'checked' : null,
          onchange: () => { toggleChrome(key); },
        }),
        el('span', { text: name }),
      ]));
    }
    box.appendChild(el('p', { class: 'ctl-pop-note',
      text: 'Hiding a piece of chrome gives its space to the data. Nothing '
          + 'is lost — tick it back on here.' }));

    box.appendChild(el('div', { class: 'ctl-pop-title', text: 'Space' }));
    box.appendChild(el('div', { class: 'ctl-pop-row' }, [
      el('button', {
        class: 'mini', text: 'Hide it all',
        title: 'Everything off at once, for a screenshot or a talk',
        onclick: () => {
          for (const [k] of CHROME_BITS) XF.chrome[k] = false;
          applyChrome(); render();
          requestAnimationFrame(() => {
            for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
          });
        },
      }),
      el('button', {
        class: 'mini', text: 'Bring it back',
        onclick: () => {
          for (const [k] of CHROME_BITS) XF.chrome[k] = true;
          applyChrome(); render();
          requestAnimationFrame(() => {
            for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
          });
        },
      }),
      el('button', {
        class: 'mini', text: 'Even up the panes',
        /* "Reset", not "Undo". It does not step back through the sizes you
           tried, it throws them all away -- and calling it undo is why
           Ctrl+Z was expected to reach it. */
        title: 'Reset the splitters to equal shares',
        onclick: () => {
          XF.split = { col: null, row: null };
          render();
          requestAnimationFrame(() => {
            for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
          });
        },
      }),
      el('button', {
        class: 'mini', text: 'Full screen',
        title: 'The whole monitor, nothing else on it',
        onclick: () => goFullscreen(document.getElementById('view-xplore')),
      }),
    ]));
    return box;
  }

  function forgetPanelData(p) {
    if (!p) return;
    p._req = (p._req || 0) + 1;
    if (p._abort) { try { p._abort.abort(); } catch (e) { /* gone */ } }
    p._abort = null;
    p._panelData = null;
    p._win = null;
  }

  function isChannelPanel(panel) {
    return ['traces', 'voltage', 'csd', 'theta'].includes(panel);
  }

  /* Change what a pane shows. The pane head's picker used to do this
     inline; it is More › Shows now (2026-10-20). */
  function changePanel(index, want) {
    const pane = XF.panes[index];
    const sess = pane && sessionOf(pane);
    if (!pane || !sess || pane.panel === want) return;
    const prev = pane.panel;
    /* The video goes BESIDE the traces, not over them (2026-12-18: "when
       we play the video, play the eeg along side it"). Swapping the only
       pane to video left nothing to play along; with the traces kept on
       the left, pressing play moves both. One pane already showing a
       channel panel is the case -- with two or more up, the person has a
       layout and this pane is the one they chose. */
    if (want === 'video' && XF.nPanes === 1 && isChannelPanel(prev)
        && !(sess.probe && sess.probe !== 'h3' && pane.colTag)) {
      BARRY.activity.log('panel.change', { from: prev, to: want, pane: index,
                                           beside: true }, sess);
      BARRY.views.xplore.setPanes([
        paneFor(sess.id, pane, prev),
        { sessionId: sess.id, panel: 'video' },
      ], { col: 0.58, row: 0.5 });
      return;
    }
    pane.panel = want;
    /* Whatever the last panel left on the pane is not this panel's:
       its picture, its read in flight, and the scale control built
       from them. Kept, a CSD's data stood in for the band-power map
       until it arrived (the strip offered uV/mm2 for a dB map), and
       a reply for the old panel could land after the new one. */
    forgetPanelData(pane);
    /* In a probe layout the panes are one view of one recording split
       by column, so the panel type belongs to the view. Changing it
       on one pane used to leave the other five behind: six clicks to
       go from CSD to voltage raster, and six chances to miss one. */
    const inProbeLayout = !!(sess && sess.probe && sess.probe !== 'h3'
                             && pane.colTag);
    /* Video and tracking have no channels, so a six-up has nothing to
       spread them across: it produced six video panes, one playing
       and five empty. Collapse to one instead of copying the panel
       into all six. */
    if (inProbeLayout && !isChannelPanel(want)) {
      BARRY.activity.log('panel.change', { from: prev, to: want,
                                           pane: index,
                                           collapsed: true }, sess);
      layoutProbe(sess, want);
      return;
    }
    const spread = inProbeLayout
      ? XF.panes.filter(
          (p, i) => p && i !== index && p.colTag
                    && p.sessionId === pane.sessionId)
      : [];
    for (const p of spread) { p.panel = want; forgetPanelData(p); }
    BARRY.activity.log('panel.change', { from: prev, to: want,
                                         pane: index,
                                         alsoSet: spread.length }, sess);
    render();
    if (spread.length) refreshAll();
    else refreshPane(index);
  }

  /* The panels a pane can show, for More › Shows. */
  function panelChoices(sess) {
    const opts = XF.panelDefs.length ? XF.panelDefs.slice()
      : [{ id: 'traces', name: 'Voltage traces' }];
    if (sess.media.videos && sess.media.videos.length) {
      opts.push({ id: 'video', name: 'Video' });
    }
    if (sess.media.tracking && sess.media.tracking.length) {
      opts.push({ id: 'tracking', name: 'Position tracking' });
    }
    return opts;
  }

  /* What each panel is, in a line, for the choosers. The server's notes
     cite the MATLAB each one copies, which is right for a tooltip and
     wrong for a button. */
  const PANEL_LINES = {
    traces: 'Stacked waveforms, one lane per channel',
    voltage: 'Channels by time, as a heat map',
    csd: 'Current source density down the array',
    theta: 'CSD of the 4–12 Hz band',
    bandpower: 'Power in narrow bands across theta, one channel',
    spectrogram: 'Frequency over time, one channel',
    scalogram: 'Wavelet frequency over time, one channel',
    video: 'The camera, in step with the recording',
    tracking: 'Where the animal was, from the tracker',
  };

  /* The panels as a list of buttons: what a pane can show, with the one it
     shows marked and the ones already up in another pane said. */
  function panelChoiceList(sess, current, onPick, skip) {
    const shownElsewhere = new Set();
    for (let i = 0; i < XF.nPanes; i++) {
      const p = XF.panes[i];
      if (i !== skip && p && p.sessionId === sess.id) shownElsewhere.add(p.panel);
    }
    return el('div', { class: 'xf-shows' }, panelChoices(sess).map((o) => {
      const on = o.id === current;
      return el('button', {
        class: 'xf-shows-item' + (on ? ' on' : ''),
        'data-panel': o.id,
        'aria-pressed': String(on),
        title: o.note || '',
        onclick: (e) => { e.stopPropagation(); if (!on) onPick(o.id); },
      }, [
        el('span', { class: 'xf-shows-name', text: o.name }),
        el('span', { class: 'xf-shows-line', text: PANEL_LINES[o.id] || o.note || '' }),
        shownElsewhere.has(o.id) && !on
          ? el('span', { class: 'xf-shows-tag', text: 'in another pane' }) : null,
      ]);
    }));
  }

  /* The pane head's chooser: every panel, one click away. */
  function panelChooserPop(index, pane, sess) {
    return popBody([
      el('div', { class: 'ctl-pop-title', text: 'This pane shows' }),
      panelChoiceList(sess, pane.panel, (id) => {
        closeMenu();
        changePanel(index, id);
      }, index),
    ]);
  }

  /* An empty pane: which recording, and what of it (2026-12-18: "when you
     add a panel... it shows you what recording to add... have options to
     select which modality"). The recording starts as the one already on
     screen, so adding a pane to a traces view is one click: CSD, say. */
  function emptyChooser(index) {
    const live = liveRecordings(null, index);
    const focusedSid = XF.panes[XF.focused] && XF.panes[XF.focused].sessionId;
    let sid = live.has(focusedSid) ? focusedSid
      : (live.size ? Array.from(live)[0] : XF.active);
    if (!XF.sessions[sid]) sid = XF.order[0];
    const box = el('div', { class: 'xf-empty' });
    const draw = () => {
      box.textContent = '';
      const sess = XF.sessions[sid];
      const name = (s) => s.identity.label || s.info.name;
      box.appendChild(el('div', { class: 'xf-empty-title', text: 'Add to this pane' }));
      if (XF.order.length > 1) {
        box.appendChild(el('label', { class: 'xf-empty-rec' }, [
          el('span', { class: 'xf-empty-label', text: 'Recording' }),
          el('select', {
            onchange: (e) => { sid = e.target.value; draw(); },
          }, XF.order.map((id) => el('option', {
            value: id,
            text: name(XF.sessions[id]) + (live.has(id) ? '  ·  on screen' : ''),
            selected: id === sid ? 'selected' : null,
          }))),
        ]));
      } else {
        box.appendChild(el('div', { class: 'xf-empty-rec' }, [
          el('span', { class: 'xf-empty-label', text: 'Recording' }),
          el('strong', { text: name(sess) }),
        ]));
      }
      if (live.size && !live.has(sid)) {
        box.appendChild(el('div', { class: 'xf-empty-warn',
          text: 'A different recording from the one on screen. You will be '
              + 'asked before they go side by side.' }));
      }
      box.appendChild(el('span', { class: 'xf-empty-label', text: 'Show' }));
      box.appendChild(panelChoiceList(sess, null,
        (panel) => assignPane(index, sid, panel), index));
      box.appendChild(el('div', { class: 'xf-empty-hint',
                                  text: 'or drag a tab here' }));
    };
    draw();
    return box;
  }

  function paneHead(index, pane, sess) {
    const panelOpts = XF.panelDefs.length ? XF.panelDefs
      : [{ id: 'traces', name: 'Voltage traces' }];

    const extras = [];
    if (sess.media.videos && sess.media.videos.length) {
      extras.push({ id: 'video', name: 'Video' });
    }
    if (sess.media.tracking && sess.media.tracking.length) {
      extras.push({ id: 'tracking', name: 'Position tracking' });
    }

    return el('div', { class: 'pane-head' }, [
      collapseArrow('heads'),
      el('span', { class: 'dot', style: 'width:7px;height:7px;border-radius:50%;background:' + sess.color }),
      el('span', { class: 'pane-name', text: sess.identity.label || sess.info.name,
                   title: sess.path }),
      el('span', { class: 'pane-meta',
                   text: Math.round(sess.info.fs) + ' Hz · ' + sess.info.channels.length + ' ch' }),
      /* Standing notice while marks are not fully drawn.

         In the header rather than only in the menu that set it, because the
         menu is shut by the time it matters. A mark you cannot see is
         indistinguishable from a mark that is not there, and this is what
         stops somebody concluding a recording has no events in it. */
      marksView(sess) !== 'show' ? el('span', {
        class: 'pane-warn' + (marksView(sess) === 'hide' ? ' hard' : ''),
        title: 'Bookmarks, events and spikes are '
             + (marksView(sess) === 'hide' ? 'not being drawn' : 'faded')
             + '. Nothing is deleted and the counts are unchanged — '
             + 'More › Marks turns them back on.',
        text: marksView(sess) === 'hide' ? 'marks hidden' : 'marks faded',
      }) : null,
      // Which probe column this pane is. Six near-identical rasters are
      // indistinguishable without it, and the CSD in each one is computed
      // over that column alone.
      pane.colTag ? el('span', {
        class: 'pane-col-tag shank-' + (pane.colShank || 'back'),
        text: pane.colTag,
        title: (pane.colLabel || pane.colTag) + ' · '
             + (pane.channels || []).length + ' contacts · the CSD here is '
             + 'run on this column alone',
      }) : null,
      pane.filt ? el('span', {
        class: 'pane-filt-tag',
        text: 'own filter ' + filterWord(pane.filt),
        title: 'This pane has a filter of its own, and the recording\u2019s '
             + 'does not reach it. Filter \u203a Applies to gives it back.',
      }) : null,
      /* The pane's tools, as one group at the right (2026-12-18). Loose, in a
         pane a third of the screen wide they squeezed the recording's name
         to a few letters a line -- "DEM / O m2 / s3 (a / longe / r one)". As
         a group they drop to a line of their own instead, and the name
         breaks only between words. */
      el('div', { class: 'pane-head-tools' }, [
      /* What this pane shows, said -- and changed under More (2026-10-20):
         a picker on every pane's head was four of them with four panes up,
         for a choice made once. */
      /* One click to the choices (2026-12-18). It opened More, or -- with
         no strip of its own to find More in -- turned into a dropdown that
         needed a second click to open. */
      el('button', {
        class: 'pane-panel-name',
        'data-pane': String(index),
        'aria-haspopup': 'true',
        title: 'What this pane shows \u2014 click to change it',
        onclick: (e) => {
          e.stopPropagation();
          togglePop(e.currentTarget, () => panelChooserPop(index, pane, sess),
                    'xf-shows-pop');
        },
      }, [
        el('span', { text: (panelOpts.concat(extras).find((p) => p.id === pane.panel)
                            || {}).name || pane.panel }),
        el('span', { class: 'ctl-menu-caret', text: '\u25be' }),
      ]),
      eventNav(index, pane, sess),
      el('button', {
        class: 'mini' + (XF.measure ? ' active' : ''), text: '\u2194',
        title: 'Measure tool (m) \u2014 drag across the trace to read '
             + '\u0394t and \u0394amplitude',
        onclick: (e) => { e.stopPropagation(); setMeasure(!XF.measure); },
      }),
      el('button', {
        class: 'mini' + (XF.zoomed === index ? ' active' : ''),
        text: XF.zoomed === index ? '\u2921' : '\u2922',
        title: XF.zoomed === index
          ? 'Back to the other panes'
          : 'Fill the workspace with this pane',
        onclick: (e) => { e.stopPropagation(); zoomPane(index); },
      }),
      el('button', {
        class: 'mini', text: '\u26f6',
        title: 'Full screen \u2014 the whole monitor, nothing else on it',
        onclick: (e) => {
          e.stopPropagation();
          const box = paneBox(index);
          goFullscreen(box || document.getElementById('view-xplore'));
        },
      }),
      el('button', {
        class: 'mini', text: '⇱',
        title: 'Pop this pane out into its own window '
             + '(shift-click for full screen)',
        onclick: (e) => {
          e.stopPropagation();
          popOut(pane, sess, { full: e.shiftKey, chrome: 'notabs' });
        },
      }),
      el('button', {
        class: 'mini pane-x', text: '✕',
        title: 'Remove this session from the pane (its tab stays open)',
        onclick: (e) => { e.stopPropagation(); clearPane(index); },
      }),
      ]),
    ]);
  }


  /* ======================================================================
     Feature 1 -- Event navigator
     Scrolling a ten-minute recording looking for the next discharge is the
     job this replaces. n / p step through whatever is currently visible
     (so the class filters apply), centring the window on each mark.
     ====================================================================== */
  function navEvents(sess) {
    const out = [];
    for (const ev of (sess.events || [])) {
      if (eventVisible(sess, ev)) out.push({ t: ev.start, what: ev.label || 'event' });
    }
    for (const st of (sess.spikeSets || [])) {
      for (const ev of (st.events || [])) {
        out.push({ t: ev.start, what: st.name || 'spikes' });
      }
    }
    for (const bm of (sess.bookmarks || [])) {
      out.push({ t: bm.t, what: bm.name || 'bookmark' });
    }
    out.sort((a, b) => a.t - b.t);
    return out;
  }

  function stepEvent(index, dir) {
    const pane = XF.panes[index];
    const sess = sessionOf(pane);
    if (!sess) return;
    const list = navEvents(sess);
    if (!list.length) {
      toast('No events, spikes or bookmarks in this session yet.', 'err', 3000);
      return;
    }
    const w = winOf(pane, sess);
    const center = w.t0 + w.span / 2;
    // A hair of slack, or repeated presses stick on the same mark.
    const eps = Math.max(1e-4, w.span * 1e-3);
    let target = null;
    if (dir > 0) target = list.find((e) => e.t > center + eps);
    else for (const e of list) if (e.t < center - eps) target = e;

    if (!target) {
      toast(dir > 0 ? 'That was the last one.' : 'That was the first one.',
            null, 2000);
      return;
    }
    setWindow(index, target.t - w.span / 2, w.span);
    BARRY.activity.log('event.navigate',
                       { dir: dir > 0 ? 'next' : 'prev', t: round(target.t, 4),
                         what: target.what }, sess);
    toast(target.what + ' at ' + fmtTime(target.t), null, 1600);
  }

  function eventNav(index, pane, sess) {
    const list = navEvents(sess);
    const n = list.length;
    /* Where in the list this pane is sitting, not just how many there are.

       It used to show the total on its own, which never changes however many
       times you press next -- so it read as a position counter stuck on the
       same number. Now it says which one you are on, and an en dash when the
       window is not centred on any of them. */
    const evw = winOf(pane, sess);
    const centre = evw.t0 + evw.span / 2;
    let at = -1;
    let best = Math.max(evw.span * 0.25, 1e-3);
    list.forEach((e, i) => {
      const d = Math.abs(e.t - centre);
      if (d < best) { best = d; at = i; }
    });
    const cntText = n
      ? ((at >= 0 ? String(at + 1) : '–') + '/' + n)
      : '0';
    return el('div', { class: 'ev-nav' }, [
      el('button', {
        class: 'mini', text: '\u2039',
        title: 'Previous event / spike / bookmark (p)',
        disabled: n ? null : 'disabled',
        onclick: (e) => { e.stopPropagation(); stepEvent(index, -1); },
      }),
      el('span', { class: 'cnt', text: cntText,
                   title: n
                     ? (at >= 0 ? ('On mark ' + (at + 1) + ' of ' + n)
                                : (n + ' navigable marks in this recording; '
                                   + 'the window is not centred on one'))
                     : 'No events, spikes or bookmarks yet' }),
      el('button', {
        class: 'mini', text: '\u203a',
        title: 'Next event / spike / bookmark (n)',
        disabled: n ? null : 'disabled',
        onclick: (e) => { e.stopPropagation(); stepEvent(index, 1); },
      }),
    ]);
  }

  /* ======================================================================
     Feature 2 -- Measure tool
     Drag across a trace pane and it reports the span in ms, the equivalent
     rate in Hz, and the amplitude difference between the endpoints on the
     channel under the cursor. Numbers people otherwise get by holding a
     ruler against the screen.
     ====================================================================== */
  function setMeasure(on) {
    XF.measure = !!on;
    render();
    toast(XF.measure
      ? 'Measure tool on \u2014 drag across a trace. Press m to turn it off.'
      : 'Measure tool off.', null, 2600);
    BARRY.activity.log('measure.toggle', { on: XF.measure });
  }

  function measureHud(pane) {
    if (!pane._hud) {
      const host = pane._canvas && pane._canvas.parentNode;
      if (!host) return null;
      pane._hud = el('div', { class: 'measure-hud' });
      host.appendChild(pane._hud);
    }
    return pane._hud;
  }

  function clearHud(pane) {
    if (pane._hud) { pane._hud.remove(); pane._hud = null; }
  }

  /* One channel's amplitude, read off the envelope already in hand. */
  function valueAt(win, laneIdx, frac) {
    if (!win || !win.series || !win.series.length) return null;
    const ser = win.series[clamp(laneIdx, 0, win.series.length - 1)];
    const j = clamp(Math.round(frac * (win.n_points - 1)), 0, win.n_points - 1);
    const lo = ser.min[j], hi = ser.max[j];
    return (lo === null || hi === null) ? null : (lo + hi) / 2;
  }

  function drawMeasure(index, pane, m) {
    const c = pane._canvas;
    if (!c || !m) return;
    const ctx = c.getContext('2d');
    const P = palette();
    const h = c.clientHeight;
    const y0 = padTopOf(index);
    ctx.save();
    ctx.globalAlpha = .12;
    ctx.fillStyle = P.accent;
    ctx.fillRect(Math.min(m.x0, m.x1), y0, Math.abs(m.x1 - m.x0), h - PAD.b - y0);
    ctx.globalAlpha = 1;
    ctx.strokeStyle = P.accent;
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 3]);
    for (const x of [m.x0, m.x1]) {
      ctx.beginPath();
      ctx.moveTo(Math.round(x) + .5, y0);
      ctx.lineTo(Math.round(x) + .5, h - PAD.b);
      ctx.stroke();
    }
    ctx.restore();
  }

  function wireMeasure(index, pane, sess, canvas) {
    let m = null;
    const geom = () => {
      const rect = canvas.getBoundingClientRect();
      const y0 = padTopOf(index);
      return { rect, padL: PAD_TRACES_L, y0,
               plotW: Math.max(1, rect.width - PAD_TRACES_L - PAD.r),
               plotH: Math.max(1, rect.height - y0 - PAD.b) };
    };

    const paint = () => {
      drawPane(index);
      if (m) drawMeasure(index, pane, m);
    };

    const down = (e) => {
      if (!XF.measure || e.button !== 0) return false;
      const g = geom();
      const x = e.clientX - g.rect.left, y = e.clientY - g.rect.top;
      if (x < g.padL || y < g.y0) return false;
      const win = paneWin(pane, sess);
      const lane = (win && win.series && win.series.length)
        ? g.plotH / win.series.length : g.plotH;
      m = { x0: x, x1: x, lane: Math.floor((y - g.y0) / lane) };
      paint();
      return true;
    };

    const move = (e) => {
      if (!m) return;
      const g = geom();
      m.x1 = clamp(e.clientX - g.rect.left, g.padL, g.padL + g.plotW);
      const win = paneWin(pane, sess);
      const f0 = (m.x0 - g.padL) / g.plotW;
      const f1 = (m.x1 - g.padL) / g.plotW;
      const w = winOf(pane, sess);
      const t0 = w.t0 + f0 * w.span;
      const t1 = w.t0 + f1 * w.span;
      const dt = Math.abs(t1 - t0);
      const v0 = valueAt(win, m.lane, f0);
      const v1 = valueAt(win, m.lane, f1);
      const label = (win && win.series && win.series[m.lane])
        ? win.series[m.lane].label : '';
      const units = (win && win.units) || 'uV';

      const hud = measureHud(pane);
      if (hud) {
        hud.textContent =
          '\u0394t   ' + (dt < 1 ? (dt * 1000).toFixed(1) + ' ms'
                                : dt.toFixed(3) + ' s') + '\n'
          + '     ' + (dt > 0 ? (1 / dt).toFixed(2) + ' Hz' : '\u2014') + '\n'
          + (v0 === null || v1 === null ? ''
             : '\u0394' + label + ' ' + sig(v1 - v0) + ' ' + units + '\n')
          + fmtTime(Math.min(t0, t1)) + ' \u2192 ' + fmtTime(Math.max(t0, t1));
        hud.style.left = Math.min(m.x0, m.x1) + 'px';
        hud.style.top = (g.y0 + 4) + 'px';
      }
      paint();
    };

    const up = () => {
      if (!m) return;
      const g = geom();
      const w = winOf(pane, sess);
      const dt = Math.abs((m.x1 - m.x0) / g.plotW) * w.span;
      const win = paneWin(pane, sess);
      if (dt > 0) {
        BARRY.activity.log('measure.read', {
          dt: round(dt, 5), hz: round(1 / dt, 3),
          channel: (win && win.series && win.series[m.lane])
            ? win.series[m.lane].label : null,
        }, sess);
      }
      m = null;
      // The readout stays put until the next click, so the number can be
      // written down without holding the mouse still.
      paint();
    };

    canvas.addEventListener('mousedown', (e) => {
      if (down(e)) { e.stopPropagation(); e.preventDefault(); }
      else if (!XF.measure) clearHud(pane);
    }, true);
    onPane(pane, window, 'mousemove', move);
    onPane(pane, window, 'mouseup', up);
    (pane._teardown = pane._teardown || []).push(() => clearHud(pane));
  }

  /* ======================================================================
     Feature 3 -- Amplitude profile on the overview strip
     The strip already carries events and bookmarks. Painting the
     recording's own envelope behind them turns a position indicator into a
     map: a seizure, a cable knock or a flat stretch shows at a glance.
     ====================================================================== */
  /* Where acquisition was paused, on the overview strip (2026-11-24). A
     recording is drawn on its own clock, so a pause is a stretch of the
     strip with nothing recorded in it -- KCNT1 m529 s1 has 33 minutes of it
     at 6:15. Drawn as what it is, hatched and named, so it cannot be read as
     a flat signal or as the recording having ended. */
  function drawStripGaps(ctx, ov, dur, w, h, P) {
    const gaps = (ov && ov.gaps) || [];
    if (!gaps.length) return;
    ctx.save();
    for (const [t0, t1] of gaps) {
      const x0 = (t0 / dur) * w, x1 = (t1 / dur) * w;
      if (x1 - x0 < 1) continue;
      ctx.fillStyle = P.bg;
      ctx.fillRect(x0, 0, x1 - x0, h - 11);
      const H = h - 11;
      ctx.save();
      ctx.beginPath(); ctx.rect(x0, 0, x1 - x0, H); ctx.clip();
      ctx.strokeStyle = P.dim;
      ctx.globalAlpha = 0.35;
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = x0 - H; x < x1; x += 7) {
        ctx.moveTo(x, H); ctx.lineTo(x + H, 0);
      }
      ctx.stroke();
      ctx.restore();
      ctx.globalAlpha = 0.9;
      const mins = (t1 - t0) / 60;
      const say = 'paused ' + (mins >= 1 ? Math.round(mins) + ' min'
                                         : Math.round(t1 - t0) + ' s')
                  + ' — nothing recorded';
      ctx.font = '10px system-ui, sans-serif';
      ctx.textBaseline = 'middle';
      ctx.textAlign = 'center';
      if (ctx.measureText(say).width < x1 - x0 - 8) {
        ctx.fillStyle = P.dim;
        ctx.fillText(say, (x0 + x1) / 2, (h - 11) / 2);
      }
    }
    ctx.restore();
  }

  async function loadOverview(sess) {
    if (sess.overview || sess.overviewReq) return;
    sess.overviewReq = true;
    const body = { path: sess.path, invert: sess.invert,
                   channel: firstSel(sess), bins: 700 };
    try {
      let res = null;
      if (BARRY.data && BARRY.data.stream) {
        res = await streamOverview(sess, body);
      } else {
        res = await apiPost('/api/csc/overview', body);
      }
      if (res && res.ok) sess.overview = res;
      else if (sess.overview && sess.overview._partial) sess.overview = null;
    } catch (e) {
      sess.overview = null;   // a slow share must not look like a failure
    }
    sess.overviewReq = false;
    refreshSession(sess);
  }

  /* The strip a bin at a time, coarse to fine (2026-10-21; the server's
     `_overview_streamed`): every sixteenth bin first, then the ones
     between, so the whole recording shows at low resolution almost at
     once and sharpens -- instead of an empty strip until the last of 700
     reads. Each bin not yet read borrows the nearest one that has been,
     and only the strip is redrawn, at most every 150 ms. An answer the
     server already kept arrives whole, in the closing line. */
  async function streamOverview(sess, body) {
    const n = body.bins;
    const cols = { lo: [], hi: [], rms: [], mabs: [] };
    const known = new Uint8Array(n);
    const filled = () => {
      const out = { ok: true, bins: n, _partial: true };
      for (const k of Object.keys(cols)) {
        const src = cols[k];
        const arr = new Array(n);
        let last = null;
        for (let i = 0; i < n; i++) {
          if (known[i]) last = src[i];
          arr[i] = last;
        }
        // Leading bins before the first known one take the first known.
        let first = null;
        for (let i = 0; i < n && first === null; i++) if (known[i]) first = src[i];
        for (let i = 0; i < n && arr[i] === null; i++) arr[i] = first;
        out[k] = arr.map((v) => (v === null ? 0 : v));
      }
      return out;
    };
    let lastPaint = 0;
    const paint = () => {
      sess.overview = filled();
      for (const i of panesOf(sess)) {
        const p = XF.panes[i];
        if (p) drawMini(i, p, sess);
      }
    };
    const end = await BARRY.data.stream('/api/csc/overview', body, (row) => {
      const i = row[0];
      if (!(i >= 0 && i < n)) return;
      cols.lo[i] = row[1]; cols.hi[i] = row[2];
      cols.rms[i] = row[3]; cols.mabs[i] = row[4];
      known[i] = 1;
      const now = performance.now();
      if (now - lastPaint > 150) { lastPaint = now; paint(); }
    });
    return (end && end.tail && end.tail.result) || null;
  }

  /* ----------------------------------------------------------------------
     Band power on the same strip

     Same route, same bins, same x axis -- so the theta line lands pixel for
     pixel on the amplitude line it replaces and the two can be compared by
     flicking between them.

     This one is expensive where the amplitude profile is not: it reads the
     channel right through instead of probing 0.35 s per bin. The server
     decimates to 250 Hz first (28.5 min of CSC1 came back in 2.8 s) and
     caches the spectrogram rather than the line, so moving the band edges
     afterwards is a few milliseconds and does not read the file again.
     Async and fire-and-forget, exactly like loadOverview: the strip keeps
     drawing the amplitude profile until this lands.
     ---------------------------------------------------------------------- */
  const STRIP_MEASURES = [
    { id: 'abs', name: 'Power',
      why: 'Integrated power in the band, uV². The direct answer, and '
         + 'the one that also moves when the 1/f background shifts or the '
         + 'electrode impedance changes' },
    { id: 'rel', name: 'Relative',
      why: 'Band power as a share of 1–100 Hz. Divides out a broadband '
         + 'offset, so this is the one to compare between channels and '
         + 'between recordings' },
    { id: 'ratio', name: 'vs delta',
      why: 'Band power divided by 1–4 Hz — the classic hippocampal '
         + 'theta index. Both bands are local, so a broadband change '
         + 'largely divides out' },
  ];

  const STRIP_BANDS = [
    ['theta', 4, 12], ['theta (narrow)', 6, 10], ['delta', 1, 4],
    ['beta', 13, 30], ['low gamma', 30, 60],
  ];

  function stripBand(sess) {
    const b = sess.stripBand || {};
    return { lo: Number(b.lo) || 4, hi: Number(b.hi) || 12 };
  }

  /* One key per (channel, band, measure-independent) request. The measure
     costs nothing server-side -- all three series come back together -- so
     it is deliberately NOT in the key: switching Power/Relative/vs delta is
     instant and offline. Only moving the band edges or the channel refetches. */
  /* How many lines the strip will carry at once.

     Ten is what was asked for, and about where the strip stops being
     readable anyway: they share one 40 px band and one scale, so past
     ten they are stacked hair-widths. */
  const STRIP_MAX_CHANS = 10;

  /* Ten colours that survive being a 1 px line on a dark strip.

     Not BARRY.hues(): that is the theme's categorical ramp and the right
     answer for four or fewer, but past four it wraps -- and two channels
     drawn the same colour on the same axis is worse than drawing them in
     no colour at all, because you cannot tell there are two. The first is
     the cyan the single line has always been, so turning a second channel
     on does not recolour the first. */
  const STRIP_HUES = ['#4bc7f0', '#ffb81c', '#7ee081', '#ff8a7a',
                      '#c58cf5', '#4ad9c0', '#ffd166', '#7aa5ff',
                      '#ff6fd8', '#b0e04a'];
  const stripHue = (i) => STRIP_HUES[i % STRIP_HUES.length];

  const chanLabel = (sess, num) => {
    const c = ((sess.info && sess.info.channels) || [])
      .find((x) => x.number === num);
    return c ? c.label : ('CSC' + num);
  };

  /* Which channels the band line is read from.

     Unset means the first selected channel -- exactly what this read
     before it could hold more than one, so a session that never touches
     the control behaves as it always did. Filtered against the channels
     the recording actually has: the list is saved with the session and
     outlives the recording it was chosen on, and asking the server for a
     channel that is not there is a 400 per repaint. */
  function stripChans(sess) {
    const have = new Set(((sess.info && sess.info.channels) || [])
                         .map((c) => c.number));
    const want = Array.isArray(sess.stripChans) ? sess.stripChans : null;
    const out = [];
    for (const n of (want && want.length ? want : [firstSel(sess)])) {
      const v = Number(n);
      if (!isFinite(v)) continue;
      if (have.size && !have.has(v)) continue;
      if (out.indexOf(v) < 0) out.push(v);
      if (out.length >= STRIP_MAX_CHANS) break;
    }
    if (!out.length) out.push(firstSel(sess));
    return out;
  }

  /* One key per (channel, band). The measure is deliberately not in it:
     all three series come back together, so switching Power / Relative /
     vs delta is offline. */
  function bandKeyFor(sess, ch) {
    const b = stripBand(sess);
    return [ch, b.lo, b.hi].join('|');
  }

  function bandKey(sess) {
    return bandKeyFor(sess, stripChans(sess)[0]);
  }

  /* The first chosen channel's payload. The panel's note and the strip's
     caption speak for the reading as a whole -- bins, resolution, what
     was bridged out -- and those belong to the request, which is the
     same for every channel in the set. */
  const stripPrimary = (sess) =>
    ((sess.overviewBands || {})[stripChans(sess)[0]] || null);

  async function loadOverviewBand(sess) {
    if (!sess.overviewBands) sess.overviewBands = {};
    if (!sess.bandReq) sess.bandReq = {};
    if (!sess.bandErrKey) sess.bandErrKey = {};
    const b = stripBand(sess);
    /* Whether anything actually moved.

       The paint calls this whenever a line is missing, and a channel that
       has failed for good stays missing -- so refreshing unconditionally
       at the end would repaint, find it missing, call back here, and
       refresh again, at frame rate, forever. */
    /* Two at a time, each line drawn as it lands (2026-10-21). All of them
       at once was one whole-channel read per line, every one on the server
       together and each holding one of the browser's six connections -- so
       the strip showed nothing until the slowest was done, and everything
       else on the page queued behind it. */
    const one = async (ch) => {
      const key = bandKeyFor(sess, ch);
      const got = sess.overviewBands[ch];
      if (got && got._key === key) return false;
      if (sess.bandReq[ch] === key) return false;
      /* A failure sticks to the request that caused it, for the same
         reason. Changing the band or the channel changes the key, which
         is what makes a retry deliberate. */
      if (sess.bandErrKey[ch] === key) return false;
      sess.bandReq[ch] = key;
      try {
        const res = await apiPost('/api/csc/overview', {
          path: sess.path, invert: sess.invert,
          channel: ch, bins: 700,
          profile: 'band', band: { lo: b.lo, hi: b.hi },
          measure: sess.stripMeasure || 'abs',
        });
        if (res && res.ok) {
          res._key = key;
          sess.overviewBands[ch] = res;
          delete sess.bandErrKey[ch];
          sess.overviewBandErr = null;
        } else {
          /* Named, because with ten lines "no band profile" does not say
             which one went missing. */
          sess.overviewBandErr = chanLabel(sess, ch) + ': '
            + ((res && res.error) || 'no band profile');
          sess.bandErrKey[ch] = key;
        }
      } catch (e) {
        sess.overviewBandErr = chanLabel(sess, ch) + ': '
          + String((e && e.message) || e);
        sess.bandErrKey[ch] = key;
      }
      if (sess.bandReq[ch] === key) delete sess.bandReq[ch];
      return true;
    };
    const worker = async (todo) => {
      while (todo.length) {
        const ch = todo.shift();
        if (await one(ch)) {
          refreshSession(sess);
          /* The panel says what the line cost and what its units are, and
             says "reading the recording" until this lands. Without this it
             goes on saying it with the answer already drawn behind it. */
          repaintMenu();
        }
      }
    };
    /* One pump per recording. Each line that lands repaints, and the paint
       asks for the lines still missing -- which must not start a second
       pair of readers beside this one, so it only says "look again". */
    if (sess._bandPump) { sess._bandAgain = true; return sess._bandPump; }
    sess._bandPump = (async () => {
      do {
        sess._bandAgain = false;
        const todo = stripChans(sess).slice();
        await Promise.all([worker(todo), worker(todo)]);
      } while (sess._bandAgain);
    })().finally(() => { sess._bandPump = null; });
    return sess._bandPump;
  }

  /* Set the channels the line is read from, and go and get them. */
  function setStripChans(index, sess, list) {
    const out = [];
    for (const n of (list || [])) {
      const v = Number(n);
      if (isFinite(v) && out.indexOf(v) < 0) out.push(v);
      if (out.length >= STRIP_MAX_CHANS) break;
    }
    /* Never empty: an empty strip with the control still saying Band
       power is a blank picture with no way to tell why. Taking the last
       one off falls back to the selection, which is where this started. */
    sess.stripChans = out.length ? out : null;
    sess.stripMode = 'band';
    relabelMenu(index, 'Strip', stripWord(sess));
    loadOverviewBand(sess);
    refreshSession(sess);
    repaintMenu();
  }

  /* The series the strip should draw, or null while it is still coming. */
  function stripSeriesFor(sess, ch) {
    const ob = (sess.overviewBands || {})[ch];
    if (!ob || ob._key !== bandKeyFor(sess, ch)) return null;
    const m = sess.stripMeasure || 'abs';
    const v = ob[m];
    return (v && v.length === ob.bins) ? v : null;
  }

  /* The first line, for the callers that only need to know whether there
     is an answer yet. */
  function stripSeries(sess) {
    return stripSeriesFor(sess, stripChans(sess)[0]);
  }

  /* Which measure, in the fewest characters that still distinguish them --
       power        uV^2 in the band
       rel. power   the band's share of 1-100 Hz
       / delta      the band over 1-4 Hz
     This is what goes on the strip itself, so a screenshot of the line can
     be read without the popover that set it. */
  function measureWord(sess) {
    const m = sess.stripMeasure || 'abs';
    return m === 'rel' ? 'rel. power' : (m === 'ratio' ? '/ delta' : 'power');
  }

  /* What the strip is showing, short enough for a control strip. */
  function stripWord(sess) {
    if ((sess.stripMode || 'amp') !== 'band') return 'amplitude';
    const b = stripBand(sess);
    const m = STRIP_MEASURES.find((o) => o.id === (sess.stripMeasure || 'abs'));
    const n = stripChans(sess).length;
    return trimNum(b.lo) + '–' + trimNum(b.hi) + ' Hz '
      + (m ? m.name.toLowerCase() : '')
      + (n > 1 ? '  \u00b7 ' + n + ' ch' : '');
  }

  function setStripBand(index, sess, lo, hi) {
    lo = Math.max(0.5, Math.min(99, Number(lo)));
    hi = Math.max(lo + 0.5, Math.min(100, Number(hi)));
    sess.stripBand = { lo: Math.round(lo * 100) / 100,
                       hi: Math.round(hi * 100) / 100 };
    sess.stripMode = 'band';
    relabelMenu(index, 'Strip', stripWord(sess));
    loadOverviewBand(sess);
    refreshSession(sess);
    repaintMenu();
  }

  function stripPop(index, sess) {
    const b = stripBand(sess);
    const mode = sess.stripMode || 'amp';
    const ob = stripSeries(sess) ? stripPrimary(sess) : null;
    const chans = stripChans(sess);
    const busy = Object.keys(sess.bandReq || {}).length > 0;
    const PAL = palette();

    const seg = (value, options, onpick) => el('div', { class: 'ctl-seg' },
      options.map((o) => el('button', {
        class: 'mini' + (value === o.id ? ' on' : ''),
        text: o.name, title: o.why,
        onclick: () => { if (value !== o.id) onpick(o.id); },
      })));

    const edge = (which, value) => el('input', {
      type: 'number', value: String(value), step: '0.5', min: '0.5',
      max: '100', style: 'width:62px',
      title: which === 'lo' ? 'Bottom of the band, Hz'
                            : 'Top of the band, Hz',
      onchange: (e) => {
        const v = parseFloat(e.target.value);
        if (!isFinite(v)) return;
        setStripBand(index, sess, which === 'lo' ? v : b.lo,
                     which === 'lo' ? b.hi : v);
      },
    });

    const rows = [
      popRow('The line on the overview strip', [
        seg(mode, [
          { id: 'amp', name: 'Average magnitude',
            why: 'Mean |amplitude| per bin — how big the signal is, '
               + 'whatever it is made of' },
          { id: 'band', name: 'Band power',
            why: 'Power in one frequency band through the whole recording' },
        ], (v) => {
          sess.stripMode = v;
          relabelMenu(index, 'Strip', stripWord(sess));
          if (v === 'band') loadOverviewBand(sess);
          refreshSession(sess);
          repaintMenu();
        }),
      ]),
    ];

    if (mode === 'band') {
      /* Which channels the line is read from.

         Chips rather than a checklist against every channel: a 64-channel
         probe would be a 64-row menu to answer a question that is almost
         always about two or three of them. What is chosen is shown; what
         is not is one dropdown away. */
      rows.push(popRow('Channels \u2014 ' + chans.length + ' of '
                       + STRIP_MAX_CHANS,
        chans.map((ch, i) => el('button', {
          class: 'mini strip-chip',
          title: chans.length > 1
            ? 'Stop reading ' + chanLabel(sess, ch)
            : chanLabel(sess, ch) + ' \u2014 the only one, so there is'
              + ' nothing to remove',
          onclick: () => {
            if (chans.length < 2) return;
            setStripChans(index, sess,
                          chans.filter((x) => x !== ch));
          },
        }, [
          el('span', { class: 'strip-dot',
            style: 'background:' + (chans.length > 1 ? stripHue(i)
                                                     : PAL.accent) }),
          el('span', { text: chanLabel(sess, ch) }),
          chans.length > 1
            ? el('span', { class: 'hint', text: '\u00d7' }) : null,
        ]))));

      const rest = ((sess.info && sess.info.channels) || [])
        .filter((c) => chans.indexOf(c.number) < 0);
      if (rest.length) {
        rows.push(popRow(null, [
          chans.length >= STRIP_MAX_CHANS
            ? el('span', { class: 'hint',
                text: 'Ten lines is the most this strip will carry. Take'
                    + ' one off to add another.' })
            : el('select', {
                title: 'Read one more channel into the same strip',
                onchange: (e) => {
                  const v = Number(e.target.value);
                  if (!isFinite(v) || !e.target.value) return;
                  setStripChans(index, sess, chans.concat([v]));
                },
              }, [el('option', { value: '', text: 'Add a channel\u2026' })]
                 .concat(rest.map((c) => el('option', {
                   value: String(c.number), text: c.label })))),
        ]));
      }

      /* Naming them costs room on a 40 px strip, so it is asked for rather
         than assumed -- but a screenshot of five unlabelled coloured
         lines is a picture nobody can put in a figure. */
      rows.push(popRow('On the strip', [
        seg(sess.stripNames ? 'named' : 'plain', [
          { id: 'plain', name: 'Lines only',
            why: 'Just the lines. The colours match the chips above' },
          { id: 'named', name: 'Name each line',
            why: 'Write the channel at the end of its own line, so a '
               + 'screenshot says which is which' },
        ], (v) => {
          sess.stripNames = (v === 'named');
          refreshSession(sess);
          repaintMenu();
        }),
      ]));

      rows.push(popRow('Band (Hz)', [
        edge('lo', b.lo),
        el('span', { class: 'hint', text: 'to' }),
        edge('hi', b.hi),
      ]));
      rows.push(popRow(null, STRIP_BANDS.map(([name, lo, hi]) => el('button', {
        class: 'mini' + (b.lo === lo && b.hi === hi ? ' on' : ''),
        text: name, title: lo + '–' + hi + ' Hz',
        onclick: () => setStripBand(index, sess, lo, hi),
      }))));
      rows.push(popRow('Measure', [
        seg(sess.stripMeasure || 'abs', STRIP_MEASURES, (v) => {
          sess.stripMeasure = v;
          relabelMenu(index, 'Strip', stripWord(sess));
          refreshSession(sess);       // already downloaded; no refetch
          repaintMenu();
        }),
      ]));
      /* Say what it cost and what it is, because a line with no units is a
         line nobody can quote. */
      rows.push(el('p', { class: 'ctl-pop-note' + (busy ? ' warn' : ''),
        text: busy
          ? 'Reading the channel through at 250 Hz… the strip keeps '
            + 'showing amplitude until this lands.'
          : (sess.overviewBandErr
             ? sess.overviewBandErr
             : (ob
                ? (ob.channel.label || 'channel') + ', '
                  + trimNum(ob.band.lo) + '–' + trimNum(ob.band.hi)
                  + ' Hz, ' + measureWord(sess) + '. '
                  + ob.n_valid + ' of ' + ob.bins + ' bins have data; '
                  + ob.resolution_hz + ' Hz resolution, '
                  + trimNum(ob.duration_s / ob.bins) + ' s per bin, '
                  + 'read at ' + ob.fs_used + ' Hz in ' + ob.surface_s
                  + ' s, 60 Hz bridged out.'
                : 'Nothing read yet.')) }));
      rows.push(el('p', { class: 'ctl-pop-note',
        text: 'Power in a band is not the strength of a rhythm: it also '
            + 'rises when the 1/f background does. Relative and vs delta '
            + 'divide most of that out.' }));
    }

    return popBody(rows);
  }

  /* ======================================================================
     The scale control

     This was a button that opened a popover, with the value it controlled
     shown separately -- so the number you wanted to change and the control
     that changed it were in different places. Now the readout is the control:
     a slider for getting there quickly and a number for saying exactly, side
     by side in the strip with everything else.

     The slider is logarithmic. Amplitudes here run from a few microvolts to a
     few thousand, and a linear slider spends nine tenths of its travel in a
     range nobody uses.
     ====================================================================== */
  const SCALE_MIN = 1, SCALE_MAX = 20000;

  const scaleToSlider = (v) => Math.round(1000
    * (Math.log(clamp(v, SCALE_MIN, SCALE_MAX) / SCALE_MIN))
    / Math.log(SCALE_MAX / SCALE_MIN));
  const sliderToScale = (n) =>
    SCALE_MIN * Math.pow(SCALE_MAX / SCALE_MIN, clamp(n, 0, 1000) / 1000);

  function scaleControl(index, pane, sess) {
    const isTraces = pane.panel === 'traces';
    const data = isTraces ? paneWin(pane, sess) : pane._panelData;

    if (!isTraces && !isImagePanel(pane.panel)) {
      return el('span');           // video and tracking have no scale
    }

    const auto = isTraces ? sessAuto(sess)
                          : (data && data.clim_auto);
    const pinned = isTraces ? (sess.ylim != null)
                            : !!climOf(pane, sess);
    /* Is zero the middle of this quantity or the floor of it?

       Voltage, CSD and theta are signed and a diverging map means something,
       so their scale is one magnitude either side of zero. Decibels above a
       reference and a modulation index are one-sided: there is no negative
       half to preserve and forcing symmetry on [-5, 25] dB gives [-25, 25],
       which is half a map showing nothing. The panel says which it is; the
       default is symmetric because that is what every panel that predates
       the flag is. */
    const twoSided = isTraces || !data
      || data.clim_symmetric !== false;
    /* Whether this strip speaks for the whole grid. Worth saying on the
       control: "pinned" on a strip that reached one of six panes was true
       about that pane and false about the picture. */
    const shared = XF.master >= 0;

    // One magnitude drives both: for traces it is the half-lane amplitude,
    // for a raster the symmetric color limit.
    let magnitude;
    if (isTraces) {
      magnitude = sess.ylim != null ? sess.ylim : (auto || 100);
    } else {
      const cur = climOf(pane, sess) || auto || [-1, 1];
      /* On a one-sided scale the slider drives the SPAN -- how far below the
         top the map reaches -- because that is the only number on a dB axis
         a person wants to move. On a signed one it drives the half-range, as
         before. */
      magnitude = twoSided
        ? (Math.max(Math.abs(cur[0]), Math.abs(cur[1])) || 1)
        : (Math.abs(cur[1] - cur[0]) || 1);
    }

    const units = isTraces ? 'uV' : ((data && data.units) || '');

    /* `commit` is false while the slider is being dragged and true when it is
       let go or a number is typed.

       Nothing rebuilds the control strip mid-drag. It used to, once per input
       event, which replaced the very slider under the pointer -- the drag
       died, and two rebuilds racing each other threw NotFoundError from
       replaceChild. A drag now only repaints. */
    const baseClim = climOf(pane, sess) || auto || [-1, 1];

    const apply = (v, commit) => {
      const m = Math.abs(v);
      if (!isFinite(m) || m <= 0) return;

      if (isTraces) {
        sess.ylim = m;
        /* Drawn from data already in hand, so this is immediate -- in every
           pane of the recording. The scale is the recording's, and a dual
           implant's second array went on at the old one until its next
           read, which is the "the uV doesn't sync" that was reported. */
        drawSession(sess);
        if (commit) {
          BARRY.activity.log('ylim.change', { ylim: m }, sess);
          queueSaveState(sess);
          publishLink(sess.t0, sess.span, sess);
          refreshSessionControls(sess);
        }
        return;
      }

      // A raster's colors are mapped server-side, so this one does need a
      // new image -- but only after the drag settles, not per pixel.
      // Measured from the scale at the start of the drag, so dragging back
      // and forth lands where the pointer says rather than compounding.
      if (twoSided) {
        const peak = Math.max(Math.abs(baseClim[0]), Math.abs(baseClim[1])) || 1;
        const k = m / peak;
        setClim(index, pane, sess,
                [round(baseClim[0] * k, 6), round(baseClim[1] * k, 6)]);
      } else {
        /* Anchored at the top. Scaling both ends about zero would drag the
           peak of a dB panel around with the dynamic range, and the top of
           the map is the one thing on that axis worth holding still. */
        const top = baseClim[1];
        setClim(index, pane, sess, [round(top - m, 6), round(top, 6)]);
      }
      /* Every pane the scale was set on, not only this one. With a master
         strip `setClim` writes the limits into all of them, and only the
         pane the strip was built from was asked for a new image -- so the
         second array of a dual implant kept its old colours until something
         else made it read again. */
      clearTimeout(pane._climTimer);
      pane._climTimer = setTimeout(() => {
        pane._climTimer = null;
        if (XF.master >= 0) refreshSession(sess); else refreshPane(index);
      }, commit ? 0 : 220);
      if (commit) {
        BARRY.activity.log('clim.change',
                           { clim: climOf(pane, sess), panel: pane.panel }, sess);
        refreshControls(index);
      }
    };

    const slider = el('input', {
      type: 'range', min: '0', max: '1000', step: '1',
      class: 'scale-slider',
      value: String(scaleToSlider(magnitude)),
      title: 'Drag for the scale, or type an exact value',
      oninput: (e) => {
        const v = sliderToScale(+e.target.value);
        const box = e.target.parentNode.querySelector('.scale-num');
        if (box) box.value = String(round(v, v < 10 ? 3 : 1));
        apply(v, false);
      },
      onchange: (e) => apply(sliderToScale(+e.target.value), true),
    });

    const num_ = el('input', {
      type: 'number', class: 'scale-num', step: 'any',
      value: String(round(magnitude, magnitude < 10 ? 3 : 1)),
      title: 'Exact scale' + (units ? ' in ' + units : ''),
      onchange: (e) => {
        const v = Math.abs(parseFloat(e.target.value));
        if (!isFinite(v) || v <= 0) { refreshControls(index); return; }
        slider.value = String(scaleToSlider(v));
        apply(v, true);
      },
      onkeydown: (e) => { if (e.key === 'Enter') e.target.blur(); },
    });

    return el('div', { class: 'ctl scale-ctl' }, [
      el('label', {
        /* "Range" on a one-sided scale, because that is what the number
           beside it is: decibels from the top of the map to the bottom, not
           a limit either side of zero. */
        text: isTraces ? '\u00b1 ' + units : (twoSided ? 'Color' : 'Range'),
        title: auto
          ? (isTraces
             ? 'Auto is ' + sig(auto) + ' ' + units
               + ' \u2014 the 99.5th percentile of this window'
             : 'Auto is [' + sig(auto[0]) + ', ' + sig(auto[1]) + ']'
               + (twoSided ? ''
                  : ' \u2014 one-sided, so the number here is how far the '
                    + 'map reaches below the top'))
          : 'Derived from each window',
      }),
      el('div', { class: 'ctl-group' }, [
        slider,
        num_,
        el('button', {
          class: 'mini' + (pinned ? '' : ' active'),
          text: (pinned ? 'pinned' : 'auto') + (shared ? ' \u00b7 all' : ''),
          title: (shared
            ? 'One scale for every pane in the grid \u2014 they are the '
              + 'same recording in the same panel, so a colour means the '
              + 'same thing in all of them.\n\n'
            : '')
            + (pinned
            ? 'Pinned \u2014 click to go back to per-window scaling'
            : 'Scaling to each window. Move the slider to pin it.'),
          onclick: () => {
            if (isTraces) {
              // The scale on screen now, not the one when the strip was
              // built: an arriving read moves it without a rebuild.
              sess.ylim = pinned ? null : Math.abs(sessAuto(sess) || magnitude);
              BARRY.activity.log('ylim.change', { ylim: sess.ylim }, sess);
              queueSaveState(sess);
              refreshSession(sess);
            } else {
              if (pinned) {
                setClim(index, pane, sess, null);
              } else {
                /* Pin what is on screen, read at the moment of the click.

                   Not `baseClim`: that was captured when this strip was
                   built, which is before the first panel came back, so on a
                   fresh pane it is the [-1, 1] placeholder. `fetchImagePanel`
                   assigns `_panelData` without rebuilding the strip -- by
                   design, because a rebuild on every fetch replaces the
                   slider under a dragging pointer -- so the closed-over value
                   never catches up. Reading it here is right whenever the
                   click lands.

                   And pinned as it is, not rebuilt from one magnitude: a dB
                   panel's [-3, 27] is not symmetric and forcing it to
                   [-27, 27] throws away most of the map. */
                const live = (pane._panelData && pane._panelData.clim)
                          || baseClim;
                setClim(index, pane, sess,
                        [round(live[0], 6), round(live[1], 6)]);
              }
              BARRY.activity.log('clim.change',
                                 { clim: climOf(pane, sess), panel: pane.panel }, sess);
              if (XF.master >= 0) refreshSession(sess); else refreshPane(index);
            }
            // Pinning a trace scale pins it for the recording, so every
            // strip that speaks for it changes, not only this one.
            if (isTraces) refreshSessionControls(sess);
            else refreshControls(index);
          },
        }),
        isTraces ? null : el('button', {
          class: 'mini', text: 'edit\u2026',
          title: 'Set the two limits independently',
          onclick: (e) => { e.stopPropagation(); toggleScalePop(index, pane, sess); },
        }),
      ]),
    ]);
  }

  /* ======================================================================
     Frequency view

     Distinct from f min / f max on purpose. Those set the band the transform
     is computed over: change them and the wavelet family, the frequency
     spacing and therefore the numbers all change. This crops what is drawn
     out of what was already computed -- the same analysis, the same values,
     a narrower view -- so you can look hard at 4-12 Hz without the result
     depending on the fact that you did.
     ====================================================================== */
  const FREQ_BANDS = [
    ['delta', 1, 4], ['theta', 4, 12], ['beta', 12, 30],
    ['gamma', 30, 100], ['ripple', 100, 250], ['all', null, null],
  ];

  /* ======================================================================
     How hard the theta CSD is smoothed across channels.

     A CSD is a second difference, so it amplifies whatever is uncorrelated
     between neighbouring contacts: a little noise on one electrode leaves a
     stripe down the whole picture. Smoothing across channels is how every
     CSD tool in this lineage deals with that, and how much is a judgement
     about this probe in this recording rather than a constant -- too little
     and the speckle hides the sink, too much and the sink has been averaged
     back into the field the derivative was there to remove.

     The number is a Gaussian sigma in CHANNELS, and 0 turns it off. The
     default matches icsd's own (f_order=(3, 1)), which is what Toothy
     computes its CSDs with. The server clamps to the same maximum; this
     copy is here so the control cannot offer something that will come back
     silently changed.
     ====================================================================== */
  const THETA_SMOOTH_DEFAULT = 1;
  const THETA_SMOOTH_MAX = 4;

  function thetaSmooth(pane) {
    const v = (pane && pane.thetaSmooth != null)
      ? Number(pane.thetaSmooth) : THETA_SMOOTH_DEFAULT;
    if (!isFinite(v)) return THETA_SMOOTH_DEFAULT;
    return clamp(v, 0, THETA_SMOOTH_MAX);
  }

  /* ======================================================================
     The band axis, for the band-resolved power panel

     Not the same thing as f min / f max above, and kept apart from them on
     purpose. Those crop a transform that was computed over a fixed band;
     these decide which filters get designed, so moving them changes the
     numbers rather than the view. Two controls that look alike and mean
     different things is how somebody reports a band they never analysed.
     ====================================================================== */
  const BAND_DEFAULT = { lo: 4, hi: 12, step: 0.5, bw: 0, scale: 'log' };

  const BAND_PRESETS = [
    ['Theta', 4, 12, 0.5],
    ['Delta-theta', 1, 12, 0.5],
    ['Slow', 1, 30, 1],
    ['Gamma', 30, 100, 5],
  ];

  function bandSet(pane) {
    const b = Object.assign({}, BAND_DEFAULT, (pane && pane.band) || {});
    // A bandwidth of 0 means "as wide as the step", which is the contiguous
    // arrangement newFCSE.m uses and the only one where the bands tile.
    b.bw = b.bw || b.step;
    return b;
  }

  function setBandAxis(index, pane, patch) {
    pane.band = Object.assign(bandSet(pane), patch);
    refreshPane(index);
  }

  /* What the filter is really going to do, worked out in the browser.

     `eegfilt` designs its order from the low cutoff -- 3 * fix(fs / f1) taps
     -- and the width that comes out is about 0.30 * f1 however narrow you
     asked. So the 0.5 Hz bands across theta are really 1.1 Hz wide at the
     bottom and 3.4 Hz at the top, and they overlap.

     That is not a defect to hide. It is the single most misleading thing
     about a band axis, and the panel that would otherwise imply seventeen
     independent measurements is the one that has to say it. The server
     measures it properly from the frequency response and sends the numbers
     back; this is the same arithmetic, done before the request, so the
     control can warn while you are still typing. */
  function roughBW(lo) { return 0.30 * lo; }

  function bandControl(index, pane, sess) {
    const b = bandSet(pane);
    const res = pane._panelData || {};
    const n = Math.max(Math.round((b.hi - b.lo) / b.step) + 1, 1);

    const num = (key, value, title, min, max, stepAttr) => el('input', {
      type: 'number', class: 'mini-num', value: value, min: min, max: max,
      step: stepAttr, title: title,
      onchange: (e) => {
        const v = parseFloat(e.target.value);
        if (!isFinite(v)) { e.target.value = value; return; }
        setBandAxis(index, pane, { [key]: v });
      },
    });

    // Measured if the panel has answered, predicted if it has not. Saying
    // which is the difference between a readout and a guess.
    const lowW = res.realised_bw_range ? res.realised_bw_range[0]
                                       : roughBW(b.lo);
    const hiW = res.realised_bw_range ? res.realised_bw_range[1]
                                      : roughBW(b.hi);
    const measured = !!res.realised_bw_range;
    const overlap = lowW > b.step * 1.25;

    return el('div', { class: 'band-ctl' }, [
      el('div', { class: 'band-row' }, [
        el('span', { class: 'hint', text: 'Hz' }),
        num('lo', b.lo, 'Bottom of the lowest band', 0.5, 400, 0.5),
        el('span', { class: 'hint', text: 'to' }),
        num('hi', b.hi, 'Bottom of the highest band', 1, 500, 0.5),
        el('span', { class: 'hint', text: 'step' }),
        num('step', b.step, 'Spacing between band edges', 0.1, 50, 0.1),
        el('span', { class: 'band-count', text: n + ' bands' }),
      ]),
      el('div', { class: 'band-row' },
         BAND_PRESETS.map(([name, lo, hi, step]) => el('button', {
           class: 'mini' + (b.lo === lo && b.hi === hi && b.step === step
                            ? ' on' : ''),
           text: name,
           title: lo + '-' + hi + ' Hz in ' + step + ' Hz steps',
           onclick: () => setBandAxis(index, pane, { lo, hi, step, bw: 0 }),
         })).concat([
           el('div', { style: 'flex:1' }),
           el('button', {
             class: 'mini' + (b.scale === 'linear' ? '' : ' on'),
             text: b.scale === 'linear' ? 'uV²' : 'dB',
             title: b.scale === 'linear'
               ? 'Linear power, the units ThetaPower.m reports. Click for dB.'
               : 'Log power. Theta spans decades within one window, so this '
                 + 'is usually the readable one. Click for linear uV².',
             onclick: () => setBandAxis(index, pane, {
               scale: b.scale === 'linear' ? 'log' : 'linear' }),
           }),
         ])),
      /* The line this panel exists to be able to print -- and a way in to
         why it is true.

         The line is short, and short is what makes it repeatable. But "the
         bands overlap" is a fact about filter length that takes a chapter to
         earn, and somebody meeting it for the first time has nowhere to go
         from here. The (i) opens that chapter, with the eleven around it for
         anyone who wants the whole story rather than this one line's worth.

         Inside the paragraph, after the sentence: a button after the
         paragraph would sit on its own line, and this belongs to the
         sentence. */
      el('p', {
        class: 'hint band-truth' + (overlap ? ' warn' : ''),
        title: 'eegfilt designs 3*fix(fs/f1) taps from the LOW cutoff, so the '
             + 'realised width is about 0.30 x that however narrow a band you '
             + 'ask for. The rows of this panel overlap, and reading them as '
             + 'independent measurements is the mistake this line exists to '
             + 'stop.',
      }, [
        el('span', {
          text: (measured ? 'Really ' : 'Will be about ')
              + lowW.toFixed(2) + '–' + hiW.toFixed(2) + ' Hz wide, '
              + 'not ' + b.step + '. '
              + (overlap ? 'The bands overlap — this is a smooth read of '
                         + 'where the rhythm sits, not ' + n + ' separate '
                         + 'measurements.'
                         : 'Wide enough apart to read separately.'),
        }),
        el('button', {
          class: 'why',
          text: 'i',
          'aria-label': 'Why the bands are wider than the step you asked for',
          title: 'Why 0.5 Hz is not 0.5 Hz — and what theta power and '
               + 'the comodulogram are doing, from the beginning',
          onclick: (e) => {
            e.preventDefault();
            e.stopPropagation();
            BARRY.cfcGuide.open('width');
          },
        }),
      ]),
      res.peak_band ? el('p', { class: 'hint',
        text: 'Strongest in this window: ' + res.peak_band.toFixed(2) + ' Hz'
            + (res.peak_power ? '  ·  ' + res.peak_power.toPrecision(3)
                                + ' uV²' : ''),
      }) : null,
    ].filter(Boolean));
  }

  function freqViewControl(index, pane, sess) {
    const res = pane._panelData || {};

    // Whether the vertical axis is frequency or channels is decided by the
    // pane's own settings, not by the last render. Reading it from the render
    // made the control one edit behind: you changed the band, the control was
    // rebuilt from the PREVIOUS response, and it grayed itself out.
    const tfN = (pane.tfChannels && pane.tfChannels.length)
      ? pane.tfChannels.length : 1;
    const mode = pane.tfMode || (tfN > 1 ? 'stack' : 'mean');
    const stacked = tfN > 1 && mode === 'stack';

    const computed = res.freqs_computed
      || [fBand(pane, sess).fmin, fBand(pane, sess).fmax];

    // Rebuilding the strip here would replace the inputs while they are being
    // used: tabbing from one to the other fired the new field's onchange as
    // focus landed, which asked for another render, which rebuilt again --
    // one edit turning into a burst of identical requests. Only the panel is
    // refreshed; the control updates its own bits in place.
    const set = (lo, hi) => {
      const cur = fBand(pane, sess);
      if (cur.fviewMin === lo && cur.fviewMax === hi) return;
      // Through setBand, so the view crop is remembered and follows the lock
      // exactly as the analysed band does.
      setBand(pane, sess, 'fviewMin', lo);
      setBand(pane, sess, 'fviewMax', hi);
      BARRY.activity.log('freq.view',
                         { fmin: lo, fmax: hi, panel: pane.panel }, sess);
      refreshBand(index, sess);
      syncFullButton();
    };

    const lo = el('input', {
      type: 'number', step: 'any', style: 'width:54px',
      value: fBand(pane, sess).fviewMin != null
        ? String(fBand(pane, sess).fviewMin) : '',
      placeholder: String(round(computed[0], 2)),
      title: 'Show from this frequency. Blank = from the bottom.',
      onchange: (e) => {
        const v = parseFloat(e.target.value);
        set(isFinite(v) ? v : null, fBand(pane, sess).fviewMax);
      },
    });
    const hi = el('input', {
      type: 'number', step: 'any', style: 'width:58px',
      value: fBand(pane, sess).fviewMax != null
        ? String(fBand(pane, sess).fviewMax) : '',
      placeholder: String(round(computed[1], 2)),
      title: 'Show up to this frequency. Blank = to the top.',
      onchange: (e) => {
        const v = parseFloat(e.target.value);
        set(fBand(pane, sess).fviewMin, isFinite(v) ? v : null);
      },
    });

    const fullBtn = el('button', {
      class: 'mini', text: 'full',
      title: 'Show the whole computed range again',
      onclick: () => { lo.value = ''; hi.value = ''; set(null, null); },
    });
    const syncFullButton = () => {
      const vb = fBand(pane, sess);
      const on = vb.fviewMin != null || vb.fviewMax != null;
      fullBtn.classList.toggle('hidden', !on);
    };
    syncFullButton();

    return el('div', { class: 'ctl freq-view' + (stacked ? ' off' : '') }, [
      el('label', {
        text: stacked ? 'Show Hz \u2014 stacked' : 'Show Hz',
        title: stacked
          ? 'This panel stacks one spectrogram per channel, so its vertical '
            + 'axis is channels, not frequency \u2014 there is '
            + 'nothing to crop. Set Combine to Average to get a frequency '
            + 'axis back.'
          : 'Crops the picture to this band. The transform is still computed '
            + 'over f min to f max \u2014 the numbers do not change.',
      }),
      el('div', { class: 'ctl-group' }, [
        lo,
        el('span', { class: 'hint', text: '\u2013' }),
        hi,
        el('select', {
          title: 'Common bands',
          onchange: (e) => {
            const b = FREQ_BANDS.find((x) => x[0] === e.target.value);
            if (b) set(b[1], b[2]);
          },
        }, [el('option', { value: '', text: 'band\u2026' })].concat(
          FREQ_BANDS.map(([name, a, b]) => el('option', {
            value: name,
            text: name + (a ? '  ' + a + '\u2013' + b : ''),
            selected: (fBand(pane, sess).fviewMin === a
                       && fBand(pane, sess).fviewMax === b)
              ? 'selected' : null,
          })))),
        fullBtn,
      ]),
    ]);
  }

  /* ---------- pinned y-axis / color scale ---------- */
  function toggleScalePop(index, pane, sess) {
    const host = paneBox(index);
    if (!host) return;
    const existing = host.querySelector('.scale-pop');
    if (existing) { existing.remove(); return; }

    const isTraces = pane.panel === 'traces';
    const data = isTraces ? paneWin(pane, sess) : pane._panelData;
    const auto = isTraces
      ? sessAuto(sess)
      : (data && data.clim_auto);

    const pop = el('div', { class: 'scale-pop' });
    pop.addEventListener('mousedown', (e) => e.stopPropagation());

    if (isTraces) {
      const cur = sess.ylim != null ? sess.ylim : (auto || 1);
      const input = el('input', { type: 'number', step: '10', value: String(round(cur, 3)) });
      pop.appendChild(el('h4', { text: 'Trace amplitude (µV)' }));
      pop.appendChild(el('div', {}, [
        el('label', { text: '± half-lane amplitude' }), input,
      ]));
      pop.appendChild(el('div', { class: 'acts' }, [
        el('button', {
          class: 'btn sm', text: 'Pin',
          onclick: () => {
            sess.ylim = Math.abs(parseFloat(input.value)) || null;
            BARRY.activity.log('ylim.change', { ylim: sess.ylim }, sess);
            queueSaveState(sess); pop.remove(); render(); refreshSession(sess);
          },
        }),
        el('button', {
          class: 'btn ghost sm', text: 'Auto',
          onclick: () => {
            sess.ylim = null;
            BARRY.activity.log('ylim.change', { ylim: null }, sess);
            queueSaveState(sess); pop.remove(); render(); refreshSession(sess);
          },
        }),
      ]));
      pop.appendChild(el('div', { class: 'hint',
        text: 'Auto uses the 99.5th percentile of this window, so amplitude '
              + 'changes as you scroll. Pinning keeps it comparable.'
              + (auto ? '  Auto here is ' + sig(auto) + ' µV.' : '') }));
    } else {
      const cur = climOf(pane, sess) || auto || [-1, 1];
      const lo = el('input', { type: 'number', step: 'any', value: String(round(cur[0], 4)) });
      const hi = el('input', { type: 'number', step: 'any', value: String(round(cur[1], 4)) });
      pop.appendChild(el('h4', { text: 'Color scale'
        + (data && data.units ? ' (' + data.units + ')' : '') }));
      pop.appendChild(el('div', { class: 'row' }, [
        el('div', {}, [el('label', { text: 'min' }), lo]),
        el('div', {}, [el('label', { text: 'max' }), hi]),
      ]));
      pop.appendChild(el('div', { class: 'acts' }, [
        el('button', {
          class: 'btn sm', text: 'Pin',
          onclick: () => {
            const a = parseFloat(lo.value), b = parseFloat(hi.value);
            if (!isFinite(a) || !isFinite(b) || b <= a) {
              toast('Max must be greater than min.', 'err'); return;
            }
            setClim(index, pane, sess, [a, b]);
            BARRY.activity.log('clim.change', { clim: climOf(pane, sess),
                                                panel: pane.panel }, sess);
            pop.remove(); render(); refreshPane(index);
          },
        }),
        el('button', {
          class: 'btn ghost sm', text: 'Auto',
          onclick: () => {
            setClim(index, pane, sess, null);
            BARRY.activity.log('clim.change', { clim: null,
                                                panel: pane.panel }, sess);
            pop.remove(); render(); refreshPane(index);
          },
        }),
        el('button', {
          class: 'btn ghost sm', text: 'Symmetric',
          title: 'Center the scale on zero using the larger limit',
          onclick: () => {
            const m = Math.max(Math.abs(parseFloat(lo.value) || 0),
                               Math.abs(parseFloat(hi.value) || 0)) || 1;
            lo.value = String(-m); hi.value = String(m);
          },
        }),
      ]));
      pop.appendChild(el('div', { class: 'hint',
        text: auto ? 'Auto is [' + sig(auto[0]) + ', ' + sig(auto[1])
                     + '] from the 99.5th percentile of this window.'
                   : 'Auto derives limits from each window.' }));
    }

    host.style.position = 'relative';
    host.appendChild(pop);
  }

  /* A pop-out carrying a whole layout rather than one pane.

     Used by StrataScope and DS curation for their aid window. The pane list
     goes over as JSON in the query string: it is a handful of short objects,
     it never needs to be read by anything but the window it opens, and the
     alternative was inventing a shorthand for it. */
  /* The address of a window of panes, without opening it. StrataScope's aid
     window frames the same four live panes this opens, and building the
     query in two places is how two windows of one recording come to
     disagree about which filters they were opened with. */
  function paneUrl(sess, specs, opts) {
    const o = opts || {};
    const q = new URLSearchParams({
      csc: sess.path, t0: sess.t0.toFixed(4), span: sess.span.toFixed(4),
      hp: sess.hp, lp: sess.lp, notch: sess.notch,
      theme: BARRY.state.theme,
      // Both windows have to be listening or they will not stay in step --
      // and this window is the whole point of the arrangement.
      link: 'session',
      panes: JSON.stringify(specs),
      // No tab bar and no headers: every pane here is the same recording,
      // and the labels would cost more room than they are worth on panels
      // this short.
      chrome: o.chrome || 'notabs,noheads',
      role: o.role || 'aids',
    });
    // The arrangement chosen for the window (supportpanels.js): a named
    // shape, or rows and widths in percent; the gain; and a span of its own.
    // A window with its own span still follows the main one -- centred on
    // the same moment, showing more or less around it (applyRemote).
    if (o.shape) q.set('shape', o.shape);
    if (o.layout) q.set('layout', JSON.stringify(o.layout));
    if (o.gain) q.set('gain', String(o.gain));
    if (o.span > 0) {
      const mid = sess.t0 + sess.span / 2;
      q.set('span', (+o.span).toFixed(4));
      q.set('t0', Math.max(0, mid - o.span / 2).toFixed(4));
      q.set('ownspan', String(o.span));
    }
    // A panel with a band of its own needs the recording's band lock off.
    if (o.flock === 'off') q.set('flock', '0');
    // The overview strip, as Profile › Support panel preferences chose it.
    if (o.overview === 'off') q.set('overview', '0');
    else if (o.overview === 'on') q.set('overview', '1');
    return location.origin + '/?' + q.toString() + '#xplore';
  }

  function popOutPanes(sess, specs, opts) {
    const o = opts || {};
    const feat = 'width=' + (o.width || 760) + ',height=' + (o.height || 980)
               + ',menubar=no,toolbar=no';
    /* window.open can throw as well as return null. Firefox threw
       NS_ERROR_ABORT here on Strawbarry (2026-11-16, entering Panning), and
       the throw went up through every mode's enter(): Panning was left
       half open, with no event shown and no presence beat. A window that
       will not open is told about and the mode carries on without it, the
       same as a blocked one. */
    let w = null;
    try {
      w = window.open(paneUrl(sess, specs, o), o.name || 'barry-aids', feat);
    } catch (e) {
      try { BARRY.debug.note('warn', 'popOutPanes: ' + ((e && e.message) || e)); }
      catch (e2) { /* not important */ }
      toast('The browser would not open the second window. Leave and '
            + 're-enter this mode to try again.', 'err', 9000);
      return null;
    }
    if (!w) {
      toast('The second window was blocked. Allow pop-ups for 127.0.0.1, '
            + 'then leave and re-enter this mode.', 'err', 9000);
      return null;
    }
    try { w.focus(); } catch (e) { /* not important */ }
    // So a support panel change while the add-on is open reaches this
    // window too (supportpanels.js refreshLive).
    try {
      if (BARRY.supportPanels && BARRY.supportPanels.noteWindow) {
        BARRY.supportPanels.noteWindow(w, o);
      }
    } catch (e) { /* not important */ }
    return w;
  }

  function popOut(pane, sess, opts) {
    const q = new URLSearchParams({
      csc: sess.path, t0: sess.t0.toFixed(4), span: sess.span.toFixed(4),
      panel: pane.panel, hp: filtOf(pane, sess).hp, lp: filtOf(pane, sess).lp,
      notch: filtOf(pane, sess).notch,
      theme: BARRY.state.theme,
      // Carry the scope across, or the new window would not be listening.
      link: XF.linkMode,
      // A pop-out is a second screen: it opens with the tab bar put away,
      // because there is only one recording in it.
      chrome: (opts && opts.chrome) || 'notabs',
    });
    if (opts && opts.full) q.set('full', '1');
    const w = window.open(location.origin + '/?' + q.toString() + '#xplore',
                          '_blank',
                          'width=1400,height=900,menubar=no,toolbar=no');
    if (!w) {
      toast('The pop-out was blocked. Allow pop-ups for 127.0.0.1 and try '
            + 'again.', 'err', 8000);
    }
    return w;
  }

  /* ==================================================================
     The pane control strip.

     Everything used to sit on one row: three window fields, seven move
     buttons, the scale, gain, three filter fields, a preset picker, the
     panel's own settings, the colormap, channel presets, read options,
     marks, spikes and two session buttons. That came to about 2500px inside
     a 900px pane, so most of it lived off the right-hand edge behind a
     scrollbar nobody thought to drag.

     What is on the strip now is what you touch while looking at the trace:
     the window, the scale, the gain. Everything else is behind a button that
     carries its own current value -- "Filter 1-70 Hz +60" rather than three
     empty-looking number boxes. Nothing is hidden; the settings are one click
     away and the strip still states them.
     ================================================================== */

  /* One popover at a time, so opening a second closes the first. */
  let openMenu = null;

  function closeMenu() {
    if (!openMenu) return;
    if (openMenu.button) openMenu.button.classList.remove('active');
    openMenu.node.remove();
    document.removeEventListener('mousedown', openMenu.away, true);
    document.removeEventListener('keydown', openMenu.esc, true);
    window.removeEventListener('resize', closeMenu);
    openMenu = null;
  }

  /* A button that opens a panel of controls.

     `build` runs on every open, so the panel reflects the session as it is
     now rather than as it was when the strip was drawn.

     The popover is fixed-positioned and parented to <body>, not to the strip:
     the strip is an overflow:auto scroller, so a child popover would be
     clipped by it and would slide away from its own button. */
  /* Open `build`'s panel against `btn`, or close it if it is the one open.
     The strip's menus and the pane head's "what this shows" chip both come
     through here, so they open, place and close the same way. */
  function togglePop(btn, build, extraClass) {
    const wasMine = openMenu && openMenu.button === btn;
    closeMenu();
    if (wasMine) return;              // a second click closes it

    const node = el('div', { class: 'ctl-pop' + (extraClass ? ' ' + extraClass : '') },
                    [build()]);
    document.body.appendChild(node);
    btn.classList.add('active');

    const r = btn.getBoundingClientRect();
    const w = node.offsetWidth;
    node.style.left = Math.max(8, Math.min(
      r.left, window.innerWidth - w - 8)) + 'px';
    // Flip above the button when there is no room below it.
    const h = node.offsetHeight;
    node.style.top = (r.bottom + 6 + h > window.innerHeight && r.top > h + 12)
      ? (r.top - h - 6) + 'px'
      : (r.bottom + 6) + 'px';

    // The button as it is now: repaintMenu can move the panel onto
    // the one that replaced it.
    const away = (ev) => {
      const b = openMenu && openMenu.button;
      if (!node.contains(ev.target) && !(b && b.contains(ev.target))) closeMenu();
    };
    const esc = (ev) => { if (ev.key === 'Escape') closeMenu(); };
    openMenu = { node, button: btn, away, esc, build };
    setTimeout(() => {
      document.addEventListener('mousedown', away, true);
      document.addEventListener('keydown', esc, true);
      window.addEventListener('resize', closeMenu);
    }, 0);
  }

  function menu(index, name, value, title, build) {
    const btn = el('button', {
      class: 'mini ctl-menu', title: title || '',
      'data-menu': name, 'data-pane': String(index),
      onclick: (e) => {
        e.stopPropagation();
        togglePop(btn, build);
      },
    }, [
      el('span', { class: 'ctl-menu-label', text: name }),
      el('span', { class: 'ctl-menu-value', text: value || '' }),
      el('span', { class: 'ctl-menu-caret', text: '▾' }),
    ]);
    return el('div', { class: 'ctl' }, [btn]);
  }

  /* Update just the value on a menu button.

     The obvious thing is to call refreshControls() after changing a setting,
     which rebuilds the strip -- and that detaches the very button the open
     popover belongs to, leaving the popover floating with no owner and a
     second click on the new button opening a duplicate. Writing the one text
     node instead keeps the strip and the popover intact. */
  function relabelMenu(index, name, value) {
    const box = stripHost(index);
    if (!box) return;
    const node = box.querySelector(
      '.ctl-menu[data-menu="' + name + '"] .ctl-menu-value');
    if (node) node.textContent = value || '';
  }

  /* Rebuild the open panel from its own builder, in place.

     For panels that change shape as you use them. The Marks switch can
     closeMenu() instead, because choosing is the last thing you do to it;
     the Strip panel grows a band, a row of presets and a measure switch
     the moment you pick Band power, so shutting it would hide the very
     controls that choice exists to reach.

     Not refreshControls(): that rebuilds the strip and detaches the button
     this popover belongs to, which is the trap relabelMenu() above exists
     to avoid. Only the panel's contents are replaced; the button, the
     outside-click watcher and the Escape key all stay as they were. */
  function repaintMenu() {
    if (!openMenu || typeof openMenu.build !== 'function') return;
    const node = openMenu.node, btn = openMenu.button;
    /* Not while somebody is typing into it. The band boxes commit on
       change, so rebuilding under a half-typed number would throw the
       number away -- and the read that finished is exactly what would
       land in the middle of typing the next band. */
    const act = document.activeElement;
    if (act && act.tagName === 'INPUT' && node.contains(act)
        && act.type !== 'checkbox' && act.type !== 'radio') return;
    let fresh;
    try { fresh = openMenu.build(); } catch (e) { return; }
    node.textContent = '';
    node.appendChild(fresh);
    /* The strip may have been rebuilt under it -- marking a channel bad
       renders the panes -- and then `btn` is a detached node at 0,0. Find
       the button that took its place, by the name and pane it was built
       for, so the panel stays against it and a click on it still closes. */
    let anchor = btn;
    if (anchor && !anchor.isConnected) {
      const name = anchor.dataset.menu, at = anchor.dataset.pane;
      anchor = Array.from(document.querySelectorAll('.ctl-menu'))
        .find((b) => b.dataset.menu === name && b.dataset.pane === at) || null;
      if (anchor) { anchor.classList.add('active'); openMenu.button = anchor; }
    }
    /* It just changed height. Keep it against its button, by the same
       rule the open used. */
    if (!anchor) return;
    const r = anchor.getBoundingClientRect();
    const h = node.offsetHeight;
    node.style.top = (r.bottom + 6 + h > window.innerHeight && r.top > h + 12)
      ? (r.top - h - 6) + 'px'
      : (r.bottom + 6) + 'px';
  }

  function popRow(title, children) {
    const kids = children.filter(Boolean);
    if (!kids.length) return null;
    return el('div', { class: 'ctl-pop-group' }, [
      title ? el('div', { class: 'ctl-pop-title', text: title }) : null,
      el('div', { class: 'ctl-pop-row' }, kids),
    ].filter(Boolean));
  }

  function popBody(children) {
    return el('div', { class: 'ctl-pop-body' }, children.filter(Boolean));
  }

  const trimNum = (v) => String(Math.round(Number(v) * 100) / 100);

  /* How the filters read on the button: short enough for a strip, complete
     enough that nobody has to open it to check. */
  function filterWord(sess) {
    const bits = [];
    if (sess.hp && sess.lp) {
      bits.push(trimNum(sess.hp) + '–' + trimNum(sess.lp) + ' Hz');
    } else if (sess.lp) bits.push('≤' + trimNum(sess.lp) + ' Hz');
    else if (sess.hp) bits.push('≥' + trimNum(sess.hp) + ' Hz');
    if (sess.notch) bits.push('+' + trimNum(sess.notch));
    return bits.length ? bits.join(' ') : 'off';
  }

  /* Which panels fix their own band and ignore the strip entirely.

     The theta CSD is a measurement of one rhythm, not a view of the
     recording, so it band-passes 4–12 Hz itself and reads nothing from
     here. Saying "300–500 Hz" over a panel that ran 4–12 would be naming a
     filter that did not run — and the two would have composed to an empty
     band if it had, so the panel would have come back blank and correct. */
  const LOCKED_BAND = { theta: [4, 12] };

  function lockedBand(pane) {
    return (pane && LOCKED_BAND[pane.panel]) || null;
  }

  function filterWordFor(pane, sess) {
    const lb = lockedBand(pane);
    if (lb) return trimNum(lb[0]) + '–' + trimNum(lb[1]) + ' Hz locked';
    if (pane && pane.filt) return 'own ' + filterWord(pane.filt);
    return filterWord(sess);
  }

  /* The corners a pane reads with: its own (`pane.filt`), when it has been
     given one in the Filter menu, else the recording's. Every request for
     a pane's samples asks through this, so "this pane only" cannot be
     honoured by the strip and ignored by the read. */
  function filtOf(pane, sess) {
    const f = (pane && pane.filt) || sess || {};
    return { hp: f.hp || 0, lp: f.lp || 0, notch: f.notch || 0 };
  }

  function ctlNum(label, value, step, onchange, title, width) {
    return el('div', { class: 'ctl' }, [
      el('label', { text: label, title: title || '' }),
      el('input', {
        type: 'number', value: String(value), step: String(step),
        title: title || '', style: width ? 'width:' + width : null,
        onchange: (e) => onchange(parseFloat(e.target.value)),
      }),
    ]);
  }

  /* ---------- per-pane controls ---------- */
  /* Set a colour scale, on one pane or on all of them.

     A master strip stands in for every pane, and `masterPane()` only
     returns one when every occupied pane is the same recording in the same
     panel -- so when it is showing, "all of them" is unambiguous and is
     what the strip already promises in its tooltip. Writing one pane's
     `clim` left the other five auto-scaled: six shanks of one H10 came up
     at [-2.71e+4], [-2.04e+4] and [-2.16e+4] while the control said
     "pinned", and a CSD read by colour across those cannot be compared.

     The value also lands on the session, so a pane opened afterwards
     picks up the shared range instead of auto-scaling itself back out of
     line (`climOf`).

     BY KIND OF PANEL. It was one `clim` on the pane and one on the
     session, so a CSD pinned at +-2.8e5 uV/mm2 painted the band-power map
     the same pane was switched to, in dB, at +-2.8e5 -- one flat colour --
     and every other kind of panel on the recording with it. A scale is a
     fact about what is being measured, so each kind keeps its own. */
  function climOf(pane, sess) {
    const k = pane && pane.panel;
    if (!k) return null;
    return ((pane.climBy || {})[k]) || (((sess && sess.climBy) || {})[k]) || null;
  }

  function setClim(index, pane, sess, value) {
    const kind = pane.panel;
    const put = (o) => {
      o.climBy = Object.assign({}, o.climBy || {});
      if (value) o.climBy[kind] = value; else delete o.climBy[kind];
    };
    const all = XF.master >= 0;
    if (!all) {
      put(pane);
      // Un-pinning un-pins: the session's range would otherwise show
      // through the pane's and the control would still read "pinned".
      if (!value && sess) put(sess);
      return;
    }
    for (let i = 0; i < XF.nPanes; i++) {
      const other = XF.panes[i];
      if (other && sessionOf(other) && other.panel === kind) put(other);
    }
    if (sess) put(sess);
  }

  function paneControls(index, pane, sess) {
    const host = el('div', { class: 'pane-ctl' });
    // Prepended after everything else is built -- see the end of this
    // function -- so it lands at the right-hand end of the strip.
    const dur = sess.info.duration_s || 0;
    const num = ctlNum;
    const W = winOf(pane, sess);

    host.appendChild(num('Start s', round(W.t0, 4), 0.1, (v) => {
      setWindow(index, isFinite(v) ? v : 0, W.span);
    }, 'Left edge of the window, in seconds'));

    host.appendChild(num('Span s', round(W.span, 4), 0.1, (v) => {
      setWindow(index, W.t0, isFinite(v) ? v : 10);
    }, 'Width of the visible window, in seconds'));

    host.appendChild(el('div', { class: 'ctl' }, [
      el('label', { text: 'Move' }),
      el('div', { class: 'ctl-group' }, [
        el('button', { class: 'mini', text: '◀',
                       title: 'Back half a window',
                       onclick: () => pan(index, -0.5) }),
        el('button', { class: 'mini', text: '▶',
                       title: 'Forward half a window',
                       onclick: () => pan(index, 0.5) }),
        el('button', { class: 'mini', text: '−', title: 'Zoom out',
                       onclick: () => zoom(index, 1.6) }),
        el('button', { class: 'mini', text: '+', title: 'Zoom in',
                       onclick: () => zoom(index, 1 / 1.6) }),
        // Jump-to-start and jump-to-end used to sit here too. They are
        // one-click shortcuts for something Fit and the minimap already do,
        // and two more buttons cost more strip than they were worth, so they
        // moved into More.
        el('button', { class: 'mini', text: 'Fit', title: 'Whole recording',
                       onclick: () => setWindow(index, 0, dur || 10) }),
      ]),
    ]));

    host.appendChild(scaleControl(index, pane, sess));

    if (pane.panel === 'traces') {
      host.appendChild(el('div', { class: 'ctl' }, [
        el('label', { text: 'Gain' }),
        el('div', { class: 'ctl-group' }, [
          el('button', { class: 'mini', text: '−',
                         onclick: () => setGain(sess, sess.gain / 1.5) }),
          el('input', {
            type: 'number', value: String(round(sess.gain, 3)), step: '0.1', style: 'width:56px',
            onchange: (e) => setGain(sess, parseFloat(e.target.value) || 1),
          }),
          el('button', { class: 'mini', text: '+',
                         onclick: () => setGain(sess, sess.gain * 1.5) }),
        ]),
      ]));
    }

    host.appendChild(el('div', { class: 'ctl-sep' }));

    host.appendChild(menu(index, 'Filter', filterWordFor(pane, sess),
      lockedBand(pane)
        ? 'This panel fixes its own band and ignores these corners — they '
          + 'still apply to every other pane on this recording'
        : 'High-pass, low-pass and notch, plus saved presets',
      () => filterPop(index, sess, pane)));

    if (panelHasOptions(pane)) {
      host.appendChild(menu(index, 'Panel', panelWord(pane, sess),
        'Settings for this panel type', () => panelPop(index, pane, sess)));
    }

    /* Every channel panel, not just traces. It used to appear here for a
       trace pane and as a side column for anything else, so the control
       moved and changed shape when the panel did. */
    if (isChannelPanel(pane.panel)) {
      host.appendChild(menu(index, 'Ch',
        sess.sel.size + '/' + sess.info.channels.length,
        'Which channels are drawn', () => channelPop(index, sess)));
    }

    /* What the overview strip's line is. It belongs with the controls
       rather than on the strip itself: the strip is 40 px tall and a button
       laid over it covers the very envelope it is describing. */
    host.appendChild(menu(index, 'Strip', stripWord(sess),
      'What the line on the overview strip shows — average magnitude, '
      + 'or power in a frequency band you choose',
      () => stripPop(index, sess)));

    host.appendChild(el('div', { class: 'ctl-sep' }));

    const marks = markCounts(sess);
    host.appendChild(menu(index, 'Marks',
      marks.total ? String(marks.total) : 'none',
      marks.total
        ? [marks.bookmark + ' bookmark(s)', marks.event + ' event(s)',
           marks.spike + ' spike(s)',
           marks.draft ? marks.draft + ' draft' : null]
          .filter(Boolean).join(', ')
        : 'Bookmarks, events and spikes appear here',
      () => marksPop(index, sess)));

    /* No spacer before More. There was one on each side of it, so it was
       centred in whatever room the strip had -- floating in the middle of an
       empty stretch, a long way from the controls it belongs with. It is
       one of the controls; it sits with them. */
    host.appendChild(menu(index, 'More', null,
      'Events, spikes, read options, and this recording on disk',
      () => morePop(index, pane, sess)));

    // The one spacer, so the collapse arrow is at the right-hand end of the
    // strip rather than in among the controls.
    host.appendChild(el('div', { class: 'ctl-spacer' }));
    host.appendChild(collapseArrow('strip'));
    return host;
  }

  /* ---------- what the menu buttons open ---------- */

  /* Which filter the Filter menu's corners are editing: the recording's,
     shared by every pane on it, or one pane's own (`pane.filt`).

     Picked from the menu, kept while it is open -- the menu is rebuilt on
     every change (repaintMenu) -- and forgotten when it closes, so it
     opens on the obvious one next time: this pane, if it has its own
     filter and has a strip of its own, else the recording. */
  let filtPick = null;            // { sessId, target: 'all' | pane index }

  function filterTargets(sess) {
    return panesOf(sess).filter((i) => {
      const p = XF.panes[i];
      return p && p.panel !== 'video' && p.panel !== 'tracking';
    });
  }

  function paneLabel(i) {
    const p = XF.panes[i];
    return 'Pane ' + (i + 1) + ' \u00b7 ' + (p ? labelForPanel(p.panel) : '');
  }

  function filterPop(index, sess, pane) {
    const lb = lockedBand(pane);
    // A fresh open (no menu up while this builds) starts from the default.
    if (!openMenu || !filtPick || filtPick.sessId !== sess.id) {
      filtPick = { sessId: sess.id,
                   target: (XF.master < 0 && pane.filt) ? index : 'all' };
    }
    let tgt = filtPick.target;
    if (tgt !== 'all' && !(XF.panes[tgt] && XF.panes[tgt].filt
                           && XF.panes[tgt].sessionId === sess.id)) {
      tgt = filtPick.target = 'all';
    }
    const tp = tgt === 'all' ? null : XF.panes[tgt];
    // The object whose corners these are: the session's or the pane's own.
    const F = tp ? tp.filt : sess;
    const relabel = () => {
      if (XF.master >= 0) {
        relabelMenu(XF.master, 'Filter',
                    filterWordFor(XF.panes[XF.master], sess));
      } else {
        for (const i of panesOf(sess)) {
          relabelMenu(i, 'Filter', filterWordFor(XF.panes[i], sess));
        }
      }
      for (const i of panesOf(sess)) refreshHead(i);
    };
    const bump = (via) => {
      BARRY.activity.log('filter.change', {
        highpass: F.hp, lowpass: F.lp, notch: F.notch, via,
        pane: tp ? tgt : null,
      }, sess);
      if (tp) {
        refreshPane(tgt);
      } else {
        queueSaveState(sess);
        refreshSession(sess);
        publishLink(sess.t0, sess.span, sess);
      }
      relabel();
    };
    const choose = (want) => {
      if (want !== 'all') {
        const p = XF.panes[want];
        if (p && !p.filt) {
          // Starts from the recording's, so choosing it changes nothing on
          // screen until a corner is changed.
          p.filt = { hp: sess.hp || 0, lp: sess.lp || 0, notch: sess.notch || 0 };
          BARRY.activity.log('filter.own', { pane: want, on: true }, sess);
        }
      }
      filtPick = { sessId: sess.id, target: want };
      relabel();
      repaintMenu();
    };
    const giveBack = (i) => {
      const p = XF.panes[i];
      if (!p || !p.filt) return;
      delete p.filt;
      BARRY.activity.log('filter.own', { pane: i, on: false }, sess);
      filtPick = { sessId: sess.id, target: 'all' };
      refreshPane(i);
      relabel();
      repaintMenu();
    };
    const targets = filterTargets(sess);
    const own = targets.filter((i) => XF.panes[i].filt && i !== tgt);
    return popBody([
      /* Above the corners, not under them. A note underneath is one nobody
         reads until after they have typed a number and watched the picture
         not change. */
      !lb ? null : el('div', { class: 'ctl-pop-note warn',
        text: 'This pane is the ' + labelForPanel(pane.panel) + ', and it '
            + 'band-passes ' + trimNum(lb[0]) + '–' + trimNum(lb[1])
            + ' Hz itself — a panel named for a rhythm should be showing '
            + 'that rhythm, whatever else is set. These corners still apply '
            + 'to every other pane on this recording.' }),
      /* Where the corners below go: every pane on this recording, or one
         pane alone -- which then keeps its own filter whatever the others
         are set to, until it is given back. */
      popRow('Applies to', [
        el('select', {
          class: 'filt-target',
          title: 'Every pane on this recording, or one pane on its own',
          onchange: (e) => choose(e.target.value === 'all' ? 'all'
                                                            : +e.target.value),
        }, [el('option', { value: 'all', text: 'Every pane on this recording',
                           selected: tgt === 'all' ? 'selected' : null })]
          .concat(targets.map((i) => el('option', {
            value: String(i),
            text: paneLabel(i) + ' only'
                + (XF.panes[i].filt ? '  (its own filter)' : ''),
            selected: tgt === i ? 'selected' : null,
          })))),
      ]),
      tp ? el('div', { class: 'ctl-pop-note' }, [
        el('span', { text: paneLabel(tgt) + ' has its own filter: these '
                         + 'corners reach it alone, and the recording\u2019s '
                         + 'filter does not. ' }),
        el('button', {
          class: 'mini', text: 'Give it back to the recording\u2019s',
          title: 'This pane follows the recording\u2019s filter again',
          onclick: () => giveBack(tgt),
        }),
      ]) : null,
      !tp && own.length ? el('div', { class: 'ctl-pop-note' },
        own.map((i) => el('div', { class: 'filt-own-line' }, [
          el('span', { text: paneLabel(i) + ' keeps its own, '
                             + filterWord(XF.panes[i].filt) + '. ' }),
          el('button', { class: 'mini', text: 'Give it back',
                         onclick: () => giveBack(i) }),
        ]))) : null,
      popRow('Corners, Hz  (0 = off)', [
        ctlNum('High-pass', F.hp || 0, 0.5, (v) => {
          F.hp = Math.max(0, isFinite(v) ? v : 0); bump('manual');
        }, 'Everything below this is removed', '68px'),
        ctlNum('Low-pass', F.lp || 0, 5, (v) => {
          F.lp = Math.max(0, isFinite(v) ? v : 0); bump('manual');
        }, 'Everything above this is removed', '68px'),
        ctlNum('Notch', F.notch || 0, 10, (v) => {
          F.notch = Math.max(0, isFinite(v) ? v : 0); bump('manual');
        }, 'Mains hum, usually 60 Hz here', '68px'),
      ]),
      popRow('Presets', [
        el('select', {
          onchange: (e) => {
            const pr = XF.presets.filters.find((x) => x.id === e.target.value);
            if (pr) {
              F.hp = +pr.highpass || 0;
              F.lp = +pr.lowpass || 0;
              F.notch = +pr.notch || 0;
              bump(pr.name);
              closeMenu();
            }
            e.target.value = '';
          },
        }, [el('option', { value: '', text: 'apply…' })].concat(
          XF.presets.filters.map((pr) => el('option', {
            value: pr.id,
            text: (pr.label || pr.name) + (pr.builtin ? '' : ' *'),
            title: pr.note || '',
          })))),
        el('button', {
          class: 'mini', text: 'Save these…',
          title: 'Save the current corners as a named preset',
          onclick: () => { closeMenu(); saveFilterPreset(F); },
        }),
        el('button', {
          class: 'mini', text: 'Clear',
          title: 'Turn every filter off',
          onclick: () => {
            F.hp = 0; F.lp = 0; F.notch = 0;
            bump('cleared');
            closeMenu();
          },
        }),
      ]),
      /* Locking a filter to a recording -- shown and disabled.
       *
       * The control is here now because the sentence it is going to make is
       * the point of it: these corners stop being a view setting and become
       * a fact about the recording, which is what lets a figure made six
       * months from now say what it was filtered at.
       *
       * It is disabled rather than absent because half of this feature is
       * worse than none. A lock the strip honours and a figure rebuild or a
       * `?hp=` deep link quietly overrides is not a lock -- it is a lock
       * somebody will trust. There are eight places that set these corners
       * and a server that will render whatever it is asked for; the switch
       * goes live when all nine refuse, not before.
       *
       * `arc-lock`, not `flock` or `locked`: both already mean the
       * FREQUENCY AXIS in this file, and `LOCKED_BAND` above means a panel
       * that fixes its own band. A third meaning of the word would be the
       * kind of naming that makes a file unreadable. */
      popRow('Lock to this recording', [
        el('button', {
          class: 'mini arc-lock off', text: 'Lock these corners',
          disabled: 'disabled',
          title: 'Not built yet (Phase 2). A locked filter will hold '
               + 'against the strip, a figure rebuild, a deep link and the '
               + 'server, so "this recording was read at these corners" is '
               + 'something a figure can state rather than assume.',
        }),
      ]),
    ]);
  }

  function panelHasOptions(pane) {
    return pane.panel === 'csd' || pane.panel === 'spectrogram'
        || pane.panel === 'scalogram' || isImagePanel(pane.panel);
  }

  /* The button's own label: the setting most likely to be wrong. */
  function panelWord(pane, sess) {
    if (pane.panel === 'spectrogram' || pane.panel === 'scalogram') {
      const n = (pane.tfChannels && pane.tfChannels.length) || 1;
      const fb = fBand(pane, sess);
      const band = trimNum(fb.fmin) + '–' + trimNum(fb.fmax);
      return n > 1 ? n + ' ch  ' + band : band;
    }
    if (pane.panel === 'bandpower') {
      const b = bandSet(pane);
      return trimNum(b.lo) + '–' + trimNum(b.hi) + '  /' + trimNum(b.step);
    }
    if (pane.panel === 'csd') return trimNum(sess.spacing) + ' µm';
    if (pane.panel === 'theta') {
      const s = thetaSmooth(pane);
      return trimNum(sess.spacing) + ' µm  ·  '
           + (s > 0 ? 'σ' + trimNum(s) : 'no smoothing');
    }
    return pane.cmap || 'jet';
  }

  function panelPop(index, pane, sess) {
    const rows = [];

    /* Both CSD panels take the probe geometry, because both are the same
       second spatial derivative -- the theta one just takes it of the
       4-12 Hz band. The spacing lives on the SESSION, not the pane: it
       describes the probe, so a CSD and a theta CSD of the same recording
       cannot be drawn at two different spacings and both be right. */
    if (pane.panel === 'csd' || pane.panel === 'theta') {
      rows.push(popRow('Geometry', [
        ctlNum('Spacing µm', sess.spacing, 5, (v) => {
          sess.spacing = Math.max(1, isFinite(v) ? v : 50);
          refreshPane(index);
          relabelMenu(index, 'Panel', panelWord(pane, sess));
        }, 'Electrode spacing for the CSD second derivative', '72px'),
      ]));
    }

    if (pane.panel === 'theta') {
      const setSmooth = (v) => {
        pane.thetaSmooth = clamp(isFinite(v) ? v : THETA_SMOOTH_DEFAULT,
                                 0, THETA_SMOOTH_MAX);
        BARRY.activity.log('panel.smooth',
          { panel: 'theta', sigma: pane.thetaSmooth }, sess);
        refreshPane(index);
        relabelMenu(index, 'Panel', panelWord(pane, sess));
        refreshControls(index);
      };
      rows.push(popRow('Smoothing across channels', [
        ctlNum('σ channels', round(thetaSmooth(pane), 2), 0.25, setSmooth,
               'Width of the Gaussian averaged down the channel axis, in '
               + 'channels. 0 draws the raw second derivative.', '72px'),
        /* Three places worth landing on, because the useful range is
           narrow and typing 0.25 at a time to find it is not how anybody
           decides this. Named, not numbered, so the button says what it is
           for rather than what it sets. */
        el('div', { class: 'ctl-seg' },
          [['None', 0, 'The raw second derivative, speckle and all'],
           ['Standard', THETA_SMOOTH_DEFAULT,
            'One channel — icsd’s own default, and what Toothy '
            + 'computes its CSDs with'],
           ['Heavy', 2.5,
            'For a noisy probe, at the price of blurring a thin sink into '
            + 'its neighbours']]
          .map(([name, v, why]) => el('button', {
            class: 'mini' + (Math.abs(thetaSmooth(pane) - v) < 1e-6
                             ? ' on' : ''),
            text: name, title: why,
            onclick: () => setSmooth(v),
          }))),
      ]));
      rows.push(el('div', { class: 'hint',
        text: 'A CSD amplifies whatever is uncorrelated between neighbouring '
            + 'contacts, so one noisy electrode stripes the whole picture. '
            + 'This averages that out down the channel axis — and averages '
            + 'real detail out with it, so a sink narrower than σ is spread '
            + 'into its neighbours. It changes the picture, not the '
            + 'recording; nothing here is saved.' }));
    }

    if (pane.panel === 'spectrogram' || pane.panel === 'scalogram') {
      const multi = !!(pane.tfChannels && pane.tfChannels.length > 1);
      rows.push(popRow('Channels', [
        multi
          ? el('button', {
              class: 'mini', text: pane.tfChannels.length + ' selected',
              title: pane.tfChannels
                .map((i) => (sess.info.channels[i] || {}).label).join(', '),
              onclick: () => { closeMenu(); openTfPicker(index, pane, sess); },
            })
          : el('select', {
              onchange: (e) => {
                pane.channel = +e.target.value;
                pane.tfChannels = [pane.channel];
                BARRY.activity.log('channels.change',
                  { panel: pane.panel, channel: pane.channel }, sess);
                refreshPane(index);
                relabelMenu(index, 'Panel', panelWord(pane, sess));
              },
            }, sess.info.channels.map((c) => el('option', {
              value: String(c.index), text: c.label,
              selected: String(pane.channel != null ? pane.channel : firstSel(sess))
                        === String(c.index) ? 'selected' : null,
            }))),
        el('button', {
          class: 'mini', text: multi ? 'edit…' : 'pick several…',
          title: 'Use several channels for this panel',
          onclick: () => { closeMenu(); openTfPicker(index, pane, sess); },
        }),
        el('div', { class: 'ctl' }, [
          el('label', { text: 'Combine' }),
          el('select', {
            disabled: multi ? null : 'disabled',
            title: multi
              ? 'Average the channels, or stack one spectrogram per channel'
              : 'Only matters with more than one channel',
            onchange: (e) => {
              pane.tfMode = e.target.value;
              BARRY.activity.log('channels.change',
                { panel: pane.panel, mode: pane.tfMode }, sess);
              refreshPane(index);
              relabelMenu(index, 'Panel', panelWord(pane, sess));
            },
          }, [
            el('option', { value: 'stack', text: 'Stack per channel',
              selected: (pane.tfMode || 'stack') === 'stack' ? 'selected' : null }),
            el('option', { value: 'mean', text: 'Average channels',
              selected: pane.tfMode === 'mean' ? 'selected' : null }),
          ]),
        ]),
      ]));

      const band = fBand(pane, sess);
      rows.push(popRow('Analyzed frequency range, Hz', [
        ctlNum('f min', band.fmin, 5, (v) => {
          // isFinite, not `v || 20`: typing 0 used to mean "give me 20".
          setBand(pane, sess, 'fmin',
                  Math.max(0.1, isFinite(v) ? v : band.fmin));
          refreshBand(index, sess);
          relabelMenu(index, 'Panel', panelWord(pane, sess));
        }, 'Lowest frequency the transform is COMPUTED over, Hz. '
         + 'Changing this changes the analysis.', '64px'),
        ctlNum('f max', band.fmax, 50, (v) => {
          setBand(pane, sess, 'fmax',
                  Math.max(1, isFinite(v) ? v : band.fmax));
          refreshBand(index, sess);
          relabelMenu(index, 'Panel', panelWord(pane, sess));
        }, 'Highest frequency the transform is COMPUTED over, Hz. '
         + 'Changing this changes the analysis.', '64px'),
        el('label', {
          class: 'ctl-check',
          title: fLocked(sess)
            ? 'Locked: every spectrogram and scalogram on this recording '
              + 'uses this band, and switching a pane between them keeps it.'
            : 'Unlocked: this pane has its own band. Others are unaffected.',
        }, [
          el('input', {
            type: 'checkbox',
            checked: fLocked(sess) ? 'checked' : null,
            onchange: (e) => {
              sess.flock = !!e.target.checked;
              if (sess.flock) {
                // Adopt what this pane was showing, so ticking the box does
                // not silently move the panel you are looking at.
                sess.fdefault = Object.assign({}, sess.fdefault || {}, {
                  fmin: band.fmin, fmax: band.fmax,
                  fviewMin: band.fviewMin, fviewMax: band.fviewMax,
                });
              }
              queueSaveState(sess);
              BARRY.activity.log('freq.lock', { on: sess.flock }, sess);
              render(); refreshSession(sess);
            },
          }),
          el('span', { text: 'Lock to recording' }),
        ]),
      ]));

      if (pane.panel === 'spectrogram') {
        rows.push(popRow('Transform', [
          el('select', {
            title: 'Which spectrogram to compute.',
            onchange: (e) => {
              sess.stftMode = e.target.value;
              queueSaveState(sess);
              BARRY.activity.log('stft.mode', { mode: sess.stftMode }, sess);
              refreshSession(sess);
            },
          }, [
            el('option', {
              value: 'legacy', text: 'Xplorefinder (as the old tool drew it)',
              title: 'Hamming STFT with the frame set to a tenth of the '
                   + 'window and 98% overlap, scaled 30*log10 of the raw '
                   + 'FFT, full-range colour. This is the old MATLAB output.',
              selected: (sess.stftMode || 'legacy') === 'legacy'
                ? 'selected' : null }),
            el('option', {
              value: 'hires', text: 'High resolution',
              title: 'Frame sized to put many FFT bins inside the band, '
                   + 'power spectral density, colour clipped 40 dB below the '
                   + '99.5th percentile. Better for reading a narrow band.',
              selected: sess.stftMode === 'hires' ? 'selected' : null }),
          ]),
        ]));
      }

      rows.push(popRow(null, [freqViewControl(index, pane, sess)]));
    }

    if (pane.panel === 'bandpower') {
      rows.push(popRow('Bands', [bandControl(index, pane, sess)]));
    }

    if (isImagePanel(pane.panel)) {
      rows.push(popRow('Colormap', [
        el('select', {
          onchange: (e) => {
            pane.cmap = e.target.value;
            BARRY.activity.log('colormap.change',
                               { cmap: pane.cmap, panel: pane.panel }, sess);
            refreshPane(index);
            relabelMenu(index, 'Panel', panelWord(pane, sess));
          },
        }, XF.colormaps.map((c) => el('option', {
          value: c.id, text: c.name, title: c.note || '',
          selected: (pane.cmap || 'jet') === c.id ? 'selected' : null,
        }))),
      ]));
    }

    return popBody(rows);
  }

  function channelPop(index, sess) {
    const st = pickState(sess);
    const apply = (k) => {
      quickSelect(sess, k);
      BARRY.activity.log('channels.change',
        { preset: k, picks: Object.assign({}, st), n: sess.sel.size }, sess);
      render(); refreshSession(sess);
      queueSaveState(sess);
      publishLink(sess.t0, sess.span, sess);
      // Left open, so a second pick can be combined with the first.
      repaintMenu();
    };
    const on = (k) => st.parity === k || st.half === k || (k === 'good' && st.good);
    const pick = (k, label, title) => el('button', {
      class: 'mini pick' + (on(k) ? ' active' : ''), text: label,
      'aria-pressed': String(on(k)), title,
      onclick: () => apply(k),
    });
    return popBody([
      popRow(sess.sel.size + ' of ' + sess.info.channels.length + ' drawn', [
        el('div', { class: 'ctl-group' }, [
          el('button', { class: 'mini', text: 'All', title: 'Every channel, '
                         + 'and every pick below off', onclick: () => apply('all') }),
          el('button', { class: 'mini', text: 'None', onclick: () => apply('none') }),
          el('button', { class: 'mini', text: 'Flip',
                         title: 'Swap what is drawn for what is not',
                         onclick: () => apply('invert') }),
        ]),
      ]),
      /* Picks that combine: Even and 1st half is the even channels of the
         first half. Each is a switch -- press it again to take it off --
         and the two in a pair exclude each other. */
      popRow('Narrow to \u2014 these combine', [
        el('div', { class: 'ctl-group' }, [
          pick('even', 'Even', 'Even channel numbers. Press again to take it off.'),
          pick('odd', 'Odd', 'Odd channel numbers. Press again to take it off.'),
        ]),
        el('div', { class: 'ctl-group' }, [
          pick('first', '1st half', halfTitle(sess, 'first')),
          pick('second', '2nd half', halfTitle(sess, 'second')),
        ]),
        el('div', { class: 'ctl-group' }, [
          pick('good', 'Good', 'Only channels not marked bad'),
        ]),
      ]),
      /* Many at once, typed: "4, 6, 32-56, 59". Clicking sixty rows one
         at a time to mark a dead headstage was the only way before. */
      bulkBadRow(sess),
      /* The list itself, because this is now the only place it is. It
         used to say "toggled on the list beside the trace" -- true for a
         trace pane, where the list is drawn in the plot, and false for a
         raster, where that list was the side column this replaces. */
      chanList(index, sess),
    ]);
  }

  /* Every channel, toggleable, with the bad ones marked.

     Scrolls inside the popover rather than growing it: sixty-four rows at
     full height would run off the screen, and `.ctl-pop` already caps its
     own height. */
  function chanList(index, sess) {
    const box = el('div', { class: 'ctl-chans' });
    for (const c of sess.info.channels) {
      /* `sess.bad` is the live set -- what somebody has marked in this
         session -- and `c.bad` is what the file itself said. The side
         column this replaces used both, and using only one would have
         quietly stopped marking half of them. */
      const isBad = sess.bad.has(c.number) || c.bad;
      box.appendChild(el('label', {
        class: 'ctl-chan' + (sess.sel.has(c.index) ? '' : ' off')
               + (isBad ? ' marked-bad' : ''),
        title: isBad ? 'Channel ' + c.number + ' is marked bad' : '',
      }, [
        el('input', {
          type: 'checkbox',
          checked: sess.sel.has(c.index) ? 'checked' : null,
          onchange: () => {
            if (sess.sel.has(c.index)) sess.sel.delete(c.index);
            else sess.sel.add(c.index);
            // A hand-picked list is no longer what the picks describe.
            sess.chanPick = null;
            BARRY.activity.log('channels.change',
              { one: c.number, n: sess.sel.size }, sess);
            render(); refreshSession(sess);
            queueSaveState(sess);
            publishLink(sess.t0, sess.span, sess);
            // The count at the top of this panel, and the row's own
            // greyed state, are drawn from the selection.
            repaintMenu();
          },
        }),
        el('span', { class: 'cc-n', text: String(c.number) }),
        /* Mark it bad from here.

           The side rail this popover replaced had a toggle on every row,
           and only the selection came across -- so on a voltage, CSD or
           theta pane, where there are no lanes on the plot to click, there
           was no way to mark a channel bad at all. A raster is exactly
           where a dead channel is obvious. */
        el('button', {
          class: 'badbtn' + (isBad ? ' on' : ''),
          text: isBad ? 'bad' : 'ok',
          title: isBad ? c.label + ' is marked bad \u2014 click to clear'
                       : 'Mark ' + c.label + ' bad',
          'aria-label': (isBad ? 'Clear the bad mark on ' : 'Mark bad: ')
                        + c.label,
          onclick: (e) => {
            e.preventDefault();
            e.stopPropagation();
            toggleBad(sess, c.number);
            /* The button said "ok" until the menu was closed and opened
               again: the panes were redrawn and this panel, which is not
               part of them, was not. */
            repaintMenu();
          },
        }),
      ].filter(Boolean)));
    }
    return box;
  }

  function marksPop(index, sess) {
    const marks = markCounts(sess);
    return popBody([
      popRow(marks.total
        ? [marks.bookmark + ' bookmark(s)', marks.event + ' event(s)',
           marks.spike + ' spike(s)',
           marks.draft ? marks.draft + ' draft' : null]
          .filter(Boolean).join(' · ')
        : 'No marks on this recording yet', [
        el('button', {
          class: 'mini', text: 'Browse…',
          title: 'Every mark on this recording — click one to jump there',
          onclick: () => { closeMenu(); openMarks(index, sess); },
        }),
        el('button', {
          class: 'mini' + (XF.placing ? ' active' : ''),
          text: XF.placing ? 'click a spot' : 'Add a bookmark',
          title: 'Arm placement, then click the exact spot you want',
          onclick: () => { closeMenu(); setPlacing(!XF.placing); },
        }),
      ]),
    ]);
  }

  /* ==================================================================
     Layer bands, read-only
     ==================================================================

     StrataScope's layer sheet, shown in ordinary XploreFinder.

     Labelling is a mode: it takes the panes, the keyboard and a second
     window. You do not want to be in it to answer "is this ripple in the
     pyramidal layer" -- but that was the only place the bands were drawn,
     so answering it meant entering a labelling mode in order to look at
     something. The sheet itself is only a channel -> region map, and
     drawing it needs none of the mode: one GET and a wash behind the data.

     Nothing below writes. The only request is the GET, there is no click
     target and no key handler, and the wash is painted into the pane canvas
     rather than laid over it -- so it cannot take a click off the pane
     either. A reader cannot relabel a channel from here by accident, which
     is the whole reason this is separate from the mode rather than a
     read-only flag inside it. */

  /* The strengths are strata.js's, read from it rather than copied. The two
     lists used to be kept in step by hand, which is a rule nothing enforces
     -- and the same recording looking different depending on which way you
     came into it is exactly what a wash setting exists to stop.

     Through a function rather than captured once, because nothing orders
     these two files: this one can be evaluated before strata.js has run.
     The fallback carries 'off' alone -- with strata.js absent there is no
     overlay to set a strength for. */
  const LAYER_WASH_NONE = [{ id: 'off', name: 'Off', alpha: 0,
                             why: 'No bands at all' }];

  function layerWashes() {
    const w = BARRY.strata && BARRY.strata.washes;
    return (w && w.length) ? w : LAYER_WASH_NONE;
  }

  function layerWash(sess) {
    const got = sess && sess.layerWash;
    return layerWashes().some((w) => w.id === got) ? got : 'off';
  }

  function layerWashAlpha(sess) {
    const w = layerWashes().find((x) => x.id === layerWash(sess));
    return w ? w.alpha : 0;
  }

  /* PER PANEL, not per window (2026-10-22: "it shows up on EVERY support
     panel. Make it so it's per panel"). A pane's own choice (`pane.layerWash`,
     set from its own More menu) wins; a pane that has not chosen follows
     what is driving the labelling -- StrataScope open in this window, or
     the labelling window this one follows -- as every pane did before. A
     pane switched Off stays off whatever the labelling does. */
  function paneLayerWash(pane, sess) {
    const own = pane && pane.layerWash;
    if (own) return layerWashes().some((w) => w.id === own) ? own : 'off';
    const st = BARRY.strata;
    if (st && st.active) {
      let id = null;
      try { id = typeof st.washId === 'function' ? st.washId() : null; }
      catch (e) { id = null; }
      return id || 'faint';
    }
    if (sess && sess._strataFromLink) return layerWash(sess);
    return 'off';
  }

  function paneLayerAlpha(pane, sess) {
    const w = layerWashes().find((x) => x.id === paneLayerWash(pane, sess));
    return w ? w.alpha : 0;
  }

  /* The pane whose canvas is being painted, for the overlay hook below:
     set around each call into it (drawPane, drawOverlayMarks). */
  let layerPaneNow = null;

  /* What strength to come on at: whatever the labelling mode is set to,
     when it will say.

     Read at the moment the switch is flipped rather than on every repaint.
     Somebody who turned the wash down while labelling should not get it
     blazing here -- and having turned it down HERE afterwards, should not
     have the mode put it back on the next frame.

     strata.js keeps `wash` private today, so this falls through to the same
     'faint' it starts at. Both ends of the try are deliberate: this is a
     courtesy read of another module's state and must never be the reason a
     menu fails to open. */
  function strataWashId() {
    const s = BARRY.strata;
    let got = null;
    try {
      got = s && (typeof s.washId === 'function' ? s.washId()
                  : ((s.state || {}).wash || null));
    } catch (e) { got = null; }
    return layerWashes().some((w) => w.id === got && w.id !== 'off')
      ? got : 'faint';
  }

  /* One lookup per recording per window, remembered including the answer
     "there isn't one".

     The control has to be able to say "no layer sheet for this recording"
     instead of offering a switch that turns on and shows nothing, and it
     has to say it without a round trip every time the menu opens. A real
     failure is deliberately NOT cached: "we could not ask" and "there is
     nothing to ask about" look identical on the canvas, so they are kept
     apart here and said differently in the note. */
  const layerCache = new Map();   // gid -> {state, sheet, error}
  const layerAsking = new Map();  // gid -> promise, so a burst asks once

  function layerLook(gid) {
    if (!gid) return Promise.resolve({ state: 'nogid' });
    if (layerCache.has(gid)) return Promise.resolve(layerCache.get(gid));
    if (layerAsking.has(gid)) return layerAsking.get(gid);
    const p = api('/api/layers/' + encodeURIComponent(gid)).then((r) => {
      const sh = (r && r.sheet) || null;
      const labels = (sh && sh.labels) || {};
      /* A sheet with no channel labelled is a row somebody's scan made, not
         something to look at: offering the switch for it would turn on and
         draw nothing, which is the failure this is meant to avoid. */
      const got = (sh && Object.keys(labels).length)
        ? { state: 'ready',
            sheet: { gid, labels, regions: (sh.regions || []) } }
        : { state: 'blank' };
      layerCache.set(gid, got);
      return got;
    }).catch((e) => {
      const msg = (e && e.message) || 'unknown error';
      // The route's own answer for a recording nobody has labelled.
      const none = /no layer sheet/i.test(msg);
      const got = none ? { state: 'none' } : { state: 'error', error: msg };
      if (none) layerCache.set(gid, got);
      return got;
    }).then((got) => { layerAsking.delete(gid); return got; });
    layerAsking.set(gid, p);
    return p;
  }

  /* Which layer a lane-less panel is showing.

     Works from whichever sheet this window has: the read-only look's
     `layerView`, or `strata` while the labelling mode is open -- so the
     chip appears on the same panels either way rather than depending on
     which door you came in by.

     Drawn with its own backing, because these panels put frequency labels
     down both edges and a chip without one would sit in the middle of
     them. */
  function layerSheetOf(sess) {
    return (sess && (sess.layerView || sess.strata)) || null;
  }

  function layerInfoOn(sess) {
    // The pane being painted decides, when there is one (paneLayerWash).
    if (layerPaneNow) return paneLayerAlpha(layerPaneNow, sess) > 0;
    if (sess && sess.layerView) return layerWashAlpha(sess) > 0;
    // The labelling mode's own setting, when that is what is driving.
    try {
      const s = BARRY.strata;
      return !!(s && s.active && (!s.washId || s.washId() !== 'off'));
    } catch (e) { return false; }
  }

  function drawLayerTag(ctx, sess, res, x0, plotW, y0, plotH) {
    const view = layerSheetOf(sess);
    if (!view || !view.labels || !layerInfoOn(sess)) return;
    const ch = res && res.channel;
    if (!ch || typeof ch.number !== 'number') return;
    const id = view.labels[String(ch.number)];
    if (!id) return;
    const reg = (view.regions || []).find((r) => r.id === id);
    if (!reg) return;
    const text = (ch.label || ('CSC' + ch.number)) + '  \u00b7  '
               + reg.name;
    ctx.save();
    ctx.font = '10px ' + MONO;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    const padX = 5, sw = 8, gap = 5, boxH = 16;
    const tw = ctx.measureText(text).width;
    const boxW = Math.min(padX * 2 + sw + gap + tw, Math.max(20, plotW - 8));
    const x = x0 + 5, y = y0 + 5;
    ctx.fillStyle = 'rgba(0,0,0,0.72)';
    ctx.fillRect(x, y, boxW, boxH);
    ctx.fillStyle = reg.color;
    ctx.fillRect(x + padX, y + (boxH - sw) / 2, sw, sw);
    ctx.fillStyle = 'rgba(255,255,255,0.96)';
    ctx.fillText(text, x + padX + sw + gap, y + boxH / 2 + 0.5);
    ctx.restore();
  }

  /* How the bands reach an image panel.

     The overlay slot on a raster is BARRY.strata.draw, called at the top of
     drawOverlayMarks -- already gated on sess.strata, and already run
     before the event, bookmark and curation marks, which is the ordering a
     backdrop needs. Wrapping it puts the read-only bands in the same slot
     in the same order, with no second call site in the panel-drawing code.

     The wrapper no longer paints anything itself. It decides WHETHER to
     paint -- this window is not labelling, the look is switched on, this
     canvas has not had its turn -- and then calls the same painter the
     labelling mode uses, at the strength this view is set to. Everything
     about which lane is which channel, and whether the lanes are channels
     at all, is that painter's to decide, and there is now one answer to it.

     Installed the first time somebody turns the bands on rather than at
     load, so a window that never uses this leaves the labelling mode's
     function exactly as it found it. */
  let layerHooked = false;

  function installLayerHook() {
    if (layerHooked || !BARRY.strata || !BARRY.strata.draw) return;
    layerHooked = true;
    const real = BARRY.strata.draw;
    BARRY.strata.draw = function (ctx, s, win, x0, plotW, y0, plotH,
                                  P, panelRes, opts) {
      /* A panel that reports no channel rows has no lanes to band. It can
         still say which layer its one channel is in, and that is worth as
         much on a spectrogram as a band is on the traces. Ahead of the
         labelling-mode branch below rather than after it, because it
         applies to both: the chip is the same answer either way, and the
         painter that branch delegates to draws nothing here anyway. */
      if (ctx && panelRes && !(Array.isArray(panelRes.rows)
                               && panelRes.rows.length)) {
        drawLayerTag(ctx, s, panelRes, x0, plotW, y0, plotH);
        return;
      }
      // While the mode is open it owns the overlay -- except on a pane
      // switched off in its own menu.
      if (BARRY.strata.active) {
        if (layerPaneNow && paneLayerWash(layerPaneNow, s) === 'off') return;
        return real.call(BARRY.strata, ctx, s, win, x0, plotW, y0, plotH,
                         P, panelRes, opts);
      }
      if (!s || !s.layerView || !ctx) return;
      /* A traces pane paints its own bands early, under the marks, and then
         reaches this same function again at the end of that pass -- after
         them. Without the stamp the wash would land back on top of the very
         marks it is meant to sit behind. */
      if (ctx.canvas && ctx.canvas.__layerBandsDrawn) return;
      const a = layerPaneNow ? paneLayerAlpha(layerPaneNow, s) : layerWashAlpha(s);
      if (a <= 0) return;
      return real.call(BARRY.strata, ctx, s, win, x0, plotW, y0, plotH,
                       P, panelRes, { alpha: a });
    };
  }

  /* Repaint what is loaded rather than refetch it. A wash changes nothing
     about the samples or the rendered raster, and a 64-channel panel is
     half a second to two and a half seconds of server work to get the same
     picture back. */
  function repaintLayers(sess) {
    XF.panes.forEach((p, i) => {
      if (p && p.sessionId === sess.id) redrawGeometry(i);
    });
  }

  function setLayerWash(index, sess, id) {
    const gid = (sess.identity || {}).gid;
    // This pane's, not the window's (paneLayerWash).
    const pane = XF.panes[index];
    if (pane) pane.layerWash = id;
    // Off has to reach the painter too (StrataScope's own bands go through it).
    installLayerHook();
    const anyOn = XF.panes.some((p) => p && p.sessionId === sess.id
                                       && p.layerWash && p.layerWash !== 'off');
    if (id === 'off') {
      /* The sheet stays loaded while another pane of this recording, or
         the labelling this window follows, still shows it. */
      if (!anyOn && !sess._strataFromLink) {
        sess.layerWash = 'off';
        delete sess.layerView;
        /* Only ours to remove. While the labelling mode is open sess.strata
           is its flag, and deleting it there blanks the overlay it is in
           the middle of drawing. */
        if (!(BARRY.strata && BARRY.strata.active)) delete sess.strata;
      }
    } else {
      const got = layerCache.get(gid);
      // Nothing to show: leave the switch off rather than on and blank.
      if (!got || got.state !== 'ready') {
        if (pane) pane.layerWash = 'off';
        return;
      }
      if (!sess._strataFromLink) sess.layerWash = id;
      sess.layerView = got.sheet;
      /* The same object shape strata.js sets (strata.js:144), because the
         image-panel overlay is gated on this flag and nothing else. */
      if (!(BARRY.strata && BARRY.strata.active)) {
        sess.strata = { gid, labels: got.sheet.labels,
                        regions: got.sheet.regions };
      }
      installLayerHook();
    }
    BARRY.activity.log('display.layers', { wash: id, pane: index,
                                           gid: gid || null }, sess);
    repaintLayers(sess);
  }

  /* The switch itself.

     A live group rather than a row built once: whether this recording has a
     layer sheet is a request, and a menu opened before it lands should say
     it is checking and then say what it found, rather than offer a switch
     that might be a lie. */
  function layerGroup(index, sess, choose) {
    const gid = (sess.identity || {}).gid;
    const row = el('div', { class: 'ctl-pop-row' });
    const note = el('p', { class: 'ctl-pop-note' });
    const legend = el('div', { class: 'layer-legend' });

    const fill = (got) => {
      row.textContent = '';
      legend.textContent = '';
      note.classList.remove('warn');
      const st = (got && got.state) || 'loading';

      if (st === 'ready') {
        const pn = XF.panes[index];
        const on = paneLayerWash(pn, sess) !== 'off';
        row.appendChild(el('label', {
          class: 'toggle sm' + (on ? ' on' : ''),
          title: 'Draw the layer sheet behind the data. Viewing only \u2014 '
               + 'labelling is StrataScope.',
        }, [
          el('input', {
            id: 'layerBandsOn', type: 'checkbox',
            checked: on ? 'checked' : null,
            onchange: (e) => {
              setLayerWash(index, sess,
                           e.target.checked ? strataWashId() : 'off');
              closeMenu();
            },
          }),
          el('span', { text: 'Show layer bands on this panel' }),
        ]));
        if (on) {
          row.appendChild(choose(paneLayerWash(pn, sess),
            layerWashes().filter((w) => w.id !== 'off'),
            (v) => { setLayerWash(index, sess, v); closeMenu(); }));
        }
        const n = Object.keys(got.sheet.labels).length;
        const total = (sess.info.channels || []).length;
        note.textContent = on
          ? 'On for this panel, behind its data; each panel has its own '
            + 'switch. Read-only: clicking a band does nothing and nothing '
            + 'here is ever saved. Labelling is StrataScope, from the ToolKit.'
          : n + ' of ' + total + ' channels are labelled on this recording. '
            + 'The bands draw behind this panel\u2019s data when it is on; '
            + 'each panel has its own switch.';
        /* The key only while the bands are on. It names colours that are on
           screen; with the bands off it is a list of regions next to
           nothing, and on a sheet using eleven of the vocabulary it is the
           tallest thing in the menu. */
        const seen = on ? new Set(Object.values(got.sheet.labels)) : new Set();
        for (const r of (got.sheet.regions || [])) {
          if (!seen.has(r.id)) continue;
          legend.appendChild(el('span', { class: 'layer-key',
                                          title: r.note || '' }, [
            el('i', { style: 'background:' + r.color }),
            el('span', { text: r.name }),
          ]));
        }
      } else if (st === 'loading') {
        note.textContent = 'Checking whether this recording has a layer '
                         + 'sheet\u2026';
      } else if (st === 'nogid') {
        note.textContent = 'This recording is not in the registry, so there '
                         + 'is no layer sheet to look up. Scan it in, then '
                         + 'label it in StrataScope.';
      } else if (st === 'error') {
        note.classList.add('warn');
        /* Said out loud, because a failed read and an unlabelled recording
           both come out as a blank pane -- and the second is a fact about
           the recording while the first is a fact about this window. */
        note.textContent = 'Could not read the layer sheet: ' + got.error
                         + '. No bands are drawn \u2014 that is not "no '
                         + 'layers", it is "could not ask".';
      } else {
        note.textContent = st === 'blank'
          ? 'This recording has a layer sheet, but no channel in it is '
            + 'labelled yet, so there is nothing to draw. Label it in '
            + 'StrataScope, from the ToolKit.'
          : 'No layer sheet for this recording. Label one in StrataScope, '
            + 'from the ToolKit, and the bands turn up here.';
      }
    };

    fill(layerCache.get(gid) || { state: gid ? 'loading' : 'nogid' });
    // The menu can be closed and rebuilt while this is in flight; writing
    // into a detached node is harmless, and the next open reads the cache.
    if (gid && !layerCache.has(gid)) layerLook(gid).then(fill);

    return el('div', { class: 'ctl-pop-group', id: 'layerGroup' }, [
      el('div', { class: 'ctl-pop-title',
                  text: 'Layers \u2014 StrataScope bands, read-only' }),
      row, note, legend,
    ]);
  }

  function morePop(index, pane, sess) {
    const rows = [];

    /* A little segmented chooser. Three of these would otherwise be three
       different shapes of control doing one job. */
    const choose = (value, options, onpick) => el('div', { class: 'ctl-seg' },
      options.map((o) => el('button', {
        class: 'mini' + (value === o.id ? ' on' : ''),
        text: o.name, title: o.why,
        onclick: () => { if (value !== o.id) onpick(o.id); },
      })));

    /* What this pane shows (2026-10-20): the view changes live here, per
       pane, rather than as a picker on every pane's head. */
    rows.push(popRow('Shows', [
      el('div', { class: 'ctl-seg wrap' }, panelChoices(sess).map((o) =>
        el('button', {
          class: 'mini' + (pane.panel === o.id ? ' on' : ''), text: o.name,
          onclick: () => { closeMenu(); changePanel(index, o.id); },
        }))),
    ]));
    /* And whether this pane has the overview strip under it -- the
       amplitude or band-power line through the whole recording. With two
       or more up there is one strip, at the bottom (placeGlobalStrip). */
    /* The overview strip, for this window -- with any number of panes, in
       the main window and in a support window alike (2026-10-22: "no way
       to hide the overview strip on the support panel"). One switch for
       the window: with two or more panes there is one strip anyway. */
    rows.push(popRow('Overview strip', [
      choose(XF.chrome.overview ? 'on' : 'off', [
        { id: 'on', name: 'Shown', why: XF.nPanes > 1
          ? 'One strip across the bottom, for the pane you last clicked'
          : 'The line through the whole recording, under the pane' },
        { id: 'off', name: 'Hidden', why: 'No overview strip in this window; '
                                          + 'nothing is lost, and View brings it back' },
      ], (v) => {
        closeMenu();
        if ((v === 'on') !== XF.chrome.overview) toggleChrome('overview');
      }),
    ]));

    rows.push(popRow('Marks \u2014 bookmarks, events, spikes', [
      choose(marksView(sess), [
        { id: 'show', name: 'Show', why: 'Drawn normally' },
        { id: 'dim', name: 'Faded',
          why: 'Drawn faintly \u2014 still there to find, out of the way of '
             + 'the trace' },
        { id: 'hide', name: 'Hidden',
          why: 'Not drawn at all. Nothing is deleted; they come back when '
             + 'you turn this off' },
      ], (v) => {
        sess.marksView = v;
        BARRY.activity.log('display.marksView', { mode: v }, sess);
        publishFacts(sess);
        queueSaveState(sess);
        render();
        refreshAll();
        // Faded keeps the menu open: its slider is the next thing to touch.
        if (v === 'dim') repaintMenu(); else closeMenu();
      }),
      /* How faint, when Faded: a slider and no numbers, fainter to the
         left. Drawn live while it moves (a repaint, not a re-read); kept
         and shared when it is let go. */
      marksView(sess) === 'dim' ? el('label', { class: 'marks-fade-wrap',
        title: 'How faint faded marks are drawn' }, [
        el('span', { class: 'marks-fade-end', text: 'Fainter' }),
        el('input', {
          type: 'range', class: 'scale-slider marks-fade',
          min: String(MARKS_FADE_MIN), max: String(MARKS_FADE_MAX), step: '0.05',
          value: String(marksFade(sess)),
          'aria-label': 'How faint faded marks are. Left is fainter, right is '
                        + 'stronger',
          'aria-valuetext': marksFade(sess) < 0.35 ? 'faint'
            : (marksFade(sess) < 0.65 ? 'medium' : 'strong'),
          oninput: (e) => {
            sess.marksFade = clampFade(Number(e.target.value));
            e.target.setAttribute('aria-valuetext', sess.marksFade < 0.35
              ? 'faint' : (sess.marksFade < 0.65 ? 'medium' : 'strong'));
            repaintLayers(sess);
          },
          onchange: () => {
            BARRY.activity.log('display.marksFade', { alpha: sess.marksFade }, sess);
            try { BARRY.prefs.set('marks_fade', sess.marksFade); }
            catch (err) { /* this session only */ }
            publishFacts(sess);
            queueSaveState(sess);
          },
        }),
        el('span', { class: 'marks-fade-end', text: 'Stronger' }),
      ]) : null,
    ]));
    /* The disclaimer. A mark you cannot see is indistinguishable from a mark
       that is not there, and that is how somebody concludes a recording has
       no events in it. */
    rows.push(el('p', { class: 'ctl-pop-note' + (marksView(sess) === 'show'
                                                 ? '' : ' warn'),
      text: marksView(sess) === 'show'
        ? 'Nothing is hidden. Bookmarks, events and spikes are all drawn.'
        : (marksView(sess) === 'hide'
            ? 'Marks are HIDDEN. Nothing has been deleted and the counts are '
              + 'unchanged \u2014 but this recording will look as though it '
              + 'has no events in it. The pane header says so while this is on.'
            : 'Marks are FADED. They are all still there, and still in the '
              + 'counts \u2014 just quiet enough to be missed. The slider sets '
              + 'how faint.') }));

    /* Under Marks, because it is the same kind of switch: what this pane
       draws over the data rather than what the data is. */
    rows.push(layerGroup(index, sess, choose));

    rows.push(popRow(sess.events.length
      ? 'Events \u2014 ' + sess.events.length + ' loaded'
      : 'Events \u2014 none loaded', [
      el('button', {
        class: 'mini', text: 'Classes\u2026',
        title: 'Names, colors and visibility for each kind of event',
        onclick: () => { closeMenu(); openEvents(index, sess); },
      }),
      el('button', {
        class: 'mini', text: 'Import\u2026',
        title: 'Bring events in, from the Event Bank or from a file',
        onclick: () => { closeMenu(); chooseImport(index, sess); },
      }),
      el('button', {
        class: 'mini', text: 'Export\u2026',
        title: 'Send events out, to the Event Bank or to a file',
        onclick: () => { closeMenu(); chooseExport(index, sess); },
      }),
    ]));

    rows.push(popRow(sess.spikeDraft
      ? 'Spikes \u2014 ' + sess.spikeDraft.events.length + ' in a draft'
      : (sess.spikeSets.length
         ? 'Spikes \u2014 ' + sess.spikeSets.length + ' set(s)'
         : 'Spikes \u2014 none detected yet'), [
      el('button', {
        class: 'mini' + (sess.spikeDraft ? ' draft-chip' : ''),
        text: 'Threshold detector\u2026',
        title: 'Threshold spike labeling',
        onclick: () => { closeMenu(); openSpikes(index, sess); },
      }),
    ]));

    // Neuralynx polarity is inverted by lab convention, and switchable.
    // There was an "Even channels only" here too: it read half the files,
    // and picking the even channels is what the Ch menu's Even does without
    // reading any less. Removed 2026-10.
    if (sess.info.source === 'ncs') {
      rows.push(popRow('Read as', [
        el('label', {
          class: 'toggle sm' + (sess.invert ? ' on' : ''),
          title: 'Lab convention: raw Neuralynx polarity is flipped',
        }, [
          el('input', {
            type: 'checkbox', checked: sess.invert ? 'checked' : null,
            onchange: (e) => {
              sess.invert = e.target.checked;
              BARRY.activity.log('read.invert', { invert: sess.invert }, sess);
              closeMenu();
              // This decides what the samples mean, so every window
              // reading this file needs it.
              publishFacts(sess);
              queueSaveState(sess);
              reopenSameView(sess);
            },
          }),
          el('span', { text: 'Invert polarity' }),
        ]),
      ]));
      rows.push(el('p', { class: 'ctl-pop-note',
        text: 'This reopens the recording, because it changes what gets '
            + 'read off disk.' }));
    }

    rows.push(popRow('Jump', [
      el('button', {
        class: 'mini', text: '⏮  To the start',
        onclick: () => {
          const span = winOf(pane, sess).span;
          closeMenu();
          setWindow(index, 0, span);
        },
      }),
      el('button', {
        class: 'mini', text: '⏭  To the end',
        onclick: () => {
          const span = winOf(pane, sess).span;
          closeMenu();
          setWindow(index, Math.max(0, (sess.info.duration_s || 0) - span),
                    span);
        },
      }),
    ]));

    rows.push(popRow('This recording', [
      el('button', {
        class: 'mini', text: 'Show in folder',
        onclick: () => {
          closeMenu();
          apiPost('/api/reveal', { path: sess.path }).catch(() => {});
        },
      }),
      el('button', {
        class: 'mini', text: 'Figure builder…',
        title: 'Open the figure builder with this session',
        onclick: () => { closeMenu(); BARRY.figure.open(XF, sess); },
      }),
    ]));

    return popBody(rows);
  }

  function openTfPicker(index, pane, sess) {
    const chosen = new Set(
      (pane.tfChannels && pane.tfChannels.length)
        ? pane.tfChannels
        : [pane.channel != null ? pane.channel : firstSel(sess)]);

    const build = () => {
      const list = el('div', {
        style: 'display:grid;grid-template-columns:repeat(auto-fill,minmax(88px,1fr));'
             + 'gap:4px;max-height:340px;overflow-y:auto',
      });
      for (const c of sess.info.channels) {
        const bad = sess.bad.has(c.number) || c.bad;
        list.appendChild(el('label', {
          class: 'ch-row' + (bad ? ' marked-bad' : ''),
          style: 'padding:3px 6px',
        }, [
          el('input', {
            type: 'checkbox', checked: chosen.has(c.index) ? 'checked' : null,
            onchange: (e) => {
              if (e.target.checked) chosen.add(c.index); else chosen.delete(c.index);
              count.textContent = chosen.size + ' selected';
            },
          }),
          el('span', { text: c.label }),
        ]));
      }
      return list;
    };

    /* Every Nth electrode down the shank, skipping ones marked bad so a dead
       channel does not silently shift the spacing. */
    const stride = (n) => {
      chosen.clear();
      const good = sess.info.channels.filter(
        (c) => !sess.bad.has(c.number) && !c.bad);
      good.forEach((c, i) => { if (i % n === 0) chosen.add(c.index); });
    };

    /* Parity of the CSC number itself -- on this rig the probe sits on the
       even channels, so "odd" is usually the reference set. */
    const parity = (want) => {
      chosen.clear();
      sess.info.channels.forEach((c) => {
        if (c.number % 2 === want) chosen.add(c.index);
      });
    };

    const count = el('span', { class: 'stat-chip', text: chosen.size + ' selected' });
    let listNode = build();

    const quick = (label, fn) => el('button', {
      class: 'mini', text: label,
      onclick: () => {
        fn();
        const fresh = build();
        listNode.replaceWith(fresh);
        listNode = fresh;
        count.textContent = chosen.size + ' selected';
      },
    });

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: 'Channels for this ' + pane.panel }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x',
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>',
          onclick: closeModal }),
      ]),
      el('div', { class: 'mb' }, [
        el('div', { class: 'chip-row', style: 'margin-bottom:10px' }, [
          count,
          quick('All', () => sess.info.channels.forEach((c) => chosen.add(c.index))),
          quick('None', () => chosen.clear()),
          quick('Every 2', () => stride(2)),
          quick('Every 4', () => stride(4)),
          quick('Every 8', () => stride(8)),
          quick('Odd', () => parity(1)),
          quick('Even', () => parity(0)),
          quick('Session selection', () => {
            chosen.clear(); sess.sel.forEach((i) => chosen.add(i));
          }),
          quick('Good only', () => {
            chosen.clear();
            sess.info.channels.forEach((c) => {
              if (!sess.bad.has(c.number) && !c.bad) chosen.add(c.index);
            });
          }),
        ]),
        listNode,
        el('p', { style: 'margin-top:10px;font-size:11.5px;color:var(--text-3);line-height:1.6',
          text: 'Average pools power across the chosen channels, which pulls a weak '
              + 'rhythm out of the noise. Stack draws one spectrogram per channel, so '
              + 'laminar differences stay visible.' }),
      ]),
      el('div', { class: 'mf' }, [
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn ghost', text: 'Cancel', onclick: closeModal }),
        el('button', {
          class: 'btn', text: 'Use these',
          onclick: () => {
            const arr = Array.from(chosen).sort((a, b) => a - b);
            if (!arr.length) { toast('Pick at least one channel.', 'err'); return; }
            pane.tfChannels = arr;
            pane.channel = arr[0];
            // Choosing several channels means "show me these", so stack them.
            // Averaging is a deliberate choice, not a default.
            if (arr.length > 1 && !pane.tfMode) pane.tfMode = 'stack';
            BARRY.activity.log('channels.change', {
              panel: pane.panel, n: arr.length, mode: pane.tfMode || 'mean',
            }, sess);
            closeModal(); render(); refreshPane(index);
          },
        }),
      ]),
    ]));
  }

  /* ---------- bookmarks ---------- */
  /* What a bookmark may be.

     Fixed hex rather than theme tokens: somebody who marks the seizure red
     means red, and a colour that changed with the theme would stop meaning
     what they chose. These are the same values the curation vocabularies
     use, which were picked to stay legible on both the dark and the light
     grounds. `null` is the theme accent -- the default, and what every
     bookmark saved before this looks like. */
  const BM_COLORS = [
    { id: null, name: 'Default', hex: null },
    { id: 'red', name: 'Red', hex: '#dc2626' },
    { id: 'amber', name: 'Amber', hex: '#E5A823' },
    { id: 'green', name: 'Green', hex: '#2f9e6e' },
    { id: 'blue', name: 'Blue', hex: '#3b82f6' },
    { id: 'violet', name: 'Violet', hex: '#8b5cf6' },
    { id: 'pink', name: 'Pink', hex: '#ec4899' },
  ];

  /* The colour to draw a bookmark in. One place, so the three canvases and
     the Marks list cannot disagree about it. */
  function bmColor(bm, P) {
    return (bm && bm.color) || P.accent;
  }

  /* Name and colour in one dialog.

     It replaced a bare askPath for the name. Asking for the colour in a
     second prompt after the first would be two dialogs to place one mark,
     and picking the colour is most of the point. */
  function bookmarkDialog(t, existing) {
    return new Promise((resolve) => {
      let color = (existing && existing.color) || null;
      const name = el('input', {
        type: 'text', class: 'cur-search',
        value: (existing && existing.name) || '',
        placeholder: 'e.g. "first clean P-spike" or "CNO onset"',
      });
      /* Built once, then only the `on` class moves. Rebuilding the row on
         every click replaced every button, which throws away focus and any
         handle anything else was holding -- including the keyboard's. */
      const swatches = el('div', { class: 'bm-swatches' });
      const buttons = BM_COLORS.map((c) => el('button', {
        class: 'bm-swatch' + (c.hex ? '' : ' default'),
        style: c.hex ? '--sw:' + c.hex : '',
        title: c.name,
        onclick: () => { color = c.hex; paint(); },
      }, [c.hex ? null : el('span', { text: 'A' })].filter(Boolean)));
      for (const b of buttons) swatches.appendChild(b);
      const paint = () => {
        buttons.forEach((b, i) => {
          b.classList.toggle('on', BM_COLORS[i].hex === color);
        });
      };
      paint();

      let settled = false;
      const done = (v) => {
        if (settled) return;
        settled = true;
        closeModal();
        resolve(v);
      };
      const save = () => {
        const got = (name.value || '').trim();
        if (!got) { toast('Give it a name.', 'err', 3000); name.focus(); return; }
        done({ name: got, color: color });
      };
      name.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { e.preventDefault(); save(); }
      });

      showModal(el('div', {}, [
        el('div', { class: 'mh' }, [
          el('h3', { text: existing ? 'Edit this bookmark'
                                    : 'Name this bookmark' }),
          t != null ? el('span', { class: 'sub', text: 'at ' + fmtTime(t) })
                    : null,
          el('div', { class: 'spacer' }),
          el('button', { class: 'close-x', onclick: () => done(null),
            html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
        ].filter(Boolean)),
        el('div', { class: 'mb' }, [
          el('div', { class: 'field' }, [
            el('label', { text: 'What it is' }), name]),
          el('div', { class: 'section-label', text: 'Colour' }),
          swatches,
          el('p', { class: 'hint',
            text: 'Eight bookmarks in one accent are eight identical flags. '
                + 'The colour is what tells them apart at a glance, before '
                + 'there is room to read the label.' }),
        ]),
        el('div', { class: 'mf' }, [
          el('div', { class: 'spacer' }),
          el('button', { class: 'btn ghost', text: 'Cancel',
                         onclick: () => done(null) }),
          el('button', { class: 'btn', text: existing ? 'Save' : 'Add',
                         onclick: save }),
        ]),
      ]));
      setTimeout(() => { try { name.focus(); name.select(); } catch (e) {} }, 30);
    });
  }
  /* ======================================================================
     Placing a bookmark

     "+ add" used to drop the bookmark in the middle of the window, which is
     almost never where the thing you wanted to mark actually is. Now it arms
     placement: a faint line follows the pointer with the time it would land
     on, and a click puts it there. Escape backs out.
     ====================================================================== */
  function setPlacing(on) {
    XF.placing = !!on;
    if (!XF.placing) {
      for (const pane of XF.panes) if (pane) clearGhost(pane);
    }
    render();
    if (XF.placing) {
      toast('Click where the bookmark goes. Escape to cancel.', null, 4000);
    }
  }

  /* Where in the window a pointer x lands, for either kind of pane. A trace
     pane reserves a left gutter for the channel rows; an image pane does not. */
  function timeAtPointer(pane, sess, host, clientX) {
    const rect = host.getBoundingClientRect();
    const isTrace = pane.panel === 'traces';
    const left = isTrace ? PAD_TRACES_L : 0;
    const right = isTrace ? PAD.r : 0;
    const plotW = Math.max(1, rect.width - left - right);
    const frac = clamp((clientX - rect.left - left) / plotW, 0, 1);
    const w = winOf(pane, sess);
    return { t: w.t0 + frac * w.span, x: left + frac * plotW, inside:
             clientX - rect.left >= left && clientX - rect.left <= left + plotW };
  }

  function showGhost(pane, host, x, t) {
    if (!pane._ghost) {
      pane._ghost = el('div', { class: 'bm-ghost' },
                       [el('span', { class: 'lbl' })]);
      host.appendChild(pane._ghost);
    }
    pane._ghost.style.left = x + 'px';
    pane._ghost.querySelector('.lbl').textContent = fmtTime(t);
  }

  function clearGhost(pane) {
    if (pane && pane._ghost) { pane._ghost.remove(); pane._ghost = null; }
  }

  /* Dragging a time, for a mode that owns one.

     `XF.grabTime` is a mode's hook: it is handed the time under the pointer
     on press, on every move while held, and on release. Braces uses it to
     drag a stamp onto its peak. Wired on the same host and torn down with
     the same list as bookmark placement -- the geometry question is
     identical, and a mode working it out for itself would be a second copy
     of `timeAtPointer` to drift from this one.

     Bookmark placement wins where both are armed: it is a deliberate,
     one-shot thing somebody has just asked for. */
  function wireTimeGrab(index, pane, sess, host) {
    let held = false;
    // Kept for `clientAtTime`, the way back from a time to the screen.
    pane._grabHost = host;
    pane._grabSess = sess;
    const at = (e) => timeAtPointer(pane, sess, host, e.clientX);
    const down = (e) => {
      const g = XF.grabTime;
      if (!g || XF.placing || e.button !== 0) return;
      const spot = at(e);
      if (!spot.inside) return;
      // A hook may refuse -- Braces does, for a press nowhere near the
      // stamp being decided -- and a refusal has to leave the pane's own
      // panning alone rather than swallowing the gesture.
      if (g.onStart && g.onStart(spot.t, index) === false) return;
      held = true;
      e.preventDefault();
      e.stopPropagation();
    };
    const move = (e) => {
      if (!held) return;
      const g = XF.grabTime;
      if (!g) { held = false; return; }
      e.preventDefault();
      if (g.onMove) g.onMove(at(e).t, index);
    };
    const up = (e) => {
      if (!held) return;
      held = false;
      const g = XF.grabTime;
      if (g && g.onEnd) g.onEnd(at(e).t, index);
    };
    // Move and up on the window, not the host: a drag that leaves the pane
    // is still the same drag, and one that ends outside it still ends.
    host.addEventListener('mousedown', down, true);
    window.addEventListener('mousemove', move, true);
    window.addEventListener('mouseup', up, true);
    (pane._teardown = pane._teardown || []).push(() => {
      host.removeEventListener('mousedown', down, true);
      window.removeEventListener('mousemove', move, true);
      window.removeEventListener('mouseup', up, true);
    });
  }

  /* Wired for both pane types; `host` is whichever element holds the plot. */
  function wirePlacement(index, pane, sess, host) {
    const move = (e) => {
      if (!XF.placing) { clearGhost(pane); return; }
      const g = timeAtPointer(pane, sess, host, e.clientX);
      if (!g.inside) { clearGhost(pane); return; }
      showGhost(pane, host, g.x, g.t);
    };
    const down = (e) => {
      if (!XF.placing || e.button !== 0) return;
      const g = timeAtPointer(pane, sess, host, e.clientX);
      if (!g.inside) return;
      e.preventDefault();
      e.stopPropagation();
      clearGhost(pane);
      XF.placing = false;
      render();
      addBookmark(index, sess, g.t);
    };
    host.addEventListener('mousemove', move);
    host.addEventListener('mousedown', down, true);
    host.addEventListener('mouseleave', () => clearGhost(pane));
    (pane._teardown = pane._teardown || []).push(() => {
      host.removeEventListener('mousemove', move);
      host.removeEventListener('mousedown', down, true);
      clearGhost(pane);
    });
  }

  async function addBookmark(index, sess, tOverride, nameOverride) {
    const pane = XF.panes[index];
    const w = winOf(pane, sess);
    const t = tOverride != null ? tOverride : w.t0 + w.span / 2;
    let name = nameOverride, color = null;
    if (!name) {
      const got = await bookmarkDialog(t);
      if (!got) return;
      name = got.name;
      color = got.color;
    }
    if (!name) return;

    if (!sess.identity || (sess.identity.mouse == null && !sess.identity.key)) {
      sess.bookmarks.push({ id: 'local' + Date.now(), t, name, color,
                            local: true });
      render();
      toast('Bookmarked locally -- this recording has no detectable id, so it '
            + 'cannot be saved across machines.', 'err', 7000);
      return;
    }
    try {
      const res = await apiPost('/api/session/bookmarks', {
        identity: sess.identity,
        // `color` rides along; save_bookmark copies the whole record, so
        // there was nothing to change on the server.
        bookmark: { t, name, span: w.span, color },
      });
      sess.bookmarks = res.bookmarks || [];
      BARRY.activity.log('bookmark.add',
                         { name, t: round(t, 4), color }, sess);
      render();
      refreshSession(sess);
      toast('Bookmarked "' + name + '" at ' + fmtTime(t), 'ok');
      BARRY.refreshSync();
    } catch (e) {
      toast(e.message, 'err');
    }
  }

  /* ======================================================================
     Marks -- bookmarks, events and spikes in one list

     These are three different things with one thing in common: each is a time
     in this recording worth going back to. Keeping them in separate panels
     meant knowing which kind you were looking for before you could look for
     it. Click any row to jump there.
     ====================================================================== */
  const MARK_KINDS = {
    bookmark: { label: 'Bookmarks', chip: 'bookmark' },
    event: { label: 'Events', chip: 'event' },
    spike: { label: 'Spikes', chip: 'spike' },
    draft: { label: 'Draft spikes', chip: 'draft' },
  };

  /* Every navigable time in the session, newest scheme first, sorted by time.
     `ref` is the underlying object so a row can act on it. */
  function allMarks(sess) {
    const P = palette();
    const out = [];

    for (const bm of (sess.bookmarks || [])) {
      out.push({
        kind: 'bookmark', t: bm.t, span: bm.span || null,
        name: bm.name || 'bookmark',
        detail: bm.local ? 'not saved -- this recording has no detectable id' : '',
        color: bmColor(bm, P), ref: bm,
      });
    }

    const classes = eventClasses(sess);
    for (const ev of (sess.events || [])) {
      const key = classKeyOf(ev);
      const cls = classes[key] || {};
      out.push({
        kind: 'event', t: ev.start,
        span: ev.end && ev.end > ev.start ? (ev.end - ev.start) * 3 : null,
        name: cls.name || key,
        detail: (ev.end && ev.end > ev.start
                 ? ((ev.end - ev.start) * 1000).toFixed(1) + ' ms' : '')
                + (ev.channel != null ? '  CSC' + ev.channel : ''),
        color: eventColor(sess, ev, P),
        hidden: !eventVisible(sess, ev),
        ref: ev,
      });
    }

    for (const st of (sess.spikeSets || [])) {
      for (const ev of (st.events || [])) {
        out.push({
          kind: 'spike', t: ev.start, span: null,
          name: st.name || 'spikes',
          detail: (ev.channel != null ? 'CSC' + ev.channel : '')
                  + (ev.amplitude != null
                     ? '  ' + Math.round(ev.amplitude) + ' uV' : '')
                  + (ev.n_channels > 1 ? '  x' + ev.n_channels + ' ch' : ''),
          color: P.accent, ref: ev, set: st,
        });
      }
    }

    if (sess.spikeDraft) {
      for (const ev of (sess.spikeDraft.events || [])) {
        out.push({
          kind: 'draft', t: ev.start, span: null, name: 'uncommitted',
          detail: (ev.channel != null ? 'CSC' + ev.channel : '')
                  + (ev.amplitude != null
                     ? '  ' + Math.round(ev.amplitude) + ' uV' : ''),
          color: P.warn, ref: ev,
        });
      }
    }

    out.sort((a, b) => a.t - b.t);
    return out;
  }

  function markCounts(sess) {
    const c = { bookmark: 0, event: 0, spike: 0, draft: 0, total: 0 };
    for (const m of allMarks(sess)) { c[m.kind] += 1; c.total += 1; }
    return c;
  }

  /* How far to zoom when jumping to a mark. A bookmark remembers the window
     it was made at; anything else keeps the window you are already using, so
     jumping does not silently change your scale. */
  function gotoMark(index, sess, m) {
    const w = winOf(XF.panes[index], sess);
    const span = m.span || w.span;
    setWindow(index, m.t - span / 2, span);
    BARRY.activity.log('mark.goto',
                       { kind: m.kind, name: m.name, t: round(m.t, 4) }, sess);
  }

  let markFilter = 'all';
  let markQuery = '';

  /* The open Marks list, so a change can redraw it.

     Deleting used to reopen the whole dialog, which stacked a second modal
     over the first -- and then the close X took the top one off and
     revealed the stale one underneath, which reads exactly like the delete
     being undone. A redraw of the list in place is what was meant. */
  let marksRedraw = null;

  function openMarks(index, sess) {
    const MAX_ROWS = 400;

    const body = el('div');
    const draw = () => {
      body.innerHTML = '';
      const all = allMarks(sess);
      const counts = markCounts(sess);
      const q = markQuery.trim().toLowerCase();

      const list = all.filter((m) => {
        if (markFilter !== 'all' && m.kind !== markFilter) return false;
        if (!q) return true;
        return (m.name + ' ' + m.detail + ' ' + fmtTime(m.t))
          .toLowerCase().includes(q);
      });

      // ---- filters ----
      const pills = el('div', { class: 'filter-row' });
      const pill = (key, label, n) => el('button', {
        class: 'pill' + (markFilter === key ? ' active' : ''),
        text: label + (n != null ? ' (' + n + ')' : ''),
        disabled: n === 0 ? 'disabled' : null,
        onclick: () => { markFilter = key; draw(); },
      });
      pills.appendChild(pill('all', 'All', counts.total));
      pills.appendChild(pill('bookmark', 'Bookmarks', counts.bookmark));
      pills.appendChild(pill('event', 'Events', counts.event));
      pills.appendChild(pill('spike', 'Spikes', counts.spike));
      if (counts.draft) pills.appendChild(pill('draft', 'Draft', counts.draft));
      body.appendChild(pills);

      body.appendChild(el('div', { class: 'search-wrap inline',
                                   style: 'margin:8px 0' }, [
        BARRY.ui.magnifier(),
        el('input', {
          type: 'search', value: markQuery,
          placeholder: 'Filter by name, channel or time\u2026',
          oninput: (e) => { markQuery = e.target.value; draw(); },
        }),
      ]));

      // ---- rows ----
      const rows = el('div', { class: 'bm-list tall' });
      if (!list.length) {
        rows.appendChild(el('div', { class: 'tree-empty', text: all.length
          ? 'Nothing matches that filter.'
          : 'No bookmarks, events or spikes in this session yet.' }));
      }

      for (const m of list.slice(0, MAX_ROWS)) {
        rows.appendChild(el('div', {
          class: 'bm-row' + (m.hidden ? ' dim' : ''),
          title: 'Jump to ' + fmtTime(m.t),
          onclick: () => { gotoMark(index, sess, m); closeModal(); },
        }, [
          el('span', { class: 'mk-dot', style: 'background:' + m.color }),
          el('span', { class: 't', text: fmtTime(m.t) }),
          el('span', { class: 'mk-name', text: m.name }),
          el('span', { class: 'mk-detail', text: m.detail || '' }),
          m.hidden ? el('span', { class: 'flagchip', text: 'hidden' }) : null,
          el('span', { class: 'mk-kind', text: m.kind }),
          m.kind === 'bookmark'
            ? el('span', {
                class: 'x', text: '✎', title: 'Rename or recolour this bookmark',
                onclick: (e) => {
                  e.stopPropagation();
                  editBookmark(index, sess, m.ref);
                },
              })
            : el('span', { class: 'x', style: 'visibility:hidden', text: '✎' }),
          m.kind === 'bookmark'
            ? el('span', {
                class: 'x', text: '✕', title: 'Delete this bookmark',
                onclick: (e) => { e.stopPropagation(); dropBookmark(index, sess, m.ref); },
              })
            : el('span', { class: 'x', style: 'visibility:hidden', text: '✕' }),
        ]));
      }

      if (list.length > MAX_ROWS) {
        rows.appendChild(el('div', { class: 'hint', style: 'padding:6px 8px',
          text: 'Showing the first ' + MAX_ROWS + ' of ' + list.length
              + '. Narrow it with the filter above, or step through with '
              + 'n / p in the viewer.' }));
      }
      body.appendChild(rows);
    };

    draw();
    /* Guarded by whether the list is still on screen, rather than cleared by
       a close callback: there are several ways this dialog goes away --
       Escape, the backdrop, closeAllModals, leaving the view -- and a handle
       that checks for itself cannot be left behind by any of them. */
    marksRedraw = () => { if (body.isConnected) draw(); };
    /* `replace` for the same reason as the figure builder and the event
       import: whatever reopens this, there must never be two stacked. */
    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: 'Marks' }),
        el('span', { class: 'sub',
                     text: sess.identity.label || sess.info.name }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x',
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>',
          onclick: closeModal }),
      ]),
      el('div', { class: 'mb' }, [body]),
      el('div', { class: 'mf' }, [
        el('button', { class: 'btn ghost sm', text: 'Bookmark current window',
          onclick: () => { closeModal(); addBookmark(index, sess); } }),
        el('span', { class: 'hint',
          text: 'Click a row to jump there. n / p step through them in the '
              + 'viewer.' }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn', text: 'Close', onclick: closeModal }),
      ]),
    ]), { replace: true });
  }

  /* A colour you cannot correct is worse than no colour, so the Marks list
     can change one -- and the name with it, since it is the same dialog. */
  async function editBookmark(index, sess, bm) {
    const got = await bookmarkDialog(bm.t, bm);
    if (!got) return;
    if (bm.local) {
      bm.name = got.name;
      bm.color = got.color;
      render();
      return;
    }
    try {
      const res = await apiPost('/api/session/bookmarks', {
        identity: sess.identity,
        // Same id, so this replaces the record rather than adding a second
        // bookmark at the same time.
        bookmark: { id: bm.id, t: bm.t, span: bm.span,
                    name: got.name, color: got.color },
      });
      sess.bookmarks = res.bookmarks || [];
      BARRY.activity.log('bookmark.edit',
                         { name: got.name, color: got.color }, sess);
      if (marksRedraw) marksRedraw();
      render();
      refreshSession(sess);
      BARRY.refreshSync();
    } catch (e) { toast(e.message, 'err', 8000); }
  }

  /* Deletes in flight, by bookmark id.

     The DELETE took 2.7 seconds and the row stayed in the list while it
     did, so it got clicked again, and again -- four requests for one
     bookmark, each queued behind the last and slower than it. The row goes
     at the click now, and comes back if the server refuses. */
  const dropping = new Set();

  async function dropBookmark(index, sess, bm) {
    if (dropping.has(bm.id)) return;

    const before = sess.bookmarks || [];
    // Gone from the list now, not in three seconds' time.
    sess.bookmarks = before.filter((x) => x.id !== bm.id);
    if (marksRedraw) marksRedraw();
    render();

    if (!bm.local) {
      dropping.add(bm.id);
      try {
        const res = await api('/api/session/bookmarks', {
          method: 'DELETE',
          body: JSON.stringify({ identity: sess.identity, id: bm.id }),
        });
        sess.bookmarks = res.bookmarks || [];
      } catch (err) {
        /* Put it back, rather than leaving the list claiming something was
           deleted that is still on disk. */
        sess.bookmarks = before;
        toast(err.message, 'err');
        if (marksRedraw) marksRedraw();
        render();
        return;
      } finally {
        dropping.delete(bm.id);
      }
    }
    BARRY.activity.log('bookmark.delete', { name: bm.name }, sess);
    if (marksRedraw) marksRedraw();
    render();
    refreshSession(sess);
  }

  /* ======================================================================
     The event bank

     Banking is the point at which a set of event times stops being a file on
     somebody's drive and becomes a record. So the dialog insists on the two
     things that make it one: who is adding it, and what produced it. Neither
     is guessable, and an entry that cannot answer them is not evidence.
     ====================================================================== */
  function bankableSets(sess) {
    const out = [];
    if ((sess.events || []).length) {
      // Split by class, so "TTL 1" and a detector's output do not get banked
      // as one undifferentiated pile.
      const classes = ensureClasses(sess);
      const byKey = {};
      for (const ev of sess.events) {
        const k = classKeyOf(ev);
        (byKey[k] = byKey[k] || []).push(ev);
      }
      for (const [k, list] of Object.entries(byKey)) {
        const cls = classes[k] || {};
        out.push({
          key: 'events:' + k,
          label: (cls.name || k) + '  (' + list.length + ' loaded events)',
          events: list,
          suggestName: cls.name || k,
          pipeline: (sess.eventsMeta && sess.eventsMeta.file)
            || (list[0] && list[0].source) || '',
        });
      }
    }
    for (const st of (sess.spikeSets || [])) {
      out.push({
        key: 'spikes:' + st.id,
        label: st.name + '  (' + (st.events || []).length + ' committed spikes)',
        events: st.events || [],
        suggestName: st.name,
        pipeline: 'BARRY threshold detector',
        parameters: st.params || {},
        detector: 'threshold',
      });
    }
    if (sess.spikeDraft && (sess.spikeDraft.events || []).length) {
      out.push({
        key: 'draft',
        label: 'Uncommitted draft  (' + sess.spikeDraft.events.length + ')',
        events: sess.spikeDraft.events,
        suggestName: 'threshold draft',
        pipeline: 'BARRY threshold detector',
        parameters: sess.spikeDraft.params || {},
        detector: 'threshold',
        draft: true,
      });
    }
    return out;
  }

  /* ======================================================================
     Banking

     Several sets can be banked in one action, and each becomes its own entry
     -- an IED run and a ripple run share a recording but not a type or a
     source, and merging them would lose both.

     What they DO share is the filing and the provenance, so those are asked
     once. The two required facts have no default: an entry that cannot say
     who added it and what produced it is not evidence.
     ====================================================================== */
  async function openBank(index, sess, sets) {
    sets = (sets || []).filter((x) => (x.events || []).length);
    if (!sets.length) {
      toast('Nothing to bank.', 'err');
      return;
    }

    let types = [];
    let me = '';
    try {
      // The shared copy (web/js/data.js): only its types and user are read.
      const d = await BARRY.data.get('/api/bank', { maxAge: 60000 });
      types = d.types || [];
      me = d.user || '';
    } catch (e) { /* the dialog still works without the menu */ }

    const id = sess.identity || {};
    const typeOptions = types.length ? types
      : [{ id: 'other', name: 'Other', note: '' }];

    // Shared filing.
    const projIn = el('input', { type: 'text', value: id.group || '',
                                 placeholder: 'e.g. PTEN, KCNT1' });
    const mouseIn = el('input', { type: 'text',
      value: id.mouse != null ? String(id.mouse) : '' });
    const sessIn = el('input', { type: 'text',
      value: id.session != null ? String(id.session) : '' });
    const whoIn = el('input', { type: 'text', value: me });
    const noteIn = el('input', { type: 'text', placeholder: 'optional' });

    /* Per set: its own name, type and source, pre-filled from where it came
       from but editable, because only a person knows which script version
       actually produced it. */
    const rows = sets.map((st) => {
      const guessType = st.type
        || (st.detector === 'threshold' ? 'spike' : 'other');
      const name = el('input', { type: 'text', value: st.name || '' });
      const pipeline = el('input', {
        type: 'text', value: st.pipeline || '',
        placeholder: 'script, detector or file this came from',
      });
      const type = el('select', {}, typeOptions.map((t) => el('option', {
        value: t.id, text: t.name,
        selected: t.id === guessType ? 'selected' : null,
      })));
      return { st, name, pipeline, type };
    });

    const field = (label, control, hint) => el('div', { class: 'field' }, [
      el('label', { text: label }), control,
      hint ? el('span', { class: 'hint', text: hint }) : null,
    ]);

    const table = el('div', { class: 'bank-rows' }, rows.map((r) => el('div', {
      class: 'bank-entry-row',
    }, [
      el('span', { class: 'stat-chip good', text: r.st.events.length + '' }),
      el('div', { class: 'field' }, [el('label', { text: 'Name' }), r.name]),
      el('div', { class: 'field' }, [el('label', { text: 'Type' }), r.type]),
      el('div', { class: 'field wide' }, [
        el('label', { text: 'Produced by' }), r.pipeline,
      ]),
      r.st.draft ? el('span', { class: 'flagchip bad', text: 'uncommitted' })
                 : null,
    ])));

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: sets.length > 1
          ? 'Bank ' + sets.length + ' sets' : 'Bank these events' }),
        el('span', { class: 'sub', text: id.label || sess.info.name }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x', onclick: closeModal,
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
      ]),
      el('div', { class: 'mb' }, [
        el('div', { class: 'section-label', text: 'Filed under' }),
        el('div', { class: 'bank-filing' }, [
          field('Project', projIn),
          field('Mouse', mouseIn),
          field('Session', sessIn),
          field('Added by', whoIn, 'From your git config.'),
        ]),
        field('Note', noteIn),
        el('div', { class: 'section-label',
                    text: sets.length > 1 ? 'One entry per set' : 'This set' }),
        table,
        el('p', { class: 'hint',
          text: 'Times are stored as seconds from the start of this '
              + 'recording. Who added it, when, and what produced it are kept '
              + 'with the entry and cannot be edited afterwards.' }),
      ]),
      el('div', { class: 'mf' }, [
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn ghost', text: 'Cancel', onclick: closeModal }),
        el('button', {
          class: 'btn',
          text: sets.length > 1 ? 'Bank all ' + sets.length : 'Bank it',
          onclick: async (e) => {
            const btn = e.target;
            const missing = rows.filter((r) => !r.pipeline.value.trim());
            if (missing.length) {
              toast('Say what produced ' + (missing.length > 1
                    ? missing.length + ' of these sets' : '"'
                    + (missing[0].name.value || 'that set') + '"') + '.',
                    'err', 7000);
              missing[0].pipeline.focus();
              return;
            }
            if (!whoIn.value.trim()) {
              toast('Say who is adding these.', 'err');
              whoIn.focus();
              return;
            }

            btn.disabled = true;
            const num = (v) => (v.trim() === '' ? null
              : (isFinite(+v.trim()) ? +v.trim() : v.trim()));
            const done = [];
            const failed = [];
            for (const r of rows) {
              try {
                const res = await apiPost('/api/bank/add', {
                  project: projIn.value.trim(),
                  mouse: num(mouseIn.value),
                  session: num(sessIn.value),
                  session_key: id.key, session_loose_key: id.loose_key,
                  session_label: id.label || sess.info.name,
                  session_path: sess.path,
                  recording_start: id.start,
                  duration_s: sess.info.duration_s,
                  type: r.type.value,
                  type_name: (r.type.selectedOptions[0] || {}).text,
                  name: r.name.value.trim() || r.st.name,
                  note: noteIn.value.trim(),
                  pipeline: r.pipeline.value.trim(),
                  added_by: whoIn.value.trim(),
                  parameters: r.st.parameters || {},
                  detector: r.st.detector,
                  source_file: (sess.eventsMeta || {}).file,
                  events: r.st.events.map((ev) => ({
                    start: ev.start, end: ev.end,
                    channel: ev.channel, amplitude: ev.amplitude,
                  })),
                });
                done.push(res.entry);
              } catch (err) {
                failed.push({ name: r.name.value, error: err.message });
              }
            }

            closeModal();
            if (done.length) {
              const n = done.reduce((a, x) => a + x.n, 0);
              toast('Banked ' + n + ' event(s) as ' + done.length
                    + ' entr(ies) under ' + done[0].project + ' m'
                    + done[0].mouse + ' s' + done[0].session, 'ok', 7000);
              BARRY.activity.log('bank.add',
                                 { entries: done.length, n }, sess);
              BARRY.refreshSync();
              if (BARRY.views.eventbank.reload) BARRY.views.eventbank.reload();
            }
            for (const f of failed) {
              toast('"' + f.name + '" was not banked: ' + f.error, 'err', 9000);
            }
          },
        }),
      ]),
    ]));
  }
  /* A two-way chooser, drawn the same for import and export so the pair
     reads as a pair. */
  function chooserModal(title, sub, options, footer) {
    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: title }),
        el('span', { class: 'sub', text: sub }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x', onclick: closeModal,
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
      ]),
      el('div', { class: 'mb' }, [
        el('div', { class: 'choice-grid' }, options.map((o) => el('button', {
          class: 'choice' + (o.disabled ? ' off' : ''),
          disabled: o.disabled ? 'disabled' : null,
          onclick: () => { closeModal(); o.run(); },
        }, [
          el('span', { class: 'choice-icon', html: o.icon }),
          el('strong', { text: o.title }),
          el('span', { class: 'choice-note', text: o.note }),
        ]))),
      ]),
      footer ? el('div', { class: 'mf' }, footer) : null,
    ]));
  }

  const ICON_BANK = '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" '
    + 'height="14" rx="2"/><path d="M3 10h18M9 5v14M15 5v14"/></svg>';
  const ICON_FILE = '<svg viewBox="0 0 24 24"><path d="M14 3H7a1 1 0 0 0-1 '
    + '1v16a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1V7z"/><path d="M14 3v4h4"/></svg>';

  function chooseImport(index, sess) {
    chooserModal(
      'Import events', sess.identity.label || sess.info.name,
      [
        { title: 'From the Event Bank', icon: ICON_BANK,
          note: 'Events already banked against this recording, by anyone.',
          run: () => fromBank(index, sess) },
        { title: 'From a file', icon: ICON_FILE,
          note: 'An ets.mat, a detector\u0027s .csv or .xlsx, a Toothy '
              + 'table \u2014 the format and units are worked out for you.',
          run: () => BARRY.eventImport.open(sess, (evts, meta) => {
            addEvents(sess, evts, meta);
          }) },
      ]);
  }

  function chooseExport(index, sess) {
    const sets = bankableSets(sess);
    chooserModal(
      'Export events', sets.length
        ? sets.reduce((n, x) => n + x.events.length, 0) + ' event(s) available'
        : 'nothing loaded yet',
      [
        { title: 'To the Event Bank', icon: ICON_BANK,
          disabled: !sets.length,
          note: 'Filed by project, mouse and session, with who added them '
              + 'and what produced them. Shared through the repo.',
          run: () => reviewThenExport(index, sess, 'bank') },
        { title: 'To a file', icon: ICON_FILE,
          disabled: !sets.length,
          note: 'A CSV of the event times on this machine. Nothing is '
              + 'recorded about where it came from.',
          run: () => reviewThenExport(index, sess, 'file') },
      ],
      sets.length ? null : [
        el('span', { class: 'hint',
          text: 'Import or detect some events first.' }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn', text: 'Close', onclick: closeModal }),
      ]);
  }

  /* ======================================================================
     Review before it leaves

     Exporting the wrong marks is easy and invisible afterwards, so the list
     is shown with everything ticked and anything can be dropped before it
     goes. The same step serves the bank and a file.
     ====================================================================== */
  /* ======================================================================
     Choosing what to export

     A dropdown that picks one set at a time cannot answer "the IEDs and the
     ripples, but not the artifacts", which is the normal request. So this is
     a tree: kind -> set -> individual event, with tri-state parents, and a
     selection that spans as many branches as you like.
     ====================================================================== */
  function eventTree(sess) {
    const groups = [];
    const classes = ensureClasses(sess);

    const evByClass = {};
    for (const ev of (sess.events || [])) {
      const k = classKeyOf(ev);
      (evByClass[k] = evByClass[k] || []).push(ev);
    }
    const classKeys = Object.keys(evByClass);
    if (classKeys.length) {
      groups.push({
        key: 'events', label: 'Loaded events', kind: 'event',
        sets: classKeys.map((k) => ({
          key: 'events:' + k,
          name: (classes[k] || {}).name || k,
          type: 'other',
          pipeline: (sess.eventsMeta && sess.eventsMeta.file) || '',
          color: (classes[k] || {}).color,
          events: evByClass[k],
        })),
      });
    }

    if ((sess.spikeSets || []).length) {
      groups.push({
        key: 'spikes', label: 'Committed spike sets', kind: 'spike',
        sets: sess.spikeSets.map((st) => ({
          key: 'spikes:' + st.id,
          name: st.name || 'spikes',
          type: 'spike',
          pipeline: 'BARRY threshold detector',
          parameters: st.params || {},
          detector: 'threshold',
          events: st.events || [],
        })),
      });
    }

    if (sess.spikeDraft && (sess.spikeDraft.events || []).length) {
      groups.push({
        key: 'draft', label: 'Uncommitted draft', kind: 'draft',
        sets: [{
          key: 'draft',
          name: 'threshold draft',
          type: 'spike',
          pipeline: 'BARRY threshold detector',
          parameters: sess.spikeDraft.params || {},
          detector: 'threshold',
          draft: true,
          events: sess.spikeDraft.events,
        }],
      });
    }
    return groups;
  }

  function reviewThenExport(index, sess, dest) {
    const groups = eventTree(sess);
    if (!groups.length) { toast('Nothing to export.', 'err'); return; }

    // Selection is per event: "<set key>#<index>". Sets and groups are
    // derived from it, so a parent is never out of step with its children.
    const picked = new Set();
    const open = new Set(groups.map((g) => g.key));
    const openSets = new Set();
    for (const g of groups) {
      for (const st of g.sets) {
        st.events.forEach((_, i) => picked.add(st.key + '#' + i));
      }
    }
    if (groups[0] && groups[0].sets[0]) openSets.add(groups[0].sets[0].key);

    const setCount = (st) =>
      st.events.reduce((n, _, i) => n + (picked.has(st.key + '#' + i) ? 1 : 0), 0);
    const groupCount = (g) => g.sets.reduce((n, st) => n + setCount(st), 0);
    const groupTotal = (g) => g.sets.reduce((n, st) => n + st.events.length, 0);
    const total = () => groups.reduce((n, g) => n + groupCount(g), 0);
    const grandTotal = groups.reduce((n, g) => n + groupTotal(g), 0);

    const setSet = (st, on) => st.events.forEach((_, i) => {
      if (on) picked.add(st.key + '#' + i); else picked.delete(st.key + '#' + i);
    });
    const setGroup = (g, on) => g.sets.forEach((st) => setSet(st, on));

    /* A checkbox that can also say "some of these". */
    const triBox = (checked, some, onchange) => {
      const box = el('input', { type: 'checkbox', onchange });
      box.checked = checked;
      box.indeterminate = !checked && some;
      return box;
    };

    const body = el('div');
    const summary = el('span', { class: 'stat-chip good' });

    const draw = () => {
      body.innerHTML = '';
      summary.textContent = total() + ' of ' + grandTotal + ' selected, across '
        + groups.reduce((n, g) => n + g.sets.filter((st) => setCount(st)).length, 0)
        + ' set(s)';

      const tree = el('div', { class: 'ev-tree' });
      for (const g of groups) {
        const n = groupCount(g), all = groupTotal(g);
        const isOpen = open.has(g.key);
        tree.appendChild(el('div', { class: 'ev-node group' }, [
          el('button', {
            class: 'ev-twist' + (isOpen ? ' open' : ''),
            title: isOpen ? 'Collapse' : 'Expand',
            html: '<svg viewBox="0 0 20 20"><path d="m8 5 5 5-5 5"/></svg>',
            onclick: () => { if (isOpen) open.delete(g.key); else open.add(g.key);
                             draw(); },
          }),
          triBox(n === all && all > 0, n > 0,
                 (e) => { setGroup(g, e.target.checked); draw(); }),
          el('span', { class: 'ev-label', text: g.label }),
          el('span', { class: 'ev-count', text: n + ' / ' + all }),
        ]));
        if (!isOpen) continue;

        for (const st of g.sets) {
          const sn = setCount(st), sall = st.events.length;
          const sOpen = openSets.has(st.key);
          tree.appendChild(el('div', { class: 'ev-node set' }, [
            el('button', {
              class: 'ev-twist' + (sOpen ? ' open' : ''),
              html: '<svg viewBox="0 0 20 20"><path d="m8 5 5 5-5 5"/></svg>',
              onclick: () => { if (sOpen) openSets.delete(st.key);
                               else openSets.add(st.key); draw(); },
            }),
            triBox(sn === sall && sall > 0, sn > 0,
                   (e) => { setSet(st, e.target.checked); draw(); }),
            st.color ? el('span', { class: 'mk-dot',
                                    style: 'background:' + st.color }) : null,
            el('span', { class: 'ev-label', text: st.name }),
            st.draft ? el('span', { class: 'flagchip bad', text: 'draft' }) : null,
            el('span', { class: 'ev-src', text: st.pipeline || '',
                         title: st.pipeline || '' }),
            el('span', { class: 'ev-count', text: sn + ' / ' + sall }),
          ]));
          if (!sOpen) continue;

          // Long sets are not worth drawing a row each; the set-level box is
          // the useful control there.
          const cap = 200;
          st.events.slice(0, cap).forEach((ev, i) => {
            const id = st.key + '#' + i;
            tree.appendChild(el('label', { class: 'ev-node leaf' }, [
              el('span', { class: 'ev-twist' }),
              triBox(picked.has(id), false, (e) => {
                if (e.target.checked) picked.add(id); else picked.delete(id);
                draw();
              }),
              el('span', { class: 't', text: fmtTime(ev.start) }),
              el('span', { class: 'ev-detail', text:
                (ev.end != null ? ((ev.end - ev.start) * 1000).toFixed(1) + ' ms  ' : '')
                + (ev.channel != null ? 'CSC' + ev.channel + '  ' : '')
                + (ev.amplitude != null ? Math.round(ev.amplitude) + ' uV' : '') }),
              el('button', {
                class: 'mini', text: 'go',
                onclick: (e) => {
                  e.preventDefault(); e.stopPropagation();
                  const w = winOf(XF.panes[index], sess);
                  setWindow(index, ev.start - w.span / 2, w.span);
                },
              }),
            ]));
          });
          if (sall > cap) {
            tree.appendChild(el('div', { class: 'ev-node leaf hint',
              text: 'and ' + (sall - cap) + ' more \u2014 use the set '
                  + 'checkbox above to take or leave all of them' }));
          }
        }
      }
      body.appendChild(tree);
    };
    draw();

    const inWindow = () => {
      const w = winOf(XF.panes[index], sess);
      picked.clear();
      for (const g of groups) {
        for (const st of g.sets) {
          st.events.forEach((ev, i) => {
            if (ev.start >= w.t0 && ev.start <= w.t0 + w.span) {
              picked.add(st.key + '#' + i);
            }
          });
        }
      }
      draw();
    };

    /* What was chosen, grouped back into the sets it came from -- so banking
       makes one entry per set rather than one undifferentiated pile. */
    const chosenSets = () => {
      const out = [];
      for (const g of groups) {
        for (const st of g.sets) {
          const evs = st.events.filter((_, i) => picked.has(st.key + '#' + i));
          if (evs.length) out.push(Object.assign({}, st, { events: evs }));
        }
      }
      return out;
    };

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: dest === 'bank' ? 'Bank events' : 'Export events' }),
        el('span', { class: 'sub', text: sess.identity.label || sess.info.name }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x', onclick: closeModal,
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
      ]),
      el('div', { class: 'mb' }, [
        el('div', { class: 'res-toolbar' }, [
          summary,
          el('div', { style: 'flex:1' }),
          el('button', { class: 'btn ghost sm', text: 'All',
            onclick: () => { groups.forEach((g) => setGroup(g, true)); draw(); } }),
          el('button', { class: 'btn ghost sm', text: 'None',
            onclick: () => { picked.clear(); draw(); } }),
          el('button', { class: 'btn ghost sm', text: 'Only this window',
            title: 'Keep just the events inside the view on screen',
            onclick: inWindow }),
          el('button', { class: 'btn ghost sm', text: 'Expand all',
            onclick: () => {
              groups.forEach((g) => { open.add(g.key);
                g.sets.forEach((st) => openSets.add(st.key)); });
              draw();
            } }),
          el('button', { class: 'btn ghost sm', text: 'Collapse',
            onclick: () => { openSets.clear(); draw(); } }),
        ]),
        body,
      ]),
      el('div', { class: 'mf' }, [
        el('span', { class: 'hint', text: dest === 'bank'
          ? 'Each set becomes its own bank entry, so their types and sources '
            + 'stay separate.'
          : 'One CSV, with a column saying which set each event came from.' }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn ghost', text: 'Cancel', onclick: closeModal }),
        el('button', {
          class: 'btn',
          text: dest === 'bank' ? 'Continue\u2026' : 'Download CSV',
          onclick: () => {
            const sets = chosenSets();
            if (!sets.length) { toast('Nothing selected.', 'err'); return; }
            closeModal();
            if (dest === 'bank') openBank(index, sess, sets);
            else exportEventsFile(sess, sets);
          },
        }),
      ]),
    ]));
  }
  /* A plain CSV, on this machine. Nothing is recorded about where it came
     from -- which is the difference between this and banking it. */
  function exportEventsFile(sess, sets) {
    const id = sess.identity || {};
    const head = ['start_s', 'end_s', 'channel', 'amplitude_uv', 'set',
                  'produced_by', 'session', 'mouse', 'session_no', 'recording'];
    const rows = [];
    for (const st of sets) {
      for (const ev of st.events) {
        rows.push([
          ev.start,
          ev.end != null ? ev.end : '',
          ev.channel != null ? ev.channel : '',
          ev.amplitude != null ? ev.amplitude : '',
          st.name || '',
          st.pipeline || '',
          id.label || sess.info.name,
          id.mouse != null ? id.mouse : '',
          id.session != null ? id.session : '',
          sess.path,
        ]);
      }
    }
    const esc = (v) => {
      const t = String(v);
      return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
    };
    const csv = [head.join(',')]
      .concat(rows.map((r) => r.map(esc).join(','))).join('\n');
    const name = 'events_' + (id.label || sess.info.name)
      .replace(/[^\w.-]+/g, '_') + '.csv';
    BARRY.saveText(name, csv, 'text/csv;charset=utf-8');
    toast('Exported ' + rows.length + ' event(s) from ' + sets.length
          + ' set(s)', 'ok');
    BARRY.activity.log('events.export_file',
                       { n: rows.length, sets: sets.map((x) => x.name) }, sess);
  }

  async function fromBank(index, sess) {
    let res;
    try {
      res = await apiPost('/api/bank/for-session', { identity: sess.identity });
    } catch (e) { toast(e.message, 'err'); return; }

    const list = res.entries || [];
    if (!list.length) {
      toast('Nothing banked against this recording yet.', null, 4000);
      return;
    }

    const rows = el('div', { class: 'bm-list tall' });
    for (const en of list) {
      const src = en.source || {}, added = en.added || {};
      rows.appendChild(el('div', {
        class: 'bm-row',
        title: 'From ' + (src.pipeline || 'unknown') + ', banked by '
             + (added.by || '?'),
        onclick: async () => {
          closeModal();
          let full;
          try { full = await api('/api/bank/' + encodeURIComponent(en.id)); }
          catch (e) { toast(e.message, 'err'); return; }
          const evs = ((full.entry || {}).events || []).map(
            (ev) => Object.assign({}, ev, { label: en.name }));
          addBankedEvents(sess, evs, {
            name: en.name, type: en.type, entry_id: en.id,
            pipeline: src.pipeline, added_by: added.by,
          });
          toast('Loaded ' + evs.length + ' event(s) from the bank', 'ok');
        },
      }, [
        el('span', { class: 'flagchip' + (en.match === 'exact' ? ' good'
                     : (en.match === 'weak' ? ' bad' : '')), text: en.match }),
        el('span', { class: 'mk-name', text: en.name }),
        el('span', { class: 'mk-detail',
                     text: en.n + ' \u00b7 ' + (src.pipeline || '') }),
        el('span', { class: 'mk-kind', text: en.type }),
      ]));
    }

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: 'Load from the bank' }),
        el('span', { class: 'sub',
                     text: sess.identity.label || sess.info.name }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x', onclick: closeModal,
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>' }),
      ]),
      el('div', { class: 'mb' }, [
        el('p', { class: 'confirm-msg',
          text: 'Matched on the session identity, so an entry banked on '
              + 'another machine still turns up here. "exact" means the '
              + 'recording start time matches too.' }),
        rows,
      ]),
      el('div', { class: 'mf' }, [
        el('button', { class: 'btn ghost sm', text: 'Open the Event Bank',
          onclick: () => { closeModal(); setView('eventbank'); } }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn', text: 'Close', onclick: closeModal }),
      ]),
    ]));
  }

  /* Events arriving from the bank. Kept distinct from a file import so the
     class carries the entry's name, and so the provenance travels with it. */
  function addBankedEvents(sess, evts, info) {
    addEvents(sess, evts, { file: 'bank: ' + (info.name || 'entry'),
                            units: 'seconds', bank: info });
    const classes = ensureClasses(sess);
    const key = classKeyOf(evts[0] || {});
    if (classes[key]) {
      classes[key].name = info.name || classes[key].name;
      classes[key].bank = info;
      saveEventClasses(sess);
    }
    render();
    refreshSession(sess);
  }

  /* Put a committed spike set onto the trace as events.

     Detected spikes used to be a parallel world: a committed set drew its own
     ticks and counted under Marks, but never entered the event system -- so
     the marks browser read "Events (2)" beside "Spikes (1522)", and none of
     the things you can do to an event (name the class, color it, hide it,
     step through it, send it to the bank as events) could touch a spike.
     Finding 1458 marks and then having no way to work with them is the gap.

     This copies rather than moves. A spike set is the record of a detector
     run and should not evaporate because someone wanted to recolor it; the
     events are a working copy. Running it twice replaces the earlier copy
     instead of doubling it. */
  function spikesToEvents(sess, set_) {
    const evs = (set_.events || []).map((e) => Object.assign({}, e, {
      label: set_.name,
      source: 'spikes',
      spike_set: set_.id,
    }));
    if (!evs.length) {
      toast('That set has no marks in it.', 'err');
      return 0;
    }
    const had = sess.events.length;
    sess.events = sess.events.filter((e) => e.spike_set !== set_.id);
    const replaced = had - sess.events.length;

    addEvents(sess, evs, {
      file: 'spikes: ' + set_.name,
      units: 'seconds',
      spike_set: set_.id,
      n: evs.length,
    });
    BARRY.activity.log('spikes.to_events',
                       { set: set_.name, n: evs.length, replaced }, sess);
    toast(evs.length + ' mark(s) from "' + set_.name + '" are now events'
          + (replaced ? ' (replacing the earlier copy)' : '')
          + ' — name and color them under Events.', 'ok', 7000);
    return evs.length;
  }

  /* ---------- event classes ---------- */
  function addEvents(sess, evts, meta) {
    // Imports accumulate rather than replace: a session often has TTLs from
    // the .nev plus a detector's output, and both are worth seeing at once.
    const tag = meta && meta.path ? baseName(meta.path) : 'import';
    for (const e of evts) {
      if (!e.label) e.label = tag;
    }
    sess.events = sess.events.concat(evts).sort((a, b) => a.start - b.start);
    sess.eventsMeta = meta;
    ensureClasses(sess);
    restoreEventClasses(sess);
    saveEventClasses(sess);
    BARRY.activity.log('events.import', {
      file: tag, n: evts.length, total: sess.events.length,
      units: meta && meta.units,
    }, sess);
    render(); refreshSession(sess);
  }

  function restoreEventClasses(sess) {
    // Names and colors are session data, so they come back with the session.
    const stored = (sess.stored && sess.stored.event_classes) || {};
    const classes = eventClasses(sess);
    for (const [key, saved] of Object.entries(stored)) {
      // Sessions saved before the spelling was made consistent used "colour".
      if (saved && saved.color === undefined && saved.colour !== undefined) {
        saved.color = saved.colour;
      }
      if (!classes[key]) continue;
      if (saved.name) classes[key].name = saved.name;
      if (saved.color) classes[key].color = saved.color;
      if (saved.visible !== undefined) classes[key].visible = saved.visible;
    }
  }

  async function saveEventClasses(sess) {
    if (!sess.identity || (sess.identity.mouse == null && !sess.identity.key)) return;
    const out = {};
    for (const [key, c] of Object.entries(eventClasses(sess))) {
      out[key] = { name: c.name, color: c.color, visible: c.visible !== false };
    }
    try {
      await apiPost('/api/session/events', {
        identity: sess.identity, event_classes: out,
      });
      BARRY.refreshSync();
    } catch (e) { /* non-fatal */ }
  }

  function openEvents(index, sess) {
    const classes = ensureClasses(sess);
    restoreEventClasses(sess);
    const keys = Object.keys(classes).sort(
      (a, b) => (classes[b].n || 0) - (classes[a].n || 0));

    const rows = el('div', { class: 'bm-list' });
    if (!keys.length) {
      rows.appendChild(el('div', { class: 'tree-empty',
        text: 'No events loaded. Use Import to bring some in.' }));
    }

    for (const key of keys) {
      const c = classes[key];
      const swatches = el('div', { class: 'cmap-row', style: 'gap:3px' });
      for (const col of EVENT_COLORS) {
        swatches.appendChild(el('button', {
          class: 'ev-swatch' + (c.color === col ? ' on' : ''),
          style: 'background:' + col, title: col,
          onclick: () => {
            c.color = col;
            saveEventClasses(sess);
            refreshSession(sess);
            openEvents(index, sess);
          },
        }));
      }

      rows.appendChild(el('div', { class: 'ev-row' }, [
        el('label', { class: 'toggle sm' + (c.visible !== false ? ' on' : '') }, [
          el('input', {
            type: 'checkbox', checked: c.visible !== false ? 'checked' : null,
            title: 'Show this class',
            onchange: (e) => {
              c.visible = e.target.checked;
              saveEventClasses(sess);
              refreshSession(sess);
              BARRY.activity.log('events.visibility',
                { cls: c.name, visible: c.visible }, sess);
            },
          }),
          el('span', { text: '' }),
        ]),
        el('span', { class: 'ev-dot', style: 'background:' + c.color }),
        el('input', {
          type: 'text', class: 'ev-name', value: c.name,
          title: 'Name for this class of events',
          onchange: (e) => {
            c.name = e.target.value || key;
            saveEventClasses(sess);
            BARRY.activity.log('events.rename', { key, name: c.name }, sess);
          },
        }),
        el('span', { class: 'stat-chip', text: (c.n || 0) + '' }),
        swatches,
        el('button', {
          class: 'mini', text: '\u2691',
          title: 'Bookmark the first event of this class',
          onclick: () => {
            const first = sess.events.find((e) => classKeyOf(e) === key);
            if (first) { closeModal(); addBookmark(index, sess, first.start, c.name); }
          },
        }),
        el('span', { class: 'ev-src', text: key === c.name ? '' : key }),
      ]));
    }

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: 'Events' }),
        el('span', { class: 'sub',
          text: sess.events.length + ' mark(s) in ' + keys.length + ' class(es)' }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x',
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>',
          onclick: closeModal }),
      ]),
      el('div', { class: 'mb' }, [
        rows,
        el('p', { style: 'margin-top:12px;font-size:11.5px;color:var(--text-3);line-height:1.6',
          text: 'Names, colors and visibility are saved with the session and '
              + 'travel through GUI_logs, so everyone sees the same scheme.' }),
      ]),
      el('div', { class: 'mf' }, [
        el('button', { class: 'btn ghost sm', text: 'Import more\u2026',
          onclick: () => BARRY.eventImport.open(sess, (evts, meta) => {
            addEvents(sess, evts, meta); openEvents(index, sess);
          }) }),
        el('button', { class: 'btn ghost sm', text: 'Clear all',
          onclick: () => {
            sess.events = []; sess.eventsMeta = null; sess._eventClasses = {};
            BARRY.activity.log('events.clear', {}, sess);
            closeModal(); render(); refreshSession(sess);
          } }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn', text: 'Done', onclick: closeModal }),
      ]),
    ]));
  }

  /* Switching between a relative and an absolute threshold has to bring the
     number with it, or the box still says "4" and now means four microvolts. */
  function setThresholdMode(P, mode) {
    if (P.threshold_mode === mode) return;
    const wasUv = P.threshold_mode === 'uv';
    P.threshold_mode = mode;
    if (mode === 'uv' && !wasUv) {
      P.threshold = 100;      // a sane starting amplitude for LFP
    } else if (mode === 'sd' && wasUv) {
      P.threshold = 4;
    }
    const sess = active();
    if (sess) openSpikes(XF.focused, sess);   // redraw with the new units
  }

  /* ---------- threshold spike labeling ---------- */
  function openSpikes(index, sess) {
    const pane = XF.panes[index];
    const w = winOf(pane, sess);
    const P = sess.spikeParams || {
      threshold: 4, threshold_mode: 'sd', polarity: 'neg',
      refractory_ms: 1, merge_channels: true, merge_ms: 2, whole: false,
    };
    sess.spikeParams = P;

    const num = (label, key, step, hint) => el('div', { class: 'field' }, [
      el('label', { text: label }),
      el('input', {
        type: 'number', step: String(step), value: String(P[key]),
        onchange: (e) => { P[key] = parseFloat(e.target.value); },
      }),
      hint ? el('span', { class: 'hint', text: hint }) : null,
    ]);

    const status = el('div', { class: 'chip-row' });
    const perCh = el('div', { class: 'preview-wrap hidden' });

    const showDraft = (res) => {
      status.innerHTML = '';
      status.appendChild(el('span', { class: 'stat-chip draft-chip',
        text: res.n + ' draft mark(s)' }));
      status.appendChild(el('span', { class: 'stat-chip',
        text: fmtTime(res.t0) + ' \u2192 ' + fmtTime(res.t1) }));
      // Detection runs on the window, channels and filters that are on
      // screen. That is the right default and also the thing most likely to
      // be forgotten, so it is stated with the result rather than implied.
      if (res.input) {
        status.appendChild(el('div', { class: 'ran-on', text: 'ran on  ' + res.input }));
      }
      perCh.classList.remove('hidden');
      perCh.innerHTML = '';
      perCh.appendChild(el('table', { class: 'preview-table' }, [
        el('thead', {}, [el('tr', {}, [
          el('th', { text: 'channel' }), el('th', { text: 'threshold (uV)' }),
          el('th', { text: 'SD (uV)' }), el('th', { text: 'n' })])]),
        el('tbody', {}, (res.per_channel || []).map((c) => el('tr', {}, [
          el('td', { text: c.label }), el('td', { text: String(c.threshold_uv) }),
          el('td', { text: String(c.sd_uv) }), el('td', { text: String(c.n) }),
        ]))),
      ]));
    };

    const run = async () => {
      status.innerHTML = '';
      status.appendChild(el('span', { class: 'stat-chip', text: 'detecting\u2026' }));
      const t0 = P.whole ? 0 : w.t0;
      const t1 = P.whole ? (sess.info.duration_s || w.t0 + w.span) : w.t0 + w.span;
      try {
        const res = await apiPost('/api/spikes/detect', {
          path: sess.path, invert: sess.invert,
          t0, t1, channels: Array.from(sess.sel).sort((a, b) => a - b),
          bad_channels: Array.from(sess.bad),
          highpass: sess.hp, lowpass: sess.lp, notch: sess.notch,
          threshold: P.threshold, threshold_mode: P.threshold_mode,
          polarity: P.polarity, refractory_ms: P.refractory_ms,
          merge_channels: P.merge_channels, merge_ms: P.merge_ms,
          max_span_s: 900,
        });
        sess.spikeDraft = res;
        showDraft(res);
        render(); refreshSession(sess);
        BARRY.activity.log('spikes.detect', {
          n: res.n, threshold: P.threshold, mode: P.threshold_mode,
          polarity: P.polarity, t0, t1,
        }, sess);
      } catch (e) {
        status.innerHTML = '';
        status.appendChild(el('span', { class: 'stat-chip warn', text: e.message }));
      }
    };

    const commit = async () => {
      if (!sess.spikeDraft || !sess.spikeDraft.n) {
        toast('Detect something first.', 'err'); return;
      }
      const name = await askPath('Name this spike set',
                                 'e.g. "P-spike 4SD neg" or "units CSC14"');
      if (!name) return;
      try {
        const res = await apiPost('/api/spikes/commit', {
          identity: sess.identity, name,
          events: sess.spikeDraft.events, params: sess.spikeDraft.params,
          t0: sess.spikeDraft.t0, t1: sess.spikeDraft.t1,
        });
        sess.spikeSets = res.sets || [];
        sess.spikeDraft = null;
        BARRY.activity.log('spikes.commit',
          { name, n: (res.set || {}).n }, sess);

        // Committing used to stop here, which left the marks visible but
        // untouchable: not events, so not nameable, colorable, or
        // exportable as events. Putting them on the trace is what people
        // meant by committing them, so it happens now and says so.
        const saved = (res.sets || []).find((x) => x.name === name)
                   || res.set || null;
        const n = saved ? spikesToEvents(sess, saved) : 0;

        closeModal(); render(); refreshSession(sess);
        if (!n) {
          toast('Committed "' + name + '" \u2014 marks are now solid', 'ok');
        }
        BARRY.refreshSync();
      } catch (e) { toast(e.message, 'err', 7000); }
    };

    const setList = el('div', { class: 'bm-list' });
    for (const st of sess.spikeSets) {
      const onTrace = sess.events.some((e) => e.spike_set === st.id);
      setList.appendChild(el('div', { class: 'bm-row' }, [
        el('span', { class: 'stat-chip committed-chip', text: st.n + '' }),
        el('span', { text: st.name }),
        el('span', { class: 't', text: (st.params || {}).threshold != null
          ? st.params.threshold + (st.params.threshold_mode === 'sd' ? ' SD' : ' uV') : '' }),
        el('button', {
          class: 'mini' + (onTrace ? ' active' : ''),
          text: onTrace ? 'on the trace' : 'Add to events',
          title: onTrace
            ? 'Already on the trace as events — click to refresh the copy'
            : 'Copy these marks onto the trace as events, so they can be '
              + 'named, colored, hidden, stepped through and exported like '
              + 'any other event',
          onclick: (e) => {
            e.stopPropagation();
            spikesToEvents(sess, st);
            render(); refreshSession(sess); openSpikes(index, sess);
          },
        }),
        el('span', {
          class: 'x', text: '\u2715', title: 'Delete this set',
          onclick: async () => {
            try {
              const res = await apiPost('/api/spikes/delete',
                { identity: sess.identity, id: st.id });
              sess.spikeSets = res.sets || [];
              BARRY.activity.log('spikes.delete', { name: st.name }, sess);
              render(); refreshSession(sess); openSpikes(index, sess);
            } catch (e) { toast(e.message, 'err'); }
          },
        }),
      ]));
    }

    showModal(el('div', {}, [
      el('div', { class: 'mh' }, [
        el('h3', { text: 'Threshold spike labeling' }),
        el('span', { class: 'sub', text: sess.identity.label || sess.info.name }),
        el('div', { class: 'spacer' }),
        el('button', { class: 'close-x',
          html: '<svg viewBox="0 0 20 20"><path d="M5 5l10 10M15 5L5 15"/></svg>',
          onclick: closeModal }),
      ]),
      el('div', { class: 'mb' }, [
        el('div', { class: 'wiz-grid' }, [
          el('div', {}, [
            el('div', { class: 'section-label', text: 'Detector' }),
            el('div', { class: 'field' }, [
              el('label', { text: 'How to set the threshold' }),
              el('div', { class: 'seg', id: 'thrMode' }, [
                el('button', {
                  class: P.threshold_mode === 'uv' ? '' : 'active',
                  text: 'Relative (\u00d7 SD)',
                  title: 'A multiple of each channel\u0027s own noise level. '
                       + 'Adapts to channels of different quality.',
                  onclick: () => setThresholdMode(P, 'sd'),
                }),
                el('button', {
                  class: P.threshold_mode === 'uv' ? 'active' : '',
                  text: 'Amplitude (\u00b5V)',
                  title: 'A plain voltage. The same bar on every channel, '
                       + 'and the number means what it says.',
                  onclick: () => setThresholdMode(P, 'uv'),
                }),
              ]),
            ]),
            num('Threshold', 'threshold',
                P.threshold_mode === 'uv' ? 5 : 0.5,
                P.threshold_mode === 'uv'
                  ? 'Microvolts. A crossing of this amplitude counts, on every '
                    + 'channel alike.'
                  : 'Multiples of a robust SD, computed per channel from the '
                    + 'median absolute deviation \u2014 so one big artifact '
                    + 'cannot raise the bar above every real event.'),
            el('div', { class: 'field' }, [
              el('label', { text: 'Polarity' }),
              el('select', { onchange: (e) => { P.polarity = e.target.value; } }, [
                el('option', { value: 'neg', text: 'Negative-going',
                  selected: P.polarity === 'neg' ? 'selected' : null }),
                el('option', { value: 'pos', text: 'Positive-going',
                  selected: P.polarity === 'pos' ? 'selected' : null }),
                el('option', { value: 'abs', text: 'Either',
                  selected: P.polarity === 'abs' ? 'selected' : null }),
              ]),
            ]),
            num('Refractory (ms)', 'refractory_ms', 0.5,
                'Minimum gap between marks on one channel.'),
            el('label', { class: 'toggle' + (P.merge_channels ? ' on' : '') }, [
              el('input', {
                type: 'checkbox', checked: P.merge_channels ? 'checked' : null,
                onchange: (e) => { P.merge_channels = e.target.checked; },
              }),
              el('span', { text: 'Merge simultaneous channels into one event' }),
            ]),
            num('Merge window (ms)', 'merge_ms', 0.5, null),
            el('label', { class: 'toggle' + (P.whole ? ' on' : ''),
                          style: 'margin-top:8px' }, [
              el('input', {
                type: 'checkbox', checked: P.whole ? 'checked' : null,
                onchange: (e) => { P.whole = e.target.checked; },
              }),
              el('span', { text: 'Whole recording (not just this window)' }),
            ]),
            el('div', { class: 'hint', style: 'margin-top:8px;font-size:11px;color:var(--text-3)',
              text: 'Detection uses the filters currently applied to the pane '
                  + '(HP ' + sess.hp + ' / LP ' + sess.lp + ' / notch ' + sess.notch + ').' }),
          ]),
          el('div', {}, [
            el('div', { class: 'section-label', text: 'Result' }),
            status,
            perCh,
            el('div', { class: 'section-label', text: 'Committed sets' }),
            setList.childNodes.length ? setList
              : el('div', { class: 'tree-empty', text: 'Nothing committed yet.' }),
            el('p', { style: 'font-size:11.5px;color:var(--text-3);line-height:1.6',
              text: 'Draft marks are drawn faint and dashed. Committing saves them '
                  + 'to GUI_logs and they become solid.' }),
          ]),
        ]),
      ]),
      el('div', { class: 'mf' }, [
        el('button', { class: 'btn ghost', text: 'Detect', onclick: run }),
        sess.spikeDraft ? el('button', {
          class: 'btn ghost sm', text: 'Discard draft',
          onclick: () => {
            sess.spikeDraft = null;
            closeModal(); render(); refreshSession(sess);
          },
        }) : null,
        el('div', { class: 'spacer' }),
        el('button', { class: 'btn ghost', text: 'Close', onclick: closeModal }),
        el('button', { class: 'btn', text: 'Commit draft', onclick: commit }),
      ]),
    ]));

    if (sess.spikeDraft) showDraft(sess.spikeDraft);
  }

  function labelForPanel(id) {
    const d = XF.panelDefs.find((p) => p.id === id);
    if (d) return d.name;
    return ({ video: 'Video', tracking: 'Position tracking' })[id] || id;
  }

  /* Re-read a session after a read option changed, without losing your place.

     Invert changes how the file is decoded, so the session has to
     be reopened -- but throwing away the window, gain and filters every time
     someone toggles polarity would be unusable. */
  /* What a reopen has to work out again, because it describes the file or
     depends on the channel list. Everything else is carried across.

     This used to be the other way round -- a list of things to keep -- and
     it had drifted: curation and StrataScope state were not on it, so
     toggling a read option in the middle of labelling silently threw away the
     dentate spike marks you were making. A deny-list cannot drift the same
     way, because a field added later is carried over by default, which is
     the safe direction to be wrong in. */
  const REDERIVED_ON_REOPEN = new Set([
    'id',        // its handle in XF.sessions; the new one owns the slot
    'info',      // channels, duration, fs -- the reason for reopening
    'win',       // samples already fetched, read the old way
  ]);

  async function reopenSameView(sess) {
    const panes = XF.panes.map((p) => (p && p.sessionId === sess.id) ? p : null);
    const wasCurating = !!(BARRY.curate && BARRY.curate.active);
    const wasStrata = !!(BARRY.strata && BARRY.strata.active);

    const reopened = await openSession(sess.path, {
      invert: sess.invert, replace: sess.id,
    });
    if (!reopened) return;
    for (const k of Object.keys(sess)) {
      if (REDERIVED_ON_REOPEN.has(k)) continue;
      reopened[k] = sess[k];
    }
    /* The selection comes across: every channel is read both times, so an
       index means the same wire. Only what is no longer there is dropped --
       a file can have gone missing between the two reads. */
    const nNow = reopened.info.channels.length;
    reopened.sel = new Set(Array.from(sess.sel).filter((i) => i < nNow));
    panes.forEach((p, i) => { if (p) XF.panes[i] = { ...p, sessionId: reopened.id }; });

    /* The modes hold their own reference to the session object. Without
       this they keep drawing onto the one that was just replaced, which
       looks exactly like the labels having been lost. */
    if (wasCurating && BARRY.curate.rebind) BARRY.curate.rebind(reopened);
    if (wasStrata && BARRY.strata.rebind) BARRY.strata.rebind(reopened);

    /* A reopen only ever happens because invert changed, and it is part
       of the saved state. Saving here rather than at each
       call site means it cannot be forgotten by a new one -- including the
       path where another window told us to change. */
    queueSaveState(reopened);

    render();
    refreshAll();
  }

  const isImagePanel = (p) => ['voltage', 'csd', 'theta', 'bandpower',
                             'spectrogram', 'scalogram'].includes(p);
  const firstSel = (sess) => (sess.sel.size ? Math.min(...sess.sel) : 0);

  /* The side channel rail used to live here: a row per channel down the
     right of every raster pane, with a bad-marking button on each.

     It went when the channel selection was consolidated into one control,
     because it moved and changed shape depending on the panel -- "The
     Channel selection moves when it is not a voltage raster, just keep it
     in the same spot with the same formatting". `channelPop` and `chanList`
     above are what replaced it: the `Ch` menu in the pane's own strip, in
     the same place whatever the pane is showing.

     The function stayed behind, unreachable, for long enough that a harness
     went on looking for its markup and reporting the absence as a fault. */


  /* The first or second half of the recording's channels, in file order.

     On a dual implant that is one array or the other, which is what it is
     for; on anything else it is half the shank. An odd count gives the
     middle channel to the first half. */
  function halfOf(sess, kind) {
    const all = sess.info.channels || [];
    const cut = Math.ceil(all.length / 2);
    return kind === 'first' ? all.slice(0, cut) : all.slice(cut);
  }

  function halfTitle(sess, kind) {
    const h = halfOf(sess, kind);
    if (!h.length) return 'No channels in this half';
    return 'Channels ' + h[0].number + '–' + h[h.length - 1].number
           + ' (' + h.length + ')';
  }

  /* The picks in the Ch menu, which narrow the selection and combine:
     parity (even | odd), half (first | second), and good. A pick is a
     switch, and the two in a pair exclude each other. Held on the session
     while they describe what is drawn; a channel ticked or unticked by
     hand ends that, and they read as off again (chanList). */
  function pickState(sess) {
    if (!sess.chanPick) sess.chanPick = { parity: null, half: null, good: false };
    return sess.chanPick;
  }

  function applyPicks(sess) {
    const st = pickState(sess);
    const first = new Set(halfOf(sess, 'first').map((c) => c.index));
    sess.sel.clear();
    for (const c of sess.info.channels || []) {
      if (st.parity && ((c.number % 2 === 0) !== (st.parity === 'even'))) continue;
      if (st.half && (first.has(c.index) !== (st.half === 'first'))) continue;
      if (st.good && (sess.bad.has(c.number) || c.bad)) continue;
      sess.sel.add(c.index);
    }
  }

  function quickSelect(sess, kind) {
    const all = sess.info.channels;
    const st = pickState(sess);
    if (kind === 'all' || kind === 'none' || kind === 'invert') {
      st.parity = null; st.half = null; st.good = false;
    }
    if (kind === 'all') all.forEach((c) => sess.sel.add(c.index));
    else if (kind === 'none') sess.sel.clear();
    else if (kind === 'invert') all.forEach((c) => sess.sel.has(c.index) ? sess.sel.delete(c.index) : sess.sel.add(c.index));
    else {
      if (kind === 'even' || kind === 'odd') st.parity = st.parity === kind ? null : kind;
      else if (kind === 'first' || kind === 'second') st.half = st.half === kind ? null : kind;
      else if (kind === 'good') st.good = !st.good;
      else return;
      applyPicks(sess);
    }
  }

  /* Marking channels bad: one from the lane beside the traces or the Ch
     menu, or a typed list from that menu.

     What is sent is the CHANGE, never the whole list. The whole list was
     this window's copy, read when the recording opened. So two clicks a
     moment apart could be saved in the wrong order, losing the second, and
     a channel marked in Doppler, Incisor or Braces after the recording
     opened here was wiped by the next click here. The server applies the
     change to what is on record and answers with the list as it now
     stands, and the lanes are drawn from that answer.

     A failed save takes the mark back off. A lane drawn bad that is not bad
     on record looks saved and is gone the next time the recording opens --
     the one outcome this must not have. */
  function toggleBad(sess, number) {
    const on = !sess.bad.has(number);
    return changeBad(sess, on ? [number] : [], on ? [] : [number]);
  }

  async function changeBad(sess, add, remove) {
    add = (add || []).map(Number);
    remove = (remove || []).map(Number);
    if (!add.length && !remove.length) return true;
    const draw = () => {
      render();
      refreshSession(sess);
      // Tell the other windows. This was missing entirely, which is why
      // hiding a channel propagated and marking one bad did not.
      publishFacts(sess);
    };
    add.forEach((n) => sess.bad.add(n));
    remove.forEach((n) => sess.bad.delete(n));
    draw();

    if (!sess.identity || sess.identity.mouse == null) {
      toast('Marked locally — this recording has no detectable mouse/session id, '
            + 'so it cannot be saved across machines.', 'err', 7000);
      return false;
    }
    const seq = (sess.badSeq = (sess.badSeq || 0) + 1);
    try {
      /* The whole list rides along for a Jarvis still running the code
         from before this: it reads only `bad_channels`, and sent the
         change alone it would have saved an empty list. */
      const res = await apiPost('/api/session/bad', {
        identity: sess.identity, add, remove,
        bad_channels: Array.from(sess.bad),
      });
      // Only the newest answer is drawn. An older one landing late would
      // put back a mark that the click after it took off.
      if (seq === sess.badSeq && Array.isArray(res.bad_channels)) {
        adoptBad(sess, res.bad_channels);
      }
      BARRY.refreshSync();
      return true;
    } catch (e) {
      add.forEach((n) => sess.bad.delete(n));
      remove.forEach((n) => sess.bad.add(n));
      draw();
      toast('Not saved, so the mark was taken back off: ' + e.message,
            'err', 9000);
      return false;
    }
  }

  /* The list on record, onto every tab showing this recording.

     One recording can be open twice -- reached by two paths, or
     duplicated -- and the tab that was not clicked kept its old list. */
  function adoptBad(sess, list) {
    const want = list.map(Number).sort((a, b) => a - b).join(',');
    const key = sessKey(sess);
    let changed = false;
    for (const id of XF.order) {
      const s = XF.sessions[id];
      if (!s || sessKey(s) !== key) continue;
      if (Array.from(s.bad).sort((a, b) => a - b).join(',') === want) continue;
      s.bad = new Set(list.map(Number));
      refreshSession(s);
      changed = true;
    }
    if (changed) { render(); publishFacts(sess); }
  }

  /* What is on record, asked again each time the trace view comes back
     into sight.

     A recording stays open here while you are elsewhere, and its bad list
     was read once, when it opened. A channel marked since -- in Doppler,
     Incisor, Braces, or on another machine -- is on the record and was not
     on these lanes, which reads exactly like a mark that did not save. */
  async function rereadBad() {
    const asked = new Set();
    for (const id of XF.order.slice()) {
      const s = XF.sessions[id];
      const gid = s && s.identity && s.identity.gid;
      if (!gid || asked.has(gid)) continue;
      asked.add(gid);
      const seq = s.badSeq || 0;
      try {
        const res = await api('/api/session/bad/' + encodeURIComponent(gid));
        // A click made while this was asking is newer than its answer.
        if (res.ok && (s.badSeq || 0) === seq && XF.sessions[id]) {
          adoptBad(s, res.bad_channels || []);
        }
      } catch (e) { /* the next look asks again */ }
    }
  }

  /* "4, 6, 32-56, 59" -> channel numbers, and what could not be read.

     Ranges run either way round, and anything that is not a channel on
     this recording is reported rather than silently dropped -- a typo of
     "5-9" for "59" would otherwise mark five channels and say nothing. */
  function parseChannelList(text, sess) {
    const have = new Set(sess.info.channels.map((c) => Number(c.number)));
    const nums = new Set();
    const unread = [];
    const missing = [];
    for (const part of String(text || '').split(/[,;\s]+/)) {
      if (!part) continue;
      const m = /^(\d+)(?:\s*[-–:]\s*(\d+))?$/.exec(part);
      if (!m) { unread.push(part); continue; }
      let a = Number(m[1]);
      let b = m[2] != null ? Number(m[2]) : a;
      if (a > b) [a, b] = [b, a];
      if (b - a > 4096) { unread.push(part); continue; }
      for (let n = a; n <= b; n++) {
        if (have.has(n)) nums.add(n); else missing.push(n);
      }
    }
    return { nums: Array.from(nums).sort((a, b) => a - b), unread, missing };
  }

  /* Contiguous runs, for saying back what a list came to: "32–56", not
     twenty-five numbers. */
  function runsOf(nums) {
    const out = [];
    let i = 0;
    while (i < nums.length) {
      let j = i;
      while (j + 1 < nums.length && nums[j + 1] === nums[j] + 1) j++;
      out.push(j > i ? nums[i] + '–' + nums[j] : String(nums[i]));
      i = j + 1;
    }
    return out.join(', ');
  }

  /* The typed list in the Ch menu: mark them all bad, or clear them all. */
  function bulkBadRow(sess) {
    const input = el('input', {
      type: 'text', class: 'bulk-bad-in',
      placeholder: 'e.g. 4, 6, 32-56, 59',
      'aria-label': 'Channels to mark bad, as a list',
      spellcheck: 'false',
    });
    const say = el('div', { class: 'bulk-bad-say hint quiet' });
    const preview = () => {
      const p = parseChannelList(input.value, sess);
      const bits = [];
      if (p.nums.length) {
        bits.push(p.nums.length + ' channel' + (p.nums.length === 1 ? '' : 's')
                  + ': ' + runsOf(p.nums));
      }
      if (p.missing.length) {
        bits.push('not on this recording: ' + runsOf(p.missing));
      }
      if (p.unread.length) bits.push('could not read: ' + p.unread.join(' '));
      say.textContent = bits.join(' · ');
      say.classList.toggle('warn', !!(p.missing.length || p.unread.length));
      return p;
    };
    input.addEventListener('input', preview);
    const go = async (mark) => {
      const p = preview();
      if (!p.nums.length) {
        // What could not be read stays on screen; it says why.
        if (!say.textContent) {
          say.textContent = 'Type channel numbers first, like 4, 6, 32-56, 59.';
        }
        say.classList.add('warn');
        return;
      }
      const ok = await changeBad(sess, mark ? p.nums : [], mark ? [] : p.nums);
      BARRY.activity.log('channels.bad.bulk',
                         { mark, n: p.nums.length, list: runsOf(p.nums) }, sess);
      if (!ok) return;          // the list stays in the box to try again
      toast((mark ? 'Marked bad and saved: ' : 'Cleared and saved: ')
            + 'CSC ' + runsOf(p.nums), 'ok', 4000);
      input.value = '';
      say.textContent = '';
      // The rows below say ok / bad, and the menu will not repaint under
      // a box that still has the cursor in it.
      input.blur();
      repaintMenu();
    };
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); go(true); }
    });
    return el('div', {}, [
      popRow('Mark bad', [
        el('div', { class: 'bulk-bad' }, [
          input,
          el('button', { class: 'mini', text: 'Mark bad',
            title: 'Mark every channel in the list bad, and save it',
            onclick: () => go(true) }),
          el('button', { class: 'mini', text: 'Clear',
            title: 'Take the bad mark off every channel in the list',
            onclick: () => go(false) }),
        ]),
      ]),
      say,
    ]);
  }

  /* ---------- the plot area ---------- */
  function panePlot(index, pane, sess) {
    const host = el('div', { class: 'pane-plot' });

    /* Slivers for whatever has been folded away. Inside the pane, so it is
       obvious which bar each one brings back -- and only present when there
       is something to restore, so an untouched pane has none of them. */
    /* Not the channel column: its way back is in its own gutter, where it
       folded to (alignChannelRows), and a second arrow up here was two
       ways back to one thing. */
    const folded = ['heads', 'strip'].filter((k) => !XF.chrome[k]);
    if (folded.length) {
      host.appendChild(el('div', { class: 'unfold-row' },
                          folded.map(unfoldStrip)));
    }

    if (pane.panel === 'video') {
      host.appendChild(buildVideo(sess));
      return host;
    }
    if (pane.panel === 'tracking') {
      const c = el('canvas', { class: 'track-canvas' });
      host.appendChild(el('div', { class: 'pane-canvas-host' }, [c]));
      pane._track = c;
      loadTracking(index, pane, sess);
      return host;
    }

    if (pane.panel === 'traces') {
      const canvas = el('canvas');
      const readout = el('div', { class: 'cursor-readout pane-readout' });
      // Same rule as the image panes: if the samples are still in hand
      // after a rebuild there is nothing to wait for, and an overlay that
      // says "reading channels" over a trace that is already drawn is a lie.
      const loading = el('div', {
        class: 'plot-loading'
             + (paneWin(pane, sess) ? ' hidden' : ''),
      }, [loader('Voltage traces', 'reading channels')]);
      const overlay = el('div', { class: 'ch-overlay' });
      const cHost = el('div', { class: 'pane-canvas-host' },
                       [canvas, overlay, readout, loading]);
      host.appendChild(cHost);
      pane._canvas = canvas; pane._readout = readout; pane._loading = loading;
      pane._overlay = overlay;
      watchResize(cHost, index);
      wireTraceCanvas(index, pane, sess, canvas, readout);
      wirePlacement(index, pane, sess, cHost);
      wireTimeGrab(index, pane, sess, cHost);
    } else {
      // No alt text and hidden until loaded: an <img> with no src renders the
      // browser's broken-image glyph, which reads as an error, not a wait.
      const img = el('img', { alt: '', class: 'hidden' });
      const gridCv = el('canvas', { class: 'raster-grid' });
      /* Whether this pane already has a picture to show.

         renderPanes tears every pane down and builds it again -- which is
         what happens when you fold a bar away -- and the new <img> starts
         with no src. Nothing put it back, and the loading overlay below is
         created visible and only ever hidden by a fetch, so folding a bar
         left every image panel stuck on "rendering" for good.

         The data survived the rebuild in pane._panelData, so it goes
         straight back on. No request, no wait. */
      const have = pane._panelData && pane._panelData.image;
      img.addEventListener('load', () => {
        img.classList.remove('hidden');
        // Draw the rules here, not when the data arrives: until the image is
        // laid out the overlay has no size to draw into. This is why the grid
        // never appeared -- it was only ever drawn on a resize or a pane
        // rebuild, moments when the panel data was usually not there yet.
        drawRasterGrid(pane, pane._panelData);
      });
      const loading = el('div', {
        class: 'plot-loading' + (have ? ' hidden' : ''),
      }, [loader(labelForPanel(pane.panel), 'rendering')]);
      const readout = el('div', { class: 'cursor-readout pane-readout' });
      const iHost = el('div', { class: 'pane-img-host' }, [img, gridCv, readout, loading]);
      pane._grid = gridCv;
      host.appendChild(iHost);
      pane._img = img; pane._loading = loading; pane._readout = readout;
      if (have) {
        img.src = pane._panelData.image;
        img.classList.remove('hidden');
        showPanelInfo(pane, pane._panelData);
        // After layout, or the image has no measured box to be placed in.
        requestAnimationFrame(() => {
          placePanelImage(pane, sess, pane._panelData);
          drawRasterGrid(pane, pane._panelData);
        });
      }
      wireImagePane(index, pane, sess, iHost);
      wirePlacement(index, pane, sess, iHost);
      wireTimeGrab(index, pane, sess, iHost);
      watchResize(iHost, index);
    }

    const mini = el('canvas');
    /* The overview, and a grip to make it taller.

       Forty pixels is enough to see where you are in the recording and not
       enough to read anything in it -- which matters the moment something
       is drawing marks down there, because a whole recording of them in
       forty pixels is a smear. Dragged from the line above it, remembered
       for next time, and double-clicked back to where it started. */
    const bar = el('div', { class: 'pane-timebar' }, [
      el('div', { class: 'pane-timebar-grip', title:
        'Drag to make the overview taller \u00b7 double-click to reset' }),
      mini,
    ]);
    bar.style.height = stripHeight() + 'px';
    wireStripResize(bar, index);
    host.appendChild(bar);
    pane._mini = mini;
    wireMini(index, pane, sess, mini);
    return host;
  }

  /* ==================================================================
     Data fetching
     ================================================================== */
  function refreshAll() {
    for (let i = 0; i < XF.nPanes; i++) refreshPane(i);
  }

  function refreshSession(sess) {
    XF.panes.forEach((p, i) => { if (p && p.sessionId === sess.id) refreshPane(i); });
  }

  /* Repaint every pane of a recording from what it already holds. */
  function drawSession(sess) {
    for (const i of panesOf(sess)) drawPane(i);
  }

  /* Every strip that speaks for this recording: the master, or each
     pane's own. Called when a drag is let go or a read lands, never per
     input event -- rebuilding a strip replaces the slider under the
     pointer. A read cannot land on a drag: dragging pins the scale, and
     only an unpinned one is rebuilt on arrival. */
  /* The trace scale's number and slider, set in place on every strip that
     shows it. Leaves alone a box somebody is typing in or a slider being
     dragged, and any strip whose scale is a colour scale. */
  function syncScaleNumbers(sess) {
    const m = sess.ylim != null ? sess.ylim : sessAuto(sess);
    if (!m) return;
    const at = XF.master >= 0 ? [XF.master] : panesOf(sess);
    for (const i of at) {
      const p = XF.panes[i];
      if (!p || p.panel !== 'traces') continue;
      const host = stripHost(i);
      const ctl = host && host.querySelector('.scale-ctl');
      if (!ctl) continue;
      const num = ctl.querySelector('.scale-num');
      const sl = ctl.querySelector('.scale-slider');
      if (num && document.activeElement !== num) {
        num.value = String(round(m, m < 10 ? 3 : 1));
      }
      if (sl && document.activeElement !== sl) {
        sl.value = String(scaleToSlider(m));
      }
    }
  }

  function refreshSessionControls(sess) {
    if (XF.master >= 0) { refreshControls(XF.master); return; }
    for (const i of panesOf(sess)) refreshControls(i);
  }

  /* A horizontal strip that a vertical wheel cannot reach is a strip whose
     right-hand end nobody finds. */
  function wireStripScroll(strip) {
    strip.addEventListener('wheel', (e) => {
      if (e.deltaY === 0 || e.shiftKey) return;
      if (strip.scrollWidth <= strip.clientWidth) return;
      e.preventDefault();
      strip.scrollLeft += e.deltaY;
    }, { passive: false });
  }

  /* Rebuild just this pane's header.

     The event counter lives there and says which mark the window is on, so
     it has to be redrawn when the window moves. refreshControls only ever
     touched the control strip, which is why the counter looked frozen. */
  function refreshHead(index) {
    const box = paneBox(index);
    if (!box || !box.classList.contains('pane')) return;
    const pane = XF.panes[index], sess = sessionOf(pane);
    if (!sess) return;
    const old = box.querySelector('.pane-head');
    if (!old || !old.isConnected || old.parentNode !== box) return;
    box.replaceChild(paneHead(index, pane, sess), old);
  }

  function refreshControls(index) {
    refreshHead(index);
    // Cheap: rebuild just the one strip -- this pane's, or the master.
    const box = stripHost(index);
    /* Only a menu open on THIS strip is touched, and it is moved onto the
       rebuilt button rather than shut. This used to close whatever menu was
       open, anywhere: a CSD pane's colour range arriving shut the Ch menu
       somebody had open on the traces pane beside it, half way through
       combining two picks. */
    const mine = !!(openMenu && openMenu.button && box
                    && box.contains(openMenu.button));
    if (!box) return;
    // When one strip speaks for every pane, it is built from the pane it
    // speaks for, not from whichever one happened to change.
    const at = XF.master >= 0 ? XF.master : index;
    const pane = XF.panes[at], sess = sessionOf(pane);
    if (!sess) return;
    // Guarded: a rebuild triggered while an earlier one was still in flight
    // could find the node it meant to replace already gone, and replaceChild
    // throws NotFoundError for that. Nothing here is worth an exception.
    const old = box.querySelector('.pane-ctl');
    if (!old || !old.isConnected || old.parentNode !== box) return;
    const strip = paneControls(at, pane, sess);
    if (XF.master >= 0) strip.classList.add('is-master');
    const left = old.scrollLeft;
    old.replaceWith(strip);
    wireStripScroll(strip);
    strip.scrollLeft = left;      // stay where the user had scrolled to
    if (mine) repaintMenu();

    // Swapping the strip can change its height, which restretches the canvas
    // underneath it. Redraw once the new height is in effect or the traces
    // drift away from everything positioned in DOM pixels.
    requestAnimationFrame(() => redrawGeometry(index));
  }

  /* Re-fit and repaint a pane at its current size, without re-fetching. */
  function redrawGeometry(index) {
    const pane = XF.panes[index];
    const sess = sessionOf(pane);
    if (!pane || !sess) return;
    if (pane.panel === 'traces') {
      if (paneWin(pane, sess)) drawPane(index);
      drawMini(index, pane, sess);
    } else if (pane._panelData) {
      drawRasterGrid(pane, pane._panelData);
    }
  }

  const debouncers = {};
  /* When each pane was last asked to refresh, so a burst can be told from
     a single move. */
  const lastAsk = {};

  /* How long a pane waits before it actually fetches.

     80 ms coalesces a drag, which is what it was for, and coalesces nothing
     at all when the window moves once every few hundred milliseconds -- a
     keystroke pass through candidates. The traces are cheap and should stay
     that responsive. An image panel is half a second to two and a half
     seconds of work on 64 channels, so asking for one per keystroke buries
     the server in renders for windows nobody is looking at any more.

     So an image panel waits long enough to be sure you have stopped. The
     wait is only long while you are moving: land on a candidate and stay
     there, and the next fetch is as quick as it ever was. */
  const PANEL_SETTLE = 420;

  function refreshDelay(index) {
    const pane = XF.panes[index];
    if (!pane || !isImagePanel(pane.panel)) return 80;
    const now = performance.now();
    const since = now - (lastAsk[index] || 0);
    lastAsk[index] = now;
    return since < 900 ? PANEL_SETTLE : 80;
  }

  /* What the wait is for.

     `loader(label, sub)` builds its text once, when the pane is built, so
     the overlay said "reading channels" whatever was being asked for. This
     rewrites the two lines per request -- cheap, and the only chance to be
     specific about a read that can take ten times as long. */
  const PANEL_WORDS = {
    traces: 'Voltage traces', voltage: 'Voltage raster', csd: 'CSD raster',
    theta: 'Theta CSD', bandpower: 'Band power',
    spectrogram: 'Spectrogram', scalogram: 'Scalogram',
  };

  function sayLoading(pane, sess) {
    const host = pane && pane._loading;
    if (!host) return;
    const strong = host.querySelector('.loader-text strong');
    const sub = host.querySelector('.loader-text span');
    const fs = (sess && sess.info && sess.info.fs) || 0;
    const rate = fs >= 1000 ? Math.round(fs / 1000) + ' kHz'
                            : (fs ? Math.round(fs) + ' Hz' : '');
    const nch = (sess && sess.sel && sess.sel.size) || 0;
    const chans = nch ? nch + ' channel' + (nch === 1 ? '' : 's') : '';
    const bits = [];
    if (pane.fullRate) {
      if (rate) bits.push('every sample at ' + rate);
      const fw = filtOf(pane, sess);
      if (fw.hp || fw.lp || fw.notch) {
        bits.push('exact filters, no shortcut');
      }
      if (pane.panel === 'bandpower' && rate) {
        bits.push('filters designed at ' + rate);
      }
      if (chans) bits.push(chans);
    } else {
      if (chans) bits.push(chans);
      if (pane.panel === 'bandpower') bits.push('one filter per band');
      else if (pane.panel === 'scalogram') bits.push('wavelet transform');
      else if (pane.panel === 'spectrogram') bits.push('short-time Fourier');
      else if (pane.panel === 'theta') {
        bits.push('4–12 Hz, then the second spatial derivative');
      }
    }
    if (strong) {
      strong.textContent = pane.fullRate
        ? 'Full rate — the slow read'
        : (PANEL_WORDS[pane.panel] || 'Reading');
    }
    if (sub) sub.textContent = bits.join('  \u00b7  ');
  }

  function refreshPane(index) {
    clearTimeout(debouncers[index]);
    debouncers[index] = setTimeout(() => doRefreshPane(index),
                                   refreshDelay(index));
  }

  async function doRefreshPane(index) {
    const pane = XF.panes[index];
    const sess = sessionOf(pane);
    if (!pane || !sess) return;

    if (pane.panel === 'video') { syncVideo(pane, sess); return; }
    if (pane.panel === 'tracking') { drawTracking(index, pane, sess); return; }

    if (pane.panel === 'traces') {
      await fetchTraces(index, pane, sess);
    } else {
      await fetchImagePanel(index, pane, sess);
    }
    drawMini(index, pane, sess);
  }

  /* How many rows a pane opening onto nothing asks for first (fetchTraces). */
  const EARLY_ROWS = 16;

  /* The first rows' answer, laid out as the whole window will be: one lane
     per channel the pane asked for, in the same order, the ones not here yet
     empty (`pending`). Lanes, labels and the channel column are then where
     they will stay when the whole answer lands. */
  function earlyWin(early, chans, sess) {
    const got = new Map(early.series.map((s) => [s.number, s]));
    const n = early.n_points || 0;
    const info = (sess.info && sess.info.channels) || [];
    const series = chans.map((i) => {
      const c = (info[i] && info[i].index === i) ? info[i]
        : (info.find((x) => x.index === i) || { index: i, number: i, label: 'CSC' + i });
      return got.get(c.number) || {
        label: c.label, number: c.number, index: c.index, bad: !!c.bad,
        min: new Array(n).fill(null), max: new Array(n).fill(null),
        pending: true,
      };
    });
    return Object.assign({}, early, { series, early: true });
  }

  async function fetchTraces(index, pane, sess) {
    if (!sess.sel.size) { sess.win = null; drawPane(index); return; }
    // A column with nothing in it draws nothing, rather than falling through
    // to the whole array and quietly showing the wrong contacts.
    if (!paneChans(pane, sess).length) {
      pane._req = (pane._req || 0) + 1;      // a read in flight is now stale
      pane._win = null;
      if (pane._loading) pane._loading.classList.add('hidden');
      drawPane(index);
      return;
    }
    // Per-PANE request id. A per-session counter made two panes onto the same
    // recording cancel one another, so whichever asked second was the only one
    // that ever rendered.
    const id = (pane._req = (pane._req || 0) + 1);
    if (pane._loading) pane._loading.classList.remove('hidden');
    sayLoading(pane, sess);
    const px = Math.max(200, Math.floor((pane._canvas ? pane._canvas.clientWidth : 900) - 70));
    const chans = paneChans(pane, sess);
    const ask = {
      path: sess.path, invert: sess.invert,
      t0: sess.t0, t1: sess.t0 + sess.span,
      channels: chans,
      px, highpass: filtOf(pane, sess).hp, lowpass: filtOf(pane, sess).lp,
      notch: filtOf(pane, sess).notch,
      mode: 'voltage', spacing_um: sess.spacing,
      bad_channels: Array.from(sess.bad),
      ylim: sess.ylim,
      full_rate: !!pane.fullRate,
    };
    /* A pane opening onto nothing: its first rows first (2026-10-22).

       A window costs the server per channel. Measured on a 128-channel
       recording: 16 channels in 0.24-0.4 s, all 128 in 2-3.5 s. So a big
       recording opened onto an empty pane and nothing at all for those
       seconds, and then every trace at once. When this pane has nothing on
       it, its first EARLY_ROWS channels are asked for as well, next to the
       whole read, and drawn the moment they land -- every lane in place, the
       rest empty until the whole answer replaces the lot. The whole answer
       is the same request as always, so what is left on screen is exactly
       what it was.

       Only onto nothing. Once traces are showing, a pan or a filter change
       keeps them until the new window is whole, rather than trading a full
       picture for a mostly empty one. */
    let whole = false;
    // A whole window on screen, for this pane. First rows alone do not count.
    const shown = () => {
      const w = paneWin(pane, sess);
      return w && !w.early ? w : null;
    };
    const heldWin = pane._win && pane._win.early ? null : pane._win;
    if (!pane.fullRate && chans.length > EARLY_ROWS + 8 && !shown()) {
      apiPost('/api/csc/window', Object.assign({}, ask,
                                               { channels: chans.slice(0, EARLY_ROWS) }))
        .then((early) => {
          if (whole || id !== pane._req || XF.panes[index] !== pane
              || !XF.sessions[sess.id] || shown()) return;
          if (!early || !early.series || !early.series.length) return;
          pane._win = earlyWin(early, chans, sess);
          if (pane._loading) pane._loading.classList.add('hidden');
          try { drawPane(index); }
          catch (err) { reportClientError('drawPane', err.message, err.stack); }
        })
        .catch(() => { /* the whole read reports what went wrong */ });
    }
    /* TWO BANDS ON ONE TRACE (2026-10-27: "two overlapping lines, not two
       separate windows"). With `sess.dual` set -- a second filter's corners
       -- every traces pane of the recording reads its window a second time
       through it, beside the first read, and draws it over the first in a
       colour of its own. The same channels, the same points, so the two
       lines sit on one lane. */
    const dual = sess.dual && !pane.fullRate ? sess.dual : null;
    const dualAsk = dual ? apiPost('/api/csc/window', Object.assign({}, ask, {
      highpass: dual.hp || 0, lowpass: dual.lp || 0, notch: dual.notch || 0,
    })).catch(() => null) : null;
    try {
      const win = await apiPost('/api/csc/window', ask);
      whole = true;
      if (id !== pane._req) return;
      /* The pane can have been replaced while this was in flight -- a
         layout change, a tab switch -- and the recording closed. Then
         this answer belongs to nothing on screen: writing `sess.win` from
         one column's read is what drew half the channels in the H3 pane
         that replaced it. */
      if (XF.panes[index] !== pane || !XF.sessions[sess.id]) return;
      const before = sessAuto(sess);
      // Not from a pane with its own filter: `sess.win` is what another
      // trace pane draws while its own read is on the way.
      if ((!pane.channels || !pane.channels.length) && !pane.filt) sess.win = win;
      pane._win = win;
      pane._win2 = null;
      if (dualAsk) {
        const w2 = await dualAsk;
        if (id !== pane._req || XF.panes[index] !== pane) return;
        if (w2 && w2.series && w2.series.length === win.series.length
            && w2.n_points === win.n_points) {
          pane._win2 = Object.assign(w2, { dual });
        }
      }
      showPanelInput(pane, {
        input: [fmtTime(win.t0) + '\u2013' + fmtTime(win.t1)
                + ' (' + round(win.t1 - win.t0, 2) + ' s)',
                win.series.length + ' ch',
                filterWords(filtOf(pane, sess))
                  + (pane._win2 ? '  +  ' + filterWords(dual) + ' over it' : ''),
                sess.bad.size ? sess.bad.size + ' bad marked' : null,
                sess.invert ? 'inverted' : null,
               ].filter(Boolean).join('  \u00b7  '),
        // The trace is a min/max envelope unless somebody said otherwise,
        // and that decides whether waveform shape can be read off it.
        sampling: win.sampling,
        downsampled: win.downsampled,
        full_rate: win.full_rate,
      });
      // Drawing is separated from fetching so a render fault is reported as
      // one, instead of being mistaken for a failed request.
      try {
        /* The recording's automatic scale can have moved with this read,
           and every pane of it is drawn at that one -- so the others are
           redrawn, from what they already hold, and the strip says the
           new number -- written into the box, not by rebuilding the strip:
           a rebuild closes any open menu, and a filter change made in the
           Filter menu is exactly what moves this scale. */
        if (sess.ylim == null && sessAuto(sess) !== before) {
          drawSession(sess);
          syncScaleNumbers(sess);
        } else {
          drawPane(index);
        }
      } catch (err) {
        reportClientError('drawPane', err.message, err.stack);
      }
    } catch (e) {
      whole = true;
      if (id === pane._req) {
        // The first rows alone are not left standing as if they were the
        // window: back to what was there (nothing, or another pane's).
        if (pane._win && pane._win.early) {
          pane._win = heldWin;
          try { drawPane(index); } catch (err) { /* reported on the next draw */ }
        }
        toast(e.message, 'err');
      }
    } finally {
      if (pane._loading) pane._loading.classList.add('hidden');
    }
  }

  /* Ask the server to render the windows we are probably about to want.

     The expensive panels are the time-frequency ones, and the way they are
     used is a loop: jump to a candidate, look, decide, jump to the next.
     Every jump used to pay the full cost, including jumping back to one
     already seen. The server caches what it renders, so this just tells it
     which windows to have ready.

     Debounced, and superseding: changing the filters or the band makes every
     queued window wrong, and it is better to drop them than to render them
     and cache pictures nobody will ask for. */
  let warmTimer = null;

  function prewarmAround(index, times) {
    const pane = XF.panes[index];
    const sess = sessionOf(pane);
    if (!pane || !sess || !times || !times.length) return;
    // Only the panels worth the trouble. Traces come back in a few hundred
    // milliseconds and are fetched by a different route anyway.
    if (!isImagePanel(pane.panel)) return;
    clearTimeout(warmTimer);
    warmTimer = setTimeout(() => {
      const spec = panelSpec(index, pane, sess);
      if (!spec) return;
      apiPost('/api/panel/prewarm', {
        path: sess.path, invert: sess.invert,
        spec, times: times.slice(0, 48), limit: 12,
      }).catch(() => { /* speculative: a failure is not worth saying */ });
    }, 400);
  }

  /* The request for an image panel.

     Built in one place because the prewarmer sends the same thing with a
     different window, and the server keys its cache on the whole spec -- so
     a prewarmed render that differs by one field is a render nobody will
     ever collect. */
  function panelSpec(index, pane, sess) {
    if (!pane || !sess) return null;
    const spec = {
      path: sess.path, invert: sess.invert,
      panel: pane.panel, t0: sess.t0, t1: sess.t0 + sess.span,
      channels: paneChans(pane, sess),
      // Rows to draw faintly. Sent even when empty so a cached render from
      // the other mode is not collected by mistake -- the server keys its
      // cache on the whole spec.
      highpass: filtOf(pane, sess).hp, lowpass: filtOf(pane, sess).lp,
      notch: filtOf(pane, sess).notch,
      cmap: pane.cmap || 'jet', spacing_um: sess.spacing,
      bad_channels: Array.from(sess.bad),
      max_cols: 1800,
      clim: climOf(pane, sess),
      // Off by default. Every panel says whether it took it.
      full_rate: !!pane.fullRate,
    };
    /* Always sent, never left to the server's default. The prewarm cache
       is keyed on the whole spec, so a field that is present on one request
       and absent on the other is a render nobody collects. */
    if (pane.panel === 'theta') spec.smooth = thetaSmooth(pane);

    /* A panel that fixes its own band asks with the corners at zero.
       The server drops them for this panel either way, so sending them
       would change nothing about the picture — but it WOULD change the
       cache key, so every touch of the filter strip would throw away a
       perfectly good theta render and spend two seconds computing the
       identical one. Zeroing them here is what makes the lock free. */
    if (lockedBand(pane)) {
      spec.highpass = 0;
      spec.lowpass = 0;
      spec.notch = 0;
    }
    if (pane.panel === 'bandpower') {
      /* One channel, and the band axis rather than a frequency range.

         Deliberately not reusing fmin/fmax. Those crop a transform that was
         computed over a fixed band; these decide which filters get designed,
         so changing them changes the numbers. Two controls that look alike
         and mean different things is how somebody ends up reporting a band
         they never analysed. */
      spec.channel = pane.channel != null ? pane.channel : firstSel(sess);
      const b = bandSet(pane);
      spec.band_lo = b.lo;
      spec.band_hi = b.hi;
      spec.band_step = b.step;
      spec.band_bw = b.bw;
      spec.band_scale = b.scale;
      spec.cmap = pane.cmap || 'jet';
    }
    if (pane.panel === 'spectrogram' || pane.panel === 'scalogram') {
      // Multi-channel: an explicit list wins, else the pane's single
      // channel, else whatever is selected in the session.
      spec.tf_channels = (pane.tfChannels && pane.tfChannels.length)
        ? pane.tfChannels
        : [pane.channel != null ? pane.channel : firstSel(sess)];
      spec.tf_mode = pane.tfMode
        || (spec.tf_channels.length > 1 ? 'stack' : 'mean');
      const fb = fBand(pane, sess);
      spec.fmin = fb.fmin;
      spec.fmax = fb.fmax;
      if (sess.stftMode) spec.stft_mode = sess.stftMode;
      // Display crop, applied after the transform -- see freqViewControl.
      if (fb.fviewMin != null) spec.fview_min = fb.fviewMin;
      if (fb.fviewMax != null) spec.fview_max = fb.fviewMax;
    }
    return spec;
  }

  async function fetchImagePanel(index, pane, sess) {
    if (!sess.sel.size && isChannelPanel(pane.panel)) return;
    const none = isChannelPanel(pane.panel) && colEmptyWords(pane, sess);
    if (none) {
      pane._req = (pane._req || 0) + 1;      // and anything in flight is stale
      pane._panelData = null;
      if (pane._img) pane._img.removeAttribute('src');
      if (pane._loading) pane._loading.classList.add('hidden');
      showPanelError(pane, none);
      return;
    }
    const id = (pane._req = (pane._req || 0) + 1);
    /* Stop the one before this. It was going to be discarded on arrival
       anyway, and until it arrived it was holding one of the six
       connections this page gets and a thread on the server. */
    if (pane._abort) { try { pane._abort.abort(); } catch (e) {} }
    const ctl = (typeof AbortController === 'function')
      ? new AbortController() : null;
    pane._abort = ctl;
    if (pane._loading) pane._loading.classList.remove('hidden');
    sayLoading(pane, sess);
    try {
      const spec = panelSpec(index, pane, sess);
      const res = await apiPost('/api/panel', spec,
                                ctl ? { signal: ctl.signal } : null);
      if (id !== pane._req) return;
      if (XF.panes[index] !== pane || !XF.sessions[sess.id]) return;
      const hadAuto = JSON.stringify((pane._panelData || {}).clim_auto || null);
      pane._panelData = res;
      /* The control strip was built before this panel had a scale, so its
         "Auto is [x, y]" is blank on a fresh pane and stale after the scale
         moves. Rebuild it when that text would change -- and only then:
         rebuilding on every fetch would replace the slider under a dragging
         pointer, which is why nothing else here does it. `_climTimer` is set
         while a drag is settling, so this stays out of its way. */
      const nowAuto = JSON.stringify(res.clim_auto || null);
      if (nowAuto !== hadAuto && !pane._climTimer) {
        refreshControls(index);
      }
      if (pane._img) {
        pane._img.src = res.image;
        placePanelImage(pane, sess, res);
      }
      showPanelInfo(pane, res);
      // The load handler covers the normal path; this covers a cached image
      // whose load event fired before the data was assigned.
      drawRasterGrid(pane, res);
    } catch (e) {
      // An abort is this code's own doing, not a failure to report.
      const aborted = (e && (e.name === 'AbortError'
                             || /abort/i.test(e.message || '')));
      if (id === pane._req && !aborted) {
        if (pane._img) pane._img.removeAttribute('src');
        showPanelError(pane, e.message);
      }
    } finally {
      if (pane._abort === ctl) pane._abort = null;
      if (id === pane._req && pane._loading) {
        pane._loading.classList.add('hidden');
      }
    }
  }

  /* Where a panel image actually sits on the pane's time axis.

     The axis belongs to the window, not to the picture. A time-frequency
     panel cannot see half an analysis window at each edge, so it covers
     slightly less than was asked for -- and stretching it to fill the pane
     is what made a spike appear at a different x in the spectrogram than in
     the traces right next to it. Measured at 0.273 s before the analysis was
     padded, and the residual is whatever a column's width happens to be.

     So: inset the image by the fraction of the window it is missing. When it
     covers the whole window -- every panel except the transforms -- the
     insets are zero and nothing changes. */
  function placePanelImage(pane, sess, res) {
    const img = pane._img;
    if (!img) return;
    const w = winOf(pane, sess);
    const ext = res && res.extent;
    if (!w || !(w.span > 0) || !ext || ext.length < 2
        || !isFinite(ext[0]) || !isFinite(ext[1]) || !(ext[1] > ext[0])) {
      img.style.left = '0';
      img.style.width = '100%';
      return;
    }
    const left = (ext[0] - w.t0) / w.span;
    const width = (ext[1] - ext[0]) / w.span;
    // A panel that claims to be wildly outside the window is a bug
    // somewhere else; filling the pane is the least confusing fallback.
    if (!isFinite(left) || !isFinite(width) || width <= 0
        || left < -0.5 || left + width > 1.5) {
      img.style.left = '0';
      img.style.width = '100%';
      return;
    }
    img.style.left = (left * 100).toFixed(4) + '%';
    img.style.width = (width * 100).toFixed(4) + '%';
  }

  /* Thin time and channel rules over a raster.

     The panel image is pixel data with no axes of its own, so the ruler is an
     overlay canvas -- which also keeps it crisp when the pane is resized. */
  function drawRasterGrid(pane, res) {
    const c = pane._grid;
    res = res || pane._panelData;
    if (!c || !res || !res.extent) return;
    sizePaneCanvas(c);
    const ctx = c.getContext('2d');
    const P = palette();
    const dpr = window.devicePixelRatio || 1;
    const w = c.width / dpr, h = c.height / dpr;
    ctx.clearRect(0, 0, w, h);
    if (pane.grid === false) return;

    /* Ticks come from the window, not from what the panel managed to
       cover -- otherwise two panes side by side carry rulers that disagree,
       which is the same misalignment one level up. */
    const gsess = sessionOf(pane);
    const gwin = gsess ? winOf(pane, gsess) : null;
    const t0 = gwin && gwin.span > 0 ? gwin.t0 : res.extent[0];
    const t1 = gwin && gwin.span > 0 ? gwin.t0 + gwin.span : res.extent[1];
    const span = t1 - t0;
    if (!(span > 0)) return;

    const rows = res.rows || [];
    const labelW = rows.length ? 52 : 0;

    /* Guidelines, not a grid.

       A single pale line disappears into the warm end of jet, which is what
       made these invisible on a CSD; a heavy dark halo under a bright line
       reads as a cage over the data, which is what they were before that. The
       middle is a pair of hairlines, one dark and one light, sitting side by
       side: against any background one of the two has contrast, and together
       they are still only two pixels of low-alpha ink. */
    const rule = (x0, y0, x1, y1, dark, light) => {
      ctx.strokeStyle = 'rgba(0,0,0,' + dark + ')';
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,' + light + ')';
      const dx = x0 === x1 ? 1 : 0, dy = y0 === y1 ? 1 : 0;
      ctx.beginPath();
      ctx.moveTo(x0 + dx, y0 + dy); ctx.lineTo(x1 + dx, y1 + dy); ctx.stroke();
    };

    const ticks = niceTicks(t0, t1, Math.max(3, Math.floor(w / 120)));
    ctx.font = '9px ' + MONO;
    ctx.textAlign = 'center';
    ctx.lineWidth = 1;
    for (const t of ticks) {
      const x = Math.round(((t - t0) / span) * w) + 0.5;
      rule(x, 0, x, h - 14, 0.22, 0.30);

      const lbl = fmtTick(t, span);
      const tw = ctx.measureText(lbl).width;
      ctx.fillStyle = 'rgba(0,0,0,0.6)';
      ctx.fillRect(x - tw / 2 - 3, h - 13, tw + 6, 12);
      ctx.fillStyle = 'rgba(255,255,255,0.92)';
      ctx.fillText(lbl, x, h - 4);
    }

    /* Channel rules and labels. Without them a stacked raster is an anonymous
       block of color -- you cannot tell which band is which electrode. */
    let gutter = 0;
    if (rows.length > 1) {
      const lane = h / rows.length;
      const compact = lane < 13;
      ctx.textAlign = 'left';
      ctx.lineWidth = 1;
      for (let i = 0; i < rows.length; i++) {
        const yTop = Math.round(i * lane) + 0.5;
        if (i > 0) {
          // Every fourth boundary a touch stronger, so rows can be counted
          // without every one of them competing with the data.
          const major = !(i % 4);
          rule(0, yTop, w, yTop, major ? 0.24 : 0.15, major ? 0.34 : 0.21);
        }
        // Label every lane when there is room, then every second or fourth
        // as they tighten -- a label on every one of 64 rows is a wall of
        // text over the data.
        const every = lane >= 16 ? 1 : (lane >= 9 ? 2 : 4);
        if (i % every) continue;
        const r = rows[i];
        const text = r.label + (r.bad ? ' (bad)' : '');
        const ty = i * lane + Math.min(lane - 3, 11);
        const tw = ctx.measureText(text).width;
        ctx.fillStyle = 'rgba(0,0,0,0.45)';
        ctx.fillRect(2, ty - 9, tw + 6, 11);
        ctx.fillStyle = r.bad ? '#ffcf8a' : 'rgba(255,255,255,0.82)';
        ctx.fillText(text, 5, ty);
        // The widest label drawn, so the caption can start clear of them.
        // Measured here because the box above needs the width anyway.
        gutter = Math.max(gutter, 2 + tw + 6);
      }
      pane._labelGutter = gutter;
      placeCaption(pane);
    }

    /* The channel lines, on the rasters as well as the traces.
       This is where a laminar landmark is easiest to read -- the layers are
       visible as bands -- so losing the marks on the way here was exactly
       backwards. The overlay already has the row geometry; it spans the
       full panel, with the labels drawn inside rather than in a gutter. */
    if (rows.length) {
      drawChannelLines(ctx, rows, 0, w, 0, h,
                       gsess ? marksAlpha(gsess) : 1);
    }
    /* The frequency axis belongs to a panel that has no channel rows --
       it was the `else` of the block above before the channel lines were
       drawn between them, and an empty `if` is a worse way to say it. */
    if (rows.length <= 1
        && (res.log_freq || (res.freqs && res.freqs.length === 2))) {
      /* The frequency axis of a single time-frequency panel.

         Chosen by measurement rather than by an every-nth rule: a candidate
         gets a number only if it clears the last one, and the ones that do
         not still get a short tick. That way a tall pane is finely ruled and
         a short one degrades to something still readable, instead of a stack
         of overlapping digits. */
      const [f0, f1] = res.freqs;
      if (f0 > 0 && f1 > f0) {
        const yOf = (f) => {
          const frac = res.log_freq
            ? (Math.log10(f / f0) / Math.log10(f1 / f0))
            : ((f - f0) / (f1 - f0));
          return (1 - frac) * h;
        };
        const fmtHz = (f) => (f >= 1000
          ? (Math.round(f / 100) / 10) + 'k'
          : String(Math.round(f * 10) / 10));

        ctx.save();
        ctx.font = '10.5px ' + MONO;
        ctx.textBaseline = 'alphabetic';
        // Both edges once there is room. The part of a scalogram you are
        // looking at is rarely against the left margin, and tracking a band
        // across to a number on the far side is how you misread one.
        const twoSided = w > 300;

        const cands = freqTickCandidates(f0, f1);
        let lastLabelY = Infinity;
        const drawn = [];
        for (const f of cands) {
          const y = yOf(f);
          if (y < 7 || y > h - 5) continue;
          // 15px apart: the label is 10.5px tall, so this is one clear line
          // of separation and no more.
          if (lastLabelY - y >= 15) { drawn.push([f, y]); lastLabelY = y; }
          else {
            // A minor tick. Short, on the edges only, so it says "the axis
            // continues" without ruling a line across the data.
            const my = Math.round(y) + 0.5;
            rule(0, my, 5, my, 0.24, 0.32);
            if (twoSided) rule(w - 5, my, w, my, 0.24, 0.32);
          }
        }

        ctx.lineWidth = 1;
        for (let i = 0; i < drawn.length; i++) {
          const [f, yRaw] = drawn[i];
          const y = Math.round(yRaw) + 0.5;
          rule(0, y, w, y, 0.20, 0.28);
          // The unit goes on the first label only. Candidates are walked
          // low to high, so that is the one at the bottom of the axis --
          // where a y-axis unit belongs anyway. Once is enough to say which
          // axis this is; on every label it is noise.
          const lbl = fmtHz(f) + (i === 0 ? ' Hz' : '');
          const tw = ctx.measureText(lbl).width;
          const put = (x, align) => {
            ctx.textAlign = align;
            ctx.fillStyle = 'rgba(0,0,0,0.66)';
            ctx.fillRect(align === 'left' ? x - 3 : x - tw - 3, y - 11,
                         tw + 6, 13);
            ctx.fillStyle = 'rgba(255,255,255,0.96)';
            ctx.fillText(lbl, x, y - 1.5);
          };
          put(5, 'left');
          if (twoSided) put(w - 5, 'right');
        }
        ctx.restore();
      }
    }

    if (pane.panel === 'bandpower') drawBandProfile(ctx, res, w, h, P);

    drawOverlayMarks(ctx, pane, res, w, h, t0, span, P);
  }

  /* The marginal: mean power in each band over the window on screen.

     Drawn here as vector rather than baked into the panel image, so it stays
     crisp at any pane height and sits on exactly the same vertical axis as
     the heatmap beside it -- which is the only reason it is worth having.
     The heatmap says when the rhythm moved; this says where it sits, and the
     two have to share a y axis or the reader has to do the alignment.

     Linear, always, even when the image is in dB: the question this answers
     is "which band is loudest", and a log axis flattens exactly the
     difference being looked for. */
  function drawBandProfile(ctx, res, w, h, P) {
    const prof = res.profile;
    if (!prof || prof.length < 2 || !res.centers) return;

    const width = Math.min(Math.max(w * 0.16, 34), 92);
    const x0 = w - width;
    let top = 0;
    for (let i = 0; i < prof.length; i++) if (prof[i] > top) top = prof[i];
    if (!(top > 0)) return;

    ctx.save();
    // A backing wash, or the curve is unreadable over the warm end of jet.
    ctx.fillStyle = P.bg;
    ctx.globalAlpha = 0.82;
    ctx.fillRect(x0, 0, width, h);
    ctx.globalAlpha = 1;
    ctx.strokeStyle = P.grid || 'rgba(128,128,128,0.35)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(x0 + 0.5, 0);
    ctx.lineTo(x0 + 0.5, h);
    ctx.stroke();

    // Row centres, top row first -- the image is drawn low-frequency-down.
    const n = prof.length;
    const yOf = (i) => h * (1 - (i + 0.5) / n);
    const xOf = (v) => x0 + 4 + (width - 10) * (v / top);

    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const x = xOf(prof[i]);
      const y = yOf(i);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = P.accent || '#2a78d6';
    ctx.lineWidth = 1.6;
    ctx.stroke();

    // The peak, marked and named. It is the number people come here for.
    let peak = 0;
    for (let i = 1; i < n; i++) if (prof[i] > prof[peak]) peak = i;
    const py = yOf(peak);
    ctx.beginPath();
    ctx.arc(xOf(prof[peak]), py, 2.6, 0, 2 * Math.PI);
    ctx.fillStyle = P.accent || '#2a78d6';
    ctx.fill();
    ctx.font = '10px ' + MONO;
    ctx.fillStyle = P.text || '#111';
    ctx.textBaseline = 'middle';
    const label = res.centers[peak].toFixed(2) + ' Hz';
    const lw = ctx.measureText(label).width;
    // Inside the strip if it fits, otherwise to the left of it -- a label
    // running off the pane is worse than one over the data.
    ctx.fillText(label, Math.min(xOf(prof[peak]) + 6, w - lw - 3),
                 Math.max(7, Math.min(py, h - 7)));
    ctx.restore();
  }

  /* Candidate frequencies for a y axis, finest first in each decade.

     Offered, not used: the caller labels the ones that fit and puts a short
     tick where a number would collide. 1-2-5 per decade was the whole set
     before, which on a 1-250 Hz panel is eight numbers however tall the pane
     is -- and the useful part of an LFP axis is 4-12 Hz, where 1-2-5 has
     nothing to say between 2 and 5.

     The list stays 1-2-5 friendly: those come first within a decade, so when
     only a few survive the spacing test they are the round ones. */
  const FREQ_STEPS = [1, 2, 5, 3, 7, 1.5, 4, 6, 8];

  function freqTickCandidates(f0, f1) {
    const out = [];
    for (let d = Math.floor(Math.log10(f0)); d <= Math.ceil(Math.log10(f1)); d++) {
      const p = Math.pow(10, d);
      for (const m of FREQ_STEPS) {
        const f = m * p;
        if (f >= f0 && f <= f1) out.push(f);
      }
    }
    /* Ascending, so the caller walks from the bottom of the axis upward and
       "the last label" is always the one below. Ties cannot happen -- the
       steps are distinct within a decade -- but a decade boundary can
       duplicate 10 x 1 and 1 x 10, so they are unique-d. */
    return Array.from(new Set(out)).sort((a, b) => a - b);
  }

  /* Events, bookmarks and spike marks over a raster, so an image panel carries
     the same annotations the traces do. */
  function drawOverlayMarks(ctx, pane, res, w, h, t0, span, P) {
    const sess = sessionOf(pane);
    if (!sess) return;
    const X = (t) => Math.round(((t - t0) / span) * w) + 0.5;

    /* The layer bands, on every image panel and not only on the traces.

       StrataScope draws onto the trace canvas, which meant that opening the
       four-way view -- the thing people actually label against, because the
       CSD is where a boundary is visible -- showed no layers at all. The
       rows of an image panel are the same channels in the same order, so
       the same overlay belongs on it.

       Before the marks: a layer band is background, and an event line
       drawn under it would be a mark you cannot see. */
    if (BARRY.strata && BARRY.strata.draw && sess.strata) {
      layerPaneNow = pane;
      try {
        BARRY.strata.draw(ctx, sess, { t0: t0, t1: t0 + span },
                          0, w, 0, h, P, res);
      } catch (e) {
        // A decoration must never take the panel down with it.
        reportClientError('strata.draw', e.message, e.stack);
      } finally {
        layerPaneNow = null;
      }
    }
    /* The candidate being curated, on the CSD and the rasters too. These
       panels are half of why the aid window exists -- deciding whether a
       deflection is a dentate spike is done by looking at the CSD next to
       the trace -- and they were the panels that never showed which
       candidate was in question. Drawn first so the trace marks and
       bookmarks sit over it. */
    /* Curation marks are gated with everything else.

       They were not, on the reasoning that while you are deciding
       candidates the candidate marks ARE the job -- but "fade the marks"
       plainly means all of them, and a setting that quietly exempts the one
       kind you were looking at is worse than one that does nothing. The
       pane header says the marks are faded or hidden either way, so nothing
       about this is silent. */
    const mAlpha = marksAlpha(sess);
    drawCurationMarks(ctx, sess, t0, t0 + span, 0, w, 0, h, P,
                      { alpha: mAlpha });
    /* And the Braces pair, which the generic painter steps aside for.
       On a strip this short the "focus full height, everything else a tick"
       rule still reads: it is the only thing that says which of forty
       alignments you are looking at. */
    if (BARRY.braces && BARRY.braces.draw && mAlpha > 0) {
      ctx.save();
      ctx.globalAlpha = mAlpha;
      BARRY.braces.draw(ctx, sess, { t0: t0, t1: t0 + span }, 0, w, 0, h, P);
      ctx.restore();
    }
    if (BARRY.panning && BARRY.panning.draw && mAlpha > 0) {
      ctx.save();
      ctx.globalAlpha = mAlpha;
      BARRY.panning.draw(ctx, sess, { t0: t0, t1: t0 + span }, 0, w, 0, h, P);
      ctx.restore();
    }
    if (mAlpha <= 0) return;

    ctx.save();
    ctx.globalAlpha = mAlpha;
    for (const ev of (sess.events || [])) {
      if (ev.start < t0 || ev.start > t0 + span) continue;
      if (!eventVisible(sess, ev)) continue;
      ctx.strokeStyle = eventColor(sess, ev, P);
      ctx.globalAlpha = 0.75 * mAlpha;
      ctx.lineWidth = 1.2;
      ctx.setLineDash([4, 3]);
      const x = X(ev.start);
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
    }
    ctx.setLineDash([]);

    for (const st of (sess.spikeSets || [])) {
      ctx.strokeStyle = P.accent; ctx.globalAlpha = 0.8 * mAlpha; ctx.lineWidth = 1.2;
      for (const ev of (st.events || [])) {
        if (ev.start < t0 || ev.start > t0 + span) continue;
        const x = X(ev.start);
        ctx.beginPath(); ctx.moveTo(x, h - Math.min(22, h * 0.16));
        ctx.lineTo(x, h); ctx.stroke();
      }
    }
    if (sess.spikeDraft) {
      ctx.strokeStyle = P.warn; ctx.globalAlpha = 0.45 * mAlpha; ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      for (const ev of (sess.spikeDraft.events || [])) {
        if (ev.start < t0 || ev.start > t0 + span) continue;
        const x = X(ev.start);
        ctx.beginPath(); ctx.moveTo(x, h - Math.min(22, h * 0.16));
        ctx.lineTo(x, h); ctx.stroke();
      }
      ctx.setLineDash([]);
    }

    for (const bm of (sess.bookmarks || [])) {
      if (bm.t < t0 || bm.t > t0 + span) continue;
      const x = X(bm.t);
      const col = bmColor(bm, P);
      ctx.strokeStyle = col; ctx.globalAlpha = 0.9 * mAlpha; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.moveTo(x, 1); ctx.lineTo(x + 7, 5); ctx.lineTo(x, 9);
      ctx.closePath(); ctx.fill();
    }
    ctx.restore();
  }

  function showPanelInfo(pane, res) {
    if (!pane._readout) return;
    const bits = [res.units];
    if (res.clim) bits.push('[' + sig(res.clim[0]) + ', ' + sig(res.clim[1]) + ']');
    /* Smoothing changes what the picture shows, so it belongs beside the
       units and the scale rather than only inside the menu that set it —
       the menu is shut by the time somebody reads the panel. */
    if (res.smooth > 0) bits.push('σ' + round(res.smooth, 2) + ' ch');
    if (res.channel) {
      bits.unshift(res.channel.label);
    } else if ((res.channels_used || []).length) {
      /* Said whole, never cut off with an ellipsis. A stack says its ORDER
         -- which row is which is the thing to check, and its rows were once
         drawn upside down under their labels -- and an average names its
         channels when they fit, else says how many and where the list is. */
      const used = res.channels_used;
      const first = used[0].label, last = used[used.length - 1].label;
      bits.unshift(res.tf_mode === 'stack'
        ? used.length + ' ch stacked, ' + first + ' at the top to ' + last
          + ' at the bottom'
        : used.length + ' ch averaged' + (used.length <= 8
          ? ': ' + used.map((c) => c.label).join(', ')
          : ', listed under Channels in the panel menu'));
    }
    pane._readout.textContent = bits.join('  ');
    pane._readout.classList.add('on');

    // What this analysis actually ran on. Panels follow the window, the
    // channel selection and the filters that are on screen, which is the
    // right default -- but it means the same panel says different things ten
    // seconds apart, so it should carry the question with its answer.
    showPanelInput(pane, res);
  }

  function showPanelInput(pane, res) {
    const host = pane._canvas ? pane._canvas.parentNode
                              : (pane._img && pane._img.parentNode);
    if (!host) return;
    let n = pane._inputLine;
    if (!n) {
      n = pane._inputLine = el('div', { class: 'panel-input' });
      host.appendChild(n);
    }
    let text = res.input || '';
    if (res.freq_cropped && res.freqs && res.freqs_computed) {
      text += '  \u00b7  showing ' + sig(res.freqs[0]) + '\u2013'
            + sig(res.freqs[1]) + ' Hz of ' + sig(res.freqs_computed[0])
            + '\u2013' + sig(res.freqs_computed[1]) + ' computed';
    }
    n.innerHTML = '';
    n.appendChild(el('span', { text: text }));

    if (res.downsampled) n.appendChild(dsBadge(pane, res));
    else if (res.full_rate || pane.fullRate) {
      /* A button, not a label. It was a `<span>`, so once full rate was on
         there was no way back to the cheap read -- the one thing this chip
         has to be able to say is "and here is how to undo me". */
      n.appendChild(dsBadge(pane, res, true));
    }
    n.classList.toggle('hidden', !text && !res.downsampled
                                 && !res.full_rate);
    placeCaption(pane);
  }

  /* Clear of the channel gutter.

     The overlay's lanes sit at left:0 too and are as wide as the longest
     channel name, so this is measured rather than guessed -- a pane showing
     CSC28-CSC29 needs a wider indent than one showing CSC2. Called from
     `showPanelInput` and again from `alignChannelRows`, because the lanes
     are built out of the canvas geometry AFTER the caption is written: on
     the first call there is usually nothing to measure yet, and on the
     second there is. */
  function placeCaption(pane) {
    const n = pane && pane._inputLine;
    if (!n) return;
    /* Two kinds of gutter. A trace pane builds its channel rows as DOM, so
       the widest lane can be measured. A raster paints its row labels onto
       the grid canvas and records the widest one it drew. Either way the
       caption starts after the labels rather than on them. */
    const lane = pane._overlay && pane._overlay.querySelector('.ch-lane');
    const indent = lane
      ? Math.ceil(lane.getBoundingClientRect().width) + 10
      : (pane._labelGutter ? Math.ceil(pane._labelGutter) + 8 : 0);
    n.style.left = indent + 'px';
    n.style.maxWidth = indent ? 'calc(70% - ' + indent + 'px)' : '62%';
    const box = pane._canvas && pane._canvas.parentNode
                && pane._canvas.parentNode.querySelector('.ds-detail');
    if (box) box.style.left = indent + 'px';
  }

  /* What was downsampled, and the way to turn it off.

     Shown as a badge rather than a line of prose because the point is that
     it is noticeable: somebody reading a panel cannot tell 3 kHz from
     30 kHz by looking, and the difference decides what the picture is
     allowed to mean. */
  function dsBadge(pane, res, full) {
    const steps = res.sampling || [];
    const folded = !full && steps.some((x) => x.antialiased === false);
    const badge = el('button', {
      class: 'ds-chip' + (folded ? ' alias' : '') + (full ? ' full' : ''),
      text: full ? 'FULL RATE' : 'DOWNSAMPLED',
      title: full
        ? 'Every sample, no envelope, exact filters. Click to go back to '
          + 'the cheap read.'
        : folded
        ? 'One of these steps is NOT anti-aliased — energy from outside '
          + 'the band is folded into this picture. Click for what happened.'
        : 'This panel did not run on every sample. Click for what happened '
          + 'and how to turn it off.',
      onclick: (e) => {
        e.preventDefault();
        e.stopPropagation();
        /* The caption's PARENT: not the strip itself, which is one line
           wide and overflow-hidden, and not an element found by class --
           `closest('.pane-canvas-host, .pane-plot')` matched something that
           is not a containing block on an image panel, and the detail
           opened over the pane's control strip.

           The caption is positioned correctly on every panel type, so
           sharing its parent shares a frame that is known to work. */
        const strip = pane._inputLine || badge.parentNode;
        const plot = strip.parentNode || badge.parentNode;
        const open = plot.querySelector('.ds-detail');
        if (open) { open.remove(); return; }
        plot.appendChild(dsDetail(pane, res));
        placeCaption(pane);
      },
    });
    return badge;
  }

  /* A sample rate as somebody would say it: 30 kHz, 3 kHz, 1017 Hz. */
  function rateWords(hz) {
    const v = Number(hz) || 0;
    if (v >= 1000 && Math.abs(v % 1000) < 1) return (v / 1000) + ' kHz';
    if (v >= 10000) return round(v / 1000, 1) + ' kHz';
    return round(v, v < 100 ? 1 : 0) + ' Hz';
  }

  function dsDetail(pane, res) {
    const steps = res.sampling || [];
    const box = el('div', { class: 'ds-detail floating' });
    for (const st of steps) {
      const bits = [];
      if (st.from && st.to) {
        /* `sig` renders 30000 as 3.00e+4. A sample rate is said in
           kHz or Hz, not in scientific notation. */
        bits.push(rateWords(st.from) + ' \u2192 '
                  + rateWords(st.to));
      }
      if (st.factor > 1) bits.push('\u00f7' + st.factor);
      if (st.column_ms) bits.push(round(st.column_ms, 2) + ' ms per column');
      box.appendChild(el('div', { class: 'ds-step' }, [
        el('span', { class: 'ds-what', text: st.what }),
        el('span', { class: 'ds-nums', text: bits.join('  \u00b7  ') }),
        el('span', { class: 'ds-why', text: st.why || '' }),
        st.antialiased === false
          ? el('span', { class: 'ds-warn',
                         text: 'not anti-aliased — this can put energy '
                             + 'here that is not in the recording' })
          : null,
        /* Said per step, because one panel can have both kinds and the
           difference decides whether the switch below will do anything. */
        st.reversible === false
          ? el('span', { class: 'ds-fixed',
                         text: 'this one cannot be turned off — a picture '
                             + 'is as wide as the pane it is drawn in' })
          : null,
      ].filter(Boolean)));
    }
    const index = XF.panes.indexOf(pane);
    /* Is there anything for the switch to do? A raster whose only step is
       its own width has nothing, and offering anyway is how "it opens the
       dialogue box but never goes through" happens. */
    const canUndo = pane.fullRate
      || (res.reversible !== undefined
          ? !!res.reversible
          : steps.some((x) => x.reversible !== false));
    box.appendChild(el('div', { class: 'ds-act' }, [
      el('button', { class: 'btn ghost sm', text: 'Close',
                     onclick: () => box.remove() }),
      !canUndo ? el('span', { class: 'hint',
        text: 'Nothing here can be turned off: what is listed above is the '
            + 'size of the picture, not a choice about the analysis.' }) : null,
      !canUndo ? null : el('button', {
        class: 'btn sm' + (pane.fullRate ? ' on' : ''),
        text: pane.fullRate ? 'Full rate is on — turn it off'
                            : 'Draw at full rate',
        title: pane.fullRate
          ? 'Back to the decimated read, which is anti-aliased and much '
            + 'cheaper.'
          : 'Every sample, no envelope, exact filters. Refused with a '
            + 'number if the window is too long for it — the decimation '
            + 'is what makes some of these analyses possible at all, not '
            + 'just faster.',
        onclick: () => {
          pane.fullRate = !pane.fullRate;
          box.remove();
          if (index >= 0) refreshPane(index);
        },
      }),
      canUndo ? el('span', { class: 'hint',
        text: 'Nothing here is saved; this is how the panel is read.' })
              : null,
    ].filter(Boolean)));
    return box;
  }

  /* The filter band in words, matching how the server describes it. */
  function filterWords(sess) {
    const hp = sess.hp || 0, lp = sess.lp || 0, nt = sess.notch || 0;
    let band;
    if (hp && lp) band = hp + '\u2013' + lp + ' Hz';
    else if (hp) band = '>' + hp + ' Hz';
    else if (lp) band = '<' + lp + ' Hz';
    else band = 'unfiltered';
    return band + (nt ? ' +' + nt + 'Hz notch' : '');
  }

  function showPanelError(pane, msg) {
    if (!pane._readout) return;
    pane._readout.textContent = msg.slice(0, 140);
    pane._readout.classList.add('on');
    pane._readout.style.color = 'var(--err)';
    pane._readout.style.maxWidth = '70%';
    pane._readout.style.whiteSpace = 'normal';
  }

  /* ==================================================================
     Time window control
     ================================================================== */
  function clampWin(sess, t0, span) {
    const dur = sess.info.duration_s || 0;
    const sp = clamp(span, 0.001, Math.max(0.002, dur || 1e9));
    return [clamp(t0, 0, Math.max(0, dur - sp)), sp];
  }

  /* The window a pane is actually showing.

     Independent mode gives each pane its own; otherwise the window lives on
     the session, which is why two panes onto one recording stay in step
     without any extra machinery. */
  function winOf(pane, sess) {
    if (XF.linkMode === 'none' && pane && pane.t0 != null) {
      return { t0: pane.t0, span: pane.span };
    }
    return { t0: sess.t0, span: sess.span };
  }

  /* True while a re-centre is in flight, so the re-centre below cannot
     trigger another one. */
  let recentring = false;

  function setWindow(index, t0, span, fromRemote) {
    const pane = typeof index === 'number' ? XF.panes[index] : null;
    const sess = pane ? sessionOf(pane) : index;   // allow a session directly
    if (!sess) return;
    const spanWas = sess.span;

    if (XF.linkMode === 'none' && pane) {
      [pane.t0, pane.span] = clampWin(sess, t0, span);
      // Mirror onto the session so it is what gets saved and restored.
      sess.t0 = pane.t0; sess.span = pane.span;
      refreshPane(XF.panes.indexOf(pane));
      refreshControls(XF.panes.indexOf(pane));
    } else if (XF.linkMode === 'all') {
      for (const id of XF.order) {
        const o = XF.sessions[id];
        [o.t0, o.span] = clampWin(o, t0, span);
      }
      XF.panes.forEach((p) => { if (p) { p.t0 = null; p.span = null; } });
      refreshAll();
      XF.panes.forEach((p, i) => refreshControls(i));
      if (!fromRemote) publishLink(t0, span, sess);
    } else {
      [sess.t0, sess.span] = clampWin(sess, t0, span);
      XF.panes.forEach((p, i) => {
        if (p && p.sessionId === sess.id) { p.t0 = null; p.span = null; }
      });
      refreshSession(sess);
      XF.panes.forEach((p, i) => {
        if (p && p.sessionId === sess.id) refreshControls(i);
      });
      // The other half of a within-session pair may be in another window.
      if (!fromRemote) publishLink(sess.t0, sess.span, sess);
    }
    BARRY.activity.log('window.change',
      { t0: round(t0, 4), span: round(span, 4), scope: XF.linkMode }, sess);
    queueSaveState(sess);

    /* Zooming while curating keeps the candidate in the middle.

       goTo centres it when it moves you there, but every other way of
       changing the span -- the pane's own zoom buttons, the wheel, the span
       field, Fit -- went through here and left the candidate wherever the
       arithmetic put it, which on a big zoom is off the edge. A pan is left
       alone: looking around deliberately is a different act, and the marker
       draws an edge arrow when the candidate is off screen. */
    /* Spotter and Panning are the same shape and want the same: a zoom
       is the span from then on, with the event kept in the middle. Without
       this they read the span once, when they opened, and put it back on
       every event. */
    const centring = [BARRY.curate, BARRY.spotter, BARRY.panning].find(
      (m) => m && m.active && typeof m.recentre === 'function');
    if (!recentring && Math.abs((sess.span || 0) - (spanWas || 0)) > 1e-9
        && centring) {
      recentring = true;
      try { centring.recentre(); } finally { recentring = false; }
    }

    /* Braid's bar reads out the window, and the comodulogram form fills
       itself in from it. Told rather than polled -- this is the one place
       the window changes, and a form that quietly went stale would be a
       form that runs the wrong window. */
    if (BARRY.cfc && BARRY.cfc.active && BARRY.cfc.refresh) BARRY.cfc.refresh();
    // The Cells' ticks follow the window (PROJECT EVOLVE phase 7).
    if (BARRY.cells && BARRY.cells.active && BARRY.cells.refresh) BARRY.cells.refresh();
  }

  function pan(index, frac) {
    const pane = XF.panes[index], sess = sessionOf(pane);
    if (!sess) return;
    const w = winOf(pane, sess);
    setWindow(index, w.t0 + w.span * frac, w.span);
  }

  function zoom(index, factor, anchorFrac) {
    const pane = XF.panes[index], sess = sessionOf(pane);
    if (!sess) return;
    const w = winOf(pane, sess);
    const a = anchorFrac === undefined ? 0.5 : anchorFrac;
    const anchorT = w.t0 + w.span * a;
    const span = clamp(w.span * factor, 0.001,
                       Math.max(0.002, sess.info.duration_s || 1e9));
    setWindow(index, anchorT - span * a, span);
  }

  /* ---------- cross-window "Link time" ---------- */
  const LINK_ID = 'w' + Math.random().toString(36).slice(2, 9);
  let linkSeen = 0;
  let linkPoll = null;      // the pending timer between held polls
  let linkRun = 0;          // bumped to abandon an in-flight chain
  let linkFails = 0;
  /* Whether the server holds a poll open. Assumed until it demonstrably
     does not -- see pollLink. */
  let holdWorks = true;
  let holdMisses = 0;

  /* How long the server may hold a poll open, in seconds. Zero means the
     old behaviour: ask, get an answer straight away, wait, ask again.

     Zero is for harnesses. Headless Chrome's --virtual-time-budget pauses
     the virtual clock while a fetch is outstanding, so a held request stops
     the clock and the run never finishes. Harnesses are served from /_dev/
     and are same-origin, so a framed or popped-open app can just look at
     who opened it. */
  function linkHold() {
    try {
      const drivers = [window.parent !== window ? window.parent : null,
                       window.opener];
      for (const d of drivers) {
        if (d && d.location
            && String(d.location.pathname).startsWith('/_dev/')) return 0;
      }
    } catch (e) { /* cross-origin, so not one of ours */ }
    /* ?linkhold=0 turns it off for one page load. Needed for anything
       driving the app under headless Chrome's --virtual-time-budget, which
       stops the virtual clock while a fetch is outstanding -- a screenshot
       of a page holding a 25s poll never gets taken. */
    try {
      const q = new URLSearchParams(location.search).get('linkhold');
      if (q != null && isFinite(+q) && +q >= 0 && +q <= 60) return +q;
    } catch (e) { /* ignore */ }
    try {
      const v = localStorage.getItem('barry.linkHold');
      if (v != null && isFinite(+v) && +v >= 0 && +v <= 60) return +v;
    } catch (e) { /* ignore */ }
    return 25;
  }

  /* The poll is a chain rather than an interval: each request can be held
     open for 25 seconds, and setInterval would have stacked a new one on top
     every 400ms. One outstanding request at a time, and the next is only
     scheduled once the last has come back. */
  function linkStop() {
    linkRun += 1;
    clearTimeout(linkPoll);
    linkPoll = null;
  }

  function linkStart() {
    linkStop();
    const mine = linkRun;
    const step = async () => {
      if (mine !== linkRun) return;               // superseded
      // A hidden window has nothing to redraw, so let it idle rather than
      // holding a connection open for a tab nobody is looking at.
      // Nothing open means pollLink returns without waiting on anything,
      // so the short gap below would spin. Idle instead.
      if (document.hidden || !XF.order.length) {
        linkPoll = setTimeout(step, 2000);
        return;
      }
      try { await pollLink(); } catch (e) { linkFails += 1; }
      if (mine !== linkRun) return;
      // A held poll returns when it has something or after its timeout, so
      // the gap between them is only there to stop a tight loop if the
      // server is refusing -- backed off, capped at ten seconds.
      /* With the hold on, the request itself is the wait, so this gap only
         exists to stop a tight loop. With it off there is nothing else
         pacing the chain, so it has to do the pacing. */
      const gap = linkFails ? Math.min(500 * linkFails, 10000)
        : ((holdWorks && linkHold())
             ? 60 : (XF.linkMode === 'none' ? 900 : 400));
      linkPoll = setTimeout(step, gap);
    };
    step();
  }

  /* Coming back to a window that was in the background should not mean
     waiting out an idle gap before it catches up. */
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && linkPoll) linkStart();
  });
  let linkSending = false;

  /* Which shared slot a session's time window travels on.

     Keyed on the session identity rather than the path, so the same recording
     opened from a different mount still lands on the same channel. */
  function linkChannel(sess) {
    if (XF.linkMode === 'all') return 'time';
    return 'time:' + sessKey(sess);
  }

  /* One name for a recording, across windows. The gid when there is one,
     because it survives a re-read header; the derived key or the path
     otherwise. */
  function sessKey(sess) {
    const id = (sess && sess.identity) || {};
    return id.gid || id.key || id.loose_key || (sess && sess.path) || 'unknown';
  }

  /* Facts about the recording, as opposed to somebody's view of it. Its own
     channel, and never gated on the link mode: a channel is broken or it is
     not, and that does not depend on whether the second window happens to be
     following the first. */
  function factsChannel(sess) {
    return 'facts:' + sessKey(sess);
  }

  /* Announce that curation is running on this recording, or has stopped.

     A pointer only: which set, and where in it. Windows that care fetch the
     rest. Sent on its own channel rather than with the facts so that moving
     between candidates -- which happens constantly -- cannot make a window
     rebuild its bad-channel state. */
  function curationChannel(sess) {
    return 'curation:' + sessKey(sess);
  }

  /* Which layer each channel is in, for the windows that are not doing the
     labelling.

     Its own channel for the same reason curation has one: it changes on a
     different clock from everything else. A stroke down the rail publishes
     one of these per channel and none of that should make another window
     rebuild its bad-channel state. */
  function strataChannel(sess) {
    return 'strata:' + sessKey(sess);
  }

  /* The same in-flight coalescing `publishLink` has, and for a sharper
     reason. Curating fires this twice per keystroke -- once for the colour
     that just changed, once from the move onto the next candidate -- and
     with none of it coalesced, a fast pass put two link POSTs per keypress
     into a six-connection pool that also holds a 25s long poll. The queue
     reached twenty-five seconds, which is what made the decision writes
     look broken: they were not slow, they were behind this.

     Only the latest pointer matters, so keep that one and send it when the
     current request finishes. Nothing is lost -- the last value is the
     truth -- and there is never more than one of these in flight. */
  let curSending = false;
  let curPending = null;

  async function publishCuration(sess, pointer) {
    if (!sess) return;
    if (curSending) {
      /* Only the latest pointer matters -- but not at the price of the
         marks. A pointer that carried every mark (a Tooth Fairy sweep has just
         relabelled the set) and was waiting here would be replaced by the
         plain move that followed it, and the other windows would never
         see the new colours. Keep them on the one that goes, as they are
         now. */
      const was = curPending && curPending.pointer;
      if (was && was.events && pointer && !pointer.off && !pointer.events
          && curPending.sess === sess) {
        const now = sess.curationMarks;
        const fresh = now && now.kind === pointer.kind && now.events;
        pointer = Object.assign({}, pointer, {
          events: fresh ? now.events : was.events,
          labels: fresh ? (now.labels || was.labels) : was.labels,
        });
      }
      curPending = { sess, pointer };
      return;
    }
    curSending = true;
    try {
      const res = await apiPost('/api/link', {
        channel: curationChannel(sess), origin: LINK_ID,
        value: pointer || { off: true },
      });
      if (res.slot) linkSeen = Math.max(linkSeen, res.slot.version);
    } catch (e) { /* best effort, like the rest of the linking */
    } finally {
      curSending = false;
      const next = curPending;
      curPending = null;
      if (next) publishCuration(next.sess, next.pointer);
    }
  }

  /* The receiving side. Fetch the set once, then follow the index.

     Guarded against re-fetching on every move: the set only changes when a
     decision is made, and the pointer's `n` and `stamp` are enough to tell
     that from a plain move. */
  async function adoptCuration(sess, pointer) {
    if (!sess) return false;
    /* The second band travels on the pointer (2026-10-27: "also on the
       support panel"): a support window draws its traces with the same two
       lines as the main one. Read before anything below can return. */
    if (pointer && !pointer.off && 'dual' in pointer) {
      const want = pointer.dual || null;
      if (JSON.stringify(want) !== JSON.stringify(sess.dual || null)) {
        sess.dual = want;
        setTimeout(refreshAll, 0);
      }
    } else if ((!pointer || pointer.off) && sess.dual) {
      sess.dual = null;
      setTimeout(refreshAll, 0);
    }
    if (!pointer || pointer.off) {
      if (sess.curationMarks) { delete sess.curationMarks; return true; }
      return false;
    }
    const have = sess.curationMarks;
    /* A set re-read after a change made somewhere else -- a Tooth Fairy sweep
       relabelling hundreds of candidates -- carries a new `marks` stamp on
       every pointer after it. What we hold is then out of date however
       alike the two look, so it is read again below rather than followed.
       The pointer that carried the new marks themselves may never be seen
       here: the live slot keeps only the latest value, and the next step
       replaces it before this window polls. */
    const staleMarks = !!have && pointer.marks != null && !pointer.events
                    && pointer.marks !== have.marks;
    const sameSet = have && have.kind === pointer.kind
                 && (have.events || []).length === pointer.n && !staleMarks;
    /* MARKS BEAT EVERYTHING. A pointer that brought its own is complete
       and current, whatever we are holding -- so it is adopted before any
       of the shortcuts below get a chance to decide nothing has changed.

       This is the whole of "the movement does not show on the support
       panels". A drag publishes the moved marks every 120 ms, and the
       set is the same size while it happens, so the shortcut for "same
       set, just a new position" ran instead: it applied the index, the
       time and the focus and kept the OLD mark positions. The other
       windows followed the stamp being decided and drew every line where
       it used to be. */
    if (sameSet && pointer.events) {
      have.events = pointer.events;
      have.labels = pointer.labels || have.labels;
      if (pointer.marks != null) have.marks = pointer.marks;
      have.index = pointer.index;
      have.at = pointer.at;
      have.rev = pointer.rev || 0;
      if (pointer.window_ms) have.window_ms = pointer.window_ms;
      if ('home_t' in pointer) have.home_t = pointer.home_t;
      if ('curve' in pointer) have.curve = pointer.curve;
      have.curveAt = pointer.curveAt;
      if (pointer.focus != null) have.focus = pointer.focus;
      return true;
    }
    if (sameSet) {
      const revJump = (pointer.rev || 0) - (have.rev || 0);
      /* A decision was made. Apply it from the pointer rather than
         re-reading the set -- one keystroke should not cost a request in
         every other window. */
      if (revJump === 1 && pointer.changed
          && have.events[pointer.changed.index]) {
        have.events[pointer.changed.index].label = pointer.changed.label;
        have.rev = pointer.rev;
        have.index = pointer.index;
        have.at = pointer.at;
        return true;
      }
      /* A jump of more than one is NORMAL, not a reason to re-read.

         `publishCuration` keeps only the latest pointer while one is in
         flight, so any burst -- stepping, dragging, a decision and the
         repaint after it -- arrives as one pointer several revisions on.
         Treating that as "we have missed something, go and fetch" sent
         Braces into `/api/curation/<gid>/braces`, which is not a curation
         set and has no route, so the fetch failed and the pointer was
         dropped in silence. Every field a pointer carries is absolute --
         the focus, the time, the reach, the curve -- so a jump loses
         nothing, and where the MARKS changed the publisher sends them.

         Only a pointer that brought marks needs the branch below, and a
         set we already hold plus a pointer without them is complete
         information either way. */
      if (revJump < 0 && pointer.events) {
        // Older than what we hold, and it brought its own marks: adopt
        // them rather than keeping a newer copy of a different set.
      } else {
        /* WHICH ONE IS IN FOCUS is part of what gets drawn, not a
           pointer beside it: Braces paints the pair being decided at full
           height and everything else as a short tick, and the painter
           reads that off each mark. This branch used to update the index
           and the time and return, so a window that already held the
           marks never learnt the focus had moved -- everything in it drew
           short, permanently, until a drag happened to coalesce enough
           publishes to jump the revision and fall through to the branch
           below. The flags are recomputed here from one number instead,
           which is what makes stepping cheap. */
        /* Every field this branch applies, and the early return is
           built from the same list.

           They do not arrive together. Stepping publishes at once -- new
           focus, new index, no curve, because the read has not come back
           -- and the curve follows on a pointer whose index, time and
           focus are all identical to the one before it. A guard that
           asked only about those three answered "nothing has changed" and
           threw the curve away, on every step, for ever. The rule is that
           a guard has to answer for everything below it. */
        const moveFocus = pointer.focus != null
                       && pointer.focus !== have.focus;
        /* Whether the curve changed, without comparing the samples.

           The pointer is parsed fresh from the slot on every poll, so an
           identity test is true every time and would repaint the panes on
           a timer. Two cheap facts settle it instead: which stamp the
           curve was read for, and whether there is one at all. A step
           publishes `curveAt` for the new stamp with no curve yet, and the
           curve follows for that same stamp -- which is why both halves
           are needed and neither is enough. */
        const newCurve = pointer.curveAt !== have.curveAt
                      || (!!pointer.curve) !== (!!have.curve);
        const newHome = ('home_t' in pointer)
                     && pointer.home_t !== have.home_t;
        const newReach = !!pointer.window_ms
                      && pointer.window_ms !== have.window_ms;
        if (have.index === pointer.index && have.at === pointer.at
            && !moveFocus && !newCurve && !newHome && !newReach) {
          return false;
        }
        have.index = pointer.index;
        have.at = pointer.at;
        have.rev = pointer.rev;
        if (newReach) have.window_ms = pointer.window_ms;
        if (moveFocus) {
          have.focus = pointer.focus;
          for (const e of (have.events || [])) {
            e.f = e.r === pointer.focus ? 1 : 0;
          }
        }
        if ('curve' in pointer) have.curve = pointer.curve;
        have.curveAt = pointer.curveAt;
        if ('home_t' in pointer) have.home_t = pointer.home_t;
        return true;
      }
    }
    /* A pointer that brought its own marks. Adopted as it stands: there is
       nothing to fetch, and the mode that published it is the only thing
       that knows what they are. This is how Braces gets its before/after
       lines onto the aid window, which is a separate page with no module of
       its own in it. */
    if (pointer.events) {
      sess.curationMarks = {
        kind: pointer.kind, index: pointer.index, at: pointer.at,
        rev: pointer.rev || 0,
        labels: pointer.labels || [],
        events: pointer.events,
        // Carried alongside the marks because the painter needs both and
        // neither is a property of any one mark: which row is being
        // decided, and how far it was allowed to move.
        focus: pointer.focus,
        window_ms: pointer.window_ms,
        curve: pointer.curve || null,
        curveAt: pointer.curveAt,
        home_t: pointer.home_t,
        gid: pointer.gid,
        marks: pointer.marks,
      };
      return true;
    }

    /* Nothing to fetch for an alignment.

       The curation route serves curation sets; a Braces pointer that got
       this far is one whose marks have not arrived yet, and asking that
       route for them returns an error that used to be swallowed. Waiting
       for the next pointer -- which carries the marks whenever they change
       -- is the honest answer. */
    if (pointer.kind === 'braces') return false;

    if (sess._curFetching) return false;
    sess._curFetching = true;
    try {
      const res = await api('/api/curation/' + encodeURIComponent(pointer.gid)
                            + '/' + encodeURIComponent(pointer.kind));
      const set = res.set || {};
      const labels = (set.labels || []).map(
        (l) => ({ id: l.id, color: l.color, name: l.name }));
      sess.curationMarks = {
        kind: pointer.kind, index: pointer.index, at: pointer.at,
        rev: pointer.rev || 0,
        labels,
        /* With where each came from, for a pooled set: Panning draws an
           event in its detector's colour, and the aid window draws what it
           is given. */
        events: (set.events || []).map((e) => {
          const o = { start: e.start, label: e.label || null };
          if (e.origin) o.origin = e.origin;
          if (e.pair_t != null) o.pair_t = e.pair_t;
          // Whose call: Prospector's is a badge here too (panning.js draw).
          if (e.label && e.by) o.by = e.by;
          return o;
        }),
        gid: pointer.gid,
        marks: pointer.marks,
      };
      return true;
    } catch (e) {
      return false;
    } finally {
      sess._curFetching = false;
    }
  }

  /* Send the sheet to the other windows, coalesced exactly like the
     curation pointer above and for the same reason: painting a run down the
     rail fires one of these per channel, into a six-connection pool that is
     also holding a 25s long poll. Only the latest sheet is worth anything,
     so keep that one and send it when the current request lands.

     The whole sheet rather than a pointer to it. A sheet is a channel-to-
     region map -- 64 short strings -- and the alternative is every other
     window re-fetching /api/layers on every stroke of a drag. */
  let strSending = false;
  let strPending = null;

  async function publishStrata(sess, payload) {
    if (!sess) return;
    if (strSending) { strPending = { sess, payload }; return; }
    strSending = true;
    try {
      const res = await apiPost('/api/link', {
        channel: strataChannel(sess), origin: LINK_ID,
        value: payload || { off: true },
      });
      if (res.slot) linkSeen = Math.max(linkSeen, res.slot.version);
    } catch (e) { /* best effort, like the rest of the linking */
    } finally {
      strSending = false;
      const next = strPending;
      strPending = null;
      if (next) publishStrata(next.sess, next.payload);
    }
  }

  /* The receiving side.

     This is why StrataScope's aid window showed no layers at all. The four
     panels a boundary is actually read off -- the CSD, the theta CSD, the
     voltage raster and the stacked time-frequency view -- live in a second
     window now (strata.js:196), and a second window is a separate PAGE with
     its own session objects. The overlay is gated on `sess.strata`, nothing
     was setting it over there, and so the one view built for the job was
     the one view without the answer on it.

     What it sets is exactly what the read-only look sets when somebody
     flips the layer switch in a menu (setLayerWash below): `layerView`,
     `strata` and a wash strength. That is deliberate -- this window is then
     an ordinary window with the layers turned on, down to the hook that
     puts the region chip on a lane-less panel, rather than a second way of
     drawing the same thing. */
  function adoptStrata(sess, v) {
    if (!sess) return false;
    if (!v || v.off || !v.labels) {
      // Only what we adopted. Somebody may have turned the wash on in this
      // window by hand, and the labelling window stopping is no reason to
      // take that away from them.
      if (!sess._strataFromLink) return false;
      delete sess._strataFromLink;
      /* A pane switched on by hand here keeps its bands: the sheet comes
         back from this window's own lookup (per panel, 2026-10-22). */
      const gid = (sess.identity || {}).gid;
      const mine = layerCache.get(gid);
      const handOn = XF.panes.some((p) => p && p.sessionId === sess.id
                                          && p.layerWash && p.layerWash !== 'off');
      if (handOn && mine && mine.state === 'ready') {
        sess.layerView = mine.sheet;
        sess.strata = { gid, labels: mine.sheet.labels, regions: mine.sheet.regions };
        return true;
      }
      delete sess.layerView;
      delete sess.strata;
      sess.layerWash = 'off';
      return true;
    }
    const sheet = { gid: v.gid, labels: v.labels, regions: v.regions || [] };
    sess.layerView = sheet;
    sess.strata = { gid: v.gid, labels: v.labels, regions: sheet.regions,
                    /* Which channels the other window has selected. The
                       rail says "rows 30 to 41"; the CSD says whether those
                       are the rows where the signal changes, and that is
                       the question this window is open to answer. */
                    picked: v.picked || [] };
    sess._strataFromLink = true;
    /* The strength the labelling window is set to. The aid window is opened
       with no control strip on it, so there is no other way for it to get
       one -- and two windows of the same recording disagreeing about how
       strong the wash is is the thing the shared setting exists to stop. */
    if (v.wash && layerWashes().some((w) => w.id === v.wash)) {
      sess.layerWash = v.wash;
    } else if (layerWash(sess) === 'off') {
      sess.layerWash = 'clear';
    }
    installLayerHook();
    return true;
  }

  async function publishFacts(sess) {
    if (!sess) return;
    try {
      const res = await apiPost('/api/link', {
        channel: factsChannel(sess), origin: LINK_ID,
        value: {
          bad: Array.from(sess.bad).sort((a, b) => a - b),
          // How the file has to be read, not how you want to look at it.
          // A window reading it inverted while another does not is two
          // windows disagreeing about what the recording is.
          invert: !!sess.invert,
          // Same reasoning: what an unchecked channel does, and how visible
          // the marks are, are facts about this recording's display that
          // every pane and every window showing it should agree on.
          marksView: marksView(sess),
          marksFade: marksFade(sess),
        },
      });
      if (res.slot) linkSeen = Math.max(linkSeen, res.slot.version);
    } catch (e) {
      /* best effort, like the rest of the linking */
    }
  }

  /* The newest position, held while a publish is in flight.

     This used to simply drop a publish that arrived while another was
     running, on the grounds that a drag emits one per frame and only the
     last matters. That is true of a drag and false of a pair: changing the
     span during curation fires twice in a row -- once for the move, once for
     the re-centre onto the candidate -- and the second, which is the one
     that centres it, was the one thrown away. The main window re-centred
     because it does that locally; the aid window only ever heard the first.

     So the latest is kept and sent when the current one finishes. Still one
     request in flight, still only the last value, but nothing is lost. */
  let linkPending = null;

  async function publishLink(t0, span, sess) {
    if (XF.linkMode === 'none') return;
    if (XF.ownSpan > 0) {
      /* Its own span stays its own (a zoom here changes it), and what goes
         to the other windows is only where the centre is, at their span. */
      XF.ownSpan = span;
      if (XF.remoteSpan > 0) {
        const mid = t0 + span / 2;
        span = XF.remoteSpan;
        t0 = Math.max(0, mid - span / 2);
      }
    }
    if (linkSending) {
      linkPending = { t0, span, sess };
      return;
    }
    linkSending = true;
    try {
      const res = await apiPost('/api/link', {
        channel: linkChannel(sess), origin: LINK_ID,
        value: {
          t0, span, mode: XF.linkMode,
          gain: sess.gain, hp: sess.hp, lp: sess.lp, notch: sess.notch,
          ylim: sess.ylim, normalize: sess.normalize,
          // Which channels are shown is part of the view, so a linked pane in
          // another window should be looking at the same ones.
          channels: Array.from(sess.sel).sort((a, b) => a - b),
          // Still the even-channel start, so a window following this one
          // does not save it as somebody's choice either.
          chan_default: chanUntouched(sess),
          /* The bad list does NOT belong here.

             It used to be sent with the view, and this channel is only
             published while the windows are linked -- so clearing a mark
             updated the facts channel and left this one holding the old
             list for good. Any window that applied the stale view update
             marked the channel bad again and saved it back, which is how a
             mark somebody had cleared came back on its own.

             Bad channels travel on the facts channel, which is published
             whatever the link mode. */
        },
      });
      // Record our own version so the poller does not echo it back at us.
      if (res.slot) linkSeen = Math.max(linkSeen, res.slot.version);
    } catch (e) {
      /* linking is best-effort */
    } finally {
      linkSending = false;
      const next = linkPending;
      linkPending = null;
      // Send whatever arrived while this was going out. Not awaited: this
      // is the tail of a best-effort publish, and awaiting it here would
      // hold the flag it just released.
      if (next) publishLink(next.t0, next.span, next.sess);
    }
  }

  function applyRemote(sess, v) {
    const dur = sess.info.duration_s || 0;
    if (XF.ownSpan > 0) {
      /* A support window with a span of its own: the same moment at its
         centre, its own width around it. */
      XF.remoteSpan = v.span;
      const mid = v.t0 + v.span / 2;
      sess.span = clamp(XF.ownSpan, 0.001, Math.max(0.002, dur || 1e9));
      sess.t0 = clamp(mid - sess.span / 2, 0, Math.max(0, dur - sess.span));
    } else {
      sess.span = clamp(v.span, 0.001, Math.max(0.002, dur || 1e9));
      sess.t0 = clamp(v.t0, 0, Math.max(0, dur - sess.span));
    }

    // Gain, filters and a pinned axis are session properties too, so a linked
    // pane in another window should match on all of them, not just the window.
    if (isFinite(v.gain) && v.gain > 0) sess.gain = v.gain;
    if (isFinite(v.hp)) sess.hp = v.hp;
    if (isFinite(v.lp)) sess.lp = v.lp;
    if (isFinite(v.notch)) sess.notch = v.notch;
    if (v.normalize) sess.normalize = v.normalize;
    sess.ylim = (v.ylim === null || v.ylim === undefined) ? null : v.ylim;

    if (Array.isArray(v.channels)) {
      const n = sess.info.channels.length;
      sess.sel = new Set(v.channels.filter((i) => i >= 0 && i < n));
      sess.chanDefault = v.chan_default ? selKey(sess) : null;
    }
    /* No bad list from a view update -- see `publishLink`. A view update
       can be minutes old and says nothing about whether a channel is
       broken; the facts channel is where that lives. */

    // A remote change is a session-level move, so per-pane overrides go.
    XF.panes.forEach((p) => {
      if (p && p.sessionId === sess.id) { p.t0 = null; p.span = null; }
    });
  }

  async function pollLink() {
    // Note what is NOT gated on the link mode: the facts poll below. A window
    // that is not following another window still needs to know that CSC41 is
    // broken.
    if (!XF.order.length) return;
    let data;
    try {
      // Held open by the server for up to 25s. An idle window costs one
      // request every 25s rather than two and a half a second, and a move
      // in another window arrives at once instead of within 400ms.
      /* Only ask for a hold while the server is actually honouring one.

         A server that predates long-polling ignores `wait`, answers
         instantly, and the short gap below then becomes a tight loop -- a
         peer running older code was making sixteen requests a second. So
         the reply is checked: it should either say it was held, or have
         taken long enough that it plainly was. Three instant empty replies
         and this stops asking. */
      const hold = holdWorks ? linkHold() : 0;
      const t0 = performance.now();
      data = await api('/api/link?since=' + linkSeen
                       + (hold ? '&wait=' + hold : ''));
      if (hold) {
        const took = performance.now() - t0;
        const gotSomething = data.channels
          && Object.keys(data.channels).length > 0;
        if (data.held === true || took > 400 || gotSomething) {
          holdMisses = 0;
        } else if ((holdMisses += 1) >= 3) {
          holdWorks = false;
          BARRY.activity.log('link.hold.off',
                             { reason: 'the server is not holding the poll' });
        }
      }
    } catch (e) { linkFails += 1; return; }
    linkFails = 0;
    /* Assigned, not max()'d. The version counter lives in the server's
       memory, so a restart puts it back below what this tab has already
       seen -- and max() would keep the stale high number and quietly ignore
       every update from then on, for the life of the tab. */
    const seen = data.version || 0;
    if (data.reset || seen < linkSeen) linkSeen = seen;
    else linkSeen = Math.max(linkSeen, seen);
    const channels = data.channels || {};
    // StrataScope's evidence window asking for a line to move (strataaids.js
    // "Move"); the steps own the lines.
    if (BARRY.strataSteps && BARRY.strataSteps.fromLink) {
      try { BARRY.strataSteps.fromLink(channels); } catch (e) { /* toasts its own */ }
    }

    let touched = false;

    // ---- facts, always ------------------------------------------------
    for (const id of XF.order) {
      const sess = XF.sessions[id];
      const slot = channels[factsChannel(sess)];
      if (!slot || slot.origin === LINK_ID || !slot.value) continue;
      const v = slot.value;

      const bad = v.bad;
      if (Array.isArray(bad)) {
        const want = bad.map(Number).sort((a, b) => a - b).join(',');
        const have = Array.from(sess.bad).sort((a, b) => a - b).join(',');
        if (want !== have) {
          sess.bad = new Set(bad.map(Number));
          touched = true;
        }
      }

      /* Invert changes which samples are read, so applying it means
         reopening the recording rather than redrawing it.

         Compared before acting, and only ever acted on when it differs --
         that is what stops two windows reopening each other in a loop. The
         reopen deliberately does not publish; the window that was clicked
         already did. An `evenOnly` from a window older than this one is
         ignored: there is one way to read a recording now. */
      const wantInv = !!v.invert;
      if (v.invert !== undefined && wantInv !== !!sess.invert) {
        sess.invert = wantInv;
        // Fire and forget: pollLink is not the place to wait on a reopen.
        reopenSameView(sess);
      }

      /* How visible the marks are. A redraw rather than a reopen: it
         changes nothing about what is read off disk. Compared before
         acting, same as above, or two windows would keep telling each
         other. */
      if (v.marksView !== undefined && v.marksView !== marksView(sess)) {
        sess.marksView = v.marksView;
        touched = true;
      }
      // The level, with a tolerance, so two windows do not echo it.
      if (Number(v.marksFade) > 0
          && Math.abs(Number(v.marksFade) - marksFade(sess)) > 0.01) {
        sess.marksFade = Number(v.marksFade);
        touched = true;
      }
    }

    /* Curation, always -- like the facts above, and for the same reason.
       Which candidate is being decided is a fact about what is going on,
       not one window's opinion about how to look at the data, and the aid
       window has no other way to learn it. */
    for (const id of XF.order) {
      const sess = XF.sessions[id];
      const slot = channels[curationChannel(sess)];
      if (!slot || slot.origin === LINK_ID) continue;
      // Skipped in the window running the curation: it owns the marks and
      // would otherwise fetch back what it just published.
      if (sess.curation) continue;
      if (await adoptCuration(sess, slot.value)) {
        // Repaint rather than refetch: only the overlay changed.
        for (let i = 0; i < XF.nPanes; i++) {
          const p2 = XF.panes[i];
          if (p2 && p2.sessionId === sess.id) {
            drawPane(i);
            if (p2._panelData) drawRasterGrid(p2, p2._panelData);
            if (p2._mini) drawMini(i, p2, sess);
          }
        }
      }
    }

    /* The layer sheet, always -- like the facts and the curation above.

       Which layer a channel is in is a fact about the recording, not one
       window's opinion about how to look at it, and the aid window has no
       other way to learn it: it is opened with no control strip, so it
       cannot even be switched on by hand over there. */
    for (const id of XF.order) {
      const sess = XF.sessions[id];
      const slot = channels[strataChannel(sess)];
      if (!slot || slot.origin === LINK_ID) continue;
      // Skipped in the window doing the labelling: it owns the sheet and
      // would otherwise adopt back what it just sent.
      if (BARRY.strata && BARRY.strata.active) continue;
      if (adoptStrata(sess, slot.value)) {
        // A repaint, not a refetch: nothing about the samples changed.
        repaintLayers(sess);
      }
    }

    if (XF.linkMode === 'none') {
      if (touched) { render(); XF.order.forEach(
        (id) => refreshSession(XF.sessions[id])); }
      return;
    }

    if (XF.linkMode === 'all') {
      const slot = channels.time;
      if (slot && slot.origin !== LINK_ID && slot.value) {
        const v = slot.value;
        if (isFinite(v.t0) && isFinite(v.span)) {
          for (const id of XF.order) applyRemote(XF.sessions[id], v);
          touched = true;
        }
      }
    } else {
      // Within-session: each open recording listens on its own channel.
      for (const id of XF.order) {
        const sess = XF.sessions[id];
        const slot = channels[linkChannel(sess)];
        if (!slot || slot.origin === LINK_ID || !slot.value) continue;
        const v = slot.value;
        if (!isFinite(v.t0) || !isFinite(v.span)) continue;
        applyRemote(sess, v);
        touched = true;
      }
    }

    if (!touched) return;
    refreshAll();
    XF.panes.forEach((p, i) => refreshControls(i));
  }

  /* Three scopes, because "linked" means two different things:
       none     every pane scrolls on its own
       session  panes showing the SAME recording move together -- including
                panes that have been popped out into their own window
       all      every pane moves together, across recordings and windows */
  function setLink(mode) {
    XF.linkMode = ['none', 'session', 'all'].includes(mode) ? mode : 'session';
    $('#xfLinkWrap').classList.toggle('on', XF.linkMode !== 'none');
    const sel = $('#xfLinkMode');
    if (sel && sel.value !== XF.linkMode) sel.value = XF.linkMode;

    linkStop();

    if (XF.linkMode === 'none') {
      // Seed each pane from its session so nothing jumps on the switch.
      XF.panes.forEach((p) => {
        const o = sessionOf(p);
        if (p && o) { p.t0 = o.t0; p.span = o.span; }
      });
      render();
    }
    /* The poll runs whatever the mode is. Both linked scopes need it -- a
       popped-out window is the only way the other half of a "within session"
       pair hears about a change -- and unlinked windows still need to hear
       that a channel has been marked bad, which is a fact about the
       recording rather than somebody's view of it. Slower when unlinked,
       because nothing there is latency-critical. */
    linkStart();
    if (XF.linkMode !== 'none') {
      const s = active();
      if (s) setWindow(XF.focused, s.t0, s.span);
    }
    try { localStorage.setItem('barry.linkMode', XF.linkMode); } catch (e) { /* ignore */ }
    BARRY.activity.log('link.scope', { scope: XF.linkMode });
  }

  /* ---------- everything is saved by default ---------- */
  const saveTimers = {};
  const savePending = {};
  function queueSaveState(sess) {
    clearTimeout(saveTimers[sess.id]);
    savePending[sess.id] = sess;
    saveTimers[sess.id] = setTimeout(() => {
      delete savePending[sess.id];
      saveState(sess);
    }, 1200);
  }

  /* Whatever is still waiting out the pause above, saved now.

     The pause is there so dragging through a recording is one save rather
     than forty. Leaving should not have to wait for it: a channel hidden a
     moment before switching views, closing the tab or reloading the page
     was a change on screen that never reached the record. `keepalive` is
     what lets the last of these finish after the page has gone. */
  function flushSaves(keepalive) {
    for (const id of Object.keys(savePending)) {
      clearTimeout(saveTimers[id]);
      const sess = savePending[id];
      delete savePending[id];
      saveState(sess, keepalive ? { keepalive: true } : undefined);
    }
  }
  window.addEventListener('pagehide', () => flushSaves(true));

  async function saveState(sess, opts) {
    if (!sess.identity || (sess.identity.mouse == null && !sess.identity.key)) return;
    try {
      await apiPost('/api/session/state', {
        identity: sess.identity,
        state: {
          t0: sess.t0, span: sess.span, gain: sess.gain,
          hp: sess.hp, lp: sess.lp, notch: sess.notch,
          normalize: sess.normalize, spacing: sess.spacing,
          ylim: sess.ylim, climBy: sess.climBy || null,
          // The frequency band and whether it is locked. Without these the
          // band was remembered by nothing and every reopen went back to
          // the built-in 20.
          // How the file is read. Not a view preference: getting it
          // wrong makes every panel wrong, and it was being forgotten the
          // moment a recording was closed.
          invert: !!sess.invert,
          // What an unchecked channel does, and how visible the marks are.
          // Both are display choices somebody made on purpose about this
          // recording; forgetting them on reopen makes the choice feel like
          // it did not take.
          marks_view: marksView(sess),
          marks_fade: Number(sess.marksFade) > 0 ? clampFade(Number(sess.marksFade)) : null,
          probe: sess.probe || null,
          fdefault: sess.fdefault || null,
          flock: sess.flock !== false,
          stft_mode: sess.stftMode || null,
          // The even-channel start is nobody's choice: saved as every
          // channel, which is what it stands in for (browseChannels).
          channels: chanUntouched(sess)
            ? (sess.info.channels || []).map((c) => c.index)
            : Array.from(sess.sel).sort((a, b) => a - b),
        },
      }, opts);
    } catch (e) { /* non-fatal */ }
  }

  /* ---------- native Neuralynx event files ---------- */
  async function autoImportNev(sess) {
    if (!sess.nev || !sess.nev.length || sess.events.length) return;
    const file = sess.nev[0];
    try {
      const res = await apiPost('/api/events/nev', {
        path: file.path, session_path: sess.path,
      });
      if (!res.n) return;
      /* Asked again, after the wait.
         The guard at the top of this function ran before the round trip, so
         anything that put events on the recording while it was in flight was
         replaced when it came back: a figure rebuild's marks, an import, a
         detector's output. Measured on a rebuild -- two marks became the
         file's twelve, half a second after the rebuild said it had put them
         back. An auto-import is a convenience for an empty recording and has
         no business overruling something somebody did. */
      if ((sess.events || []).length) return;
      sess.events = res.events;
      sess.eventsMeta = { path: file.path, n: res.n, source: 'nev',
                          relative_to: res.relative_to, labels: res.labels };
      ensureClasses(sess);
      restoreEventClasses(sess);
      render();
      refreshSession(sess);
      const rel = res.relative_to === 'recording' ? '' :
        ' (times relative to the first event -- no CSC clock available)';
      toast('Loaded ' + res.n + ' events from ' + file.name + rel, 'ok', 5000);
      BARRY.activity.log('events.import', {
        file: file.name, n: res.n, source: 'nev',
        relative_to: res.relative_to, auto: true,
      }, sess);
    } catch (e) {
      toast('Could not read ' + file.name + ': ' + e.message, 'err', 7000);
    }
  }


  /* ==================================================================
     Canvas drawing (traces)
     ================================================================== */
  // Trace panes reserve a wider left gutter: the channel checkboxes live
  // inside it, right next to the trace each one controls.
  const PAD = { l: 58, r: 12, t: 8, b: 24 };
  /* The traces' left gutter: the channel column (checkbox, name, ok/bad)
     when it is shown, a sliver when it is folded away (2026-10-21: "a
     channel collapse option that hides the check and ok/bad buttons, and
     shows the channel number on hover, as the rasters do"). Set by
     applyChrome from `XF.chrome.channels`; read at draw time everywhere. */
  const PAD_TRACES_FULL = 112, PAD_TRACES_SLIM = 18;
  let PAD_TRACES_L = PAD_TRACES_FULL;

  /* Height of the channel-column header, fixed in CSS as .ch-top.

     This used to be measured from the DOM, but positioning the rows changes
     that same layout -- so each draw measured a slightly different header and
     the lanes and checkboxes never converged. A constant shared by the CSS and
     the canvas removes the feedback entirely. */
  const CH_HEADER_H = 104;

  function padTopOf(index) {
    const box = paneBox(index);
    if (!box || !box.querySelector('.ch-list')) return PAD.t;
    return CH_HEADER_H;
  }

  /* Read once per theme, not once per draw.

     This is called at the top of drawPane, drawMini and drawTracking, so a
     pan through a 2x2 grid asked getComputedStyle three times a frame and
     pulled eight properties off each answer -- for values that only move
     when somebody changes theme.

     The key is the two attributes on <html> that a theme change actually
     sets: applyTheme writes data-theme, applyVacc writes data-vacc, and
     between them that is every path that can repaint these tokens. Keying on
     the attributes rather than clearing from applyTheme means a third switch
     added later invalidates this for free instead of silently not doing.

     An empty read is not cached: app.css may not have applied yet on the
     first frame after boot, and a fallback frozen in at that moment would
     outlive the stylesheet -- the traces would come up in default colours
     and stay there until somebody changed theme. */
  let paletteCache = null;
  let paletteKey = '';

  function palette() {
    const d = document.documentElement.dataset;
    const key = (d.theme || '') + '|' + (d.vacc || '');
    if (paletteCache && key === paletteKey) return paletteCache;
    const cs = getComputedStyle(document.documentElement);
    let missing = false;
    const get = (n, fb) => {
      const v = (cs.getPropertyValue(n) || '').trim();
      if (!v) missing = true;
      return v || fb;
    };
    const out = {
      bg: get('--bg', '#0a1310'), grid: get('--line-soft', '#1a3227'),
      text: get('--text-2', '#a3bdb0'), dim: get('--text-3', '#6f8c7d'),
      trace: get('--trace', '#7FE3B0'), warn: get('--warn', '#ED8B33'),
      // The second band's line, over the first (`sess.dual`, 2026-10-27).
      trace2: get('--trace-2', '#FF7AC8'),
      event: get('--event', '#FF8A7A'), accent: get('--accent', '#FFB81C'),
    };
    if (!missing) { paletteCache = out; paletteKey = key; }
    return out;
  }

  /* What writing c.width used to do for free.

     Setting the width attribute reallocates the bitmap AND resets the whole
     2D context -- transform, globalAlpha, line styles, dash, text alignment.
     Every draw in this file has been getting that reset as a side effect.
     sizePaneCanvas below now only reallocates when the box has really
     changed, so the reset has to be asked for by name; without this, state
     leaks into the next frame and shows up in a different function.

     Two that would leak today: ctx.lineJoin is set to 'round' for the trace
     polylines and never put back, and the "No channels selected" message
     leaves textAlign at 'center'. Both are invisible until they are not. */
  function resetPaneCtx(ctx, dpr) {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.globalAlpha = 1;
    ctx.lineWidth = 1;
    ctx.lineJoin = 'miter';
    ctx.lineCap = 'butt';
    ctx.setLineDash([]);
    ctx.textAlign = 'start';
    ctx.textBaseline = 'alphabetic';
  }

  function sizePaneCanvas(c) {
    if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    // Measure the CANVAS, not its parent. With height:100% inside a flex item
    // the two can disagree, and drawing against one while positioning DOM
    // against the other is what pulled the channel rows off their lanes.
    const r = c.getBoundingClientRect();
    const w = Math.round(r.width), h = Math.round(r.height);
    if (!w || !h) return;
    const bw = Math.max(1, Math.round(w * dpr));
    const bh = Math.max(1, Math.round(h * dpr));
    // Only when it has actually changed. This ran on every frame of a pan,
    // and writing either dimension reallocates and clears the whole bitmap.
    //
    // Compared against the BITMAP rather than a remembered CSS size on
    // purpose: dragging the window to a monitor at a different scale changes
    // dpr with no change in rect.width, and comparing bitmaps catches that
    // without anyone having to watch for it.
    const ctx = c.getContext('2d');
    if (c.width !== bw || c.height !== bh) {
      c.width = bw;
      c.height = bh;
    } else {
      /* Cleared by hand, because the realloc above is what used to do it.
         Every caller does clear its own area immediately after this, but
         each of them computes that area its own way -- drawPane from the
         bitmap, drawMini and drawTracking from clientWidth -- and those
         agree only while the canvases carry no border or padding, which is
         true today and is not a thing this function should depend on.
         Clearing the whole bitmap here makes the guard exactly what it
         claims to be: the same result, without the allocation. */
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, c.width, c.height);
    }
    resetPaneCtx(ctx, dpr);
  }

  /* Redraw when a pane changes size.

     A canvas keeps the bitmap it was drawn at; CSS then stretches it to fit
     the new box, so the traces silently scale while everything laid out in DOM
     pixels does not. That mismatch is what pulled the channel rows off their
     lanes whenever the control strip re-wrapped. */
  function watchResize(node, index) {
    if (!window.ResizeObserver) return;
    const pane = XF.panes[index];
    if (!pane) return;
    let timer = null;
    const ro = new ResizeObserver(() => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        const p = XF.panes[index];
        if (!p || !p._canvas) return;      // pane was torn down
        if (p.panel === 'traces') {
          drawPane(index);
          drawMini(index, p, sessionOf(p));
        } else if (p._panelData) {
          drawRasterGrid(p, p._panelData);
        }
      }, 60);
    });
    ro.observe(node);
    (pane._teardown = pane._teardown || []).push(() => {
      clearTimeout(timer);
      ro.disconnect();
    });
  }

  function drawPane(index) {
    const pane = XF.panes[index], sess = sessionOf(pane);
    if (!pane || !sess || pane.panel !== 'traces' || !pane._canvas) return;
    const canvas = pane._canvas;
    sizePaneCanvas(canvas);
    const ctx = canvas.getContext('2d');
    const P = palette();
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.width / dpr, h = canvas.height / dpr;

    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = P.bg; ctx.fillRect(0, 0, w, h);

    const win = paneWin(pane, sess);
    if (!win || !win.series || !win.series.length) {
      ctx.fillStyle = P.dim; ctx.font = '12px system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(colEmptyWords(pane, sess)
                   || (sess.sel.size ? 'Loading…' : 'No channels selected.'),
                   w / 2, h / 2);
      return;
    }

    const padTop = PAD.t;
    const padL = PAD_TRACES_L;
    const plotW = w - padL - PAD.r, plotH = h - padTop - PAD.b;
    const n = win.series.length, lane = plotH / n;

    // Remember the lane geometry so the channel checkboxes can be lined up
    // with the traces they control.
    pane._geom = { top: padTop, padBottom: PAD.b, lane, n,
                   // The horizontal extent too, so a channel line can be
                   // hit-tested without recomputing what was just drawn.
                   padL, plotW, plotH,
                   labels: win.series.map((x) => x.number) };
    pane._padTop = padTop;
    try {
      alignChannelRows(index);
    } catch (err) {
      // Lining the checkboxes up is cosmetic; it must never stop the traces.
      reportClientError('alignChannelRows', err.message, err.stack);
    }

    /* The layer bands go down first -- under the grid, the marks and the
       traces. Same reasoning as the image panels: a band is background, and
       an event line drawn under one is a mark you cannot see.

       The stamp is set whether or not a band is drawn, because it is what
       tells the BARRY.strata.draw hook at the end of this function -- which
       runs after the marks -- that this canvas has had its turn.

       Lanes come from win.series, not from the sheet's channel list: this
       pane draws one lane per TICKED channel, so a 64-channel sheet laid
       over it would be off by however many are unticked. */
    /* Cleared before the early paint, set after it.

       The stamp says "this canvas has had its layer pass", and it is read
       by the wrapper at the END of this function so the wash does not land
       back on top of the marks. It lives on the canvas, which outlives the
       pass -- so leaving last frame's stamp standing means the early paint
       below, which now goes through that same wrapper, is turned off from
       the second repaint onwards. First frame banded, every one after it
       bare. */
    if (canvas) canvas.__layerBandsDrawn = false;
    if (sess.layerView && !(BARRY.strata && BARRY.strata.active)) {
      // Re-asserted because leaving StrataScope deletes this flag
      // (strata.js:163), and the image panels are gated on it.
      if (!sess.strata) {
        sess.strata = { gid: sess.layerView.gid,
                        labels: sess.layerView.labels,
                        regions: sess.layerView.regions };
      }
      /* The rows this canvas is about to draw, named for the painter:
         one lane per TICKED channel, so the sheet's own channel list
         would be off by however many are unticked. */
      if (BARRY.strata && BARRY.strata.draw) {
        layerPaneNow = pane;
        try {
          BARRY.strata.draw(
            ctx, sess, win, padL, plotW, padTop, plotH, P,
            { rows: win.series.map((x) => ({ number: x.number })) });
        } finally { layerPaneNow = null; }
      }
    }
    /* After the call above, not before it: the stamp is what tells the
       wrapper at the END of this pass that this canvas has had its turn,
       and now that the early paint goes through the wrapper too, setting
       it first would turn the early one off instead. Set whether or not
       a band was actually drawn. */
    canvas.__layerBandsDrawn = true;

    const ticks = niceTicks(win.t0, win.t1, Math.max(2, Math.floor(plotW / 100)));
    ctx.strokeStyle = P.grid; ctx.lineWidth = 1;
    ctx.font = '9px ' + MONO; ctx.fillStyle = P.dim; ctx.textAlign = 'center';
    for (const t of ticks) {
      const x = padL + ((t - win.t0) / (win.t1 - win.t0)) * plotW;
      ctx.beginPath(); ctx.moveTo(Math.round(x) + .5, padTop);
      ctx.lineTo(Math.round(x) + .5, padTop + plotH); ctx.stroke();
      ctx.fillText(fmtTick(t, win.t1 - win.t0), x, h - 8);
    }

    /* One gate for all three kinds, rather than the same check inside each
       of them. Curation below is deliberately outside it: while you are
       deciding candidates, the candidate marks are the only thing you are
       looking at, and hiding those would hide the job. */
    const mAlpha = marksAlpha(sess);
    if (mAlpha > 0) {
      ctx.save();
      ctx.globalAlpha = mAlpha;
      drawEventMarks(ctx, sess, win, padL, plotW, padTop, plotH, P);
      drawSpikeMarks(ctx, sess, win, padL, plotW, padTop, plotH, P);
      drawBookmarkMarks(ctx, sess, win, padL, plotW, padTop, plotH, P);
      ctx.restore();
    }
    /* Curation draws last, over everything -- but at the same alpha as the
       rest, so fading or hiding the marks reaches the dentate-spike marks
       too. It used to be exempt, on the reasoning that the candidate under
       decision is the job rather than an annotation over it; "fade the
       marks" means all of them, and the pane header announces it either
       way.

       Through sess.curationMarks rather than by asking BARRY.curate, so the
       aid window -- a separate page, with no curate module in it -- draws
       the same marks from the same data. The curate module still gets a
       turn afterwards for the label text, which only makes sense in the
       window doing the deciding. */
    drawChannelLines(ctx, win.series, padL, plotW, padTop, plotH, mAlpha);
    drawCurationMarks(ctx, sess, win.t0, win.t1, padL, plotW, padTop, plotH,
                      P, { alpha: mAlpha });
    /* At the marks' strength, like everything above: each reads the alpha
       it is handed as its base (2026-10-22). */
    const faded = (fn) => {
      if (mAlpha <= 0) return;
      ctx.save(); ctx.globalAlpha = mAlpha; fn(); ctx.restore();
    };
    if (BARRY.braces && BARRY.braces.draw) {
      faded(() => BARRY.braces.draw(ctx, sess, win, padL, plotW, padTop, plotH, P));
    }
    if (BARRY.curate && BARRY.curate.draw) {
      faded(() => BARRY.curate.draw(ctx, sess, win, padL, plotW, padTop, plotH, P));
    }
    /* Spotter draws the same shape as Checkup and for the same reason. It
       reads `sess.curationMarks` rather than its own module state, so the
       aid window -- a separate page with no Spotter in it -- draws the same
       mark from the same data. */
    if (BARRY.spotter && BARRY.spotter.draw) {
      faded(() => BARRY.spotter.draw(ctx, sess, win, padL, plotW, padTop, plotH, P));
    }
    /* Panning draws every pooled event itself, in its detector's colour;
       the generic painter above steps aside for it. From the session, so
       the aid window draws the same. */
    if (BARRY.panning && BARRY.panning.draw && mAlpha > 0) {
      ctx.save();
      ctx.globalAlpha = mAlpha;
      BARRY.panning.draw(ctx, sess, win, padL, plotW, padTop, plotH, P);
      ctx.restore();
    }
    if (BARRY.strata && BARRY.strata.draw) {
      /* With the lanes this pane drew, as the early paint above passes
         them: one lane per TICKED channel. Without them the overlay laid
         every channel of the recording over the drawn lanes, so with the
         even channels ticked each band sat on a lane twice its width
         (web/_dev/strataalign.html). */
      layerPaneNow = pane;
      try {
        BARRY.strata.draw(ctx, sess, win, padL, plotW, padTop, plotH, P,
                          { rows: win.series.map((x) => ({ number: x.number })) });
      } finally { layerPaneNow = null; }
    }
    /* The Arc's two verify modes share one drawing function -- they differ
       in what they highlight, not in how they reach the canvas. */
    if (BARRY.arcmode && BARRY.arcmode.draw) {
      BARRY.arcmode.draw(ctx, sess, win, padL, plotW, padTop, plotH, P);
    }

    // A pinned amplitude is applied here rather than fetched. The server
    // echoes ylim back as robust_max, but the envelope it returns does not
    // depend on it -- so honouring it locally makes the amplitude slider
    // instant instead of one request per pixel of drag.
    // A pinned amplitude is applied here rather than fetched. The server
    // echoes ylim back as robust_max, but the envelope it returns does not
    // depend on it -- so honouring it locally makes the amplitude slider
    // instant instead of one request per pixel of drag.
    const shared = (sess.ylim != null ? sess.ylim
                    : ((!pane.filt && sessAuto(sess, 'robust_max'))
                       || win.robust_max)) || 1;
    const npts = win.n_points, dx = npts > 1 ? plotW / (npts - 1) : plotW;
    ctx.textAlign = 'right';

    for (let i = 0; i < n; i++) {
      const s = win.series[i];
      const mid = padTop + lane * (i + .5);
      const scale = sess.normalize === 'per' ? (localMax(s) || 1) : shared;
      // `pane.gain`: this pane's own multiple of the recording's gain (a
      // support window's traces panel, Profile › Support panel preferences).
      const k = (lane * .44) * sess.gain * (pane.gain > 0 ? pane.gain : 1)
                / scale;
      const isBad = s.bad || sess.bad.has(s.number);
      const color = isBad ? P.warn : P.trace;

      ctx.strokeStyle = P.grid; ctx.globalAlpha = .45;
      ctx.beginPath(); ctx.moveTo(padL, Math.round(mid) + .5);
      ctx.lineTo(padL + plotW, Math.round(mid) + .5); ctx.stroke();
      ctx.globalAlpha = 1;

      ctx.fillStyle = color;
      ctx.beginPath();
      let started = false;
      for (let j = 0; j < npts; j++) {
        const v = s.max[j]; if (v === null) continue;
        const x = padL + j * dx, y = clampY(mid - v * k, padTop, padTop + plotH);
        if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
      }
      for (let j = npts - 1; j >= 0; j--) {
        const v = s.min[j]; if (v === null) continue;
        ctx.lineTo(padL + j * dx, clampY(mid - v * k, padTop, padTop + plotH));
      }
      if (started) { ctx.closePath(); ctx.fill(); }

      // Zoomed in, the envelope collapses below a pixel; the midline keeps the
      // trace visible at every scale.
      ctx.strokeStyle = color; ctx.lineWidth = 1; ctx.lineJoin = 'round';
      ctx.beginPath(); started = false;
      for (let j = 0; j < npts; j++) {
        const lo = s.min[j], hi = s.max[j];
        if (lo === null || hi === null) { started = false; continue; }
        const x = padL + j * dx, y = clampY(mid - (lo + hi) * .5 * k, padTop, padTop + plotH);
        if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
      }
      ctx.stroke();
      // Back to solid before the next row, and before anything drawn after
      // this loop -- the marks read their own alpha and would inherit this.
      ctx.globalAlpha = 1;
    }
    drawDual(ctx, pane, sess, win, P, { padL, padTop, plotH, lane, dx, shared });
  }

  /* The second band, drawn over the first on the same lanes and at the same
     scale, so the two are read against each other rather than side by side:
     the midline only, in its own colour, with a faint envelope. Only when
     the read matches the first point for point; otherwise nothing, rather
     than a line that sits a sample off. */
  function drawDual(ctx, pane, sess, win, P, g) {
    const w2 = pane._win2;
    if (!sess.dual || !w2 || !w2.series || w2.series.length !== win.series.length
        || w2.n_points !== win.n_points) return;
    const npts = win.n_points;
    const { padL, padTop, plotH, lane, dx, shared } = g;
    ctx.save();
    for (let i = 0; i < w2.series.length; i++) {
      const s = w2.series[i];
      const mid = padTop + lane * (i + .5);
      const scale = sess.normalize === 'per' ? (localMax(win.series[i]) || 1)
                                               : shared;
      const k = (lane * .44) * sess.gain * (pane.gain > 0 ? pane.gain : 1)
                / scale;
      ctx.fillStyle = P.trace2;
      ctx.globalAlpha = .18;
      ctx.beginPath();
      let started = false;
      for (let j = 0; j < npts; j++) {
        const v = s.max[j]; if (v === null) continue;
        const x = padL + j * dx, y = clampY(mid - v * k, padTop, padTop + plotH);
        if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
      }
      for (let j = npts - 1; j >= 0; j--) {
        const v = s.min[j]; if (v === null) continue;
        ctx.lineTo(padL + j * dx, clampY(mid - v * k, padTop, padTop + plotH));
      }
      if (started) { ctx.closePath(); ctx.fill(); }
      ctx.globalAlpha = .95;
      ctx.strokeStyle = P.trace2; ctx.lineWidth = 1.2; ctx.lineJoin = 'round';
      ctx.beginPath(); started = false;
      for (let j = 0; j < npts; j++) {
        const lo = s.min[j], hi = s.max[j];
        if (lo === null || hi === null) { started = false; continue; }
        const x = padL + j * dx, y = clampY(mid - (lo + hi) * .5 * k, padTop, padTop + plotH);
        if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    ctx.restore();
    ctx.globalAlpha = 1;
  }

  function drawEventMarks(ctx, sess, win, x0, plotW, y0, plotH, P) {
    if (!sess.events.length) return;
    // The alpha it is handed is the marks' strength (marksAlpha).
    const A = ctx.globalAlpha;
    const span = win.t1 - win.t0;
    let shown = 0;
    for (const ev of sess.events) {
      const s = ev.start;
      if (s < win.t0 || s > win.t1) continue;
      if (!eventVisible(sess, ev)) continue;
      const color = eventColor(sess, ev, P);
      const x = x0 + ((s - win.t0) / span) * plotW;
      if (ev.end && ev.end > s) {
        const xe = x0 + ((Math.min(ev.end, win.t1) - win.t0) / span) * plotW;
        ctx.fillStyle = color; ctx.globalAlpha = .14 * A;
        ctx.fillRect(x, y0, Math.max(1, xe - x), plotH);
        ctx.globalAlpha = A;
      }
      ctx.strokeStyle = color; ctx.globalAlpha = .6 * A;
      ctx.setLineDash([4, 3]);
      ctx.beginPath(); ctx.moveTo(Math.round(x) + .5, y0);
      ctx.lineTo(Math.round(x) + .5, y0 + plotH); ctx.stroke();
      ctx.setLineDash([]); ctx.globalAlpha = A;
      if (++shown > 900) break;
    }
  }

  /* Line each channel row up with its trace.

     A plain scrolling list drifts out of step with the canvas as soon as the
     lane height stops matching the row height, which is what made the
     checkboxes and the traces disagree. So the rows are positioned from the
     canvas geometry instead of being laid out independently. */
  /* Channel rows, placed on their traces.

     Positions come straight from the lane geometry the canvas just used, in
     the canvas host's own coordinate space -- so a row is on its trace by
     construction rather than by two layouts happening to agree. */
  function alignChannelRows(index) {
    const pane = XF.panes[index];
    const host = pane && pane._overlay;
    if (!pane || !host || !pane._geom) return;

    const { labels, top, padBottom } = pane._geom;
    const sess = sessionOf(pane);
    if (!sess) return;

    const byNumber = new Map(sess.info.channels.map((c) => [c.number, c]));
    const rows = labels.map((num) => byNumber.get(num)).filter(Boolean);
    if (!rows.length) { host.innerHTML = ''; return; }

    /* Folded: no rows at all, just the way back, and the channel numbers
       come up on hover instead (hoverTraces). */
    if (!XF.chrome.channels) {
      host.innerHTML = '';
      host.style.width = PAD_TRACES_L + 'px';
      host.style.paddingTop = host.style.paddingBottom = '0';
      host.style.gridTemplateRows = '';
      host.classList.add('folded');
      host.appendChild(el('button', {
        type: 'button', class: 'ch-fold open-it',
        title: 'Show the channel column: each channel\u2019s checkbox, number '
             + 'and ok/bad button',
        'aria-label': 'Show the channel column',
        text: '\u203a',
        onclick: (e) => { e.stopPropagation(); toggleChrome('channels'); },
      }));
      return;
    }
    host.classList.remove('folded');

    // The rows are a grid of equal fractions inside the same top and bottom
    // insets the canvas draws with, rather than a list of absolute pixel
    // offsets. Absolute offsets were computed once per draw and went stale the
    // moment the pane changed height -- the canvas restretched, the rows did
    // not, and the labels drifted a lane or two off their traces by the
    // bottom of a 32-channel session. As a grid the browser keeps them
    // proportional for free, so they track a resize even between redraws.
    host.style.width = (PAD_TRACES_L - 6) + 'px';
    host.style.paddingTop = top + 'px';
    host.style.paddingBottom = padBottom + 'px';
    // minmax(0, 1fr), not 1fr: a bare 1fr keeps an automatic minimum of the
    // row's own content height, so 32 rows of 18px refused to fit into 549px
    // of plot and each one sat 0.85 px lower than its trace -- a 27 px drift
    // by the bottom channel. A zero floor lets them divide the space.
    host.style.gridTemplateRows =
      'repeat(' + rows.length + ', minmax(0, 1fr))';

    const lane = pane._geom.lane;
    const compact = lane < 15;            // no room for a checkbox in the lane
    /* Below this there is no room for a 9 px label on every row, so the
       names thin out and the rest of the rows keep their controls. One name
       every `every` rows, which is the stride a crowded axis gets. */
    const micro = lane < 10.5;
    const every = micro ? Math.ceil(10.5 / Math.max(lane, 1)) : 1;

    host.innerHTML = '';
    let row_i = -1;
    for (const c of rows) {
      row_i += 1;
      const isBad = sess.bad.has(c.number) || c.bad;
      const named = !micro || (row_i % every === 0);
      const laneEl = el('label', {
        class: 'ch-lane' + (isBad ? ' marked-bad' : '')
               + (compact ? ' compact' : '') + (micro ? ' micro' : '')
               + (named ? '' : ' unnamed'),
        title: c.label + (isBad ? '  (marked bad)' : ''),
      }, [
        el('input', {
          type: 'checkbox', checked: 'checked',
          title: 'Hide this channel',
          onchange: () => {
            sess.sel.delete(c.index);
            render(); refreshSession(sess);
            BARRY.activity.log('channels.change',
              { hidden: c.label, n: sess.sel.size }, sess);
            queueSaveState(sess);
            publishLink(sess.t0, sess.span, sess);
          },
        }),
        el('span', { class: 'nm', text: c.label }),
        /* Always present. At 64 channels the lane is under 15px and this
           used to be dropped, which took the bad-channel control away on
           precisely the recordings that have the most wires to go wrong.
           It shrinks to a dot instead -- hollow for ok, filled for bad --
           which fits in any lane the traces themselves fit in. */
        el('button', {
          class: 'badbtn' + (compact ? ' dot' : ''),
          text: compact ? '' : (isBad ? 'BAD' : 'ok'),
          'aria-label': (isBad ? 'Clear the bad mark on ' : 'Mark bad: ')
                        + c.label,
          title: isBad ? c.label + ' is marked bad -- click to clear'
                       : 'Mark ' + c.label + ' bad',
          onclick: (e) => {
            e.preventDefault(); e.stopPropagation();
            toggleBad(sess, c.number);
          },
        }),
      ]);
      /* Sized from the measured pitch rather than from a constant: a 12 px
         lane in a 7.8 px slot is what put sixty-four labels on top of one
         another. */
      if (lane < 18) {
        laneEl.style.height = Math.max(5, Math.floor(lane)) + 'px';
        laneEl.style.fontSize =
          Math.max(7, Math.min(10.5, Math.floor(lane) - 1)) + 'px';
      }
      host.appendChild(laneEl);
    }
    /* The way to fold it, in the corner under the column where the time
       axis leaves room. */
    host.appendChild(el('button', {
      type: 'button', class: 'ch-fold',
      title: 'Fold the channel column away: the traces get the room, and a '
           + 'channel\u2019s number shows when you hover its trace',
      'aria-label': 'Fold the channel column away',
      text: '\u2039',
      onclick: (e) => { e.stopPropagation(); toggleChrome('channels'); },
    }));
    // Now that there is a gutter, the caption can be moved off it.
    placeCaption(pane);
  }

  /* Threshold-detector marks.

     A draft is faint and dashed; committing makes the marks solid. That
     difference is the point -- you can see at a glance whether what is on
     screen has been saved. */
  function drawSpikeMarks(ctx, sess, win, x0, plotW, y0, plotH, P) {
    const span = win.t1 - win.t0;
    const A = ctx.globalAlpha;
    const draw = (events, committed) => {
      ctx.save();
      ctx.strokeStyle = committed ? P.accent : P.warn;
      ctx.globalAlpha = (committed ? 0.85 : 0.4) * A;
      ctx.lineWidth = committed ? 1.4 : 1;
      if (!committed) ctx.setLineDash([3, 3]);
      const tick = Math.min(26, plotH * 0.18);
      let shown = 0;
      for (const ev of events) {
        const t = ev.start;
        if (t < win.t0 || t > win.t1) continue;
        const x = Math.round(x0 + ((t - win.t0) / span) * plotW) + 0.5;
        ctx.beginPath();
        ctx.moveTo(x, y0 + plotH - tick);
        ctx.lineTo(x, y0 + plotH);
        ctx.stroke();
        if (++shown > 900) break;
      }
      ctx.restore();
    };
    for (const st of (sess.spikeSets || [])) draw(st.events || [], true);
    if (sess.spikeDraft) draw(sess.spikeDraft.events || [], false);
  }

  function drawBookmarkMarks(ctx, sess, win, x0, plotW, y0, plotH, P) {
    if (!sess.bookmarks || !sess.bookmarks.length) return;
    const span = win.t1 - win.t0;
    const A = ctx.globalAlpha;
    ctx.save();
    ctx.font = '9px ' + MONO;
    for (const bm of sess.bookmarks) {
      if (bm.t < win.t0 || bm.t > win.t1) continue;
      const x = Math.round(x0 + ((bm.t - win.t0) / span) * plotW) + 0.5;
      const col = bmColor(bm, P);
      ctx.strokeStyle = col;
      ctx.globalAlpha = 0.7 * A;
      ctx.beginPath();
      ctx.moveTo(x, y0); ctx.lineTo(x, y0 + plotH);
      ctx.stroke();
      ctx.globalAlpha = A;
      ctx.fillStyle = col;
      const label = ' ⚑ ' + bm.name;
      const flip = (x + ctx.measureText(label).width + 4) > (x0 + plotW);
      ctx.textAlign = flip ? 'right' : 'left';
      ctx.fillText(label, flip ? x - 2 : x + 2, y0 + 9);
    }
    ctx.restore();
  }

  function localMax(s) {
    let m = 0;
    for (let j = 0; j < s.max.length; j++) {
      if (s.max[j] !== null) m = Math.max(m, Math.abs(s.max[j]));
      if (s.min[j] !== null) m = Math.max(m, Math.abs(s.min[j]));
    }
    return m;
  }

  /* The band-power line on the overview strip.

     Drawn in log10 for 'abs' and 'vs delta' and linearly for 'relative'.
     Absolute band power on CSC1 of M1ptens2oct2 runs 359 to 2616 uV^2
     between the 5th and 95th percentile -- a factor of seven, which on a
     linear 24 px strip puts nine tenths of the recording in the bottom
     third. 'Relative' is already a fraction of a whole and has no such
     spread, so a log there would only make a share of 20% look dramatic.

     Scaled to the 2nd/98th percentile rather than min/max: one artifact bin
     is enough to flatten the entire rest of the line against the floor, and
     the strip exists to show where the band is high through the recording,
     not to give a single bin its correct height. */
  function drawStripBand(ctx, sess, w, top, bot) {
    if ((sess.stripMode || 'amp') !== 'band') return;
    const chans = stripChans(sess);
    const series = chans.map((ch) => stripSeriesFor(sess, ch));
    // Anything still missing is worth asking for; the loader decides
    // what is already in flight or already failed for good.
    if (series.some((s) => !s)) loadOverviewBand(sess);
    const drawn = [];
    for (let k = 0; k < chans.length; k++) {
      if (series[k]) drawn.push({ ch: chans[k], v: series[k], i: k });
    }
    if (!drawn.length) return;

    const logged = (sess.stripMeasure || 'abs') !== 'rel';
    /* One scale across every line, not one each.

       The reason to put two channels on one strip is to compare them, and
       a per-line scale would draw a weak channel and a strong one at the
       same height -- the picture would say they were the same when the
       numbers say one is ten times the other. */
    const fin = [];
    const ys = drawn.map(({ v }) => {
      const y = new Array(v.length);
      for (let i2 = 0; i2 < v.length; i2++) {
        const raw = v[i2];
        if (raw === null || !isFinite(raw) || (logged && raw <= 0)) {
          y[i2] = null;                       // a gap is not a zero
        } else {
          y[i2] = logged ? Math.log10(raw) : raw;
          fin.push(y[i2]);
        }
      }
      return y;
    });
    if (fin.length < 2) return;
    fin.sort((a, b) => a - b);
    const at = (q) => fin[Math.max(0, Math.min(fin.length - 1,
                                   Math.round(q * (fin.length - 1))))];
    let lo = at(0.02), hi = at(0.98);
    if (!(hi > lo)) { lo = fin[0]; hi = fin[fin.length - 1]; }
    if (!(hi > lo)) { hi = lo + 1; }

    const P = palette();
    const many = drawn.length > 1;
    const h = (bot - top) * 0.92;
    const ends = [];
    ctx.save();
    ctx.lineWidth = 1.2;
    for (let k = 0; k < drawn.length; k++) {
      const v = drawn[k].v, y = ys[k];
      const bw = w / v.length;
      /* A single line keeps the accent it has always had, so turning the
         second channel off puts the strip back exactly as it was. */
      ctx.strokeStyle = many ? stripHue(drawn[k].i) : P.accent;
      ctx.globalAlpha = many ? 0.9 : 0.95;
      ctx.beginPath();
      let pen = false, lastX = 0, lastY = 0, any = false;
      for (let i2 = 0; i2 < v.length; i2++) {
        if (y[i2] === null) { pen = false; continue; }
        const frac = Math.max(0, Math.min(1, (y[i2] - lo) / (hi - lo)));
        const py = bot - frac * h;
        const px = i2 * bw;
        if (pen) ctx.lineTo(px, py); else ctx.moveTo(px, py);
        pen = true; lastX = px; lastY = py; any = true;
      }
      ctx.stroke();
      if (any) ends.push({ x: lastX, y: lastY, i: drawn[k].i,
                           ch: drawn[k].ch });
    }

    /* The names, when asked for.

       At the end of each line rather than in a legend box: on a 40 px
       strip a legend is most of the picture, and a label sitting on its
       own line needs no key to read. Each gets its own backing because
       the line it is naming runs underneath it. */
    if (sess.stripNames && ends.length) {
      ctx.globalAlpha = 1;
      ctx.font = '9px ' + MONO;
      ctx.textBaseline = 'middle';
      ctx.textAlign = 'right';
      for (const e of ends) {
        const t = chanLabel(sess, e.ch);
        const tw = ctx.measureText(t).width;
        const x = Math.min(w - 3, e.x + 2);
        const ty = Math.max(top + 6, Math.min(bot - 6, e.y));
        ctx.fillStyle = 'rgba(0,0,0,0.66)';
        ctx.fillRect(x - tw - 3, ty - 6, tw + 5, 12);
        ctx.fillStyle = many ? stripHue(e.i) : P.accent;
        ctx.fillText(t, x - 1, ty + 0.5);
      }
    }
    ctx.restore();
  }

  /* ---------- minimap ---------- */
  /* How tall the overview is. One number for every pane, remembered in
     the preferences the rest of the interface uses -- a strip that is tall
     in one pane and short in the next is two answers to one question. */
  const STRIP_DEFAULT = 40;
  const STRIP_MIN = 28;
  const STRIP_MAX = 320;

  function stripHeight() {
    let n = STRIP_DEFAULT;
    try {
      n = parseFloat(BARRY.prefs.get('xf_strip_h', STRIP_DEFAULT));
    } catch (e) { n = STRIP_DEFAULT; }
    if (!(n > 0)) n = STRIP_DEFAULT;
    return Math.max(STRIP_MIN, Math.min(STRIP_MAX, n));
  }

  function setStripHeight(px) {
    const n = Math.max(STRIP_MIN, Math.min(STRIP_MAX, Math.round(px)));
    for (const bar of $$('.pane-timebar')) bar.style.height = n + 'px';
    try { BARRY.prefs.set('xf_strip_h', n); } catch (e) { /* ignore */ }
    // Every overview is a canvas sized from its box, so they all have to be
    // redrawn -- and the panes above them just changed height too.
    for (let i = 0; i < XF.nPanes; i++) {
      const p2 = XF.panes[i];
      if (!p2) continue;
      const sess = sessionOf(p2);
      if (p2._mini && sess) drawMini(i, p2, sess);
    }
    window.dispatchEvent(new Event('resize'));
    return n;
  }

  function wireStripResize(bar, index) {
    const grip = bar.querySelector('.pane-timebar-grip');
    if (!grip) return;
    let from = 0, start = 0;
    const move = (e) => {
      // Up is taller: the strip grows into the pane above it.
      setStripHeight(start + (from - e.clientY));
      e.preventDefault();
    };
    const up = () => {
      window.removeEventListener('mousemove', move, true);
      window.removeEventListener('mouseup', up, true);
      document.body.classList.remove('strip-resizing');
    };
    grip.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;
      from = e.clientY;
      start = bar.getBoundingClientRect().height;
      document.body.classList.add('strip-resizing');
      window.addEventListener('mousemove', move, true);
      window.addEventListener('mouseup', up, true);
      e.preventDefault();
      e.stopPropagation();
    });
    grip.addEventListener('dblclick', (e) => {
      setStripHeight(STRIP_DEFAULT);
      e.preventDefault();
      e.stopPropagation();
    });
  }

  function drawMini(index, pane, sess) {
    const c = pane._mini;
    if (!c) return;
    // Put away (View › Overview strip): nothing to size or paint.
    if (!XF.chrome.overview) return;
    /* And a session that is still there.

       This is called from three timers -- a resize debounce, a settle after
       a drag, and the tail of a refresh that has just awaited a fetch -- and
       any of them can fire after the pane's session has been closed or
       swapped. One hands over `sessionOf(p)`, which is null by then, and the
       whole thing threw. Reproduced every run by ticking a read option,
       which reopens the session while the panes are still redrawing.

       Here rather than at each call site: with no session there is nothing
       to draw wherever the call came from, and the next timer somebody adds
       gets this for free. */
    if (!sess || !sess.info) return;
    sizePaneCanvas(c);
    const ctx = c.getContext('2d');
    const P = palette();
    const w = c.clientWidth, h = c.clientHeight;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = P.bg; ctx.fillRect(0, 0, w, h);

    const dur = sess.info.duration_s || 1;

    // The recording's own amplitude, behind everything else.
    const ov = sess.overview;
    if (ov && ov.rms && ov.rms.length) {
      const top = 3, bot = h - 13;
      const mid = (top + bot) / 2, halfH = (bot - top) / 2;
      let peak = 0;
      for (const v of ov.hi) peak = Math.max(peak, Math.abs(v));
      for (const v of ov.lo) peak = Math.max(peak, Math.abs(v));
      if (peak > 0) {
        const bw = w / ov.bins;
        ctx.fillStyle = P.grid || P.dim;
        ctx.globalAlpha = .5;
        for (let i = 0; i < ov.bins; i++) {
          const a = (ov.hi[i] / peak) * halfH;
          const b = (ov.lo[i] / peak) * halfH;
          ctx.fillRect(i * bw, mid - a, Math.max(1, bw), Math.max(1, a - b));
        }
        /* The average line on top, so loud stretches read even at this
           size. Mean |amplitude| rather than RMS: squaring makes a bin's
           value follow its loudest few samples, so one spike lifted a whole
           minute of the strip and the quiet stretches all looked the same.
           The mean of the absolute value is what "how big is the signal
           around here" actually asks for.

           RMS is still sent, and is used if an older cached overview comes
           back without the new series. */
        const avg = (ov.mabs && ov.mabs.length === ov.bins) ? ov.mabs : ov.rms;
        let rpeak = 0;
        for (const v of avg) rpeak = Math.max(rpeak, v);
        // Not both lines at once. Two traces on a 40 px strip in a
        // screenshot with no legend is two unlabelled lines; the min/max
        // envelope behind them stays either way, so position is still
        // readable when the amplitude line steps aside for the band one.
        if (rpeak > 0 && (sess.stripMode || 'amp') !== 'band') {
          ctx.globalAlpha = .8;
          ctx.strokeStyle = P.dim;
          ctx.lineWidth = 1;
          ctx.beginPath();
          for (let i = 0; i < ov.bins; i++) {
            const y = bot - (avg[i] / rpeak) * (bot - top) * .92;
            if (i === 0) ctx.moveTo(0, y); else ctx.lineTo(i * bw, y);
          }
          ctx.stroke();
        }
        ctx.globalAlpha = 1;
      }
      drawStripBand(ctx, sess, w, top, bot);
      drawStripGaps(ctx, ov, dur, w, h, P);
    } else {
      loadOverview(sess);
      // The amplitude probe is a fraction of a second per bin and the band
      // profile reads the whole file, so the slow one must not wait on the
      // quick one having arrived.
      if ((sess.stripMode || 'amp') === 'band') drawStripBand(ctx, sess, w, 3, h - 13);
    }

    /* Curation candidates along the whole recording, so the strip shows
       how far through you are and where the flagged ones bunch up. Small,
       because at this size the point is the distribution rather than any
       one of them. */
    const cm = curationMarks(sess);
    // Marks on the strip at the marks' strength too; none when hidden.
    const mA = marksAlpha(sess);
    /* An alignment has its own scheme and its own idea of which mark is
       the one you are on, so it draws itself -- the same reason the panes
       hand it the canvas. Everything below is the curation scheme: one
       mark per candidate, coloured by its label. */
    if (cm && cm.kind === 'braces' && BARRY.braces
        && BARRY.braces.drawStrip) {
      if (mA > 0) {
        ctx.save(); ctx.globalAlpha = mA;
        BARRY.braces.drawStrip(ctx, sess, w, h, dur);
        ctx.restore();
      }
    } else if (mA > 0 && cm && (cm.events || []).length) {
      ctx.save();
      const bw2 = Math.max(1, w / Math.max(1, cm.events.length));
      for (let i = 0; i < cm.events.length; i++) {
        const e = cm.events[i];
        const x = (e.start / dur) * w;
        const isNow = i === cm.index;
        ctx.globalAlpha = (isNow ? 1 : (e.label ? 0.55 : 0.3)) * mA;
        ctx.fillStyle = curationColor(cm, e.label, P);
        ctx.fillRect(x, isNow ? 2 : h - 20,
                     isNow ? 2 : Math.max(1, Math.min(2, bw2)),
                     isNow ? h - 13 : 6);
      }
      ctx.restore();
      ctx.globalAlpha = 1;
    }

    if (mA > 0 && sess.events.length) {
      ctx.globalAlpha = .6 * mA;
      for (const ev of sess.events) {
        if (!eventVisible(sess, ev)) continue;
        ctx.fillStyle = eventColor(sess, ev, P);
        ctx.fillRect((ev.start / dur) * w, 4, 1, h - 15);
      }
      ctx.globalAlpha = 1;
    }

    // Committed sets, drafts and bookmarks belong on the overview strip too --
    // that is where you go looking for the next thing to inspect.
    for (const st of (mA > 0 ? (sess.spikeSets || []) : [])) {
      ctx.fillStyle = P.accent; ctx.globalAlpha = 0.5 * mA;
      for (const ev of (st.events || [])) ctx.fillRect((ev.start / dur) * w, h - 12, 1, 7);
      ctx.globalAlpha = 1;
    }
    if (mA > 0 && sess.spikeDraft) {
      ctx.fillStyle = P.warn; ctx.globalAlpha = 0.45 * mA;
      for (const ev of (sess.spikeDraft.events || [])) {
        ctx.fillRect((ev.start / dur) * w, h - 12, 1, 7);
      }
      ctx.globalAlpha = 1;
    }
    for (const bm of (mA > 0 ? (sess.bookmarks || []) : [])) {
      const bx = (bm.t / dur) * w;
      ctx.fillStyle = P.accent; ctx.globalAlpha = mA;
      ctx.beginPath();
      ctx.moveTo(bx, 2); ctx.lineTo(bx + 4, 6); ctx.lineTo(bx, 10);
      ctx.closePath(); ctx.fill();
    }

    ctx.globalAlpha = 1;
    const wnow = winOf(pane, sess);
    const x0 = (wnow.t0 / dur) * w, x1 = ((wnow.t0 + wnow.span) / dur) * w;
    ctx.fillStyle = P.accent; ctx.globalAlpha = .2;
    ctx.fillRect(x0, 3, Math.max(2, x1 - x0), h - 13);
    ctx.globalAlpha = 1;
    ctx.strokeStyle = P.accent; ctx.lineWidth = 1;
    ctx.strokeRect(Math.round(x0) + .5, 3.5, Math.max(2, x1 - x0), h - 14);

    ctx.fillStyle = P.dim; ctx.font = '8px ' + MONO;
    ctx.textAlign = 'left'; ctx.fillText('0', 3, h - 3);
    ctx.textAlign = 'right'; ctx.fillText(fmtTime(dur), w - 3, h - 3);
    ctx.textAlign = 'center';
    /* What the line is, on the strip itself. A screenshot of a theta
       profile that does not say 4-12 Hz, or does not say whether it is
       power or a share of it, is a picture nobody can put in a figure --
       and the control that set it is three clicks away in a popover. */
    const band = (sess.stripMode || 'amp') === 'band' ? stripPrimary(sess) : null;
    /* The measure comes off the SESSION, not off the payload. All three
       series arrive together and switching between them never refetches, so
       `overviewBand.measure` is whichever one happened to be asked for
       first -- writing that on the strip would label a relative-power line
       "power" from the second click onwards. */
    const bandWord = (sess.stripMode || 'amp') !== 'band' ? null
      : (stripSeries(sess)
         ? trimNum(band.band.lo) + '–' + trimNum(band.band.hi) + ' Hz '
           + measureWord(sess)
         : (sess.overviewBandErr ? 'band: ' + sess.overviewBandErr
                                 : 'reading band power…'));
    ctx.fillText(fmtTime(sess.t0) + ' → ' + fmtTime(sess.t0 + sess.span)
                 + (sess.events.length ? '  ·  ' + sess.events.length + ' events' : '')
                 + (ov && ov.channel ? '  ·  ' + ov.channel.label : '')
                 + (bandWord ? '  ·  ' + bandWord : ''),
                 w / 2, h - 3);
  }

  /* ==================================================================
     Interaction
     ================================================================== */
  /* The wheel moves through the recording (2026-12-18: "switch the
     scrolling to always be moving the recording forward or back not
     changing the span"). Down is later. A notch is an eighth of the
     window, and a trackpad's small steps move it smoothly. Ctrl+wheel
     still zooms about the pointer, for when the span is what you mean to
     change. */
  function wheelMove(index, e, anchorFrac) {
    e.preventDefault();
    const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
    if (!d) return;
    if (e.ctrlKey || e.metaKey) {
      zoom(index, d > 0 ? 1.22 : 1 / 1.22, anchorFrac);
      return;
    }
    const px = e.deltaMode === 1 ? d * 40 : (e.deltaMode === 2 ? d * 800 : d);
    pan(index, clamp(px / 800, -0.5, 0.5));
  }

  function wireTraceCanvas(index, pane, sess, canvas, readout) {
    canvas.addEventListener('wheel', (e) => {
      const rect = canvas.getBoundingClientRect();
      const frac = clamp((e.clientX - rect.left - PAD_TRACES_L) /
                         Math.max(1, rect.width - PAD_TRACES_L - PAD.r), 0, 1);
      if (e.shiftKey) {
        e.preventDefault();
        // Shift turns a wheel sideways in some browsers: read either axis.
        const d = e.deltaY || e.deltaX;
        if (d) setGain(sess, sess.gain * (d < 0 ? 1.18 : 1 / 1.18));
      } else {
        wheelMove(index, e, frac);
      }
    }, { passive: false });

    let drag = null;
    canvas.addEventListener('mousedown', (e) => {
      XF.focused = index; XF.active = pane.sessionId;
      if (e.altKey) { addEventAt(sess, canvas, e); return; }
      if (XF.measure || XF.placing) return;   // another handler owns this drag
      /* A channel line gets first refusal. Inside this handler rather than
         in one of its own: the canvas already has a mousedown that pans, so
         a second listener would be two of them fighting over one press. */
      const rect0 = canvas.getBoundingClientRect();
      const hit = channelLineAt(pane, e.clientX - rect0.left,
                                e.clientY - rect0.top);
      if (hit) {
        dragLine = hit;
        canvas.style.cursor = 'ns-resize';
        repaintTraces();
        return;
      }
      const w0 = winOf(pane, sess);
      drag = { x: e.clientX, t0: w0.t0, span: w0.span };
      canvas.style.cursor = 'grabbing';
    });
    const move = (e) => {
      if (dragLine) {
        // Followed live, snapped to a lane, so it is obvious which channel
        // it will land on before the mouse is let go.
        const rect = canvas.getBoundingClientRect();
        const win = pane._win, geom = pane._geom;
        if (win && geom) {
          const i = clamp(Math.floor(((e.clientY - rect.top) - geom.top)
                                     / geom.lane), 0, win.series.length - 1);
          const number = Number(win.series[i].number);
          if (Number(dragLine.number) !== number) {
            dragLine.number = number;
            repaintTraces();
          }
        }
        return;
      }
      if (drag) {
        const rect = canvas.getBoundingClientRect();
        const plotW = Math.max(1, rect.width - PAD_TRACES_L - PAD.r);
        setWindow(index, drag.t0 - ((e.clientX - drag.x) / plotW) * drag.span,
                  drag.span);
        return;
      }
      // The cursor says a line can be taken hold of before it is.
      const r2 = canvas.getBoundingClientRect();
      if (channelLineAt(pane, e.clientX - r2.left, e.clientY - r2.top)) {
        canvas.style.cursor = 'ns-resize';
      } else if (canvas.style.cursor === 'ns-resize') {
        canvas.style.cursor = 'crosshair';
      }
      hoverTraces(pane, sess, canvas, readout, e);
    };
    const up = (e) => {
      if (dragLine) {
        const rect = canvas.getBoundingClientRect();
        channelLineDrop(pane, (e && e.clientY != null)
                        ? e.clientY - rect.top : 0);
        canvas.style.cursor = 'crosshair';
        return;
      }
      if (drag) { drag = null; canvas.style.cursor = 'crosshair'; }
    };
    onPane(pane, window, 'mousemove', move);
    onPane(pane, window, 'mouseup', up);
    canvas.addEventListener('mouseleave', () => {
      readout.classList.remove('on');
      laneTag(canvas, false);
    });
    // Registered last, in the capture phase, so a measure drag can swallow
    // the event before the pan handler above sees it.
    wireMeasure(index, pane, sess, canvas);
  }

  function addEventAt(sess, canvas, e) {
    const rect = canvas.getBoundingClientRect();
    const plotW = rect.width - PAD_TRACES_L - PAD.r;
    const frac = clamp((e.clientX - rect.left - PAD_TRACES_L) / plotW, 0, 1);
    const t = sess.t0 + frac * sess.span;
    sess.events.push({ start: t, label: 'manual' });
    sess.events.sort((a, b) => a.start - b.start);
    ensureClasses(sess);
    saveEventClasses(sess);
    BARRY.activity.log('events.mark', { t: round(t, 4) }, sess);
    render(); refreshSession(sess);
    toast('Marked an event at ' + fmtTime(t) + ' (alt-click)', 'ok', 2200);
  }

  /* With the channel column folded, the channel under the cursor says
     which it is in a small label at the start of its lane -- the same dark
     box a raster labels its rows with (drawRasterGrid). */
  function laneTag(canvas, show, text, bad, left, top) {
    const host = canvas.parentNode;
    if (!host) return;
    let tag = host.querySelector(':scope > .ch-hover-tag');
    if (!show) { if (tag) tag.classList.remove('on'); return; }
    if (!tag) {
      tag = el('span', { class: 'ch-hover-tag', 'aria-hidden': 'true' });
      host.appendChild(tag);
    }
    tag.textContent = text;
    tag.classList.toggle('bad', !!bad);
    tag.style.left = Math.round(left) + 'px';
    tag.style.top = Math.round(top) + 'px';
    tag.classList.add('on');
  }

  function hoverTraces(pane, sess, canvas, readout, e) {
    const win = paneWin(pane, sess);
    if (!win || !win.series.length) {
      readout.classList.remove('on'); laneTag(canvas, false); return;
    }
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    const padTop = PAD.t;
    const padL = PAD_TRACES_L;
    const plotW = rect.width - padL - PAD.r, plotH = rect.height - padTop - PAD.b;
    if (x < 0 || x > padL + plotW || y < padTop || y > padTop + plotH) {
      readout.classList.remove('on'); laneTag(canvas, false); return;
    }
    if (!XF.chrome.channels) {
      const ln = plotH / win.series.length;
      const k = clamp(Math.floor((y - padTop) / ln), 0, win.series.length - 1);
      const sk = win.series[k];
      laneTag(canvas, true, sk.label + ((sk.bad || sess.bad.has(sk.number))
                                        ? '  (bad)' : ''),
              sk.bad || sess.bad.has(sk.number), padL + 3,
              padTop + k * ln + Math.max(0, Math.min(ln - 13, ln / 2 - 7)));
    } else {
      laneTag(canvas, false);
    }
    if (x < padL) { readout.classList.remove('on'); return; }
    const frac = (x - padL) / plotW;
    const t = win.t0 + frac * (win.t1 - win.t0);
    const lane = plotH / win.series.length;
    const idx = clamp(Math.floor((y - padTop) / lane), 0, win.series.length - 1);
    const s = win.series[idx];
    const j = clamp(Math.round(frac * (win.n_points - 1)), 0, win.n_points - 1);
    const lo = s.min[j], hi = s.max[j];
    const v = (lo === null || hi === null) ? null : (lo + hi) / 2;
    readout.textContent = s.label + '  ' + fmtTime(t) + '  '
      + (v === null ? '—' : sig(v) + ' ' + win.units);
    readout.classList.add('on');
  }

  function wireImagePane(index, pane, sess, host) {
    host.addEventListener('wheel', (e) => {
      const rect = host.getBoundingClientRect();
      wheelMove(index, e, clamp((e.clientX - rect.left) / rect.width, 0, 1));
    }, { passive: false });

    let drag = null;
    host.addEventListener('mousedown', (e) => {
      XF.focused = index; XF.active = pane.sessionId;
      if (XF.placing) return;              // the placement handler owns it
      const w0 = winOf(pane, sess);
      drag = { x: e.clientX, t0: w0.t0, span: w0.span };
      host.style.cursor = 'grabbing';
    });
    const move = (e) => {
      if (!drag) return;
      const rect = host.getBoundingClientRect();
      setWindow(index, drag.t0 - ((e.clientX - drag.x) / rect.width) * drag.span,
                drag.span);
    };
    const up = () => { if (drag) { drag = null; host.style.cursor = ''; } };
    onPane(pane, window, 'mousemove', move);
    onPane(pane, window, 'mouseup', up);
  }

  function wireMini(index, pane, sess, mini) {
    const jump = (e) => {
      const rect = mini.getBoundingClientRect();
      const frac = clamp((e.clientX - rect.left) / rect.width, 0, 1);
      const w = winOf(pane, sess);
      setWindow(index, frac * (sess.info.duration_s || 0) - w.span / 2, w.span);
    };
    mini.addEventListener('mousedown', (e) => {
      jump(e);
      const mv = (ev) => jump(ev);
      const up = () => {
        window.removeEventListener('mousemove', mv);
        window.removeEventListener('mouseup', up);
      };
      window.addEventListener('mousemove', mv);
      window.addEventListener('mouseup', up);
    });
    setTimeout(() => drawMini(index, pane, sess), 30);
  }

  /* ==================================================================
     Video + tracking panes
     ================================================================== */
  function buildVideo(sess) {
    const box = el('div', { class: 'video-box' });
    const vids = sess.media.videos || [];
    if (!vids.length) {
      box.appendChild(el('div', { class: 'video-msg',
        text: 'No video file beside this recording.' }));
      return box;
    }
    /* The biggest file, not the first by name (2026-12-18: "always auto
       select the largest video file possible"). Cheetah splits a session's
       video, and the pieces sort ahead of or behind the main one by luck:
       m522 s2 has VT1.0001.mpg at 434 MB beside a VT1.0002.mpg of nothing. */
    if (!sess._video) {
      sess._video = vids.reduce((a, b) => ((b.bytes || 0) > (a.bytes || 0) ? b : a));
    }
    if (sess._videoOffset === undefined) sess._videoOffset = 0;

    // Neuralynx writes MPEG-1, which no browser decodes, so those files have
    // to go through ffmpeg. Saying so here beats a spinner that never stops.
    const needsFfmpeg = vids.some((x) => !x.native);
    const haveFfmpeg = !!(BARRY.state.catalog && BARRY.state.catalog.ffmpeg);
    if (needsFfmpeg && !haveFfmpeg) {
      box.appendChild(el('div', { class: 'video-msg' }, [
        el('strong', { text: 'This video needs ffmpeg' }),
        el('p', { text: vids[0].name + ' is MPEG-1, which browsers cannot play. '
                      + 'Jarvis transcodes a few seconds at a time, but ffmpeg '
                      + 'was not found on this machine.' }),
        el('p', { text: 'Run the setup script, or install ffmpeg and restart '
                      + 'BARRY. Everything else works without it.' }),
      ]));
      return box;
    }

    /* No native controls: they draw a third timeline, in video seconds,
       right above two of ours -- and on an unconverted file it spans the
       clip, so it disagreed with the recording bar by ten minutes with
       nothing to explain why. Play, seek and position are all below;
       fullscreen and volume are on the right-click menu the browser still
       provides. */
    /* The same element across rebuilds of the panes (2026-12-18). A new
       one each time stopped a playing video whenever anything re-rendered
       -- a filter change, a fold -- and on an MPEG asked ffmpeg for the
       clip all over again. Moved into the new pane in the same task, it is
       never out of the document long enough to be paused. */
    const old = sess._videoEl;
    const reuse = old && !old.isConnected && old._barrySess === sess.id ? old : null;
    const v = reuse || el('video', { preload: 'metadata', playsinline: 'playsinline' });
    const status = el('div', { class: 'video-status hidden' });
    if (reuse && sess._videoStatus) {
      status.className = sess._videoStatus.className;
      status.textContent = sess._videoStatus.textContent;
    }
    sess._videoEl = v;
    sess._videoStatus = status;
    if (!reuse) wireVideoElement(sess, v);

    const bar = el('div', { class: 'vbar' }, [
      el('select', {
        onchange: (e) => {
          stopPlayback(sess, true);
          sess._video = vids.find((x) => x.path === e.target.value) || vids[0];
          syncVideoNow(sess, true);
        },
      }, vids.map((x) => el('option', {
        value: x.path, text: x.name + ' (' + fmtBytes(x.bytes) + ')',
        selected: sess._video.path === x.path ? 'selected' : null,
      }))),
      el('span', { text: 'offset' }),
      el('input', {
        type: 'number', step: '0.1', value: String(sess._videoOffset),
        style: 'width:64px;padding:2px 5px;border-radius:4px;border:1px solid var(--line);background:var(--bg);color:var(--text);font-family:var(--mono);font-size:10px',
        title: 'Seconds to shift video time relative to recording time',
        onchange: (e) => { sess._videoOffset = parseFloat(e.target.value) || 0; syncVideoNow(sess, true); },
      }),
      el('span', { text: 's' }),
      el('div', { style: 'flex:1' }),
      el('button', { class: 'mini', text: 'Sync to cursor',
                     onclick: () => syncVideoNow(sess, true) }),
    ]);

    box.appendChild(v);
    box.appendChild(status);
    // Two bars, different units, each labelled: where in the video, and
    // where in the recording.
    box.appendChild(videoSlider(sess));
    box.appendChild(recordingBar(sess));
    box.appendChild(bar);
    if (!sess._video.native) box.appendChild(convertRow(sess));
    // The wheel moves the recording here too, as it does on the traces.
    box.addEventListener('wheel', (e) => {
      if (e.target && /^(SELECT|INPUT)$/.test(e.target.tagName)) return;
      const i = paneIndexOf(sess);
      if (i >= 0) wheelMove(i, e, 0.5);
    }, { passive: false });
    // A reused element is already where it should be, and a playing one is
    // the clock: forcing it back to the window's edge would jump it.
    if (!reuse) syncVideoNow(sess, true);
    else if (!sess._playing) syncVideoNow(sess, false);
    paintPlayButtons(sess);
    return box;
  }

  /* Listeners on the video element, once per element. The bars under it
     are rebuilt with the pane and register their painters on the session
     (`_vsPaint`, `_videoPaint`), so these reach whichever bars are current
     rather than piling up a set per rebuild. */
  function wireVideoElement(sess, v) {
    v._barrySess = sess.id;
    const bars = () => {
      if (sess._vsPaint) sess._vsPaint();
      if (sess._videoPaint) sess._videoPaint();
    };
    for (const ev of ['timeupdate', 'seeked', 'play', 'pause',
                      'durationchange', 'loadedmetadata']) {
      v.addEventListener(ev, bars);
    }
    // A failed clip request returns JSON with a 400, which the element reports
    // only as a generic error. Read the body and show what actually happened,
    // rather than leaving it loading forever.
    v.addEventListener('error', async () => {
      const url = v.currentSrc || v.src;
      if (!url) return;
      let msg = 'The browser could not play this clip.';
      try {
        const res = await fetch(url);
        if (!res.ok) {
          const data = await res.json();
          msg = data.error || msg;
        }
      } catch (e) { /* keep the generic message */ }
      sess._videoSwapping = false;
      videoStatus(sess, msg, 'err');
    });
    v.addEventListener('loadeddata', () => {
      videoStatus(sess, '');
      /* A new clip, arrived while playing: carry on from where the
         playhead had got to, not from the clip's start. */
      if (sess._videoSwapping) {
        sess._videoSwapping = false;
        if (sess._playing) {
          seekVideoTo(sess, Math.max(sess.t0, sess._lastPlayT || sess.t0));
          v.play().catch(() => {});
        }
      }
    });
    wirePlayback(sess, v);
  }

  /* ==================================================================
     Playing the recording with its video (2026-12-18)
     ==================================================================
     "When we play the video, play the eeg along side it." The video is the
     clock: a line runs across every pane of the recording at the moment
     the frame on screen was taken, and when it reaches the right edge the
     window turns to the next page -- one read per page, the way an EEG
     review station pages, rather than a read every frame. With Loop on,
     the line goes back to the window's left edge instead and the window
     stays put: the same stretch, again, as many times as it takes. */
  function videoWhole(sess) {
    return !!(sess._video && (sess._video.native || sess._video.converted));
  }

  /* Where the video is, in recording seconds. A whole file's time is
     recording time bar the camera offset; a clip's is relative to where
     that clip starts. */
  function videoRecTime(sess) {
    const v = sess._videoEl;
    if (!v || !isFinite(v.currentTime)) return sess.t0;
    const off = sess._videoOffset || 0;
    const clip = sess._videoClip;
    if (!videoWhole(sess) && clip) return clip.start + v.currentTime - off;
    return v.currentTime - off;
  }

  /* The video to recording time `t`, if what is loaded reaches it. False
     when it does not -- a clip that ends before `t`. */
  function seekVideoTo(sess, t) {
    const v = sess._videoEl;
    if (!v) return false;
    const want = t + (sess._videoOffset || 0);
    try {
      if (videoWhole(sess)) { v.currentTime = Math.max(0, want); return true; }
      const c = sess._videoClip;
      if (c && sess._video && c.path === sess._video.path
          && want >= c.start && want <= c.end - 0.15) {
        v.currentTime = Math.max(0, want - c.start);
        return true;
      }
    } catch (e) { /* not seekable yet */ }
    return false;
  }

  function paneIndexOf(sess) {
    for (let i = 0; i < XF.nPanes; i++) {
      const p = XF.panes[i];
      if (p && sess && p.sessionId === sess.id) return i;
    }
    return -1;
  }

  /* The element's own events, so a play or pause from anywhere -- our
     button, the browser's right-click menu -- drives the traces the same. */
  function wirePlayback(sess, v) {
    v.addEventListener('play', () => {
      if (!sess._playing) { sess._playing = true; playTick(sess); }
      paintPlayButtons(sess);
    });
    v.addEventListener('pause', () => {
      // A new clip loading under a playing video is not somebody pausing.
      if (sess._playing && !sess._videoSwapping && !v.ended) stopPlayback(sess);
      paintPlayButtons(sess);
    });
    v.addEventListener('ended', () => {
      if (!sess._playing) return;
      if (sess._videoLoop) {
        if (seekVideoTo(sess, sess.t0)) v.play().catch(() => {});
        else stopPlayback(sess);
      } else if (videoWhole(sess)) {
        stopPlayback(sess);                 // the end of the video
      } else {
        /* The clip ran out mid-page. The next one is cut from where the
           playhead is, and the page stays as it is: turning it here put
           the page edges at whatever second a clip happened to end. */
        syncVideoNow(sess, true, videoRecTime(sess));
      }
    });
  }

  function startPlayback(sess) {
    const v = sess._videoEl;
    if (!v) return;
    sess._playing = true;
    /* From the window's left edge, unless the video is already somewhere
       inside the window -- paused mid-page, it carries on from there. */
    const t = videoRecTime(sess);
    if (!(t >= sess.t0 - 0.05 && t < sess.t0 + sess.span - 0.05)) {
      seekVideoTo(sess, sess.t0);
    }
    v.play().catch(() => {});
    playTick(sess);
    BARRY.activity.log('video.play', { t0: round(sess.t0, 3),
                                       loop: !!sess._videoLoop }, sess);
  }

  /* `pause` stops the element too; without it this is the element telling
     us it stopped. The line stays where the frame is, so a pause on
     something is a pause on its EEG as well. */
  function stopPlayback(sess, pause) {
    if (!sess) return;
    if (sess._playing) sess._pausedAt = { t0: sess.t0, span: sess.span };
    sess._playing = false;
    cancelAnimationFrame(sess._playRaf);
    sess._playRaf = null;
    const v = sess._videoEl;
    if (pause && v && !v.paused) { try { v.pause(); } catch (e) { /* gone */ } }
    paintPlayButtons(sess);
  }

  function turnPage(sess, t) {
    const dur = sess.info.duration_s || 0;
    if (dur && t >= dur - sess.span * 0.02) { stopPlayback(sess, true); return; }
    const i = paneIndexOf(sess);
    setWindow(i < 0 ? sess : i, t, sess.span);
    sess._turnT0 = sess.t0;                 // as clamped: see syncVideoNow
  }

  function playTick(sess) {
    cancelAnimationFrame(sess._playRaf);
    const step = () => {
      if (!sess._playing || !XF.sessions[sess.id]) return;
      const v = sess._videoEl;
      if (!v || !v.isConnected) { stopPlayback(sess); return; }
      sess._playRaf = requestAnimationFrame(step);
      const t = videoRecTime(sess);
      // Still arriving: a clip being transcoded, a seek in flight.
      if (v.paused || v.seeking || v.readyState < 2 || sess._videoSwapping) return;
      const end = sess.t0 + sess.span;
      if (t >= end) {
        if (sess._videoLoop) {
          if (!seekVideoTo(sess, sess.t0)) turnPage(sess, sess.t0);
          drawPlayheads(sess, sess.t0);
          return;
        }
        turnPage(sess, end);
      } else if (t < sess.t0 - sess.span * 0.5 && !sess._videoLoop) {
        /* Well behind the window -- it was moved on without the video --
           so the video goes to it. */
        seekVideoTo(sess, sess.t0);
      }
      drawPlayheads(sess, t);
    };
    sess._playRaf = requestAnimationFrame(step);
  }

  /* The line across each pane of the recording at time `t`. A DOM line
     moved by a transform, not a redraw of the traces: sixty redraws a
     second of every lane to move one vertical line is the wrong trade. */
  function drawPlayheads(sess, t) {
    sess._lastPlayT = t;
    for (let i = 0; i < XF.nPanes; i++) {
      const p = XF.panes[i];
      if (!p || p.sessionId !== sess.id) continue;
      const host = p._grabHost;
      if (!host || !host.isConnected) continue;
      let line = p._playhead;
      if (!line || line.parentNode !== host) {
        line = el('div', { class: 'xf-playhead' });
        host.appendChild(line);
        p._playhead = line;
      }
      const w = winOf(p, sess);
      const frac = (t - w.t0) / (w.span || 1);
      if (!(frac >= 0 && frac <= 1)) { line.style.display = 'none'; continue; }
      const isTrace = p.panel === 'traces';
      /* Not over the last page's traces. A page turn keeps them up until
         the next page has been read, and a line at the left edge of the
         page that is still showing points at the wrong second. */
      const got = isTrace ? paneWin(p, sess) : null;
      if (got && isFinite(got.t0) && Math.abs(got.t0 - w.t0) > w.span * 0.02) {
        line.style.display = 'none';
        continue;
      }
      const left = isTrace ? PAD_TRACES_L : 0;
      const right = isTrace ? PAD.r : 0;
      const x = left + frac * Math.max(1, host.clientWidth - left - right);
      line.style.display = '';
      line.style.transform = 'translateX(' + x.toFixed(1) + 'px)';
      line.classList.toggle('looping', !!sess._videoLoop);
    }
  }

  function hidePlayheads(sess) {
    for (let i = 0; i < XF.nPanes; i++) {
      const p = XF.panes[i];
      if (p && p.sessionId === sess.id && p._playhead) {
        p._playhead.remove();
        p._playhead = null;
      }
    }
  }

  /* Every play button for this recording says what pressing it does. */
  function paintPlayButtons(sess) {
    const v = sess._videoEl;
    const on = !!(sess._playing || (v && !v.paused));
    for (const b of document.querySelectorAll('.vs-play[data-sess="' + sess.id + '"]')) {
      const g = b.querySelector('span');
      if (g) g.textContent = on ? '⏸' : '▶';
      b.title = on ? 'Pause the video and the traces'
                   : 'Play the video, with the traces following it';
      b.setAttribute('aria-label', on ? 'Pause' : 'Play');
    }
  }

  /* A scrub bar in recording seconds.

     Deliberately not the browser's own control, which scrubs in video time.
     Everything else in this pane -- the traces, the CSD, the events, the
     curation marks -- is on recording time, and on some rigs the camera and
     the acquisition did not start together, which is what the offset field
     is for. A bar in video time would disagree with every other panel by
     that offset and there would be nothing on screen to say so.

     So: the track is the whole recording, the filled part is where you are,
     the pale band is the window the traces are showing, and dragging moves
     the recording window -- which moves the video, the traces and everything
     else together. */
  /* ------------------------------------------------------------------
     The video slider: where in this video.
     ------------------------------------------------------------------
     Drawn here rather than left to the browser so it can say what it is
     spanning. On a converted or native file that is the whole recording; on
     an unconverted one it is the few-second clip that was transcoded around
     the cursor, which is a different thing and has to be labelled as one.
     ------------------------------------------------------------------ */
  function videoSlider(sess) {
    const track = el('div', { class: 'vs-track' });
    const played = el('div', { class: 'vs-played' });
    const knob = el('div', { class: 'vs-knob' });
    const time = el('span', { class: 'vs-time' });
    const scope = el('span', { class: 'vs-scope' });
    track.appendChild(played);
    track.appendChild(knob);

    const play = el('button', {
      class: 'mini vs-play', 'data-sess': sess.id,
      title: 'Play the video, with the traces following it',
      onclick: () => {
        const v = sess._videoEl;
        if (!v) return;
        if (sess._playing || !v.paused) stopPlayback(sess, true);
        else startPlayback(sess);
      },
    }, [el('span', { text: '\u25b6' })]);

    /* What happens at the right-hand edge of the window: the traces turn
       to the next page and play on, or the same window plays again. Two
       named states, the pressed one being what happens (2026-12-18: "a
       loop function... play and loop the selected window"). */
    const loopSeg = el('div', { class: 'ctl-seg vs-loop', role: 'group',
                                'aria-label': 'At the end of the window' });
    const paintLoop = () => {
      loopSeg.textContent = '';
      for (const [id, name, why] of [
        ['on', 'Continue', 'At the window\u2019s right edge the traces turn '
                           + 'to the next page and keep playing'],
        ['loop', 'Loop window', 'Play the window the traces show, then '
                                + 'again from its left edge, until you stop it'],
      ]) {
        const pressed = (id === 'loop') === !!sess._videoLoop;
        loopSeg.appendChild(el('button', {
          class: 'mini' + (pressed ? ' on' : ''), text: name, title: why,
          'aria-pressed': String(pressed),
          onclick: () => {
            if (pressed) return;
            sess._videoLoop = id === 'loop';
            BARRY.activity.log('video.loop', { loop: sess._videoLoop }, sess);
            paintLoop();
            if (sess._videoPaint) sess._videoPaint();
            const t = videoRecTime(sess);
            /* Looping from outside the window starts it at the window. */
            if (sess._videoLoop && sess._playing
                && !(t >= sess.t0 && t < sess.t0 + sess.span)) {
              seekVideoTo(sess, sess.t0);
            }
          },
        }));
      }
    };
    paintLoop();

    const row = el('div', { class: 'vs' }, [
      play, loopSeg, track, time, scope,
    ]);

    const paint = () => {
      const v = sess._videoEl;
      const len = v && isFinite(v.duration) ? v.duration : 0;
      const at = v && isFinite(v.currentTime) ? v.currentTime : 0;
      const pct = len > 0 ? Math.max(0, Math.min(1, at / len)) * 100 : 0;
      played.style.width = pct + '%';
      knob.style.left = pct + '%';
      time.textContent = fmtTime(at) + ' / ' + (len ? fmtTime(len) : '–');
      const whole = sess._video && (sess._video.native
                                    || sess._video.converted);
      scope.textContent = whole ? 'whole file' : 'clip';
      scope.title = whole
        ? 'This is the whole video, so it seeks anywhere instantly.'
        : 'This is a few seconds transcoded around the cursor. Convert the '
          + 'file to scrub the whole thing.';
      scope.className = 'vs-scope' + (whole ? '' : ' partial');
      const g = play.querySelector('span');
      if (g) g.textContent = (v && !v.paused) ? '\u23f8' : '\u25b6';
    };

    const seek = (clientX) => {
      const v = sess._videoEl;
      if (!v || !isFinite(v.duration) || !(v.duration > 0)) return;
      const r = track.getBoundingClientRect();
      const f = Math.max(0, Math.min(1, (clientX - r.left) / r.width));
      try { v.currentTime = f * v.duration; } catch (e) { /* not ready */ }
      paint();
    };
    track.addEventListener('mousedown', (e) => {
      e.preventDefault();
      seek(e.clientX);
      const move = (ev) => seek(ev.clientX);
      const up = () => {
        window.removeEventListener('mousemove', move);
        window.removeEventListener('mouseup', up);
      };
      window.addEventListener('mousemove', move);
      window.addEventListener('mouseup', up);
    });

    // Repainted by the element's own events (wireVideoElement).
    sess._vsPaint = paint;
    paint();
    return row;
  }

  /* ------------------------------------------------------------------
     The recording bar: the whole session, end to end.
     ------------------------------------------------------------------
     This is the pan. The band is the window the traces are showing; the
     paler stretch is what the video currently covers, which on an
     unconverted file is only a few seconds and is worth being able to see.
     Dragging moves the recording window, so the traces, the panels and the
     video all follow.
     ------------------------------------------------------------------ */
  function recordingBar(sess) {
    const dur = sess.info.duration_s || 0;
    const track = el('div', { class: 'vrec-track' });
    const covered = el('div', { class: 'vrec-covered' });
    const band = el('div', { class: 'vrec-band' });
    const cursor = el('div', { class: 'vrec-cursor' });
    const time = el('span', { class: 'vrec-time' });
    track.appendChild(covered);
    track.appendChild(band);
    track.appendChild(cursor);

    const row = el('div', { class: 'vrec' }, [
      el('span', { class: 'vrec-label', text: 'Recording' }),
      track, time,
    ]);

    /* Where the video is, in recording seconds -- the one piece of
       arithmetic both bars need (videoRecTime), and the playback too. */
    const recTime = () => videoRecTime(sess);

    const paint = () => {
      if (!(dur > 0)) return;
      const pc = (t) => Math.max(0, Math.min(1, t / dur)) * 100;
      // The trace window -- the stretch a loop replays, when Loop is on.
      const w0 = pc(sess.t0 || 0);
      const w1 = pc((sess.t0 || 0) + (sess.span || 0));
      band.style.left = w0 + '%';
      band.style.width = Math.max(0.5, w1 - w0) + '%';
      band.classList.toggle('looping', !!sess._videoLoop);
      // What the video covers.
      const whole = sess._video && (sess._video.native
                                    || sess._video.converted);
      const clip = sess._videoClip;
      if (whole) {
        covered.style.left = '0%';
        covered.style.width = '100%';
      } else if (clip) {
        covered.style.left = pc(clip.start) + '%';
        covered.style.width = Math.max(0.4, pc(clip.end) - pc(clip.start)) + '%';
      } else {
        covered.style.width = '0%';
      }
      // Where the video actually is.
      cursor.style.left = pc(recTime()) + '%';
      time.textContent = fmtTime(sess.t0 || 0) + ' / ' + fmtTime(dur);
    };

    const goThere = (clientX) => {
      const r = track.getBoundingClientRect();
      const f = Math.max(0, Math.min(1, (clientX - r.left) / r.width));
      const t = f * dur;
      const idx = XF.panes.findIndex((p) => p && p.sessionId === sess.id);
      setWindow(idx < 0 ? 0 : idx,
                Math.max(0, t - (sess.span || 1) / 2), sess.span || 1);
      paint();
    };
    track.addEventListener('mousedown', (e) => {
      e.preventDefault();
      goThere(e.clientX);
      const move = (ev) => goThere(ev.clientX);
      const up = () => {
        window.removeEventListener('mousemove', move);
        window.removeEventListener('mouseup', up);
      };
      window.addEventListener('mousemove', move);
      window.addEventListener('mouseup', up);
    });

    // Repainted by the element's own events (wireVideoElement).
    sess._videoPaint = paint;
    paint();
    return row;
  }

  /* Offer to convert the whole file, and show how it is going.

     Without it, an MPEG is transcoded a few seconds at a time around the
     cursor: every jump is an ffmpeg run and there is a seam at every clip
     boundary. Converted once, the browser seeks it like any other video.
     The cost is disk and a few minutes, so it is offered rather than done
     -- and the clip player keeps working while it runs. */
  function convertRow(sess) {
    const f = sess._video;
    const row = el('div', { class: 'vconv' });
    const label = el('span', { class: 'vconv-text' });
    /* Every video beside this recording, with the one being shown marked --
       so converting is not limited to whichever file the pane happened to
       open with. */
    const others = (sess.media.videos || []).filter((x) => !x.native);
    const barOuter = el('div', { class: 'vconv-bar hidden' });
    const barFill = el('div', { class: 'vconv-fill' });
    barOuter.appendChild(barFill);
    const btn = el('button', { class: 'btn sm' });
    row.appendChild(label);
    row.appendChild(barOuter);
    row.appendChild(el('div', { class: 'spacer', style: 'flex:1' }));
    if (others.length > 1) {
      row.appendChild(el('select', {
        title: 'Which file to convert',
        onchange: (e) => {
          sess._video = (sess.media.videos || [])
            .find((x) => x.path === e.target.value) || sess._video;
          render();
        },
      }, others.map((x) => el('option', {
        value: x.path,
        text: x.name + (x.converted ? '  \u2713' : ''),
        selected: x.path === f.path ? 'selected' : null,
      }))));
    }
    row.appendChild(btn);

    let timer = null;
    const stopPolling = () => { clearInterval(timer); timer = null; };
    // The pane can be rebuilt underneath us; do not leave a timer behind.
    const pane = XF.panes[XF.focused];
    if (pane) (pane._teardown = pane._teardown || []).push(stopPolling);

    const paint = (st) => {
      const state = (st && st.state) || 'none';
      if (state === 'ready') {
        stopPolling();
        barOuter.classList.add('hidden');
        label.textContent = 'Converted \u2014 scrubbing is native now'
          + (st.bytes ? '  \u00b7  ' + (st.bytes / 1048576).toFixed(0) + ' MB'
                      : '');
        btn.textContent = 'Reconvert';
        btn.className = 'btn ghost sm';
        btn.onclick = () => start(true);
        if (!f.converted) {
          // Switch the player over to it without rebuilding the pane.
          f.converted = true;
          syncVideoNow(sess, true);
        }
      } else if (state === 'running' || state === 'queued') {
        barOuter.classList.remove('hidden');
        barFill.style.width = (st.pct || 0) + '%';
        label.textContent = 'Converting to MP4\u2026 ' + (st.pct || 0) + '%'
          + (st.seconds_done ? '  \u00b7  ' + fmtTime(st.seconds_done)
                               + ' done' : '');
        btn.textContent = 'Converting\u2026';
        btn.disabled = 'disabled';
        if (!timer) timer = setInterval(poll, 1200);
      } else if (state === 'error') {
        stopPolling();
        barOuter.classList.add('hidden');
        label.textContent = 'Conversion failed: ' + (st.error || '');
        btn.textContent = 'Try again';
        btn.disabled = null;
        btn.onclick = () => start(true);
      } else {
        stopPolling();
        barOuter.classList.add('hidden');
        label.textContent = 'This is MPEG, so each jump is transcoded on the '
          + 'fly. Convert it once for instant scrubbing.';
        btn.textContent = 'Convert to MP4';
        btn.disabled = null;
        btn.onclick = () => start(false);
      }
    };

    const poll = async () => {
      try {
        paint(await api('/api/video/convert/status?path='
                        + encodeURIComponent(f.path)));
      } catch (e) { stopPolling(); }
    };

    const start = async (force) => {
      btn.disabled = 'disabled';
      btn.textContent = 'Starting\u2026';
      try {
        const st = await apiPost('/api/video/convert',
                                 { path: f.path, force: !!force });
        BARRY.activity.log('video.convert', { path: f.path }, sess);
        paint(st);
        if (!timer) timer = setInterval(poll, 1200);
      } catch (e) {
        toast(e.message, 'err', 9000);
        btn.disabled = null;
        btn.textContent = 'Convert to MP4';
      }
    };

    paint(f.converted ? { state: 'ready' } : { state: 'none' });
    poll();
    return row;
  }

  function videoStatus(sess, text, kind) {
    const n = sess._videoStatus;
    if (!n) return;
    n.textContent = text || '';
    n.className = 'video-status' + (text ? '' : ' hidden') + (kind ? ' ' + kind : '');
  }

  function syncVideo(pane, sess) {
    /* A pause leaves the line on the frame; a window moved after it takes
       the video somewhere else, and the line with it. */
    if (!sess._playing && sess._pausedAt != null
        && (sess._pausedAt.t0 !== sess.t0 || sess._pausedAt.span !== sess.span)) {
      sess._pausedAt = null;
      hidePlayheads(sess);
    }
    syncVideoNow(sess, false);
    // Both bars show the trace window or the clip's extent, so a move has to
    // repaint them.
    if (sess._videoPaint) sess._videoPaint();
    if (sess._vsPaint) sess._vsPaint();
  }

  /* Fetching a transcoded clip costs an ffmpeg run, so it is worth only doing
     when it is actually needed. */
  /* `at`: a clip cut around this recording time rather than the window's
     left edge -- for a playing video whose clip ran out mid-page. */
  function syncVideoNow(sess, force, at) {
    const v = sess._videoEl, f = sess._video;
    if (!v || !f) return;
    const base = (at != null && isFinite(at)) ? at : sess.t0;
    /* A page the playing video turned itself (turnPage). The video is
       already there and moving; seeking it back to the page's first frame
       would stutter it at every turn. */
    const ownTurn = !force && sess._playing && sess._turnT0 != null
      && Math.abs(sess._turnT0 - sess.t0) < 1e-6;

    /* A converted copy is an ordinary MP4, so it behaves exactly like a file
       that was native to begin with: loaded once, seeked by the browser, no
       server in the loop. That is the whole reason for converting. */
    if (f.native || f.converted) {
      const url = f.converted && !f.native
        ? '/api/video/converted?path=' + encodeURIComponent(f.path)
        : '/api/video/clip?path=' + encodeURIComponent(f.path);
      if (v.dataset.src !== url) { v.dataset.src = url; v.src = url; }
      if (ownTurn) return;
      const seek = () => {
        try { v.currentTime = Math.max(0, sess.t0 + sess._videoOffset); }
        catch (e) { /* not seekable yet */ }
      };
      if (v.readyState >= 1) seek();
      else v.addEventListener('loadedmetadata', seek, { once: true });
      return;
    }

    /* Playing, a clip is half a minute: each new one is an ffmpeg run and
       a pause, and a few seconds' clip paused every few seconds. */
    const clipLen = sess._playing ? Math.max(30, Math.min(60, sess.span * 3))
      : Math.min(Math.max(sess.span * 3, 4), 60);
    const want = base + sess._videoOffset;

    // Already covered. Every pan used to change the cache key and start
    // another transcode, so dragging the window queued a pile of multi-second
    // ffmpeg runs that each replaced the last -- the video appeared to load
    // forever. If the cursor is still inside the clip on screen, just seek
    // within it: no request at all.
    const have = sess._videoClip;
    if (!force && have && have.path === f.path
        && want >= have.start + 0.15 && want <= have.end - 0.15) {
      if (ownTurn) return;
      try { v.currentTime = Math.max(0, want - have.start); } catch (e) { /* not ready */ }
      return;
    }

    // Coalesce: a drag emits a refresh per frame, and only the last one
    // matters. Requests are also serialized, so ffmpeg is never asked for two
    // clips at once.
    clearTimeout(sess._videoTimer);
    sess._videoTimer = setTimeout(() => {
      const start = Math.max(0, want - clipLen * 0.25);
      const url = '/api/video/clip?' + new URLSearchParams({
        path: f.path, t0: (base - clipLen * 0.25).toFixed(3),
        duration: clipLen.toFixed(1),
        offset: sess._videoOffset, width: 640,
      }).toString();
      if (v.dataset.src === url && !force) return;
      v.dataset.src = url;
      sess._videoClip = { path: f.path, start, end: start + clipLen };
      videoStatus(sess, 'Transcoding ' + clipLen.toFixed(0)
                        + ' s around ' + fmtTime(base) + '\u2026');
      // Playing on into a new clip: its arrival resumes (buildVideo).
      sess._videoSwapping = !!sess._playing;
      v.src = url;
    }, force ? 0 : 450);
  }

  async function loadTracking(index, pane, sess) {
    const tf = (sess.media.tracking || [])[0];
    if (!tf) return;
    if (sess._tracking) { drawTracking(index, pane, sess); return; }
    try {
      sess._tracking = await apiPost('/api/video/tracking', { path: tf.path });
      drawTracking(index, pane, sess);
    } catch (e) {
      toast('Tracking: ' + e.message, 'err');
    }
  }

  function drawTracking(index, pane, sess) {
    const c = pane._track, tr = sess._tracking;
    if (!c || !tr) return;
    sizePaneCanvas(c);
    const ctx = c.getContext('2d');
    const P = palette();
    const w = c.clientWidth, h = c.clientHeight;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = P.bg; ctx.fillRect(0, 0, w, h);

    const bx = tr.bounds.x, by = tr.bounds.y;
    const pad = 18;
    const sx = (w - pad * 2) / Math.max(1, bx[1] - bx[0]);
    const sy = (h - pad * 2) / Math.max(1, by[1] - by[0]);
    const sc = Math.min(sx, sy);
    const X = (v) => pad + (v - bx[0]) * sc;
    const Y = (v) => pad + (v - by[0]) * sc;

    // Whole path, faint.
    ctx.strokeStyle = P.grid; ctx.lineWidth = 1;
    ctx.beginPath();
    let started = false;
    for (let i = 0; i < tr.t.length; i++) {
      if (tr.x[i] === null) { started = false; continue; }
      const px = X(tr.x[i]), py = Y(tr.y[i]);
      if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
    }
    ctx.stroke();

    // The current window, bright, with the cursor position as a dot.
    ctx.strokeStyle = P.accent; ctx.lineWidth = 1.8;
    ctx.beginPath(); started = false;
    let cur = null;
    for (let i = 0; i < tr.t.length; i++) {
      const t = tr.t[i];
      if (t < sess.t0 || t > sess.t0 + sess.span) continue;
      if (tr.x[i] === null) { started = false; continue; }
      const px = X(tr.x[i]), py = Y(tr.y[i]);
      if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
      cur = [px, py];
    }
    ctx.stroke();
    if (cur) {
      ctx.fillStyle = P.accent;
      ctx.beginPath(); ctx.arc(cur[0], cur[1], 4.5, 0, Math.PI * 2); ctx.fill();
    }

    ctx.fillStyle = P.dim; ctx.font = '9px ' + MONO; ctx.textAlign = 'left';
    ctx.fillText(tr.name + '  ' + tr.n + ' pts  ' + tr.fps + ' fps  '
                 + Math.round(tr.lost_frac * 100) + '% lost', 8, h - 7);
  }

  /* ==================================================================
     Filter presets
     ================================================================== */
  async function loadPresets() {
    try {
      const f = await api('/api/presets/filters');
      XF.presets.filters = f.presets || [];
    } catch (e) { /* non-fatal */ }
  }

  async function saveFilterPreset(sess) {
    const name = await askPath('Name this filter preset',
                               'e.g. "P-spike tight" or "Ripple 150-250"');
    if (!name) return;
    try {
      const res = await apiPost('/api/presets/filters', {
        preset: {
          name, highpass: sess.hp, lowpass: sess.lp, notch: sess.notch,
          note: 'HP ' + sess.hp + ' / LP ' + sess.lp + ' / notch ' + sess.notch,
        },
      });
      XF.presets.filters = res.presets || [];
      XF.panes.forEach((p, i) => refreshControls(i));
      toast('Saved preset "' + name + '" to GUI_logs', 'ok');
      BARRY.refreshSync();
    } catch (e) {
      toast(e.message, 'err');
    }
  }

  /* ==================================================================
     Helpers
     ================================================================== */
  const MONO = 'ui-monospace, Consolas, monospace';
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const clampY = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
  const round = (v, n) => Math.round(v * Math.pow(10, n)) / Math.pow(10, n);

  function sig(v) {
    if (v === null || !isFinite(v)) return '—';
    const a = Math.abs(v);
    if (a === 0) return '0';
    if (a >= 1000 || a < 0.01) return v.toExponential(2);
    return v.toFixed(a < 1 ? 3 : a < 100 ? 2 : 1);
  }

  function niceTicks(a, b, want) {
    const span = b - a;
    if (!(span > 0)) return [a];
    const raw = span / Math.max(1, want);
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    const step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
    const out = [];
    for (let t = Math.ceil(a / step) * step; t <= b + 1e-12; t += step) out.push(t);
    return out;
  }

  function fmtTick(t, span) {
    if (span < 0.02) return (t * 1000).toFixed(1) + 'ms';
    if (span < 2) return t.toFixed(3) + 's';
    if (span < 120) return t.toFixed(2) + 's';
    return fmtTime(t);
  }

  async function pickFolder() {
    const p = await pickPath('folder', '');
    if (p) openSession(p, { browse: true });
  }

  /* ==================================================================
     Init
     ================================================================== */
  function init() {
    wireDropzone($('#xfDrop'), (p) => openSession(p, { browse: true }));
    $('#xfPickFolder').addEventListener('click', pickFolder);
    $('#xfAddSession').addEventListener('click', pickFolder);
    $('#xfPickFile').addEventListener('click', async () => {
      const p = await pickPath('file', '');
      if (p) openSession(p, { browse: true });
    });
    $('#xfGoSessions').addEventListener('click', () => setView('sessions'));

    // The View menu reuses the strip's popover, so there is one way a menu
    // behaves in this section rather than two.
    $('#xfView').addEventListener('click', (e) => {
      e.stopPropagation();
      const btn = e.currentTarget;
      const wasMine = openMenu && openMenu.button === btn;
      closeMenu();
      if (wasMine) return;
      const node = el('div', { class: 'ctl-pop' }, [viewMenu()]);
      document.body.appendChild(node);
      btn.classList.add('active');
      const r = btn.getBoundingClientRect();
      node.style.left = Math.max(8, Math.min(
        r.right - node.offsetWidth, window.innerWidth - node.offsetWidth - 8))
        + 'px';
      node.style.top = (r.bottom + 6) + 'px';
      const away = (evt) => {
        if (!node.contains(evt.target) && !btn.contains(evt.target)) closeMenu();
      };
      const esc = (evt) => { if (evt.key === 'Escape') closeMenu(); };
      openMenu = { node, button: btn, away, esc };
      setTimeout(() => {
        document.addEventListener('mousedown', away, true);
        document.addEventListener('keydown', esc, true);
        window.addEventListener('resize', closeMenu);
      }, 0);
    });
    $('#xfFigure').addEventListener('click', () => {
      if (!XF.order.length) { toast('Open a session first.', 'err'); return; }
      BARRY.figure.open(XF, active());
    });

    /* Switching probe is not a label change: an H10-D is six independent
       columns and a CSD is only meaningful down one of them, so picking it
       lays the panes out that way. Going back to H3 restores a single pane
       over the whole array. */
    const probeSel = $('#xfProbe');
    if (probeSel) probeSel.addEventListener('change', (e) => {
      const sess = active();
      if (!sess) { toast('Open a recording first.', 'err');
                   e.target.value = 'h3'; return; }
      /* Whatever the panes are showing now. Switching probe changes how
         the array is divided, not what you want to look at -- it used to
         force a CSD in both directions, so a voltage raster silently
         became a CSD every time somebody changed probe. */
      const keep = panelNow(sess);
      sess.probe = e.target.value;
      queueSaveState(sess);
      /* Written to the RECORDING, not only to this window.

         Which probe went into the animal is a fact about the recording, and
         it decides how a CSD is computed -- so leaving it in view state
         meant Incisor, a colleague's machine and this window's own next
         open could each believe something different about the same animal.
         Best effort: the layout has already changed either way, and a
         registry that is briefly behind is better than a control that
         refuses to move because the write failed. */
      /* `sess.identity.gid`, not `sess.gid` -- there is no such property,
         and reading it would have made this whole write a silent no-op
         that looked exactly like a working one. */
      const pgid = (sess.identity || {}).gid;
      if (pgid) {
        apiPost('/api/registry/' + pgid + '/probe', { probe: sess.probe })
          .then(() => { sess.probeSource = 'manual'; })
          .catch(() => toast('The layout changed here, but this recording '
                             + 'could not be updated — other views will '
                             + 'still read the old probe.', 'err', 7000));
      }
      BARRY.activity.log('probe.change', { probe: sess.probe,
                                           panel: keep }, sess);
      if (sess.probe === 'h3') {
        BARRY.views.xplore.setPanes([{ panel: keep }], { col: 0.5, row: 0.5 });
      } else if (!layoutProbe(sess, keep)) {
        // The layout refused -- say so by putting the control back rather
        // than leaving it claiming a mode that is not on.
        sess.probe = 'h3';
        e.target.value = 'h3';
      }
    });

    $$('#xfLayoutSeg button').forEach((b) =>
      b.addEventListener('click', () => {
        // Leaving the six-up by hand means leaving H10 mode: the per-pane
        // column overrides would otherwise survive into a layout that has
        // nowhere to show them.
        const s0 = active();
        /* Any template with columns, not just the H10-D. A dual implant
           lays out two panes for the same reason, and leaving that layout
           by hand has to drop the overrides just the same or a pane keeps
           showing one implant's channels in a layout that no longer means
           anything. */
        const d0 = s0 && probeDef(s0.probe);
        if (s0 && d0 && d0.columns && d0.columns.length) {
          s0.probe = 'h3';
          if (probeSel) probeSel.value = 'h3';
        }
        /* Every pane, and every column field. A column left over from a
           layout that is gone is a pane showing half a recording with
           nothing saying why. */
        XF.panes.forEach(dropColumns);
        XF.nPanes = +b.dataset.panes;
        $$('#xfLayoutSeg button').forEach((x) => x.classList.toggle('active', x === b));
        /* New panes open empty, on a chooser of recording and what to show
           (emptyChooser) -- not on whichever other recordings happened to
           be open in tab order. That filled a 2-up with a second recording
           nobody asked to compare, and with many tabs open a 4-up with
           three (2026-12-18). */
        render();
        refreshAll();
      }));

    $('#xfLinkMode').addEventListener('change', (e) => setLink(e.target.value));

    document.addEventListener('keydown', (e) => {
      if (BARRY.state.view !== 'xplore') return;
      if (isTyping(e)) return;
      // A key a support window passed on is for the mode only (core.js):
      // what the mode leaves, that window does in its own panes.
      if (e.barryAid) return;
      const s = active();
      if (!s) return;
      const fi = XF.focused;
      // One way to change the gain, so the three doors onto it cannot
      // drift apart. This one used to refetch every pane as well, which
      // gain does not need: it is applied when the trace is drawn.
      const gainBy = (f) => setGain(s, s.gain * f);
      const map = {
        ArrowLeft: () => pan(fi, e.shiftKey ? -1 : -0.25),
        ArrowRight: () => pan(fi, e.shiftKey ? 1 : 0.25),
        ArrowUp: () => gainBy(1.3),
        ArrowDown: () => gainBy(1 / 1.3),
        '-': () => zoom(fi, 1.5), '_': () => zoom(fi, 1.5),
        '=': () => zoom(fi, 1 / 1.5), '+': () => zoom(fi, 1 / 1.5),
        // Navigation and tools, so the common moves need no mouse at all.
        n: () => stepEvent(fi, 1),
        p: () => stepEvent(fi, -1),
        m: () => setMeasure(!XF.measure),
        b: () => addBookmark(fi, s),
        Home: () => setWindow(fi, 0, winOf(XF.panes[fi], s).span),
        End: () => {
          const w = winOf(XF.panes[fi], s);
          setWindow(fi, (s.info.duration_s || 0) - w.span, w.span);
        },
        Escape: () => {
          if (XF.placing) setPlacing(false);
          else if (XF.measure) setMeasure(false);
        },
      };
      if (map[e.key]) { e.preventDefault(); map[e.key](); }
    });

    window.addEventListener('resize', debounce(() => {
      if (XF.order.length) refreshAll();
      placeTabs();
      placeChanPrompt();
    }, 180));

    let savedMode = new URLSearchParams(location.search).get('link');
    if (!savedMode) {
      try { savedMode = localStorage.getItem('barry.linkMode'); } catch (e) { /* ignore */ }
    }
    setLink(savedMode || 'session');

    /* A pop-out arrives with instructions.

       `chrome` says what to put away -- a pop-out is a second screen showing
       one recording, so the tab bar is pointless in it by default. `full`
       asks for the whole monitor, which a browser will only grant off the
       back of a gesture, so it waits for the first click rather than being
       refused on load. */
    const params = new URLSearchParams(location.search);

    /* A window opened with a whole layout in it. Applied after the session
       is open, so the panes have something to draw. */
    const wantPanes = params.get('panes');
    if (wantPanes) {
      try {
        const specs = JSON.parse(wantPanes);
        if (Array.isArray(specs) && specs.length) {
          // Deferred: openSession is still in flight when this runs on a
          // cold load, and setPanes needs XF.active to exist.
          // This window's arrangement, for this window only: not saved,
          // so a support window never rearranges the main one.
          const shapeAsked = params.get('shape');
          if (shapeAsked) XF.shape[specs.length] = shapeAsked;
          const own = parseFloat(params.get('ownspan'));
          if (own > 0) XF.ownSpan = own;
          try {
            const lay = JSON.parse(params.get('layout') || 'null');
            if (lay && Array.isArray(lay.rows)) {
              XF.customLayout = Object.assign({ n: specs.length }, lay);
            }
          } catch (e) { /* the named shape stands */ }
          const apply = () => {
            if (!XF.order.length) { setTimeout(apply, 120); return; }
            BARRY.views.xplore.setPanes(specs, { col: 0.5, row: 0.5 });
          };
          apply();
        }
      } catch (e) {
        toast('That window was opened with a layout it could not read.',
              'err', 6000);
      }
      // The aid window is a second screen for one recording; say so, so it
      // is never mistaken for the window you are supposed to be reading.
      if (params.get('role') === 'aids') document.body.classList.add('aid-window');
    }

    const chrome = params.get('chrome');
    if (chrome) {
      const off = chrome === 'none'
        ? ['channels', 'strip', 'heads', 'tabs', 'overview']
        : chrome.split(',').map((k) => k.replace(/^no/, ''));
      for (const k of off) {
        if (k in XF.chrome) XF.chrome[k] = false;
      }
    }
    applyChrome();
    /* The overview strip: what the add-on's Profile choice asked for
       (`overview` in the address), else how this kind of window was last
       left. */
    {
      const ov = params.get('overview');
      const setOv = (on) => {
        if (on === XF.chrome.overview) return;
        XF.chrome.overview = on;
        applyChrome();
        render();
        requestAnimationFrame(() => {
          for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
        });
      };
      if (ov === '0' || ov === '1') setOv(ov === '1');
      else if (XF.chrome.overview && !BARRY.inCheckPage && BARRY.prefs && BARRY.prefs.load) {
        BARRY.prefs.load().then(() => {
          const kept = BARRY.prefs.get(
            document.body.classList.contains('aid-window')
              ? 'xf_overview_aid' : 'xf_overview_main', 'shown');
          setOv(kept !== 'hidden');
        }).catch(() => { /* shown, as by default */ });
      }
    }
    // The channel column as this computer last left it (not in a check
    // page, which starts from the defaults: core.js BARRY.inCheckPage).
    if (!chrome && !BARRY.inCheckPage && BARRY.prefs && BARRY.prefs.load) {
      BARRY.prefs.load().then(() => {
        if (BARRY.prefs.get('xf_chan_column', 'full') === 'folded'
            && XF.chrome.channels) {
          XF.chrome.channels = false;
          applyChrome();
          render();
          requestAnimationFrame(() => {
            for (let i = 0; i < XF.nPanes; i++) redrawGeometry(i);
          });
        }
      }).catch(() => { /* shown, as by default */ });
    }
    if (params.get('full')) {
      const once = () => {
        document.removeEventListener('click', once);
        goFullscreen(document.getElementById('view-xplore'));
      };
      document.addEventListener('click', once);
      toast('Click anywhere to go full screen.', null, 8000);
    }

    loadPresets();
    api('/api/probes').then((d) => {
      XF.probes = d.probes || [];
      /* Built from the server, not written out in index.html.

         The list used to be two hard-coded `<option>` tags, so adding a
         template to backend/probes.py gave every part of the app the new
         geometry except the one control anybody uses to pick it. */
      const sel = document.getElementById('xfProbe');
      if (sel && XF.probes.length) {
        const keep = sel.value;
        sel.innerHTML = '';
        for (const p of XF.probes) {
          /* However the template groups its channels. A montage with
             regions has no columns and still has twelve groups, and
             reading only `n_columns` labelled it as though it had one. */
          const n = p.n_groups || p.n_columns || 1;
          const kind = p.group_kind === 'regions' ? ' regions' : ' columns';
          sel.appendChild(el('option', {
            value: p.id, title: p.note || '',
            text: p.name + (n > 1 ? '  ·  ' + n + kind : ''),
          }));
        }
        sel.value = XF.probes.some((p) => p.id === keep) ? keep : 'h3';
        syncProbeControl();
      }
      /* The table arrives after the page does, and a recording reopened at
         startup can be on screen before it. Without this the first thing
         you see after a restart is a dual implant drawn as one array --
         the same disagreement between the label and the layout, arrived at
         by a different route. Asked again here, once there is something to
         ask. */
      const s0 = active();
      if (s0 && probeSplits(s0) && !isProbeLayoutOf(s0)) showSession(s0.id);
    }).catch(() => {});
    api('/api/panels').then((d) => {
      XF.panelDefs = d.panels || [];
      XF.colormaps = d.colormaps || [];
      if (XF.order.length) render();
    }).catch(() => {});
  }

  /* Put every open session on screen if the layout can hold them.

     Called after a multi-select open, so picking three recordings in the
     Sessions view lands you on a filled 4-up grid instead of one pane and two
     idle tabs. */
  /* Several recordings opened together (a multi-select in Sessions) go
     side by side only when somebody says so (2026-12-18). Otherwise they
     are tabs, and the last one opened is what the panes show. `ids` are
     the recordings that were just opened. */
  async function fillPanes(ids) {
    const want = (ids && ids.length ? ids : XF.order)
      .filter((id) => XF.sessions[id]);
    if (want.length < 2) { render(); refreshAll(); return; }
    const said = await askBeside(XF.sessions[want[want.length - 1]],
                                 new Set(want.slice(0, -1)));
    if (said !== 'beside') {
      showSession(want[want.length - 1]);
      return;
    }
    const n = Math.min(4, want.length);
    BARRY.views.xplore.setPanes(want.slice(0, n).map((id) => ({
      sessionId: id, panel: DEFAULT_PANEL,
    })), { col: 0.5, row: 0.5 });
    if (want.length > n) {
      toast(n + ' side by side; the other ' + (want.length - n)
            + ' are open as tabs.', null, 6000);
    }
  }

  /* NOT named `api`. `api()` is the global fetch helper from core.js and
     this module calls it everywhere; a `const api` in here shadows it for
     the whole IIFE and every one of those calls becomes "api is not a
     function" -- which is what happened. */
  const handle = {
    init,
    setChannelLines, channelLines,
    open: openSession,
    popOutPanes,
    paneUrl,
    /* Whatever recording is on screen. Braid's `enter()` with no argument
       means "this one", which is what somebody already looking at a window
       and wanting a closer look is asking for. */
    current: () => active(),
    addBankedEvents,
    /* Placing a bookmark and opening the Marks list, from outside. The
       command palette has reason to offer both, and web/_dev/newfeat.html
       drives the real dialogs rather than a copy of them -- a harness that
       reimplements the thing it is testing tests nothing. */
    bookmarkAt: (index, t, name) => addBookmark(
      index == null ? XF.focused : index, sessionOf(
        XF.panes[index == null ? XF.focused : index]), t, name),
    openMarks: (index) => {
      const i = index == null ? XF.focused : index;
      return openMarks(i, sessionOf(XF.panes[i]));
    },
    /* Deleting a bookmark by name.

       For web/_dev/marks.html, which checks that a repeat delete while one
       is already in flight sends nothing more -- the thing that turned one
       impatient click into four DELETEs. It cannot be checked through the
       list any more, because the row is gone the moment it is clicked,
       which is the other half of the fix. */
    _dropByName: (index, name) => {
      const i = index == null ? XF.focused : index;
      const sess = sessionOf(XF.panes[i]);
      const bm = (sess && sess.bookmarks || []).find((x) => x.name === name);
      return bm ? dropBookmark(i, sess, bm) : null;
    },
    /* One pane, and the word on its own Panel button.

       For web/_dev/cfc.html, and they exist because of a bug that seventy-two
       passing checks walked straight past. A block of panelSpec's code had
       been pasted into panelWord() by an edit whose anchor was not unique,
       where the variable it assigns to does not exist -- so naming a
       bandpower pane threw a ReferenceError on every render. Nothing in the
       harness had rendered a pane header in the main window, because the
       mode puts its panels in a pop-out with the headers folded away.

       `_panelWord` calls the real function rather than reimplementing it,
       which is the only version of this check worth having. */
    _pane: (index) => XF.panes[index == null ? XF.focused : index] || null,
    _panelWord: (index) => {
      const i = index == null ? XF.focused : index;
      const pane = XF.panes[i];
      const sess = pane && sessionOf(pane);
      return (pane && sess) ? panelWord(pane, sess) : null;
    },
    /* Redraw one pane on demand.

       For web/_dev/display.html: it instruments the canvas prototype and
       then asks for a redraw, so what it measures is the real drawing on the
       real pane rather than a copy of it wired up for the test. `drawPane`
       owns its own canvas and takes no context, which is why there is no
       "draw onto this" hook here -- one would have been a second code path,
       and a second code path is exactly what let the traces go undimmed. */
    _redrawPane: (index) => {
      const i = index == null ? XF.focused : index;
      drawPane(i);
      return true;
    },
    /* The candidate marks, drawable onto any context.

       For web/_dev/display.html, which checks that fading and hiding the
       marks reaches these too -- a claim about pixels, so the harness draws
       with the real function and counts the alpha it strokes at, rather than
       reading the setting back and trusting it. */
    _drawCuration: (ctx, sess, t0, t1, x0, plotW, y0, plotH) =>
      drawCurationMarks(ctx, sess, t0, t1, x0, plotW, y0, plotH, palette(),
                        { alpha: marksAlpha(sess) }),
    /* A mode taking over pointer drags on a pane, to be told the time
       under the pointer. `null` hands it back. */
    grabTime: (hooks) => { XF.grabTime = hooks || null; },
    /* Where a time is on the screen, in client pixels: `timeAtPointer` run
       backwards, for a mode drawing over a pane (Braces' glove, 2026-10-15).
       `{ x, top, bottom }`, or null when the pane is not drawn or the time
       is off it. */
    clientAtTime: (t, index) => {
      const pane = (XF.panes || [])[index || 0];
      const host = pane && pane._grabHost;
      if (!host || !host.isConnected) return null;
      const rect = host.getBoundingClientRect();
      const isTrace = pane.panel === 'traces';
      const left = isTrace ? PAD_TRACES_L : 0;
      const right = isTrace ? PAD.r : 0;
      const plotW = Math.max(1, rect.width - left - right);
      const w = winOf(pane, pane._grabSess);
      if (!w || !(w.span > 0)) return null;
      const frac = (t - w.t0) / w.span;
      if (frac < -0.05 || frac > 1.05) return null;
      return { x: rect.left + left + frac * plotW, top: rect.top,
               bottom: rect.bottom };
    },
    fillPanes,
    /* Repaint what is loaded, in every kind of pane -- the traces, and on a
       raster its grid, bands, marks and StrataScope's lines -- with no
       fetch. `redraw` only knows the traces, so a line dragged in
       StrataScope moved on the traces and stayed put on a CSD in the same
       window (2026-10-12). */
    repaint: (index) => {
      for (let i = 0; i < XF.nPanes; i++) {
        if (index === undefined || i === index) redrawGeometry(i);
      }
    },
    /* Where a pane's channel lanes are on screen, whichever panel it shows:
       the traces' plot box, or a raster's image. Client pixels, measured
       off the canvas the lanes were drawn on, plus the channel numbers in
       lane order. StrataScope's rail is laid on exactly this, so a row is
       on its lane by construction rather than by two layouts agreeing
       (2026-10-12: the rail assumed every channel and an 8/22 px inset,
       and drifted off a raster or a partial selection). */
    laneRows: (index) => {
      const pane = XF.panes[index == null ? 0 : index];
      if (!pane) return null;
      if (pane.panel === 'traces') {
        const g = pane._geom, c = pane._canvas;
        if (!g || !c || !c.isConnected || !g.labels || !g.labels.length) {
          return null;
        }
        const r = c.getBoundingClientRect();
        return { kind: 'traces', top: r.top + g.top,
                 height: r.height - g.top - g.padBottom,
                 numbers: g.labels.slice() };
      }
      const res = pane._panelData, c = pane._grid;
      const rows = res && res.rows;
      if (!c || !c.isConnected || !rows || !rows.length) return null;
      const r = c.getBoundingClientRect();
      return { kind: pane.panel, top: r.top, height: r.height,
               numbers: rows.map((x) => x.number) };
    },
    state: XF,
    refreshAll,
    render,
    setWindow,
    /* Marking a channel bad, from outside. Exposed because it is a fact
       about the recording rather than a view action -- curation and
       StrataScope both have reason to set it, and it is the one thing a
       cross-window test has to be able to trigger without hunting for a
       button that moves depending on the pane's height. */
    toggleBad: (number, sess) => toggleBad(sess || active(), number),
    /* Invert changes what is read off disk, so a harness that wants to
       test it syncing between windows has to be able to set it the way the
       toggle does -- publish, then reopen. */
    publishFacts: (sess) => publishFacts(sess || active()),
    /* A channel preset by name -- 'even', 'odd', 'first', 'second',
       'good', 'all' -- the Ch menu's buttons without the menu. For a deep
       link: Incisor's traces window opens on the even channels this way,
       now that there is no even-only read to open it with. */
    select: (kind, sess) => {
      const s = sess || active();
      if (!s) return;
      quickSelect(s, kind);
      render();
      refreshSession(s);
    },
    publishCuration: (sess, pointer) => publishCuration(sess, pointer),
    /* Draw every traces pane of a recording through a second band too,
       over the first ({hp, lp, notch}), or stop (null). */
    setDual: (sess, f) => {
      const want = f ? { hp: +f.hp || 0, lp: +f.lp || 0, notch: +f.notch || 0 }
                     : null;
      if (!sess) return;
      if (JSON.stringify(want) === JSON.stringify(sess.dual || null)) return;
      sess.dual = want;
      refreshAll();
    },
    /* StrataScope's way of telling the other windows what it has. Exposed
       rather than reached for, because the sheet lives in strata.js and the
       linking lives here, and neither should have to know the other's
       internals to say one sentence. */
    publishStrata: (sess, payload) => publishStrata(sess, payload),
    reopenSameView: (sess) => reopenSameView(sess || active()),
    // Repaint what is already loaded. Curation redraws its overlay on every
    // keystroke; going back to the server for the same samples would make
    // the fastest part of the job the slowest.
    /* A pane AND the strip under it.

       The overview draws the whole set, so anything that changes which
       marks exist changes it -- and it was not being repainted here at
       all, which left it showing the previous answer until something else
       happened to repaint it. Redrawing a pane without its strip is a half
       redraw with a name that does not say so. */
    redraw: (index) => {
      const one = (i) => {
        drawPane(i);
        const pane = XF.panes[i];
        const sess = pane && sessionOf(pane);
        if (pane && pane._mini && sess) drawMini(i, pane, sess);
      };
      if (index === undefined) {
        for (let i = 0; i < XF.nPanes; i++) one(i);
      } else one(index);
    },
    /* Curation knows which candidates are coming next; this view knows what
       a panel request looks like. Neither can prewarm without the other. */
    prewarm: (times, index) => {
      const i = (index == null) ? XF.focused : index;
      for (let k = 0; k < XF.nPanes; k++) {
        // Every image pane, not just the focused one: in curation the
        // scalogram beside the traces is the slow one.
        if (XF.panes[k] && isImagePanel(XF.panes[k].panel)) prewarmAround(k, times);
      }
      return i;
    },
    // Curation mode needs to arrange the panes for its own job, and to move
    // the window to each candidate. Exposed rather than reimplemented, so
    // there is one function that knows how a pane is built.
    /* What a pane is actually showing, as the request it would send.

       Exported for the figure builder: a figure of a spectrogram has to
       carry the channel list, the mode, the analysed band and the display
       crop, and re-deriving those a second way is how a figure comes to
       differ from the screen it was made from. `panelSpec` is already the
       one place that answers this -- the pane and the prewarmer both go
       through it so the server's cache key matches. */
    panelSpec: (index) => {
      const pane = XF.panes[index];
      if (!pane) return null;
      const sess = XF.sessions[pane.sessionId] || active();
      return panelSpec(index, pane, sess);
    },
    /* The effective frequency band for a pane: the recording's when the
       band is locked, which it is by default, and the pane's when it is
       not. Read it rather than reaching for `pane.fmin`, which is empty
       whenever the band is shared. */
    bandOf: (index) => {
      const pane = XF.panes[index];
      const sess = pane && (XF.sessions[pane.sessionId] || active());
      return fBand(pane, sess);
    },
    /* Give one pane its own filter ({hp, lp, notch}), or give it back
       (null). The Filter menu's "Applies to" does the same. */
    paneFilter: (index, f) => {
      const p = XF.panes[index];
      if (!p) return;
      if (f) p.filt = { hp: +f.hp || 0, lp: +f.lp || 0, notch: +f.notch || 0 };
      else delete p.filt;
      render();
      refreshPane(index);
    },
    setPanes: (specs, split) => {
      /* Twelve, not six.
       *
       * Six was an H10-D's column count, and it was the right number until
       * a template arrived with more groups than that: the DEWEY montage
       * has twelve regions, and capping at six silently dropped half of
       * them -- the layout came up showing CSC 1-20 and no left OFC, left
       * ACC, either hippocampus or either retrosplenial, with nothing
       * anywhere saying so.
       *
       * A cap still exists because a pane costs a canvas and a request,
       * and there is no montage in this lab with more groups than this. */
      /* The old panes are torn down first. Replacing the array dropped
         them with their window listeners, ResizeObservers and reads still
         live -- renderPanes only disposes what is in the array -- and
         every layout change added another set. */
      for (let i = 0; i < XF.panes.length; i++) disposePane(i);
      XF.nPanes = Math.max(1, Math.min(MAX_PANES, specs.length));
      XF.panes = specs.slice(0, XF.nPanes).map((p) => Object.assign(
        { sessionId: XF.active }, p));
      XF.zoomed = null;
      if (XF.focused >= XF.nPanes) XF.focused = 0;
      // Applied before the render that reads it, or the first paint uses the
      // old proportions and then jumps.
      if (split) XF.split = split;
      $$('#xfLayoutSeg button').forEach(
        (b) => b.classList.toggle('active', +b.dataset.panes === XF.nPanes));
      render();
      refreshAll();
    },
    // What one pane shows: More › Shows, for a caller (and a harness).
    setPanel: (i, panel) => changePanel(i, panel),
    /* One pane's layer bands: More › Layers' switch, for a caller (and a
       harness). `id` is a wash ('faint', 'clear', ...) or 'off'. */
    paneLayers: (i, id) => {
      const p = XF.panes[i];
      const s = p && sessionOf(p);
      if (s) setLayerWash(i, s, id);
    },
    onShow: () => {
      if (!XF.order.length) return;
      render(); refreshAll();
      // Marks made elsewhere while this view was out of sight. See rereadBad.
      rereadBad();
      /* A recording reopened in the background (Sessions' restore) starts
         on its even channels too, and was never offered the rest: the
         offer waits for the view rather than floating over another. */
      const s = active();
      if (s && chanUntouched(s) && !s._chanOffered && !chanTip) chanPrompt(s);
    },
    // Leaving saves what is waiting. See flushSaves.
    onHide: () => {
      flushSaves(false);
      closeChanPrompt();
      // A video playing on a view nobody can see is noise and a reader.
      for (const id of XF.order) stopPlayback(XF.sessions[id], true);
    },
    /* The even-channel start and its offer, for a harness. */
    _chanUntouched: (sess) => chanUntouched(sess || active()),
    _chanPromptOpen: () => !!chanTip,
  };

  /* Published as a real property so another WINDOW can drive this one.

     `BARRY` is declared `const` in core.js, which makes it a lexical binding
     and not a property of `window` -- `popup.BARRY` is undefined however
     completely the popup has loaded. `barryCfc` and `barrySpectrum` exist
     for the same reason. Incisor uses this to put its channel lines on a
     traces window it opened. */
  window.barryXplore = handle;
  return handle;
})();
