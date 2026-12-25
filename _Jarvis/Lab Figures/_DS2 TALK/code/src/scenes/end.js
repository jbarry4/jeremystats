/* Section dividers (with the running list of what we know), the recap, the
   discussion, strengths and weaknesses, thanks and questions. */
import { overlay, title, el, rv, showBeats, Fig, figImg, smooth } from './kit.js';

const KNOW = ['when it happens', 'where it goes', 'which neurons control it', 'what it encodes', 'whether learning needs it'];

/* a divider: n, big title, the question; spoiler on the second beat; known: how many of KNOW are answered so far */
export function divider(o) {
  return {
    id: o.id, section: o.section, name: o.name || o.title.replace(/<[^>]+>/g, ''), beats: o.spoiler ? 2 : 1, uses3d: false,
    mount(root) {
      const d = el('div', 'divider', `<div class="n">${o.n}</div><h2>${o.title}</h2>${o.q ? `<div class="q">${o.q}</div>` : ''}`);
      if (o.spoiler) { const s = el('div', 'spoil', `<span class="k">Spoiler</span> ${o.spoiler}`); s.dataset.b = 1; rv(s); d.appendChild(s); }
      root.appendChild(d);
      if (o.known != null) {
        const row = el('div', 'abs', '', { left: '160px', top: '880px', display: 'flex', gap: '12px', flexWrap: 'wrap', width: '1600px' });
        KNOW.forEach((k, i) => {
          const done = i < o.known, now = i === o.known;
          row.appendChild(el('div', 'tag', `${done ? '<span style="color:var(--ds2b)">✓</span>' : now ? '<span style="color:var(--gold)">?</span>' : '<span style="opacity:.4">·</span>'} ${k}`,
            { opacity: done ? 0.9 : now ? 1 : 0.4, borderColor: now ? 'rgba(255,198,90,0.5)' : '' }));
        });
        root.appendChild(row);
      }
      if (o.img) { const im = figImg(o.img.name, o.img.style, o.img.anim); root.appendChild(im); }
    },
    beat(b, dir) { showBeats(this.root, b, dir > 0); },
  };
}

/* the recap: five pillars light up one by one */
const PILLARS = [
  ['DS2 is unique', 'A frequent, independent offline event that marks a flash of arousal', 'fig1gk', [0, 0, 1, 1], 'ds2'],
  ['Circuit mechanisms', 'Axo-axonic cells fire with DS2; TORO cells only with ripples', 'ed6', [0, 0, 1, 0.65], 'aac'],
  ['Global hypothesis', 'DS2 is a brain-wide spike, strongest in higher-order networks', 'fig2', [0, 0, 1, 1], 'gold'],
  ['Encoding', 'DS2 is a snapshot of where the animal is, right now', 'fig3', [0, 0, 1, 1], 'ds2'],
  ['Learning', 'Silencing DS2 after a tone stops place-aversion learning', 'ed4', [0, 0, 1, 1], 'tone'],
];
export const recapScene = {
  id: 'recap', section: 'Wrap-up', name: 'DS2 recap', beats: 6, uses3d: false,
  mount(root) {
    title(root, { num: '09', kicker: 'Wrap-up', title: 'DS2, in five findings' });
    this.cards = PILLARS.map((p, i) => {
      const x = 96 + i * 350;
      const c = el('div', 'abs card', `<div class="kicker c-${p[4]}" style="font-size:15px">${i + 1}</div><div style="font-size:26px;font-weight:720;line-height:1.15;margin:6px 0 10px">${p[0]}</div><div class="sm" style="font-size:18px">${p[1]}</div>`,
        { left: x + 'px', top: '200px', width: '330px', height: '300px' });
      c.dataset.b = i + 1; rv(c); root.appendChild(c);
      return c;
    });
    this.figs = PILLARS.map((p, i) => new Fig(root, p[2], { radius: 10 }));
    const core = el('div', 'abs core-card', '<div class="kicker">The take-home</div><div class="q">DS2 is the hippocampus checking in with reality: a fast, global, here-and-now signal that lets a resting brain update what it knows</div>',
      { left: '96px', top: '880px', width: '1728px', padding: '24px 32px' });
    core.querySelector('.q').style.fontSize = '30px';
    core.dataset.b = 5; rv(core); root.appendChild(core);
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    this.figs.forEach((f, i) => f.set({ box: [96 + i * 350, 520, 330, 330], view: PILLARS[i][3], op: b >= i + 1 ? 1 : 0 }, dir > 0 ? 0.8 : 0));
  },
};

export const discussionScene = {
  id: 'discussion', section: 'Wrap-up', name: 'Discussion', beats: 3, uses3d: false,
  mount(root) {
    title(root, { num: '09', kicker: 'Discussion', title: 'What the discussion adds' });
    this.k = new Fig(root, 'fig1k', { radius: 12 });
    this.c = new Fig(root, 'circuit_lecmec', { radius: 12 });
    const card = (b, x, y, w, html) => { const e = el('div', 'abs claim', html, { left: x + 'px', top: y + 'px', width: w + 'px', position: 'absolute' }); e.dataset.b = b; rv(e); root.appendChild(e); return e; };
    card(0, 560, 200, 620, '<div class="k">Fig. 1k</div><div class="t">No difference between a tone and an air puff</div>');
    card(1, 560, 360, 620, '<div class="k">Beyond the senses</div><div class="t">No sensory input needed: DS2 also comes with <b>spontaneous</b> arousal</div><div class="s">A “check-in” signal</div>');
    card(2, 560, 560, 620, '<div class="k c-mec">The likely trigger</div><div class="t">DS2 is most likely driven by the <b class="c-mec">medial entorhinal cortex</b></div><div class="s">MEC holds cells for self-referenced movement, for locations (grid cells) and for environmental borders</div>');
    const note = el('div', 'abs xs', 'The discussion mostly restates the figures; these are the points it adds.', { left: '96px', top: '1010px' });
    root.appendChild(note);
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    const a = dir > 0 ? 0.8 : 0;
    this.k.set({ box: [96, 200, 420, 600], view: [0, 0, 1, 1] }, a);
    this.c.set({ box: [1240, 200, 600, 560], view: [0.02, 0.02, 1, 0.92], op: b >= 2 ? 1 : 0, dim: b >= 2 ? 1 : 0, spots: [{ r: [0.84, 0.62, 1.0, 0.76], c: '#6f9be0' }] }, a);
  },
};

