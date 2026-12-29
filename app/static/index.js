import { $, el, post } from "/common.js";
import { lampOn, ring, alarm } from "/sounds.js";
import { startDrill, stopDrill, look, homes, show, running } from "/drill.js";

const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const laptop = ["localhost", "127.0.0.1"].includes(location.hostname);  // the team's laptop runs the real drill, with the officer screen
const starts = [...document.querySelectorAll("[data-start]")];

for (const b of starts) b.onclick = async () => {
  if (!laptop) return startDrill({ calm, sound: { lampOn, ring, alarm } });
  for (const s of starts) s.disabled = true;
  try { location.href = `/officer/${(await post("/api/drills")).key}`; }
  catch (error) { for (const s of starts) s.disabled = false; b.textContent = error.message; }
};
$("stop").onclick = stopDrill;
addEventListener("keydown", (e) => { if (e.key === "Escape" && running()) stopDrill(); });
addEventListener("pageshow", () => { for (const s of starts) s.disabled = false; });
if (["#drill-now", "#try"].includes(location.hash) && !laptop) startDrill({ calm, sound: null });

// ---------- everything that follows the scroll
const clamp = (v) => Math.max(0, Math.min(1, v)), ease = (v) => v * v * (3 - 2 * v), part = (v, a, b) => clamp((v - a) / (b - a));
const far = (node) => { const r = node.getBoundingClientRect(); return clamp(-r.top / Math.max(1, r.height - innerHeight)); };
const near = (node) => { const r = node.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0; };
const hero = document.querySelector(".hero"), story = $("call"), silence = $("silence"), storm = document.querySelector(".storm"), screen = $("screen");
const figures = [...story.querySelectorAll("figure")], lines = [...$("beats").children], steps = [...$("steps").children];
const order = [4, 1, 7, 9, 2, 6, 0, 10, 5, 3, 8, 11];
let beat = 0;

function hold(t, i, n) {  // 1 while scene i is on, with a short fade at each end
  const a = i / n, b = (i + 1) / n, f = .22 / n;
  return Math.min(i ? part(t, a - f, a + f) : 1, i < n - 1 ? 1 - part(t, b - f, b + f) : 1);
}
function frame() {
  document.querySelector(".top").classList.toggle("solid", scrollY > innerHeight * .7);
  $("dock").classList.toggle("on", scrollY > innerHeight * .7 && !near(document.querySelector(".end")) && !near(document.querySelector(".phone-call")));
  if (near(hero) && !running()) {
    const t = far(hero), tall = innerWidth < innerHeight;
    look(tall ? .22 + .5 * ease(part(t, .1, 1)) : .5, .5 + .3 * t, 1 + (calm ? 0 : .24) * ease(t), .5);
    $("words").style.opacity = 1 - part(t, .12, .34); $("words").style.visibility = t > .34 ? "hidden" : "";
    $("lit-line").style.opacity = part(t, .4, .52);
    const lit = Math.round(part(t, .3, .88) * 12);
    order.forEach((n, i) => show(n, i < lit ? "safe" : ""));
  }
  if (storm && near(storm)) { const t = far(storm); storm.querySelector("img").style.transform = calm ? "" : innerWidth < innerHeight ? `scale(${1.3 - .28 * t})` : `scale(${1.45 - .25 * t}) rotate(${-5 * t}deg)`; }
  if (near(story)) {
    const t = far(story), n = lines.length;
    beat = Math.min(n - 1, Math.floor(t * n));
    figures.forEach((f, i) => { const v = hold(t, i, n), own = part(t, i / n, (i + 1) / n); f.style.opacity = i === 0 ? 1 : i / n - .06 < t ? part(t, i / n - .055, i / n + .055) : 0;
      if (v > 0 && !calm) f.firstElementChild.style.transform = i < 2 ? `scale(${1.02 + .16 * (i + own)})` : i === 2 ? `scale(${1 + .3 * own})` : `scale(${1.14 - .12 * own})`; f.firstElementChild.style.transformOrigin = i < 2 ? "72% 38%" : i === 2 ? "66% 66%" : "66% 45%"; });
    lines.forEach((l, i) => { const v = hold(t, i, n); l.style.opacity = v ** 3; l.style.visibility = v ? "" : "hidden"; });
  }
  if (near(silence)) {
    const t = far(silence) * steps.length;
    steps.forEach((s, i) => { s.style.setProperty("--p", clamp(t - i)); s.classList.toggle("on", t >= i && t < i + 1 || i === steps.length - 1 && t >= i); });
    $("house").classList.toggle("on", t >= 3);
  }
  if (near(screen) && !calm) { const r = screen.parentElement.getBoundingClientRect(), t = ease(part(innerHeight - r.top, 0, innerHeight * .75)); screen.style.transform = `rotateX(${34 * (1 - t)}deg) scale(${.86 + .14 * t})`; }
}
let queued = false;
const queue = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; frame(); }); } };
addEventListener("scroll", queue, { passive: true });

