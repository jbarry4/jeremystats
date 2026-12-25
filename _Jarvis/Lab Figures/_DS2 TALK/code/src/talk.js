/* talk.js -- the order of the talk, and the paper's figures beat by beat.

   Figure states: {box: where on the stage the card may sit [x, y, w, h],
   view: the part of the picture to show [u0, v0, u1, v1] (0..1), spots: what
   to light (same units; c: a colour name from fig.js COL or a hex), dim: how
   far the rest steps back, marks: guides drawn in the picture's units}.
   The spot positions come from the highlight boxes of the original slides
   (read out of the .pptx), adjusted where the original box was rotated. */
import { add } from './engine.js';
import { titleScene } from './scenes/title.js';
import { gapScene } from './scenes/gap.js';
import { snapScene } from './scenes/snap.js';
import { whereScene } from './scenes/where.js';
import { aacScene } from './scenes/aac.js';
import { toroScene } from './scenes/toro.js';
import { globalScene } from './scenes/global.js';
import { placeScene } from './scenes/place.js';
import { optoScene } from './scenes/opto.js';
import { divider, recapScene, discussionScene, swScene, thanksScene, questionsScene } from './scenes/end.js';
import { figScene, BOX } from './scenes/kit.js';

/* a claim: id, [kicker, text], colour (a class suffix: ds2, ds1, spw, gold, aac, toro...) */
const C = (id, k, t, c, x) => Object.assign({ id, k, t, c }, x || {});
const core = (id, t) => ({ id, k: 'Core insight', t, core: true, keep: true });
const L = BOX.left;