export const swScene = {
  id: 'sw', section: 'Wrap-up', name: 'Strengths and weaknesses', beats: 4, uses3d: false,
  mount(root) {
    title(root, { num: '09', kicker: 'Critique', title: 'Strengths &amp; weaknesses' });
    const col = (x, k, cls) => { const e = el('div', 'abs', `<div class="kicker ${cls}" style="font-size:20px;letter-spacing:.2em">${k}</div>`, { left: x + 'px', top: '200px' }); root.appendChild(e); };
    col(96, 'Strengths', 'c-ds2'); col(1000, 'Weaknesses', 'c-ds1');
    const s = (b, y, t, sub) => { const e = el('div', 'abs claim', `<div class="t">${t}</div><div class="s">${sub}</div>`, { left: '96px', top: y + 'px', width: '820px', position: 'absolute' }); e.dataset.b = b; rv(e); root.appendChild(e); };
    s(0, 250, 'Disrupts the “binary state” dogma', 'Rest is not one offline state: a third event, DS2, punctuates it');
    s(1, 430, 'Causal test with optogenetics', 'Silencing DS2 after the tone, with a timing control, stops learning');
    s(2, 610, 'Cross-dataset validation', 'Their own recordings, and public Allen Institute and Steinmetz data');
    const wall = el('div', 'abs wall', '', { left: '1000px', top: '250px', width: '820px', height: '720px', overflow: 'hidden', borderRadius: '14px', background: '#000', boxShadow: '0 20px 60px rgba(0,0,0,.5)' });
    const im = figImg('weaknesses', { position: 'relative', width: '100%' });
    im.classList.add('wall-in');
    wall.appendChild(im);
    wall.dataset.b = 3; rv(wall, 'z'); root.appendChild(wall);
    const n = el('div', 'abs', '<span style="font-size:22px;font-weight:700;color:var(--ds1)">…all 100 of them</span>', { left: '1600px', top: '990px' });
    n.dataset.b = 3; rv(n); root.appendChild(n);
    this.wall = im;
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    if (dir <= 0) this.wall.classList.add('inst');
    this.wall.classList.toggle('roll', b >= 3);
    if (dir <= 0) { void this.wall.offsetWidth; requestAnimationFrame(() => this.wall.classList.remove('inst')); }
  },
};

export const thanksScene = {
  id: 'thanks', section: 'Wrap-up', name: 'Thank you', beats: 1, uses3d: false,
  mount(root) {
    title(root, { kicker: 'Thank you', title: 'Thank you for your time and attention!' });
    const ph = (name, x, y, w) => { const e = figImg(name, { left: x + 'px', top: y + 'px', width: w + 'px', borderRadius: '14px', overflow: 'hidden', boxShadow: '0 20px 60px rgba(0,0,0,.5)' }); root.appendChild(e); };
    ph('lab_photo2', 640, 200, 700);
    ph('lab_photo1', 1380, 200, 444);
    const ngp = el('div', 'abs', '', { left: '96px', top: '200px', width: '500px', display: 'flex', gap: '20px', alignItems: 'center' });
    const lg = figImg('ngp_logo', { position: 'relative', width: '120px', flex: '0 0 120px' });
    ngp.appendChild(lg);
    ngp.appendChild(el('div', '', '<div style="font-size:28px;font-weight:800;letter-spacing:.02em;line-height:1.1">NEUROSCIENCE<br>GRADUATE PROGRAM</div><div class="sm" style="margin-top:6px">The University of Vermont</div>'));
    root.appendChild(ngp);
    const lab = figImg('ecd_logo', { left: '96px', top: '380px', width: '420px', borderRadius: '12px', overflow: 'hidden' });
    root.appendChild(lab);
    const card = (x, y, w, k, t) => { const e = el('div', 'abs claim', `<div class="k">${k}</div><div class="t" style="font-size:21px;line-height:1.5">${t}</div>`, { left: x + 'px', top: y + 'px', width: w + 'px', position: 'absolute' }); root.appendChild(e); };
    card(96, 640, 420, 'Mentors', '<span style="font-size:28px;font-weight:750">JOM! · Elaine! · et al.!</span>');
    card(640, 700, 700, 'Epilepsy, Cognition &amp; Development Lab', 'Jeremy Barry · Rain Younger · Mohsen Bayat · Thomas Bausman · Isabella Piatek · Angelina Woychosky · Sylvia Clouse · Hunter Holoubek');
    card(1380, 700, 444, 'NGP cohort', 'Adam: PowerPoint mentor · Laura: immaculate EQ · Maddy: being so FR · Senjuti: existential chitchat');
  },
};

export const questionsScene = {
  id: 'questions', section: 'Wrap-up', name: 'Questions?', beats: 1, uses3d: false,
  mount(root) {
    const d = el('div', 'divider', '<div class="n">QUESTIONS</div><h2>Questions?</h2>', {});
    root.appendChild(d);
    root.appendChild(figImg('emoji_think', { left: '1180px', top: '300px', width: '520px' }, 'float'));
  },
};