new IntersectionObserver(([e], me) => { if (e.isIntersecting) { e.target.classList.add("on"); me.disconnect(); } }, { threshold: .35 }).observe($("zone-map"));

// One house from the same picture, seen close.
function house() {
  const box = $("house"), img = box.querySelector("img"), [cx, cy] = [545, 662], s = Math.max(box.clientWidth / 235, box.clientHeight / 260);
  Object.assign(img.style, { width: `${1600 * s}px`, left: `${box.clientWidth / 2 - cx * s}px`, top: `${box.clientHeight / 2 - cy * s}px` });
  for (const u of box.querySelectorAll("u")) u.remove();
  for (const [x, y, w, h] of homes[3].windows) { const u = el("u"); Object.assign(u.style, { left: `${box.clientWidth / 2 + (x - cx) * s}px`, top: `${box.clientHeight / 2 + (y - cy) * s}px`, width: `${w * s}px`, height: `${h * s}px` }); img.after(u); }
}
addEventListener("resize", () => { house(); size(); queue(); });
house();

// ---------- rain, far lightning, and the line that moves while someone speaks
const rain = $("rain"), g = rain.getContext("2d"), voice = $("voice"), v = voice.getContext("2d");
let drops = [], W = 0, H = 0, flash = 4;
function size() {
  const r = Math.min(devicePixelRatio, 1.5);
  W = rain.clientWidth; H = rain.clientHeight; rain.width = W * r; rain.height = H * r; g.setTransform(r, 0, 0, r, 0, 0);
  voice.width = voice.clientWidth * r; voice.height = voice.clientHeight * r; v.setTransform(r, 0, 0, r, 0, 0);
  drops = Array.from({ length: Math.min(420, W * H / 3400) }, () => { const z = Math.random() ** 2; return { x: Math.random() * W * 1.3, y: Math.random() * H, z, l: 9 + 34 * z, s: 620 + 1100 * z }; });
}
size();
let last = performance.now();
function tick(now) {
  requestAnimationFrame(tick);
  const dt = Math.min(.05, (now - last) / 1000); last = now;
  if (near(hero)) {
    g.clearRect(0, 0, W, H); g.strokeStyle = "#cfe2ec";
    for (const d of drops) {
      d.y += d.s * dt; d.x -= d.s * .2 * dt; if (d.y > H) { d.y = -d.l; d.x = Math.random() * W * 1.3; }
      g.globalAlpha = .08 + .2 * d.z; g.lineWidth = .6 + .9 * d.z; g.beginPath(); g.moveTo(d.x, d.y); g.lineTo(d.x + d.l * .2, d.y - d.l); g.stroke();
    }
    flash -= dt; if (flash < 0) { flash = 7 + Math.random() * 8; $("flash").animate([{ opacity: 0 }, { opacity: .55 }, { opacity: .12 }, { opacity: .38 }, { opacity: 0 }], { duration: 620 }); }
  }
  if (near(story)) {
    const w = voice.clientWidth, h = voice.clientHeight, t = now / 1000, n = 46, on = [1, 1, .9, .7][beat];
    v.clearRect(0, 0, w, h); v.fillStyle = beat === 1 ? "#a8d8ef" : "#ffc36a";
    for (let i = 0; i < n; i++) { const a = Math.abs(Math.sin(t * 5.1 + i * .55) * Math.cos(t * 2.7 - i * .23)) * (.4 + .6 * Math.abs(Math.sin(t * 1.3 + i * .08))) * Math.sin(Math.PI * (i + .5) / n) * on, y = Math.max(3, a * h); v.fillRect(i * w / n, (h - y) / 2, 3, y); }
  }
}
if (calm) { $("rain").remove(); $("voice").remove(); } else requestAnimationFrame(tick);
frame();
addEventListener("load", frame);

// The free server sleeps when nobody visits. Wake it now, so it is ready when they want to talk.
if (location.hostname.endsWith("vercel.app")) import("/live.js").then(({ LIVE }) => { for (const u of [LIVE].flat()) new Image().src = `${u}/icon.png?${Date.now()}`; }).catch(() => {});
