/* ==========================================================================
   trail.js -- every click and keystroke, for the sealed trail.

   activity.js records what was done ("session.open", "curation.bank");
   this records how: each click, each key pressed outside a text box, each
   menu or tick-box change. The server seals each batch to the lab's public
   key before it is written (backend/trail.py), so nobody can read it
   without the private key on netfiles.

   What is never recorded:
     * what is typed in a text box -- only how many keys, per box, per burst;
     * anything in a password box -- not even that it was touched.

   A batch goes to the server once a minute (or at 400 events, or when the
   page is hidden). If the lab has no trail key the server says so once and
   the page stops recording.
   ========================================================================== */
'use strict';

BARRY.trail = (function () {
  const FLUSH_MS = 60000;
  const MAX = 400;
  let on = false;
  let queue = [];
  let start = 0;
  let timer = null;
  let typing = null;           // the open burst of typing: {el, n, t}

  function now() { return Date.now(); }

  function view() {
    try { return (BARRY.state && BARRY.state.view) || null; } catch (e) { return null; }
  }

  function isPassword(el) {
    return !!(el && el.tagName === 'INPUT' && String(el.type).toLowerCase() === 'password');
  }

  function isTextBox(el) {
    if (!el) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === 'TEXTAREA') return true;
    if (el.tagName !== 'INPUT') return false;
    const t = String(el.type || 'text').toLowerCase();
    return !['button', 'submit', 'reset', 'checkbox', 'radio', 'range', 'color', 'file'].includes(t);
  }

  // Enough to tell which control it was, nothing from inside a text box.
  function describe(el) {
    if (!el || el.nodeType !== 1) return null;
    const d = { tag: el.tagName.toLowerCase() };
    if (el.id) d.id = el.id;
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 3).join(' ') : '';
    if (cls) d.cls = cls;
    for (const a of ['data-action', 'data-tool', 'data-id', 'data-key', 'data-view', 'name', 'role']) {
      const v = el.getAttribute && el.getAttribute(a);
      if (v) d[a.replace('data-', '')] = v;
    }
    const label = el.getAttribute && (el.getAttribute('aria-label') || el.getAttribute('title'));
    if (label) d.label = label;
    if (!isTextBox(el) && el.tagName !== 'SELECT') {
      const txt = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
      if (txt) d.text = txt.slice(0, 60);
    }
    return d;
  }

  function target(e) {
    const t = e.target;
    if (!t || !t.closest) return t;
    return t.closest('button, a, label, select, input, textarea, [role="button"], [role="tab"], ' +
      '[data-action], [data-tool], [data-id], [onclick], .tab, .chip, .btn') || t;
  }

  function push(ev) {
    if (!on) return;
    if (!queue.length) start = now();
    ev.t = now() - start;
    const v = view();
    if (v) ev.view = v;
    if (window.opener || window !== window.top) ev.win = 'popout';
    queue.push(ev);
    if (queue.length >= MAX) flush();
    else if (!timer) timer = setTimeout(flush, FLUSH_MS);
  }

  function endTyping() {
    if (!typing) return;
    push({ k: 'type', n: typing.n, el: typing.el });
    typing = null;
  }

  function onClick(e) {
    const el = target(e);
    if (isPassword(el)) return;
    endTyping();
    push({ k: 'click', el: describe(el) });
  }

  function onKey(e) {
    const el = e.target;
    if (isPassword(el)) return;
    if (['Shift', 'Control', 'Alt', 'Meta', 'CapsLock'].includes(e.key)) return;
    if (isTextBox(el)) {
      // Counted, not recorded. Enter, Escape and Tab say something about
      // what happened next, so they are kept, as names.
      if (['Enter', 'Escape', 'Tab'].includes(e.key)) {
        endTyping();
        push({ k: 'key', key: e.key, el: describe(el) });
        return;
      }
      if (typing && typing.node !== el) endTyping();
      if (!typing) typing = { node: el, el: describe(el), n: 0 };
      typing.n += 1;
      return;
    }
    endTyping();
    const mods = (e.ctrlKey ? 'Ctrl+' : '') + (e.metaKey ? 'Meta+' : '') +
      (e.altKey ? 'Alt+' : '') + (e.shiftKey && e.key.length > 1 ? 'Shift+' : '');
    push({ k: 'key', key: mods + e.key, el: describe(el) });
  }

  function onChange(e) {
    const el = e.target;
    if (!el || isPassword(el) || isTextBox(el)) return;
    let val = null;
    if (el.tagName === 'SELECT') {
      const o = el.options && el.options[el.selectedIndex];
      val = o ? (o.text || o.value) : el.value;
    } else if (el.type === 'checkbox' || el.type === 'radio') {
      val = el.checked;
    } else if (el.type === 'range') {
      val = el.value;
    }
    push({ k: 'change', el: describe(el), val: val });
  }

  function flush(sync) {
    clearTimeout(timer);
    timer = null;
    endTyping();
    if (!queue.length) return;
    const body = JSON.stringify({
      events: queue, start: new Date(start).toISOString(), view: view(),
    });
    queue = [];
    if (sync && navigator.sendBeacon) {
      navigator.sendBeacon('/api/trail', new Blob([body], { type: 'application/json' }));
      return;
    }
    fetch('/api/trail', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body })
      .then((r) => r.json())
      .then((j) => { if (j && j.on === false) stop(); })
      .catch(() => { /* the trail never breaks the app */ });
  }

  function stop() {
    on = false;
    queue = [];
  }

  async function init() {
    try {
      const j = await (await fetch('/api/trail')).json();
      if (!j || !j.on) return;
    } catch (e) { return; }
    on = true;
    document.addEventListener('click', onClick, true);
    document.addEventListener('keydown', onKey, true);
    document.addEventListener('change', onChange, true);
    window.addEventListener('beforeunload', () => flush(true));
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'hidden') flush(true);
    });
  }

  return { init, flush, pending: () => queue.length, isOn: () => on };
})();
