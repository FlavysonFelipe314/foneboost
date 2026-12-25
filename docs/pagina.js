"use strict";
const $ = (id) => document.getElementById(id), root = document.documentElement;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, t) => a + (b - a) * t;
const ease = (t) => t * t * (3 - 2 * t);
const small = matchMedia("(max-width: 900px)");
/** Quanto de uma seção alta já foi rolado, de 0 a 1. */
const progress = (el) => clamp(-el.getBoundingClientRect().top / Math.max(1, el.offsetHeight - innerHeight));

/* ---------- a rolagem é o volume ---------- */
const hero = document.querySelector(".hero"), wave = $("wave"), ctx = wave.getContext("2d");
const budL = $("budL"), budR = $("budR"), shell = $("case"), product = $("product"), intro = $("intro"), louder = $("louder");
let loud = 0, open = 0, pointer = { x: 0.7, y: 0.5 }, shownDb = "";
addEventListener("pointermove", (e) => { pointer = { x: e.clientX / innerWidth, y: e.clientY / innerHeight }; }, { passive: true });

function fit(canvas, context) {
  const r = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * r) || canvas.height !== Math.round(h * r)) {
    canvas.width = Math.round(w * r); canvas.height = Math.round(h * r);
  }
  context.setTransform(r, 0, 0, r, 0, 0);
  return [w, h];
}

/** Onde os fones param: um de cada lado do número, ou acima dele no celular. */
let half = 0, before = 0;
function measure() {
  const probe = $("db"), text = probe.textContent, range = document.createRange();
  probe.textContent = "+12 dB"; range.selectNodeContents(probe);
  half = range.getBoundingClientRect().width / 2; probe.textContent = text;
}
addEventListener("resize", measure); document.fonts.ready.then(measure);

/** Ondas finas que saem dos fones; o miolo fica livre para o texto. */
function drawRings(t, x, y, inner, reach, strength) {
  const [w, h] = fit(wave, ctx), count = 6;
  ctx.clearRect(0, 0, w, h);
  ctx.lineWidth = 1.5;
  for (let i = 0; i < count; i++) {
    const far = ((i + t * 0.35) % count) / count;
    ctx.strokeStyle = `rgba(255,150,105,${(Math.sin(Math.PI * far) * strength).toFixed(3)})`;
    ctx.beginPath(); ctx.arc(x, y, inner + far * reach, 0, Math.PI * 2); ctx.stroke();
  }
}

const part = (p, from, to) => ease(clamp((p - from) / (to - from)));
function heroFrame(t) {
  if (!half) measure();
  loud += (progress(hero) - loud) * (calm ? 1 : 1 - Math.exp(-Math.min(0.1, t - before) * 11));
  before = t;
  const p = loud, phone = small.matches, W = wave.clientWidth, H = wave.clientHeight;
  const size = product.offsetWidth, unit = size / 400;
  // O conjunto vai para o centro, o estojo desce e some, e só então os fones se abrem.
  const go = part(p, 0.06, 0.42), leave = part(p, 0.2, 0.42), spread = part(p, 0.3, 0.58);
  const homeX = product.offsetLeft + (phone ? 0 : size / 2), homeY = product.offsetTop;
  const x = mix(homeX, W / 2, go), y = mix(homeY, H / 2 - (phone ? 130 : 0), go);
  product.style.transform = `translate(calc(-50% + ${x - homeX + (phone ? 0 : size / 2)}px), calc(-50% + ${y - homeY}px))`;
  const peek = mix(100, 30, ease(open)), lift = mix(mix(peek, -30, go), 11, spread);
  const away = mix(mix(-30, 0, Math.max(go, 0)), (phone ? 92 : (half + size * 0.23) / unit) - 78, spread);
  const sway = calm ? 0 : Math.sin(t * 1.3) * 3 * go, tilt = mix(0, 8, spread);
  budL.setAttribute("transform", `translate(${-away} ${lift + sway}) rotate(${-tilt} 122 84)`);
  budR.setAttribute("transform", `translate(${away} ${lift - sway}) rotate(${tilt} 278 84)`);
  shell.setAttribute("transform", `translate(0 ${leave * 90})`);
  shell.setAttribute("opacity", (1 - leave).toFixed(3));
  const out = clamp((p - 0.04) / 0.16);
  intro.style.opacity = 1 - out; intro.style.visibility = out >= 1 ? "hidden" : "visible";
  intro.style.marginTop = `${-out * 50}px`;
  louder.style.opacity = part(p, 0.46, 0.6);
  const db = `+${Math.round(clamp((p - 0.46) / 0.36) * 12)} dB`;
  if (db !== shownDb) $("db").textContent = shownDb = db;
  $("glow").style.transform = `translate(${x}px, ${y}px) scale(${(phone ? 0.6 : 0.85) + 0.45 * part(p, 0.4, 0.9)})`;
  const ring = mix(size * 0.42, phone ? size * 0.5 : half + size * 0.42, spread);
  drawRings(calm ? 0.5 : t, x, y, ring, mix(size * 0.3, W * 0.42, spread), mix(0.22, 0.5, spread));
}

