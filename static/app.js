'use strict';

const $ = (id) => document.getElementById(id);

// Swatches drawn on the pattern tiles
const SWATCH = {
  shuffle: 'conic-gradient(from 90deg, #e5484d, #f2b134, #46a758, #3e63dd, #8e4ec6, #e5484d)',
  twinkle: 'radial-gradient(circle at 25% 40%, #fff 0 3px, transparent 5px), radial-gradient(circle at 60% 70%, #fff 0 2px, transparent 4px), radial-gradient(circle at 82% 30%, #fff 0 3px, transparent 5px), #6b4520',
  candy_cane: 'repeating-linear-gradient(135deg, #e5484d 0 9px, #fbeee6 9px 18px)',
  traditional: 'linear-gradient(90deg, #e5484d 0 25%, #46a758 25% 50%, #f2b134 50% 75%, #3e63dd 75%)',
  snowfall: 'radial-gradient(circle at 20% 30%, #fff 0 2px, transparent 3px), radial-gradient(circle at 55% 65%, #fff 0 3px, transparent 4px), radial-gradient(circle at 85% 35%, #fff 0 2px, transparent 3px), linear-gradient(#1b2d5a, #0d1630)',
  comet: 'linear-gradient(90deg, #0d1630 10%, #2a8fbd 70%, #e8f7ff 95%)',
  rainbow: 'linear-gradient(90deg, #ff3b3b, #ff9f1a, #ffe11a, #3ddc5a, #1ab8ff, #5b5bff, #c64dff)',
  breathe: 'radial-gradient(circle at 50% 50%, #e5484d, #3b0d10 75%)',
  candle: 'radial-gradient(circle at 50% 65%, #ffd486, #d9661c 55%, #3a1503)',
  fire: 'linear-gradient(0deg, #fff3a0 0%, #ff9a00 30%, #c8250f 65%, #2a0500 100%)',
  fill: 'linear-gradient(0deg, #46a758 0 55%, #0f1a14 55%)',
  confetti: 'radial-gradient(circle at 18% 35%, #ff4fa3 0 4px, transparent 5px), radial-gradient(circle at 48% 70%, #3ad1ff 0 4px, transparent 5px), radial-gradient(circle at 78% 35%, #ffd23a 0 4px, transparent 5px), #1d1d22',
  rainbow_bands: 'linear-gradient(90deg, #f00 0 14%, #f80 14% 28%, #fd0 28% 43%, #0c0 43% 57%, #00f 57% 71%, #4b00a0 71% 86%, #ee82ee 86%)',
  scanner: 'linear-gradient(90deg, #1a0000 15%, #ff2a2a 50%, #1a0000 85%)',
  solid: null,   // uses the chosen colour
  star_only: 'radial-gradient(circle at 50% 50%, #f2b134 0 5px, #2a1d05 8px, #111 60%)',
};

let view = null;          // last response from /api/state
let pending = {};         // changes waiting to be sent
let sendTimer = null;
let tilesBuilt = false;

// ---------------------------------------------------------------------------
// Talking to the Pi

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}

function deepMerge(target, patch) {
  for (const [key, value] of Object.entries(patch)) {
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      target[key] = deepMerge(target[key] || {}, value);
    } else {
      target[key] = value;
    }
  }
  return target;
}

// Queue a change. Sliders wait briefly so dragging sends a few requests, not hundreds.
function send(patch, delay = 0) {
  deepMerge(pending, patch);
  if (view) deepMerge(view.settings, patch);   // show the change straight away
  render();
  clearTimeout(sendTimer);
  sendTimer = setTimeout(flush, delay);
}

async function flush() {
  const patch = pending;
  pending = {};
  if (!Object.keys(patch).length) return;
  try {
    view = await api('/api/state', patch);
    setStatus();
  } catch (e) {
    setStatus('Could not save: ' + e.message, true);
    refresh();
  }
  render();
}

