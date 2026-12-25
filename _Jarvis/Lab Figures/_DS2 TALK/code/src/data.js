/* data.js -- everything the talk carries inside the HTML file.

   The build (code/build.py) writes each asset into the page as a script tag
   that the browser never runs:
     <script type="application/octet-stream" id="b:NAME">base64</script>   a Seahorse blob (.shb.gz)
     <script type="application/json" id="j:NAME">...</script>              JSON (kb, rides, figure sizes)
     <script type="text/plain" id="f:NAME" data-type="image/webp">base64</script>   a picture
   Nothing is fetched from the network; a data: URL or a Blob is all it takes,
   so the file works from a USB stick, a download folder or an email. */
import { gunzipSync } from './vendor/fflate.js';

const DTYPE = { uint8: Uint8Array, int8: Int8Array, uint16: Uint16Array, int16: Int16Array,
                uint32: Uint32Array, int32: Int32Array, float32: Float32Array, float64: Float64Array };

const el = (id) => document.getElementById(id);
export const has = (id) => !!el(id);

export async function b64bytes(s) {
  s = s.replace(/\s+/g, '');
  try {
    const r = await fetch('data:application/octet-stream;base64,' + s);
    return new Uint8Array(await r.arrayBuffer());
  } catch (e) {
    const bin = atob(s), out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
}
async function gunzip(u8) {
  if (!(u8[0] === 0x1f && u8[1] === 0x8b)) return u8;
  if (typeof DecompressionStream !== 'undefined') {
    try {
      const ds = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'));
      return new Uint8Array(await new Response(ds).arrayBuffer());
    } catch (e) { /* fall through to the bundled inflater */ }
  }
  return gunzipSync(u8);
}
/* Seahorse's blob: 'SHB1' | u32 header length | header JSON | pad to 8 | arrays */
function unpack(u8) {
  const magic = String.fromCharCode(u8[0], u8[1], u8[2], u8[3]);
  if (magic !== 'SHB1') throw new Error('not a Seahorse blob');
  const hlen = new DataView(u8.buffer, u8.byteOffset + 4, 4).getUint32(0, true);
  const header = JSON.parse(new TextDecoder().decode(u8.subarray(8, 8 + hlen)));
  const base = u8.byteOffset + 8 + hlen;
  const buf = (base % 8 === 0) ? u8.buffer : u8.slice().buffer;
  const b0 = (base % 8 === 0) ? base : 8 + hlen;
  const arrays = {};
  for (const a of header.arrays) {
    const T = DTYPE[a.dtype];
    arrays[a.name] = new T(buf, b0 + a.offset, a.nbytes / T.BYTES_PER_ELEMENT);
  }
  return { header, arrays };
}
export async function blob(name) {
  const e = el('b:' + name);
  if (!e) throw new Error('missing blob ' + name);
  const raw = await b64bytes(e.textContent);
  const out = unpack(await gunzip(raw));
  e.textContent = '';                 // the page keeps the decoded copy only
  return out;
}
export function json(name) {
  const e = el('j:' + name);
  return e ? JSON.parse(e.textContent) : null;
}

/* The fine Nissl travels as one JPEG sheet of coronal tiles (Seahorse's
   format): turn it back into a volume a row of tiles at a time. */
export async function decodeFine(b) {
  const h = b.header, J = h.nissl_jpeg;
  const bmp = await createImageBitmap(new Blob([b.arrays.nissl_jpeg], { type: 'image/jpeg' }));
  const [th, tw] = J.tile;
  const vol = new Uint8Array(J.slices * th * tw);
  const cv = document.createElement('canvas');
  cv.width = bmp.width; cv.height = th;
  const ctx = cv.getContext('2d', { willReadFrequently: true });
  for (let r = 0; r < J.rows; r++) {
    ctx.clearRect(0, 0, cv.width, th);
    ctx.drawImage(bmp, 0, r * th, bmp.width, th, 0, 0, bmp.width, th);
    const px = ctx.getImageData(0, 0, cv.width, th).data;
    for (let c = 0; c < J.cols; c++) {
      const i = r * J.cols + c;
      if (i >= J.slices) break;
      for (let y = 0; y < th; y++) {
        const src = (y * cv.width + c * tw) * 4, dst = (i * th + y) * tw;
        for (let x = 0; x < tw; x++) vol[dst + x] = px[src + x * 4];
      }
    }
    if (r % 3 === 2) await new Promise((z) => setTimeout(z, 0));
  }
  if (bmp.close) bmp.close();
  return vol;
}

/* Pictures: object URLs made once, decoded ahead so nothing pops in. */
const figURL = {}, figImg = {};
export const FIGS = {};          // name -> {w, h}
export async function loadFigures(onEach) {
  const man = json('figs') || {};
  Object.assign(FIGS, man);
  const names = Object.keys(man);
  let n = 0;
  await Promise.all(names.map(async (name) => {
    const e = el('f:' + name);
    if (!e) return;
    const bytes = await b64bytes(e.textContent);
    e.textContent = '';
    const url = URL.createObjectURL(new Blob([bytes], { type: e.dataset.type || 'image/webp' }));
    figURL[name] = url;
    const im = new Image();
    im.src = url;
    try { await im.decode(); } catch (err) { /* drawn when it can be */ }
    figImg[name] = im;
    n++;
    if (onEach) onEach(n, names.length);
  }));
}
export const figSrc = (name) => figURL[name] || '';
export const figImage = (name) => figImg[name] || null;
export function fontFace(name) { return name; }