/* ---------- ouça: música gerada e tratada no navegador ---------- */
const BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
const PRESETS = {
  "Neutro": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0], "Mais presença": [0, 0, 0, 0, 1, 2.5, 4, 3, 1, 0],
  "Música": [3, 2.5, 1.5, 0, -1, 0, 1, 2, 2.5, 2], "Graves fortes": [6, 5, 3.5, 1.5, 0, 0, 0, 0, 0.5, 0.5],
  "Voz": [-4, -3, -1, 0, 2, 3.5, 4, 2.5, 0, -1], "Filmes": [3, 3, 1.5, 0, 1, 2, 2.5, 2, 1, 1],
};
const demo = { on: true, boost: 6, preset: "Música", playing: false };
let audio, bus, eq, lift, analyser, noise, timer, step = 0, nextAt = 0;

function build() {
  audio = new (window.AudioContext || window.webkitAudioContext)();
  bus = audio.createGain(); bus.gain.value = 0.16;
  eq = BANDS.map((f) => { const b = audio.createBiquadFilter(); b.type = "peaking"; b.frequency.value = f; b.Q.value = 1.41; return b; });
  lift = audio.createGain();
  const limit = audio.createDynamicsCompressor();
  Object.entries({ threshold: -4, knee: 3, ratio: 20, attack: 0.002, release: 0.18 }).forEach(([k, v]) => { limit[k].value = v; });
  analyser = audio.createAnalyser(); analyser.fftSize = 4096; analyser.smoothingTimeConstant = 0.82;
  [bus, ...eq, lift, limit, analyser, audio.destination].reduce((a, b) => (a.connect(b), b));
  noise = audio.createBuffer(1, audio.sampleRate, audio.sampleRate);
  noise.getChannelData(0).forEach((_, i, d) => { d[i] = Math.random() * 2 - 1; });
  tune();
}

function tune() {
  if (!audio) return;
  const now = audio.currentTime;
  eq.forEach((b, i) => b.gain.setTargetAtTime(demo.on ? PRESETS[demo.preset][i] : 0, now, 0.03));
  lift.gain.setTargetAtTime(demo.on ? 10 ** (demo.boost / 20) : 1, now, 0.03);
}

function voice(type, freq, at, length, level, cutoff) {
  const o = audio.createOscillator(), g = audio.createGain(), f = audio.createBiquadFilter();
  o.type = type; o.frequency.value = freq; f.type = "lowpass"; f.frequency.setValueAtTime(cutoff, at);
  f.frequency.exponentialRampToValueAtTime(Math.max(120, cutoff * 0.3), at + length);
  g.gain.setValueAtTime(0.0001, at); g.gain.exponentialRampToValueAtTime(level, at + 0.012);
  g.gain.exponentialRampToValueAtTime(0.0001, at + length);
  o.connect(f).connect(g).connect(bus); o.start(at); o.stop(at + length + 0.02);
  return o;
}

function hit(at, length, level, freq) {
  const s = audio.createBufferSource(), f = audio.createBiquadFilter(), g = audio.createGain();
  s.buffer = noise; f.type = "highpass"; f.frequency.value = freq;
  g.gain.setValueAtTime(level, at); g.gain.exponentialRampToValueAtTime(0.0001, at + length);
  s.connect(f).connect(g).connect(bus); s.start(at, Math.random() * 0.5, length + 0.02);
}

