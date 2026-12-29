// One call, told by a wall of windows. Scrolling moves the call forward.
import { $, el } from "/common.js";

const beats = [
  { who: "Foresight", said: "Hello Lakshmi. This is a drill. Are you safe?", did: "It rings and asks", how: "In Telugu or English, on any kind of phone.", wall: "agent" },
  { who: "Lakshmi", said: "No… I can't breathe properly.", did: "It listens", how: "She used her own words. AI turns them into one fact: breathing trouble.", wall: "you" },
  { who: "Foresight", said: "Stay with me. I'm finding someone now.", did: "It decides by fixed rules", how: "Breathing trouble goes first. She needs a car, so a nearer bike is passed over.", wall: "!" },
  { who: "Foresight", said: "Anitha is coming by car. About 4 minutes.", did: "It acts", how: "Anitha said yes on her phone. If she drops out, the next car is asked.", wall: "4 MIN" },
  { who: "Anitha, at the door", said: "I'm with her. She is okay.", did: "Only now, the light", how: "A person confirmed it, so the officer sees Lakshmi's home lit.", wall: "SAFE" },
];
const FONT = { S: "01111 10000 10000 01110 00001 00001 11110", A: "01110 10001 10001 11111 10001 10001 10001", F: "11111 10000 10000 11110 10000 10000 10000", E: "11111 10000 10000 11110 10000 10000 11111",
  M: "10001 11011 10101 10101 10001 10001 10001", I: "111 010 010 010 010 010 111", N: "10001 11001 10101 10011 10001 10001 10001", 4: "00010 00110 01010 10010 11111 00010 00010", "!": "11 11 11 11 11 00 11", " ": "0 0 0 0 0 0 0" };
const COLOR = { agent: [255, 210, 122], you: [150, 205, 255], "!": [255, 88, 106], "4 MIN": [255, 184, 72], SAFE: [255, 226, 160] };
const section = $("onecall"), canvas = $("wall"), g = canvas.getContext("2d"), box = $("beat");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let ROWS = 13, cols = 0, heat, word = new Set(), at = -1, seen = false, color = [...COLOR.agent];

for (const b of beats) $("ticks").append(el("li", "", b.did));

function write(text) {
  word = new Set();
  if (!(text[0] in FONT) || text === "agent") return;
  const glyphs = [...text].map((c) => FONT[c].split(" ")), wide = glyphs.reduce((n, a) => n + a[0].length + 1, -1);
  let x = Math.floor((cols - wide) / 2);
  for (const a of glyphs) { a.forEach((row, y) => [...row].forEach((bit, i) => { if (bit === "1") word.add((y + (ROWS - 7) / 2) * cols + x + i); })); x += a[0].length + 1; }
}
function size() {
  const r = Math.min(devicePixelRatio, 2), w = canvas.clientWidth, h = Math.max(40, canvas.clientHeight);
  canvas.width = w * r; canvas.height = h * r; g.setTransform(r, 0, 0, r, 0, 0);
  ROWS = 13;
  cols = Math.min(121, Math.max(25, Math.round(w / (h / ROWS) * 1.12))); if (cols % 2 === 0) cols += 1;
  ROWS = Math.max(13, Math.round(h / (w / cols) / 1.12)); if (ROWS % 2 === 0) ROWS += 1;  // near-square windows on a tall phone
  heat = new Float32Array(cols * ROWS);
  if (at >= 0) write(beats[at].wall);
}
function show(n) {
  if (n === at) return;
  at = n;
  const b = beats[n], said = el("div", "said"), did = el("div", "did");
  said.append(el("span", "", b.who), el("p", "", b.said)); did.append(el("b", "", b.did), el("p", "", b.how));
  box.replaceChildren(said, did); box.dataset.who = b.wall === "you" ? "you" : "";
  [...$("ticks").children].forEach((li, i) => li.classList.toggle("on", i <= n));
  write(b.wall);
}
function scroll() {
  const r = section.getBoundingClientRect(), far = -r.top / (r.height - innerHeight);
  show(Math.max(0, Math.min(beats.length - 1, Math.floor(far * beats.length))));
}
function draw(now) {
  if (!seen) return;
  requestAnimationFrame(draw);
  const w = canvas.clientWidth, h = canvas.clientHeight, cw = w / cols, ch = h / ROWS, wall = beats[at].wall, t = calm ? 0 : now / 1000;
  const talks = wall === "agent" || wall === "you";
  COLOR[wall].forEach((c, i) => { color[i] += (c - color[i]) * .12; });
  g.clearRect(0, 0, w, h);
  for (let x = 0; x < cols; x++) {
    const near = (x - cols / 2) / cols;
    // a made-up voice: slow phrases times quick syllables, tall in the middle
    const tall = Math.max(0, .35 + .65 * Math.sin(t * 1.7 + x * .09)) * (.45 + .55 * Math.abs(Math.sin(t * 5.3 + x * .62) * Math.cos(t * 3.1 - x * .27))) * Math.exp(-near * near * 9);
    for (let y = 0; y < ROWS; y++) {
      const i = y * cols + x, far = Math.abs(y - (ROWS - 1) / 2) / (ROWS / 2);
      const home = ((x * 37 + y * 91) % 23 === 0) ? .2 : 0;  // a few homes are already lit, faintly
      const goal = talks ? Math.max(home, Math.min(1, (tall * 1.25 - far) * 4)) : word.has(i) ? (wall === "!" && !calm ? .72 + .28 * Math.sin(t * 6) : 1) : wall === "SAFE" ? home + .13 : home;
      heat[i] += (goal - heat[i]) * (goal > heat[i] ? .2 : .09);
      const v = Math.max(0, heat[i]);
      g.fillStyle = `rgba(${color[0] | 0},${color[1] | 0},${color[2] | 0},${.055 + v * .945})`;
      if (v > .55) { g.shadowColor = `rgba(${color[0] | 0},${color[1] | 0},${color[2] | 0},.8)`; g.shadowBlur = 20 * v; } else g.shadowBlur = 0;
      g.beginPath(); g.roundRect(x * cw + cw * .19, y * ch + ch * .14, cw * .62, ch * .72, 3); g.fill();
    }
  }
  g.shadowBlur = 0;
}
size(); scroll();
addEventListener("resize", size); addEventListener("scroll", scroll, { passive: true });
new IntersectionObserver(([e]) => { const was = seen; seen = e.isIntersecting; if (seen && !was) requestAnimationFrame(draw); }).observe(section);
