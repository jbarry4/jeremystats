/* main.js -- boot: fonts, pictures, the 3D brain, then the talk.

   The title needs only the brain's surface (2 MB): it shows within a second or
   two. The rest of the atlas (layers, cells, the sections and their Nissl,
   ~13 MB) is unpacked behind the first slides; a 3D slide that needs it before
   it is ready says so in a small chip and fills in when it is. */
import { D, h, start, layer3d, go, next, back, setLite } from './engine.js';
import { initStills, showStill, hideStills, STILLS } from './stills.js';
import { loadFigures } from './data.js';
import { boot3d, loadRest, S3 } from './stage.js';
import { ensureStyles } from './ui.js';
import { buildTalk } from './talk.js';

async function main() {
  const bootS = document.getElementById('boot-s');
  const say = (s) => { if (bootS) bootS.textContent = s; };
  ensureStyles();
  try { await Promise.all([document.fonts.load("600 20px 'InterDeck'"), document.fonts.load("italic 600 20px 'InterDeck'"), document.fonts.load("500 16px 'MonoDeck'")]); } catch (e) { /* system fonts */ }
  say('the figures');
  await loadFigures((n, N) => say('the figures ' + n + ' / ' + N));
  const deck = document.getElementById('deck');
  const host = layer3d(deck);
  say('the brain');
  let gl = false;
  try { gl = await boot3d(host); } catch (e) { console.error(e); S3.err = e; }
  if (gl) D.stage3d = (on) => { if (on) S3.st.resume(); else setTimeout(() => { if (!D.uses3d) S3.st.pause(); }, 800); };
  say('the stills');
  await initStills();
  D.canLite = gl && STILLS.count > 0;
  D.onLite = (on) => { if (on) { if (S3.st) S3.st.pause(); showStill(D.scenes[D.i], D.b); } else { hideStills(); if (S3.st && D.uses3d) S3.st.resume(); } };
  D.onBeat.push((sc, b) => { if (D.lite3d) showStill(sc, b); });
  buildTalk();
  window.DECK = { D, S3, go, next, back, setLite };      // for the build's screenshot checks (code/shoot.py)
  if (!gl) { D.lite3d = true; D.l3d.classList.add('lite'); }
  start(deck);
  const boot = document.getElementById('boot');
  boot.classList.add('done');
  setTimeout(() => boot.remove(), 800);
  const chip = h('div', { id: 'wait3d' });
  document.body.appendChild(chip);
  // a hint for the first seconds, gone at the first key or click
  const hint = h('div', { id: 'hint', html: '<kbd>F</kbd> full screen &nbsp;·&nbsp; <kbd>→</kbd> or a clicker to move &nbsp;·&nbsp; <kbd>?</kbd> all keys' });
  document.body.appendChild(hint);
  const dropHint = () => { hint.classList.add('gone'); setTimeout(() => hint.remove(), 700); window.removeEventListener('keydown', dropHint, true); window.removeEventListener('pointerdown', dropHint, true); };
  window.addEventListener('keydown', dropHint, true); window.addEventListener('pointerdown', dropHint, true);
  setTimeout(dropHint, 12000);
  if (!gl) {
    const n = h('div', { id: 'nogl', text: STILLS.count ? 'This browser has no WebGL 2: the 3D scenes show pictures instead.' : 'This browser has no WebGL 2: the 3D scenes are off.' });
    document.body.appendChild(n);
    n.style.display = 'block';
    setTimeout(() => { n.style.display = 'none'; }, 9000);
    return;
  }
  let pct = 'the layers';
  setInterval(() => {
    const sc = D.scenes[D.i];
    const need = sc && sc.needsAtlas && (typeof sc.needsAtlas === 'function' ? sc.needsAtlas(D.b) : true);
    chip.classList.toggle('on', !!(need && !S3.full));
    chip.textContent = 'Unpacking the atlas: ' + pct + '…';
  }, 300);
  try { await loadRest((s) => { pct = s; }); } catch (e) { console.error(e); S3.err = e; }
}
main();