export function buildTalk() {
  add(titleScene);

  /* ---------------------------------------------------------------- 01 the question */
  add(gapScene);
  add(snapScene);

  /* ---------------------------------------------------------------- 02 three offline spikes */
  add(figScene({
    id: 'fig1ab', section: 'Three offline spikes', num: '02', kicker: 'Not all spikes are created equal', title: 'Three offline events, one probe',
    beats: [
      { figs: { fig1ab: { box: [96, 190, 1150, 840], view: [0, 0, 1, 1] } } },
      { figs: { fig1ab: { box: [96, 190, 1150, 840], view: [0.03, 0, 0.63, 0.2], spots: [[0.12, 0.005, 0.27, 0.19], [0.34, 0.005, 0.49, 0.17]], dim: 1 } },
        claims: [C('a', 'Fig. 1a · The recording', 'Neuropixels probes through dorsal CA1 and the <b>dentate gyrus</b>, in head-fixed mice', 'gold')] },
      { figs: { fig1ab: { box: [96, 190, 1150, 840], view: [0.04, 0.19, 0.64, 0.98], dim: 1,
        spots: [{ r: [0.492, 0.398, 0.524, 0.512], c: 'spw' }, { r: [0.55, 0.474, 0.584, 0.664], c: 'ds1' }, { r: [0.584, 0.517, 0.617, 0.641], c: 'ds2' }] } },
        claims: [C('raw', 'Fig. 1a · Raw LFP, probe 4', 'Three kinds of offline event, side by side in the raw signal', 'gold')] },
      { figs: { fig1ab: { box: [96, 170, 1150, 870], view: [0.655, 0.0, 0.995, 0.87], dim: 1, spots: [{ r: [0.68, 0.06, 0.99, 0.33], c: 'spw' }] } },
        claims: [C('spw', 'SPW-R', 'Internal memory consolidation (<span class="c-spw">offline</span>)', 'spw')] },
      { figs: { fig1ab: { box: [96, 170, 1150, 870], view: [0.655, 0.0, 0.995, 0.87], dim: 1, spots: [{ r: [0.68, 0.31, 0.99, 0.58], c: 'ds1' }] } },
        claims: [C('ds1', 'DS1 · dentate spike type 1', 'Processing objects and context (<span class="c-lec">LEC</span> input)', 'ds1')] },
      { figs: { fig1ab: { box: [96, 170, 1150, 870], view: [0.655, 0.0, 0.995, 0.87], dim: 1, spots: [{ r: [0.68, 0.56, 0.99, 0.83], c: 'ds2' }] } },
        claims: [C('ds2', 'DS2 · dentate spike type 2', 'Processing spatial coordinates and arousal (<span class="c-mec">MEC</span> input)', 'ds2')] },
    ],
  }));
  add(whereScene);

  /* ---------------------------------------------------------------- 03 getting to know them */
  add(divider({ id: 'd03', section: 'Getting to know them', n: '03', title: 'Getting to know our <span class="c-spw">offline</span> spikes', known: 0,
    q: 'How often, how independent, and in which state of the animal?' }));
  add(figScene({
    id: 'fig1cf', section: 'Getting to know them', num: '03', kicker: 'Getting to know our offline spikes', title: 'Frequent, independent, and at rest',
    beats: [
      { figs: { fig1cf: { box: L, view: [0, 0, 1, 1] } } },
      { figs: { fig1cf: { box: L, view: [0, 0, 1, 0.588], dim: 1, spots: [{ r: [0.357, 0.187, 0.463, 0.434], c: 'ds2' }] } },
        claims: [C('c', 'Fig. 1c · Frequency', 'DS2 is as frequent as <span class="c-spw">ripples</span>', 'ds2')] },
      { figs: { fig1cf: { box: L, view: [0.314, 0, 1, 0.622], dim: 1, spots: [{ r: [0.547, 0.043, 0.715, 0.129], c: 'ds2' }, { r: [0.541, 0.258, 0.72, 0.344], c: 'ds1' }],
        marks: [{ id: 'g8', t: 'line', pts: [[0.555, 0.086], [0.69, 0.086]], c: 'ds2', dash: [7, 7] }, { id: 'g2', t: 'line', pts: [[0.555, 0.3], [0.69, 0.3]], c: 'ds1', dash: [7, 7], delay: 0.9 }] } },
        claims: [C('d', 'Fig. 1d · Independence', 'DS2 and ripples are mutually exclusive', 'ds2', { s: 'Only a few percent of ripples have a dentate spike nearby: about 8% (DS2) and 2% (DS1) at the peak' })] },
      { figs: { fig1cf: { box: L, view: [0, 0.5, 1, 1], dim: 1, spots: [{ r: [0.072, 0.809, 0.502, 0.931], c: 'ds2' }],
        marks: [{ id: 'mean', t: 'line', pts: [[0.1, 0.776], [0.5, 0.776]], c: 'gold', dash: [8, 6] }] } },
        claims: [C('e', 'Fig. 1e · State', 'DS2 comes with <b>low arousal</b>: a constricted pupil', 'ds2')] },
      { figs: { fig1cf: { box: L, view: [0.285, 0.5, 1, 1], dim: 1, spots: [{ r: [0.537, 0.906, 0.973, 0.976], c: 'ds2' }] } },
        claims: [C('f', 'Fig. 1f · Behavior', 'DS2 happens only during <b>immobility</b>', 'ds2')] },
      { figs: { fig1cf: { box: [96, 190, 900, 830], view: [0, 0, 1, 1] } },
        claims: [core('core', 'DS2 is a frequent, independent network event of low arousal and immobility')] },
    ],
  }));

  /* ---------------------------------------------------------------- 04 why DS2 is unique */
  add(divider({ id: 'd04', section: 'Why DS2 is unique', n: '04', title: 'Why <span class="c-ds2">DS2</span> is unique', known: 1,
    q: 'If DS2 lives in rest, what happens around it?' }));
  const gk = (v, spots, extra) => ({ fig1gk: Object.assign({ box: [96, 210, 1130, 760], view: v, dim: spots ? 1 : 0, spots: spots || [] }, extra || {}) });
  add(figScene({
    id: 'fig1gk', section: 'Why DS2 is unique', num: '04', kicker: 'Why DS2 is unique', title: 'A flash of arousal, on cue',
    beats: [
      { figs: { fig1gk: { box: [96, 300, 1728, 460], view: [0, 0, 1, 1] } } },
      { figs: gk([0, 0.02, 0.2, 1], [{ r: [0.11, 0.294, 0.138, 0.808], c: 'ds2' }]), claims: [C('g', 'Fig. 1g · Micro-arousal', 'The face moves right after DS2', 'ds2')] },
      { figs: gk([0.18, 0.02, 0.38, 1], [{ r: [0.338, 0.405, 0.365, 0.826], c: 'ds2' }]), claims: [C('h', 'Fig. 1h · Physiology', 'The pupil dilates: a sympathetic arousal response', 'ds2')] },
      { figs: gk([0.37, 0.006, 0.61, 1]), claims: [C('i', 'Fig. 1i · Reactivity', 'A <span class="c-tone">tone</span> or an <span class="c-puff">air puff</span> evokes DS2', 'ds2')] },
      { figs: gk([0.6, 0, 0.79, 1]), claims: [C('j', 'Fig. 1j · Robustness', 'More than half of the startles evoke a DS2', 'ds2', { s: '53% of tones, 58% of puffs' })] },
      { figs: gk([0.79, 0, 1, 1]), claims: [C('k', 'Fig. 1k · Speed', 'DS2 follows the stimulus within <b>30–40 ms</b>', 'ds2')] },
      { figs: { fig1gk: { box: [96, 230, 1728, 460], view: [0, 0, 1, 1], dim: 0, spots: [] } }, clear: true,
        claims: [core('core', 'DS2 is a high-speed, sensory-driven reflex that toggles the brain from offline to online')] },
    ],
    claimsAt: { x: 1290, y: 200, w: 560 },
    beat(b) { this.claims.el.style.top = b === 6 ? '760px' : '200px'; this.claims.el.style.left = b === 6 ? '96px' : '1290px'; this.claims.el.style.width = b === 6 ? '1728px' : '560px'; },
  }));

  /* ---------------------------------------------------------------- 04b not convinced? */
  add(divider({ id: 'nc', section: 'Why DS2 is unique', n: 'EXTENDED DATA', title: 'Not convinced?', q: 'The extended figures, panel by panel',
    img: { name: 'emoji_suspicious', style: { left: '1260px', top: '260px', width: '460px' }, anim: 'float' } }));
  const e3 = (v, spots, extra) => ({ ed3: Object.assign({ box: L, view: v, dim: spots && spots.length ? 1 : 0, spots: spots || [] }, extra || {}) });
  add(figScene({
    id: 'ed3', section: 'Why DS2 is unique', num: '04', kicker: 'Why DS2 is unique · Extended Data Fig. 3', title: 'The body moves with DS2',
    beats: [
      { figs: e3([0, 0, 1, 1]) },
      { figs: e3([0, 0, 0.6, 0.65], [{ r: [0.114, 0.159, 0.241, 0.207], c: 'ds2' }]), claims: [C('ab', 'ED Fig. 3a, b · Motor coupling', 'The eyes move with DS2; ripples are absent', 'ds2', { s: 'Panel a: gaze speed (a.u.)' })] },
      { figs: e3([0, 0, 0.6, 0.65], [{ r: [0.337, 0.194, 0.481, 0.278], c: 'ds2' }]), claims: [C('p', 'How to read b', 'Events exceeding the 97.5th percentile (P < 0.05)', 'gold')] },
      { figs: e3([0, 0, 0.6, 0.65], [{ r: [0.137, 0.41, 0.223, 0.493], c: 'ds2' }, { r: [0.337, 0.437, 0.498, 0.52], c: 'ds2' }]), claims: [C('de', 'ED Fig. 3d, e · The face', 'The face moves too; e settles what the averages in d leave open', 'ds2')] },
      { figs: e3([0.43, 0, 1, 0.667], [{ r: [0.558, 0.126, 0.77, 0.236], c: 'ds2' }, { r: [0.809, 0.12, 1.0, 0.24], c: 'blue' }]), clear: true,
        claims: [C('cf', 'ED Fig. 3c, f · Neural state', 'DS2’s neural pattern overlaps gaze and face movement', 'ds2', { s: 'Population activity grouped by similarity (t-SNE)' })] },
      { figs: e3([0.43, 0, 1, 0.667], [{ r: [0.558, 0.439, 0.77, 0.549], c: 'ds2' }, { r: [0.809, 0.433, 1.0, 0.553], c: 'blue' }]) },
      { figs: e3([0.005, 0.62, 0.98, 1.0], [{ r: [0.09, 0.79, 0.24, 0.96], c: 'tone' }, { r: [0.28, 0.79, 0.4, 0.96], c: 'tone' }, { r: [0.46, 0.79, 0.58, 0.96], c: 'tone' }]), clear: true,
        claims: [C('g', 'ED Fig. 3g · Sensory tuning', 'Sounds (clicks, tones, white noise) trigger DS2…', 'ds2')] },
      { figs: e3([0.005, 0.62, 0.98, 1.0], [{ r: [0.64, 0.66, 0.79, 0.96], c: 'blue' }, { r: [0.82, 0.66, 0.97, 0.96], c: 'blue' }]),
        claims: [C('v', 'ED Fig. 3g · Visual', '…visual stimuli (Gabors, visual noise) do not', 'ds2')] },
      { figs: { gabor_shoes: { box: [1290, 560, 420, 400], view: [0, 0, 1, 1], marks: [{ id: 'x1', t: 'line', pts: [[0.08, 0.08], [0.92, 0.92]], c: '#ff4d4d', lw: 10, delay: 0.5 }, { id: 'x2', t: 'line', pts: [[0.92, 0.08], [0.08, 0.92]], c: '#ff4d4d', lw: 10, delay: 0.7 }] } },
        claims: [C('gs', 'Gabors', 'Not those Gabors', 'gold')] },
      { figs: { gabor_shoes: null, gabors: { box: [1290, 560, 560, 360], view: [0, 0, 1, 1] } }, drop: ['gs'],
        claims: [C('gp', 'Gabors', 'These: drifting gratings', 'gold')] },
    ],
  }));
  add(figScene({
    id: 'ed5', section: 'Why DS2 is unique', num: '04', kicker: 'Why DS2 is unique · Extended Data Fig. 5', title: 'The offline precondition',
    beats: [
      { figs: { ed5: { box: [96, 200, 1728, 560], view: [0, 0, 1, 1] } },
        claims: [C('p', 'ED Fig. 5 · The precondition', 'Low arousal <b>before</b> the sound predicts an evoked DS2', 'ds2')] },
      { figs: { ed5: { box: [96, 200, 1728, 560], view: [0, 0, 1, 1], dim: 1, spots: [{ r: [0.19, 0.0, 0.25, 0.45], c: 'gold' }, { r: [0.49, 0.0, 0.55, 0.45], c: 'gold' }, { r: [0.79, 0.0, 0.86, 0.45], c: 'gold' }, { r: [0.86, 0.08, 0.92, 0.2], c: 'ds2' }] } },
        claims: [C('m', 'Reading it', 'Reflex magnitude is identical across trials (P > 0.5), yet DS2 is gated by pre-stimulus immobility (P < 0.0001)', 'gold')] },
      { figs: { ed5: { box: [96, 200, 1728, 460], view: [0, 0, 1, 1], dim: 0, spots: [] } }, clear: true,
        claims: [core('core', 'DS2 is a high-speed, sensory-driven reflex that coincides with the onset of arousal')] },
    ],
    claimsAt: { x: 96, y: 790, w: 1728 },
  }));

  /* ---------------------------------------------------------------- 05 the gatekeepers */
  add(divider({ id: 'd05', section: 'The gatekeepers', n: '05', title: 'Circuit mechanisms: <span class="c-gold">the gatekeepers</span>', known: 2,
    q: 'How does the hippocampus toggle between offline (SPW-R) and online (DS2)?', spoiler: 'Two inhibitory cell types act as opposing gatekeepers' }));
  add(figScene({
    id: 'gk2', section: 'The gatekeepers', num: '05', kicker: 'The gatekeepers', title: 'Two inhibitory cells, two opposite jobs',
    beats: [
      { figs: { aac_schematic: { box: [96, 260, 820, 560], view: [0.08, 0.08, 0.93, 0.95] }, toro_morph: { box: [1004, 260, 820, 560], view: [0, 0, 1, 1] } } },
    ],
    mount(root) {
      const lab = (x, k, t, cls) => { const e = document.createElement('div'); e.className = 'abs'; e.style.left = x + 'px'; e.style.top = '850px'; e.style.width = '820px';
        e.innerHTML = `<div class="kicker ${cls}">${k}</div><div style="font-size:30px;font-weight:700;margin-top:6px">${t}</div>`; root.appendChild(e); };
      lab(96, 'GABAergic axo-axonic cell (AAC)', 'a.k.a. chandelier cell (ChC)', 'c-aac');
      lab(1004, '“Theta off, ripple on”', 'TORO cells', 'c-toro');
    },
  }));
  add(aacScene);
  const e6 = (v, spots, extra) => ({ ed6: Object.assign({ box: L, view: v, dim: spots && spots.length ? 1 : 0, spots: spots || [] }, extra || {}) });
  add(figScene({
    id: 'ed6', section: 'The gatekeepers', num: '05', kicker: 'Linking AACs with DS2 · Extended Data Fig. 6', title: 'AACs switch on with DS2',
    beats: [
      { figs: e6([0, 0, 1, 0.65]) },
      { figs: e6([0, 0, 0.37, 0.33]), claims: [C('a', 'ED Fig. 6a · The setup', 'Two-photon imaging of AACs (jRGECO1a) through a window over CA1, with an electrode for the dentate spikes', 'aac')] },
      { figs: e6([0.357, 0, 1, 0.33], null, { marks: [{ id: 'sw', t: 'sweep', r: [0.405, 0.035, 0.955, 0.305], period: 6, c: 'aac', w: 0.03 }] }),
        claims: [C('b', 'ED Fig. 6b · Raw traces', 'AAC calcium rises at movement onset and at DS2', 'aac')] },
      { figs: e6([0, 0.3, 0.27, 0.65], [{ r: [0.099, 0.326, 0.252, 0.474], c: 'aac' }]), claims: [C('c', 'ED Fig. 6c · Behavior', 'AAC activity tracks facial motion', 'aac')] },
      { figs: e6([0.25, 0.3, 0.62, 0.65], [{ r: [0.33, 0.33, 0.6, 0.62], c: 'ds2' }]), claims: [C('d', 'ED Fig. 6d · Event coupling', 'AACs are active at DS2, not at ripples', 'ds2')] },
      { figs: e6([0.6, 0.3, 1, 0.65], [{ r: [0.818, 0.429, 1.0, 0.521], c: 'aac' }]), claims: [C('e', 'ED Fig. 6e · Senses', 'A tone or a puff evokes AAC activity', 'aac')] },
      { figs: e6([0, 0, 1, 0.65]), clear: true, claims: [core('core', 'AACs are recruited at the onset of the online (DS2) state and stay silent during offline replay (SPW-R)')] },
    ],
  }));
  add(toroScene);
  const fg = (v, spots) => ({ ed6fg: { box: [96, 200, 1110, 800], view: v, dim: spots ? 1 : 0, spots: spots || [] } });
  add(figScene({
    id: 'ed6fg', section: 'The gatekeepers', num: '05', kicker: 'Linking TORO cells with SPW-R · Extended Data Fig. 6f, g', title: 'TORO cells: ripples, not DS2',
    beats: [
      { figs: fg([0, 0, 0.5, 1], [{ r: [0.06, 0.1, 0.105, 0.8], c: 'gold' }, { r: [0.12, 0.87, 0.49, 0.96], c: 'gold' }]),
        claims: [C('read', 'How to read f', 'Each dot is a CA1 neuron: up, it fires in ripples; right, it fires while running', 'gold')] },
      { figs: fg([0, 0, 0.5, 1], [{ r: [0.155, 0.23, 0.215, 0.64], c: 'toro' }]), claims: [C('f', 'ED Fig. 6f · Identified', 'TORO cells: busy in ripples, silent in locomotion', 'toro')] },
      { figs: fg([0.5, 0, 1, 1], [{ r: [0.72, 0.1, 0.795, 0.38], c: 'spw' }]), claims: [C('g', 'ED Fig. 6g · Opposite tuning', 'They surge at ripples…', 'toro')] },
      { figs: fg([0.5, 0, 1, 1], [{ r: [0.735, 0.6, 0.8, 0.77], c: 'ds2' }]), claims: [C('g2', 'ED Fig. 6g', '…and stay quiet at DS2', 'ds2')] },
      { figs: fg([0, 0, 1, 1]), clear: true, claims: [core('core', 'TORO cells surge during ripples and stay silent during DS2: the two events engage opposite circuits')] },
    ],
  }));
  add(figScene({
    id: 'gk3', section: 'The gatekeepers', num: '05', kicker: 'The gatekeepers', title: 'The switch, in two cells',
    beats: [
      { figs: { aac_schematic: { box: [96, 220, 820, 520], view: [0.08, 0.08, 0.93, 0.95] }, toro_morph: { box: [1004, 220, 820, 520], view: [0, 0, 1, 1] } } },
    ],
    mount(root) {
      const lab = (x, k, t, cls) => { const e = document.createElement('div'); e.className = 'abs claim'; Object.assign(e.style, { left: x + 'px', top: '780px', width: '820px', position: 'absolute' });
        e.innerHTML = `<div class="k ${cls}">${k}</div><div class="t">${t}</div>`; root.appendChild(e); };
      lab(96, 'AACs · online', 'Fire at DS2 and with arousal: they gate CA1’s output at its source', 'c-aac');
      lab(1004, 'TORO cells · offline', 'Fire at ripples, silenced by acetylcholine in arousal', 'c-toro');
    },
  }));

  /* ---------------------------------------------------------------- 06 global */
  add(globalScene);
  const f2 = (v, spots, extra) => ({ fig2: Object.assign({ box: L, view: v, dim: spots && spots.length ? 1 : 0, spots: spots || [] }, extra || {}) });
  add(figScene({
    id: 'fig2', section: 'Global hypothesis', num: '06', kicker: 'DS2 is a global spike · Fig. 2', title: 'The whole brain fires with DS2',
    beats: [
      { figs: f2([0, 0, 1, 1]) },
      { figs: f2([0, 0, 0.5, 0.72], [{ r: [0.035, 0.078, 0.09, 0.69], c: 'gold' }]),
        claims: [C('a', 'Fig. 2a · The “eye test”', 'Rows: brain regions, grouped', 'gold', { s: 'Midbrain · septum and basal ganglia · hippocampal formation · zona incerta · thalamus · association cortex · visual cortex' })] },
      { figs: f2([0, 0, 0.5, 0.72], [{ r: [0.088, 0.058, 0.208, 0.69], c: 'spw' }, { r: [0.215, 0.058, 0.337, 0.69], c: 'ds1' }, { r: [0.348, 0.058, 0.468, 0.69], c: 'ds2' }]),
        claims: [C('cols', 'Columns', 'Each region’s firing around each kind of event', 'gold')] },
      { figs: f2([0, 0, 0.5, 0.72], [{ r: [0.12, 0.262, 0.17, 0.345], c: 'spw' }, { r: [0.25, 0.215, 0.3, 0.255], c: 'ds1' }, { r: [0.385, 0.262, 0.45, 0.375], c: 'ds2' }, { r: [0.385, 0.49, 0.45, 0.535], c: 'ds2' }]),
        claims: [C('eye', 'Eyeballing it', 'DS2 > SPW-R > DS1', 'ds2')] },
      { figs: f2([0.53, 0, 0.75, 0.52], [{ r: [0.55, 0.465, 0.73, 0.515], c: 'gold' }]), clear: true,
        claims: [C('b', 'Fig. 2b · The ranking', 'Firing at DS2 minus firing at SPW-R, region by region', 'gold')] },
      { figs: f2([0.53, 0, 0.75, 0.52], [{ r: [0.6, 0.02, 0.73, 0.43], c: 'ds2' }]), claims: [C('b2', 'Brain-wide', 'DS2 drives more firing than SPW-R almost everywhere', 'ds2')] },
      { figs: f2([0.53, 0, 0.75, 0.52], [{ r: [0.55, 0.39, 0.62, 0.465], c: 'spw' }]), claims: [C('b3', 'Locally', 'In CA1, CA3 and the subiculum, ripples still win', 'spw')] },
      { figs: f2([0.74, 0, 0.95, 0.52], [{ r: [0.84, 0.02, 0.94, 0.47], c: 'ds2' }]), claims: [C('c', 'Fig. 2c · Recruitment', 'In most regions, most neurons prefer DS2', 'ds2')] },
      { figs: f2([0, 0.77, 0.53, 1], [{ r: [0.385, 0.775, 0.535, 0.985], c: 'ds2' }, { r: [0.24, 0.975, 0.4, 0.998], c: 'gold' }]), clear: true,
        claims: [C('d', 'Fig. 2d · Hierarchy', 'DS2 recruits higher-order regions more (r = 0.62)', 'ds2', { s: 'Anatomical hierarchy score: primary sensory to higher-order association areas (Harris et al. 2019, ~3,000 viral injections, Allen Institute)' })] },
      { figs: f2([0.53, 0.53, 1, 1], [{ r: [0.555, 0.78, 0.64, 1.0], c: 'ds2' }]), claims: [C('e', 'Fig. 2e · Peak firing', 'DS2 brings the highest global firing', 'ds2')] },
      { figs: f2([0.53, 0.53, 1, 1], [{ r: [0.63, 0.765, 0.835, 0.995], c: 'ds2' }]), claims: [C('f', 'Fig. 2f · Connectivity', 'Dense brain-wide coupling during DS2', 'ds2')] },
      { figs: f2([0.53, 0.53, 1, 1], [{ r: [0.84, 0.77, 0.995, 0.995], c: 'ds2' }]), claims: [C('gh', 'Fig. 2g, h · Coordination', 'More regions talk (breadth), and say more (mutual information)', 'ds2')] },
      { figs: f2([0, 0, 1, 1]), clear: true, claims: [core('core', 'DS2 is a global spike')] },
    ],
  }));
  add(figScene({
    id: 'ed7', section: 'Global hypothesis', num: '06', kicker: 'Extended Data Fig. 7', title: 'Different neurons for DS2 and ripples',
    beats: [
      { figs: { ed7: { box: L, view: [0, 0, 1, 0.52] } }, claims: [C('a', 'ED Fig. 7 · Global activity', 'DS2 and SPW-R recruit distinct neurons, region by region', 'ds2')] },
      { figs: { ed7: { box: L, view: [0, 0.5, 1, 1] } } },
    ],
  }));
  const e8 = (v, spots, extra) => ({ ed8: Object.assign({ box: L, view: v, dim: spots && spots.length ? 1 : 0, spots: spots || [] }, extra || {}) });
  add(figScene({
    id: 'ed8', section: 'Global hypothesis', num: '06', kicker: 'Extended Data Fig. 8', title: 'Brain-wide synchrony rides on DS2',
    beats: [
      { figs: e8([0, 0, 1, 0.74], null, { marks: [{ id: 'sw', t: 'sweep', r: [0.06, 0.03, 0.94, 0.66], period: 7, c: 'ds2', w: 0.025 }] }),
        claims: [C('a', 'ED Fig. 8a · Peaks', 'The top 0.1% of global firing (red) lines up with DS2', 'ds2')] },
      { figs: e8([0, 0, 1, 0.74], [{ r: [0.05, 0.585, 0.94, 0.66], c: 'ds2' }]), claims: [C('a2', 'Reading a', 'Spiking of ~100 cells, the mean rate, speed, and each event’s ticks', 'gold')] },
      { figs: e8([0, 0, 1, 0.74], [{ r: [0.132, 0.49, 0.322, 0.565], c: 'gold' }, { r: [0.589, 0.47, 0.78, 0.565], c: 'gold' }]), claims: [C('b', 'ED Fig. 8b · State', 'Global synchrony happens mostly at rest', 'gold')] },
      { figs: e8([0.5, 0.68, 1, 1], [{ r: [0.66, 0.79, 0.91, 0.86], c: 'ds2' }]), claims: [C('d', 'ED Fig. 8d · Prediction', 'DS2, specifically, predicts brain-wide synchrony', 'ds2')] },
      { figs: e8([0, 0, 1, 1]), clear: true, claims: [core('core', 'DS2 is a global spike')] },
    ],
  }));

  /* ---------------------------------------------------------------- 07 encoding */
  add(divider({ id: 'd07', section: 'What does DS2 encode?', n: '07', title: 'What does <span class="c-ds2">DS2</span> encode?', known: 3,
    q: 'We know when it happens, where it goes and which neurons control it. What is it doing?', spoiler: 'DS2 encodes stationary, real-world position' }));
  add(placeScene);
  add(figScene({
    id: 'ed11', section: 'What does DS2 encode?', num: '07', kicker: 'Extended Data Fig. 11', title: 'Place cells fire with DS2',
    beats: [
      { figs: { ed11: { box: [96, 200, 1110, 800], view: [0, 0, 1, 1], dim: 1, spots: [{ r: [0.0, 0.31, 1.0, 0.63], c: 'ds2' }] } },
        claims: [C('pc', 'ED Fig. 11', 'CA1 place cells (PC) fire robustly during DS2', 'ds2', { s: 'FS: fast-spiking interneurons, the brakes · PC: place cells, the map · nPC: other CA1 cells' })] },
    ],
  }));
  const f3 = (v, spots) => ({ fig3: { box: L, view: v, dim: spots ? 1 : 0, spots: spots || [] } });
  add(figScene({
    id: 'fig3', section: 'What does DS2 encode?', num: '07', kicker: 'DS2 encodes current position · Fig. 3', title: 'A snapshot of here',
    beats: [
      { figs: f3([0, 0, 1, 1]) },
      { figs: f3([0.02, 0.01, 0.45, 0.5], [{ r: [0.065, 0.2, 0.41, 0.47], c: 'gold' }]), claims: [C('a', 'Fig. 3a · Locomotion', '117 CA1 place cells, sorted by their spot on a 120 cm treadmill: a diagonal', 'gold')] },
      { figs: f3([0.25, 0.01, 0.75, 0.5], [{ r: [0.574, 0.214, 0.65, 0.353], c: 'spw' }, { r: [0.574, 0.361, 0.65, 0.482], c: 'spw' }]), claims: [C('b', 'Fig. 3b · Ripples', 'Ripples do not represent the current location', 'spw')] },
      { figs: f3([0.52, 0.01, 1, 0.5], [{ r: [0.83, 0.214, 0.924, 0.357], c: 'ds2' }]), claims: [C('c', 'Fig. 3c · DS2', 'DS2 firing lines up with the current location', 'ds2')] },
      { figs: f3([0, 0.48, 0.4, 1], [{ r: [0.174, 0.748, 0.266, 0.822], c: 'ds2' }]), clear: true, claims: [C('d', 'Fig. 3d · Decoding', 'DS2 decodes to the actual position', 'ds2')] },
      { figs: f3([0.33, 0.48, 0.68, 1]), claims: [C('e', 'Fig. 3e', 'A stationary spatial representation', 'ds2')] },
      { figs: f3([0.62, 0.48, 1, 1], [{ r: [0.838, 0.735, 0.998, 0.83], c: 'ds2' }]), claims: [C('f', 'Fig. 3f · Slopes', 'DS2 shows zero mental travel', 'ds2', { s: 'High slope: a moving sequence of distant places. Low slope: a stationary snapshot of here' })] },
      { figs: f3([0, 0, 1, 1]), clear: true, claims: [core('core', 'DS2 encodes the current location')] },
    ],
  }));

  /* ---------------------------------------------------------------- 08 learning */
  add(divider({ id: 'd08', section: 'Is DS2 needed for learning?', n: '08', title: 'Is <span class="c-ds2">DS2</span> necessary for learning?', known: 4,
    q: 'We know when it happens, where it goes, which neurons control it and what it encodes. Is it actually vital?', spoiler: 'Yes' }));
  add(optoScene);
  const e4 = (v, spots) => ({ ed4: { box: L, view: v, dim: spots ? 1 : 0, spots: spots || [] } });
  add(figScene({
    id: 'ed4', section: 'Is DS2 needed for learning?', num: '08', kicker: 'DS2 is needed for spatial learning · Extended Data Fig. 4', title: 'No DS2, no avoidance',
    beats: [
      { figs: e4([0, 0, 1, 1]) },
      { figs: e4([0, 0, 1, 0.3], [{ r: [0.016, 0.0, 0.447, 0.252], c: 'tone' }]), claims: [C('a', 'ED Fig. 4a · The test', 'Baseline, then pairing with the tone: conditioned place aversion', 'tone')] },
      { figs: e4([0, 0, 1, 0.3], [{ r: [0.52, 0.03, 0.7, 0.27], c: 'blue' }]), claims: [C('a2', 'The tool', 'ChR2 in dentate interneurons (mDlx), both sides: light silences DS2', 'blue')] },
      { figs: e4([0, 0, 1, 0.3], [{ r: [0.875, 0.06, 0.96, 0.18], c: 'blue' }]), claims: [C('a3', 'The timing', 'Experimental: light in the first 80 ms (no DS2). Control: the last 80 ms (DS2 intact)', 'blue')] },
      { figs: e4([0, 0.27, 1, 0.6], [{ r: [0.409, 0.335, 0.5, 0.508], c: 'puff' }, { r: [0.855, 0.335, 0.945, 0.507], c: 'tone' }]), clear: true,
        claims: [C('b', 'ED Fig. 4b · Behavior', 'Control mice learn to avoid the tone side; silenced mice do not', 'tone')] },
      { figs: e4([0, 0.57, 1, 1], [{ r: [0.0, 0.6, 0.5, 1.0], c: 'puff' }, { r: [0.5, 0.6, 1.0, 1.0], c: 'tone' }]), claims: [C('c', 'ED Fig. 4c · Statistics', 'Learning needs DS2 (control P = 0.003; silenced P = 0.98)', 'ds2')] },
      { figs: e4([0, 0, 1, 1]), clear: true, claims: [core('core', 'DS2 is needed for spatial learning')] },
    ],
  }));

  /* ---------------------------------------------------------------- 09 wrap-up */
  add(recapScene);
  add(discussionScene);
  add(swScene);
  add(thanksScene);
  add(questionsScene);
}