const hz = (n) => 440 * 2 ** ((n - 69) / 12);
const CHORDS = [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 65]];
const TUNE = [76, 0, 72, 0, 74, 72, 0, 69, 0, 72, 0, 74, 76, 0, 79, 0];
function schedule() {
  const beat = 60 / 104 / 4;
  while (nextAt < audio.currentTime + 0.18) {
    const s = step % 16, chord = CHORDS[Math.floor(step / 16) % 4];
    if (s % 8 === 0 || s === 11) voice("sine", 118, nextAt, 0.28, 0.95, 900).frequency.exponentialRampToValueAtTime(42, nextAt + 0.12);
    if (s % 8 === 4) { hit(nextAt, 0.16, 0.42, 1600); voice("triangle", 190, nextAt, 0.1, 0.3, 1400); }
    if (s % 2 === 0) hit(nextAt, 0.045, 0.17, 7500);
    if ([0, 3, 6, 10, 14].includes(s)) voice("sawtooth", hz(chord[0] - 24), nextAt, beat * 2.4, 0.42, 620);
    if (s === 0 || s === 6) chord.forEach((n) => voice("sawtooth", hz(n), nextAt, beat * 5, 0.075, 2300));
    if (TUNE[s]) voice("triangle", hz(TUNE[s]), nextAt, beat * 2.2, 0.2, 5200);
    nextAt += beat; step++;
  }
}

function say() {
  $("state").textContent = !demo.playing ? "Aperte tocar para começar" : demo.on ? `${demo.preset}, reforço de +${String(demo.boost).replace(".", ",")} dB` : "Som original";
}
$("play").onclick = async () => {
  if (!audio) build();
  demo.playing = !demo.playing;
  $("play").setAttribute("aria-pressed", demo.playing);
  $("play").setAttribute("aria-label", demo.playing ? "Pausar" : "Tocar a música de exemplo");
  if (demo.playing) { await audio.resume(); nextAt = audio.currentTime + 0.06; timer = setInterval(schedule, 40); }
  else { clearInterval(timer); await audio.suspend(); }
  say();
};
const pick = (group, chosen) => group.forEach((b) => b.setAttribute("aria-pressed", b === chosen));
const ab = [...document.querySelectorAll("[data-ab]")];
const setOn = (on) => { demo.on = on; pick(ab, ab.find((b) => (b.dataset.ab === "on") === on)); tune(); say(); };
ab.forEach((b) => { b.onclick = () => setOn(b.dataset.ab === "on"); });
$("boost").oninput = (e) => { demo.boost = +e.target.value; $("boostOut").textContent = `+${e.target.value.replace(".", ",")} dB`; setOn(true); };
const chips = Object.keys(PRESETS).map((name) => {
  const b = document.createElement("button"); b.textContent = name; b.setAttribute("aria-pressed", name === demo.preset);
  b.onclick = () => { demo.preset = name; pick(chips, b); setOn(true); };
  $("chips").append(b); return b;
});
document.addEventListener("visibilitychange", () => { if (document.hidden && demo.playing) $("play").click(); });

const spec = $("spec"), sx = spec.getContext("2d"); let bins; const heights = new Float32Array(72);
function drawSpec(t) {
  const [w, h] = fit(spec, sx), n = heights.length, gap = w / n;
  sx.clearRect(0, 0, w, h);
  if (analyser && demo.playing) analyser.getFloatFrequencyData(bins ||= new Float32Array(analyser.frequencyBinCount));
  for (let i = 0; i < n; i++) {
    let goal = 0.03 + 0.03 * Math.abs(Math.sin(i * 0.3 + (calm ? 0 : t)));
    if (demo.playing && bins) {
      const f = 30 * 600 ** (i / n), at = Math.max(1, Math.round(f / audio.sampleRate * analyser.fftSize));
      goal = clamp((bins[at] + 88 + i * 0.22) / 78, 0.015);
    }
    heights[i] += (goal - heights[i]) * 0.3;
    const size = heights[i] * h * 0.86;
    sx.fillStyle = demo.on ? `rgb(255 ${106 + i} ${43 + i})` : "#8b8890";
    sx.beginPath(); sx.roundRect(i * gap + 2, h - size, gap - 4, size + 6, 5); sx.fill();
  }
}

/* ---------- telas do app ---------- */
const steps = [...document.querySelectorAll(".steps article")], shots = [...document.querySelectorAll(".tilt img")];
function showcase() {
  let best = 0, far = Infinity;
  steps.forEach((s, i) => { const r = s.getBoundingClientRect(), d = Math.abs(r.top + r.height / 2 - innerHeight / 2); if (d < far) { far = d; best = i; } });
  steps.forEach((s, i) => s.classList.toggle("on", i === best));
  shots.forEach((s, i) => s.classList.toggle("on", i === best));
  if (!calm) { $("tilt").style.setProperty("--ry", `${mix(-13, 1, pointer.x)}deg`); $("tilt").style.setProperty("--rx", `${mix(5, -3, pointer.y)}deg`); }
}