async function refresh() {
  try {
    const fresh = await api('/api/state');
    if (!Object.keys(pending).length) view = fresh;
    setStatus();
    render();
  } catch (e) {
    setStatus('Cannot reach the lights. Retrying…', true);
  }
}

function setStatus(message, isError = false) {
  const el = $('status');
  if (message === undefined) {
    message = view
      ? (view.simulated ? 'Simulated LEDs' : 'Connected') +
        (view.settings.power && view.fps ? ` · ${Math.round(view.fps)} fps` : '')
      : '';
  }
  el.textContent = message;
  el.classList.toggle('error', isError);
}

// ---------------------------------------------------------------------------
// Rendering the controls

function setValue(el, value) {
  // Do not overwrite a control the user is in the middle of changing
  if (document.activeElement !== el && String(el.value) !== String(value)) el.value = value;
}

function buildTiles() {
  const box = $('patterns');
  box.textContent = '';
  for (const p of view.patterns) {
    const tile = document.createElement('button');
    tile.type = 'button';
    tile.className = 'tile';
    tile.dataset.id = p.id;
    tile.setAttribute('role', 'radio');
    tile.title = p.description;
    const swatch = document.createElement('span');
    swatch.className = 'swatch';
    if (SWATCH[p.id]) swatch.style.background = SWATCH[p.id];
    const name = document.createElement('span');
    name.textContent = p.name;
    tile.append(swatch, name);
    tile.addEventListener('click', () => send({ pattern: p.id, power: true }));
    box.append(tile);
  }
  const star = $('star');
  star.textContent = '';
  for (const s of view.star_styles) {
    const b = document.createElement('button');
    b.type = 'button';
    b.dataset.id = s.id;
    b.textContent = s.name;
    b.setAttribute('role', 'radio');
    b.addEventListener('click', () => send({ star: s.id }));
    star.append(b);
  }
  tilesBuilt = true;
}

function render() {
  if (!view) return;
  if (!tilesBuilt) buildTiles();
  const s = view.settings;
  const info = view.schedule_info;

  // Header
  $('power').setAttribute('aria-pressed', String(s.power));
  const current = view.patterns.find((p) => p.id === s.pattern);
  $('summary').textContent = s.power ? `On · ${current ? current.name : ''}` : 'Off';

  // Patterns
  for (const tile of $('patterns').children) {
    tile.setAttribute('aria-checked', String(tile.dataset.id === s.pattern));
    if (tile.dataset.id === 'solid') tile.querySelector('.swatch').style.background = s.colour;
  }
  $('pattern-description').textContent = current ? current.description : '';
  $('colour-row').hidden = s.pattern !== 'solid';
  setValue($('colour'), s.colour);

  // Now showing
  const shuffling = s.pattern === 'shuffle';
  $('showing').textContent = !s.power ? 'Lights off'
    : shuffling && view.showing ? `Shuffle: ${view.showing}` : (view.showing || '');
  $('next').hidden = !(shuffling && s.power);

  // Sliders and star
  setValue($('brightness'), s.brightness);
  $('brightness-out').textContent = `${s.brightness}%`;
  setValue($('speed'), s.speed);
  $('speed-out').textContent = `${Number(s.speed).toFixed(2).replace(/\.?0+$/, '')}×`;
  for (const b of $('star').children) b.setAttribute('aria-checked', String(b.dataset.id === s.star));

  // Schedule
  const sc = s.schedule;
  $('sched-enabled').checked = sc.enabled;
  $('sched-body').classList.toggle('disabled', !sc.enabled);
  setValue($('sched-on'), sc.on);
  $('sched-on-time').hidden = sc.on !== 'time';
  $('offset-row').hidden = sc.on !== 'sunset';
  $('off-row').hidden = sc.on === 'always';
  setValue($('sched-on-time'), sc.on_time);
  setValue($('sched-offset'), sc.on_offset);
  setValue($('sched-off-time'), sc.off_time);
  if (!sc.enabled) {
    $('sched-summary').textContent = 'Off. The lights stay as you set them.';
  } else if (info.always) {
    $('sched-summary').textContent = 'Always on. The lights come on at startup; the power button still turns them off.';
  } else {
    const how = sc.on === 'sunset' && info.sunset
      ? ` (sunset ${info.sunset}${sc.on_offset ? `, ${sc.on_offset > 0 ? '+' : ''}${sc.on_offset} min` : ''})`
      : '';
    const day = info.day === 'today' ? 'Today' : 'Tomorrow';
    $('sched-summary').textContent = `${day}: on at ${info.on}${how}, off at ${info.off}.`;
  }

  // Settings
  setValue($('shuffle-minutes'), s.shuffle_minutes);
  setValue($('lat'), s.location.lat);
  setValue($('lon'), s.location.lon);
}

