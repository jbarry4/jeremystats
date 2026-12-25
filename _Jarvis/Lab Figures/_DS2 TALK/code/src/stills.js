/* stills.js -- the 3D scenes as pictures, for a computer that cannot (or
   should not) draw them live.

   The build renders every build of every 3D scene to a JPEG (shoot.py
   --stills) and puts them in the page. They are used
     - automatically, when the browser has no WebGL 2 at all;
     - on demand: L switches "lite" mode on and off (a weak laptop on a 4K
       projector, a driver that stutters), and the talk carries on with the
       same words, the same figures and the same clicks.
   The words, cards and the paper's figures stay live; only the stage is a
   picture. */
import { D, h } from './engine.js';
import { b64bytes } from './data.js';

const URLS = {};
let imgs = null, cur = '', front = 0, ready = false;
export const STILLS = { count: 0 };

export async function initStills() {
  const nodes = document.querySelectorAll('script[id^="s:"]');
  STILLS.count = nodes.length;
  for (const n of nodes) {
    const key = n.id.slice(2);
    const bytes = await b64bytes(n.textContent);
    n.textContent = '';
    URLS[key] = URL.createObjectURL(new Blob([bytes], { type: 'image/jpeg' }));
  }
  ready = true;
}
function ensureImgs() {
  if (imgs) return;
  imgs = [0, 1].map(() => {
    const im = h('img', { class: 'still', alt: '' });
    Object.assign(im.style, { position: 'absolute', inset: '0', width: '100%', height: '100%', objectFit: 'cover', opacity: '0', transition: 'opacity .6s ease' });
    D.l3d.appendChild(im);
    return im;
  });
}
/* show the still for this scene and build (or the nearest earlier build that has one) */
export function showStill(sc, b) {
  if (!ready || !sc || !sc.uses3d) return;
  ensureImgs();
  let key = null;
  for (let k = b; k >= 0; k--) if (URLS[sc.id + '.' + k]) { key = sc.id + '.' + k; break; }
  if (!key || key === cur) return;
  cur = key;
  const next = imgs[1 - front];
  next.src = URLS[key];
  next.style.opacity = '1';
  imgs[front].style.opacity = '0';
  front = 1 - front;
}
export function hideStills() { if (imgs) imgs.forEach((im) => { im.style.opacity = '0'; }); cur = ''; }