/* ---------- a fita da IA ---------- */
const SCENES = [
  { n: 46, what: "Uma música", why: "Só música, com 4 minutos", out: "Perfil Música", f: (i) => 0.35 + 0.6 * Math.abs(Math.sin(i * 0.8)) * Math.abs(Math.sin(i * 0.13 + 1)) },
  { n: 12, what: "Silêncio", why: "Nada tocando", out: "Som neutro, na hora", f: () => 0.03 },
  { n: 46, what: "Uma aula", why: "Só fala, e o título diz “aula”", out: "Perfil Voz, com limpeza de ruído", f: (i) => (i % 9 < 6 ? 0.18 + 0.4 * Math.abs(Math.sin(i * 1.9)) : 0.05) },
  { n: 46, what: "Um episódio de série", why: "Fala e trilha, com 48 minutos", out: "Perfil Filmes, sem mexer nas vozes", f: (i) => 0.14 + 0.25 * Math.abs(Math.sin(i * 1.7)) + (i > 28 ? 0.5 * Math.abs(Math.sin(i * 0.4)) : 0) },
  { n: 46, what: "Um jogo no navegador", why: "Tem som, mas nenhum vídeo tocando", out: "Perfil Jogos", f: (i) => (i % 11 === 0 ? 0.95 : 0.12 + 0.2 * Math.abs(Math.sin(i * 2.3))) },
];
const reel = $("reel"), segs = SCENES.map((s) => {
  const d = document.createElement("div"); d.className = "seg";
  for (let i = 0; i < s.n; i++) { const b = document.createElement("i"); b.style.height = `${(s.f(i) * 100).toFixed(1)}%`; d.append(b); }
  reel.append(d); return d;
});
let scene = -1;
function tape() {
  const p = clamp(progress(document.querySelector(".ai")), 0, 0.999), x = reel.offsetWidth * mix(0.03, 0.97, p);
  reel.style.transform = `translateX(${-x}px)`;
  const now = Math.max(0, segs.findIndex((s) => x < s.offsetLeft + s.offsetWidth));
  if (now === scene) return;
  scene = now; segs.forEach((s, i) => s.classList.toggle("on", i === now));
  $("vWhat").textContent = SCENES[now].what; $("vWhy").textContent = SCENES[now].why; $("vDo").textContent = SCENES[now].out;
}

/* ---------- frase, faixa de fones e números ---------- */
const sayBox = $("say");
sayBox.innerHTML = sayBox.textContent.split(" ").map((w) => `<span>${w}</span>`).join(" ");
const words = [...sayBox.children], belt = document.querySelector(".run");
function rest() {
  const r = sayBox.getBoundingClientRect(), p = calm ? 1 : clamp((innerHeight * 0.85 - r.top) / (innerHeight * 0.45 + r.height));
  words.forEach((w, i) => w.classList.toggle("on", i < p * words.length + 0.01));
  const b = belt.getBoundingClientRect();
  if (b.top < innerHeight && b.bottom > 0) belt.style.setProperty("--belt", `${-clamp((innerHeight - b.top) / (innerHeight + b.height)) * (belt.scrollWidth - innerWidth) * 0.7}px`);
}

/* ---------- um só relógio para tudo ---------- */
const seen = new Set(), watch = new IntersectionObserver((list) => list.forEach((e) => (e.isIntersecting ? seen.add(e.target) : seen.delete(e.target))), { rootMargin: "80px" });
const parts = [[hero, heroFrame], [document.querySelector(".demo"), drawSpec], [document.querySelector(".show"), showcase], [document.querySelector(".ai"), tape], [document.querySelector(".fit"), rest], [document.querySelector(".priv"), rest]];
parts.forEach(([el]) => watch.observe(el));
const began = performance.now();
function frame(now) {
  const t = now / 1000;
  open = calm ? 1 : clamp((now - began - 250) / 1100);
  $("nav").classList.toggle("solid", scrollY > hero.offsetHeight - innerHeight * 0.6);
  parts.forEach(([el, draw]) => { if (seen.has(el)) draw(t); });
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