// ---------------------------------------------------------------------------
// Live preview of the tree

const tree = { canvas: $('tree'), points: null, w: 0, h: 0 };

function layoutTree() {
  const c = tree.canvas;
  const dpr = window.devicePixelRatio || 1;
  const rect = c.getBoundingClientRect();
  c.width = Math.round(rect.width * dpr);
  c.height = Math.round(rect.height * dpr);
  tree.w = rect.width;
  tree.h = rect.height;
  c.getContext('2d').setTransform(dpr, 0, 0, dpr, 0, 0);

  const n = view ? view.num_pixels : 50;
  const starIndex = view ? view.star_index : 49;
  const body = [];
  for (let i = 0; i < n; i++) if (i !== starIndex) body.push(i);

  const cx = tree.w / 2;
  const top = 46;
  const base = tree.h - 30;
  const halfBase = Math.min(tree.w * 0.36, (base - top) * 0.42);
  const turns = 5;
  tree.points = body.map((index, k) => {
    const f = k / Math.max(1, body.length - 1);          // 0 at the bottom, 1 at the top
    const y = base - f * (base - top - 14);
    const radius = halfBase * (1 - f) * 0.95 + 6;
    const angle = f * turns * 2 * Math.PI;
    return { index, x: cx + radius * Math.sin(angle), y: y + 6 * Math.cos(angle), depth: Math.cos(angle) };
  });
  tree.points.sort((a, b) => a.depth - b.depth);   // draw the back of the tree first
  tree.star = { index: starIndex, x: cx, y: top - 16 };
  tree.outline = { cx, top, base, halfBase };
}

function hexAt(hex, i) {
  return [0, 2, 4].map((o) => parseInt(hex.substr(i * 6 + o, 2), 16) || 0);
}

function drawStar(ctx, x, y, r, fill) {
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const a = -Math.PI / 2 + (i * Math.PI) / 5;
    const rr = i % 2 ? r * 0.45 : r;
    ctx.lineTo(x + rr * Math.cos(a), y + rr * Math.sin(a));
  }
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
}

