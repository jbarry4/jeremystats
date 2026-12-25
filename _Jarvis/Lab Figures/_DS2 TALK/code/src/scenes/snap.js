/* How does the brain snap back to reality? (the speaker's comic, kept) */
import { el, rv, showBeats, figImg, title } from './kit.js';

export const snapScene = {
  id: 'snap', section: 'The question', name: 'Snap back to reality', beats: 4, uses3d: false,
  mount(root) {
    title(root, { num: '01', kicker: 'The question', title: 'How does the brain <em>snap back</em> to reality?' });
    const mouse = (name, x, cap, sub, b) => {
      const m = figImg(name, { left: x + 'px', top: '196px', width: '410px' }, 'float');
      m.dataset.b = b; rv(m, 'z'); root.appendChild(m);
      const c = el('div', 'abs', `<div style="font-size:27px;font-weight:680">${cap}</div><div class="sm" style="margin-top:4px">${sub}</div>`,
        { left: x + 'px', top: '640px', width: '410px', textAlign: 'center' });
      c.dataset.b = b; rv(c); root.appendChild(c);
    };
    mouse('mouse_dream', 110, 'At rest, replaying', 'offline: sharp-wave ripples', 0);
    mouse('mouse_q', 760, 'Something changes…', 'a sound, a touch', 1);
    mouse('mouse_cat', 1400, 'Danger!', 'back online, now', 2);
    const arrow = (x, b) => {
      const a = el('div', 'abs', `<svg width="140" height="40" viewBox="0 0 140 40"><path d="M4 20 H118" stroke="#ffc65a" stroke-width="5" stroke-linecap="round"/><path d="M108 7 L132 20 L108 33 Z" fill="#ffc65a"/></svg>`,
        { left: x + 'px', top: '470px' });
      a.dataset.b = b; rv(a, 'l'); root.appendChild(a);
    };
    arrow(570, 1); arrow(1218, 2);
    const em = figImg('eminem', { left: '1460px', top: '738px', width: '400px', borderRadius: '14px', overflow: 'hidden', boxShadow: '0 20px 60px rgba(0,0,0,.55)' });
    em.dataset.b = 2; rv(em, 'r'); root.appendChild(em);
    const lyric = el('div', 'abs', '<span style="opacity:.6">“…</span>snap back to reality<span style="opacity:.6">…”</span>', { left: '1490px', top: '992px', fontSize: '22px', fontStyle: 'italic', color: '#fff', textShadow: '0 2px 10px rgba(0,0,0,.9)' });
    lyric.dataset.b = 2; rv(lyric); root.appendChild(lyric);
    const stamp = el('div', 'abs stamp', '', { left: '930px', top: '730px', width: '470px' });
    stamp.appendChild(figImg('spoiler', { position: 'relative', width: '100%' }));
    stamp.dataset.b = 3; rv(stamp, 'n'); root.appendChild(stamp);
    const ds = el('div', 'abs', '<div class="kicker c-gold" style="letter-spacing:.24em">The answer they found</div><div style="font-size:64px;font-weight:800;letter-spacing:-.03em;margin-top:6px">The <span class="c-ds2">dentate spike</span></div>',
      { left: '110px', top: '800px' });
    ds.dataset.b = 3; rv(ds); root.appendChild(ds);
    this.stamp = stamp;
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    this.stamp.classList.toggle('slam', b >= 3 && dir > 0);
  },
};