function drawTree(hex) {
  if (!tree.points) return;
  const ctx = tree.canvas.getContext('2d');
  const { cx, top, base, halfBase } = tree.outline;
  ctx.clearRect(0, 0, tree.w, tree.h);

  // Silhouette and trunk
  ctx.fillStyle = '#5a3a22';
  ctx.fillRect(cx - 9, base + 2, 18, 18);
  ctx.beginPath();
  ctx.moveTo(cx, top - 6);
  ctx.lineTo(cx + halfBase + 12, base + 6);
  ctx.lineTo(cx - halfBase - 12, base + 6);
  ctx.closePath();
  ctx.fillStyle = '#163024';
  ctx.fill();

  for (const p of tree.points) {
    const [r, g, b] = hexAt(hex, p.index);
    const lum = Math.max(r, g, b) / 255;
    const size = 3.2 + 1.3 * (p.depth + 1) / 2;
    const fade = 0.55 + 0.45 * (p.depth + 1) / 2;
    if (lum > 0.02) {
      ctx.globalCompositeOperation = 'lighter';
      const glow = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, size * 4.5);
      glow.addColorStop(0, `rgba(${r},${g},${b},${0.55 * lum * fade})`);
      glow.addColorStop(1, `rgba(${r},${g},${b},0)`);
      ctx.fillStyle = glow;
      ctx.fillRect(p.x - size * 5, p.y - size * 5, size * 10, size * 10);
      ctx.globalCompositeOperation = 'source-over';
    }
    ctx.beginPath();
    ctx.arc(p.x, p.y, size, 0, 2 * Math.PI);
    const k = Math.max(0.25, lum) * fade;
    ctx.fillStyle = lum > 0.02
      ? `rgb(${Math.round(r * fade)},${Math.round(g * fade)},${Math.round(b * fade)})`
      : `rgba(70,90,80,${0.6 * k})`;
    ctx.fill();
  }

  // Star
  const s = tree.star;
  if (s.index !== null && s.index !== undefined) {
    const [r, g, b] = hexAt(hex, s.index);
    const lum = Math.max(r, g, b) / 255;
    if (lum > 0.02) {
      ctx.globalCompositeOperation = 'lighter';
      const glow = ctx.createRadialGradient(s.x, s.y, 0, s.x, s.y, 40);
      glow.addColorStop(0, `rgba(${r},${g},${b},${0.6 * lum})`);
      glow.addColorStop(1, `rgba(${r},${g},${b},0)`);
      ctx.fillStyle = glow;
      ctx.fillRect(s.x - 40, s.y - 40, 80, 80);
      ctx.globalCompositeOperation = 'source-over';
    }
    drawStar(ctx, s.x, s.y, 15, lum > 0.02 ? `rgb(${r},${g},${b})` : '#3a4a42');
  }
}

let frameTimer = null;
async function pollFrame() {
  clearTimeout(frameTimer);
  if (document.hidden) return;
  try {
    const f = await api('/api/frame');
    drawTree(f.pixels);
  } catch (e) {
    /* the state poll reports connection problems */
  }
  frameTimer = setTimeout(pollFrame, 250);
}

// ---------------------------------------------------------------------------
// Wiring up the controls

$('power').addEventListener('click', () => send({ power: !(view && view.settings.power) }));
$('next').addEventListener('click', async () => {
  try { await api('/api/next', {}); setTimeout(refresh, 300); } catch (e) { setStatus(e.message, true); }
});
$('colour').addEventListener('input', (e) => send({ colour: e.target.value }, 150));
$('brightness').addEventListener('input', (e) => send({ brightness: Number(e.target.value) }, 120));
$('speed').addEventListener('input', (e) => send({ speed: Number(e.target.value) }, 120));
$('sched-enabled').addEventListener('change', (e) => send({ schedule: { enabled: e.target.checked } }));
$('sched-on').addEventListener('change', (e) => send({ schedule: { on: e.target.value } }));

function onCommit(id, build) {
  // Number and time fields are sent when they hold a valid value
  $(id).addEventListener('change', (e) => {
    if (!e.target.checkValidity() || e.target.value === '') { render(); return; }
    send(build(e.target.value));
  });
}
onCommit('sched-on-time', (v) => ({ schedule: { on_time: v } }));
onCommit('sched-off-time', (v) => ({ schedule: { off_time: v } }));
onCommit('sched-offset', (v) => ({ schedule: { on_offset: Math.round(Number(v)) } }));
onCommit('shuffle-minutes', (v) => ({ shuffle_minutes: Math.round(Number(v)) }));
onCommit('lat', (v) => ({ location: { lat: Number(v) } }));
onCommit('lon', (v) => ({ location: { lon: Number(v) } }));

window.addEventListener('resize', () => { layoutTree(); });
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) { refresh(); pollFrame(); }
});

(async function start() {
  await refresh();
  layoutTree();
  pollFrame();
  setInterval(() => { if (!document.hidden) refresh(); }, 5000);
})();
