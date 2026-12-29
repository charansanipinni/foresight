// A photograph of a colony before a cyclone (AI-made). Every light is a home: dark until somebody answers.
import { el } from "/common.js";

const NS = "http://www.w3.org/2000/svg";
const svg = (tag, attrs = {}, ...kids) => {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...kids);
  return node;
};
const calm = matchMedia("(prefers-reduced-motion: reduce)");
export const at = (p) => [p.x * 9.6 + 20, 235 + p.y * 3.95];  // map position to picture position
const MARK = { safe: "✓", help: "!", silent: "?", moving: "»", staying: "–" };

const SKY = `
<defs>
  <linearGradient id="top" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f1a22"/><stop offset="1" stop-color="#0f1a22" stop-opacity="0"/></linearGradient>
  <radialGradient id="lamp"><stop offset="0" stop-color="#ffd98f" stop-opacity=".85"/><stop offset=".35" stop-color="#ffb648" stop-opacity=".32"/><stop offset="1" stop-color="#ff9a2e" stop-opacity="0"/></radialGradient>
  <radialGradient id="flare"><stop offset="0" stop-color="#ff5a6a" stop-opacity=".9"/><stop offset=".4" stop-color="#ff2f48" stop-opacity=".3"/><stop offset="1" stop-color="#ff2f48" stop-opacity="0"/></radialGradient>
</defs>
<rect x="-1000" y="-1500" width="3000" height="3000" fill="#0f1a22"/>
<image href="/img/aerial.webp" x="-500" y="-355" width="2000" height="1125" preserveAspectRatio="none"/>
<rect x="-1000" y="-357" width="3000" height="140" fill="url(#top)"/>`;

// Each home is a light on the photograph: dark until somebody answers.
const HOUSE = `<rect class="edge" x="-10" y="-24" width="20" height="20" rx="10"/><g class="windows"><rect x="-7" y="-21" width="14" height="14" rx="7"/></g>`;
const SHELTER = `<circle class="glow" cy="-18" r="78" fill="url(#lamp)"/><rect class="edge" x="-15" y="-33" width="30" height="30" rx="8"/><g class="windows"><path d="M-9-7v-11L0-26l9 8v11z"/></g><text class="name" y="16"></text>`;
const VEHICLE = {
  car: `<path d="M-13 0v-7l5-1 4-6H5l6 6 3 2v6z"/>`, auto: `<path d="M-10 0v-15H5l6 8v7z"/>`,
  bike: `<path d="M-10-2l6-7h7l5 7M-2-9l-3-6"/>`, boat: `<path d="M-14-5h28l-6 7H-8zM0-5v-13l9 9z"/>` };

export class Scene {
  constructor(box, { names = false, onHome, view = "0 0 1000 640", fit = "xMidYMax slice" } = {}) {
    this.root = svg("svg", { viewBox: view, preserveAspectRatio: fit, class: "scene-svg", role: "img", "aria-label": "Map of the colony. Each lit window is a home that is safe." });
    this.root.innerHTML = SKY;
    this.trails = svg("g", { class: "trails" });
    this.layer = svg("g");
    this.movers = svg("g");
    this.shelter = svg("g", { class: "house shelter", transform: "translate(92 412)", "data-status": "waiting" });
    if (names) { this.shelter.innerHTML = SHELTER; this.gather(0); this.layer.append(this.shelter); }
    this.root.append(this.trails, this.layer, this.movers);
    this.rain = el("canvas", "rain");
    this.rain.setAttribute("aria-hidden", "true");
    box.append(this.root, this.rain);
    Object.assign(this, { box, names, onHome, homes: new Map(), cars: new Map() });
    this.weather();
  }

  build(homes) {
    const things = homes.filter((h) => !this.homes.has(h.number)).map((h) => { const [x, y] = at(h); return { h, x, y }; }).sort((a, b) => a.y - b.y);
    for (const { h, x, y } of things) {
      const size = .82 + (y - 330) / 520;
      const node = svg("g", { class: "house", transform: `translate(${x} ${y})`, "data-status": "waiting" });
      node.innerHTML = `<g transform="scale(${size})"><circle class="glow" cy="-14" r="64" fill="url(#lamp)"/><circle class="ring" cy="-14" r="30"/>${HOUSE}</g>
        <g class="mark" transform="translate(0 ${-52 * size})"><circle r="12"/><text y="5"></text></g>${this.names ? `<text class="name" y="19"></text>` : ""}`;
      if (this.names) node.querySelector(".name").textContent = h.name.replace(" family", "");
      if (this.onHome) {
        node.setAttribute("tabindex", "0");
        node.setAttribute("role", "button");
        node.onclick = () => this.onHome(h.number);
        node.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); this.onHome(h.number); } };
      }
      this.layer.append(node);
      this.homes.set(h.number, { node, x, y, size });
    }
  }

  players(homes) {
    for (const h of homes) {
      const node = this.homes.get(h.number).node, tag = node.querySelector(".name"), text = h.name.replace(" family", "") + (h.armed ? ` (${h.player || "live"})` : "");
      if (tag && tag.textContent !== text) { tag.textContent = text; node.classList.toggle("live", h.armed); }
    }
  }

  gather(people) {
    this.shelter.dataset.status = people ? "safe" : "waiting";
    this.shelter.querySelector(".name").textContent = people ? `School shelter, ${people} here` : "School shelter";
  }

  show(homes) {
    if (homes.some((h) => !this.homes.has(h.number))) this.build(homes);
    for (const h of homes) {
      const { node } = this.homes.get(h.number);
      if (this.names) this.tries(node, h);
      if (node.dataset.status === h.status) continue;
      node.dataset.status = h.status;
      node.querySelector(".glow").setAttribute("fill", h.status === "help" ? "url(#flare)" : "url(#lamp)");
      node.querySelector(".mark text").textContent = MARK[h.status] ?? "";
      if (this.onHome) node.setAttribute("aria-label", `${h.name}: ${h.status}`);
    }
  }

  // One dot for each call that is ringing or was not answered.
  tries(node, h) {
    const n = h.status === "alarm" || h.status === "silent" ? h.tries ?? 0 : 0;
    if (node.dataset.tries === String(n)) return;
    node.dataset.tries = n;
    node.querySelector(".tries")?.remove();
    if (n < 2) return;
    const dots = svg("g", { class: "tries", transform: "translate(0 31)" });
    for (let i = 0; i < 3; i++) dots.append(svg("circle", { cx: (i - 1) * 9, r: 3, class: i < n ? "on" : "" }));
    node.append(dots);
  }

  // Volunteers are small vehicles. They drive along a lit trail to the home they are going to.
  move(volunteers) {
    for (const v of volunteers) {
      let car = this.cars.get(v.number);
      const here = at(v);
      if (!car) {
        const node = svg("g", { class: "car" });
        node.innerHTML = `<circle class="beam" r="26" cy="-6" fill="url(#lamp)"/><g class="body">${VEHICLE[v.vehicle]}</g><text y="15"></text>`;
        node.querySelector("text").textContent = v.name;
        this.movers.append(node);
        const trail = svg("path", { class: "trail" });
        this.trails.append(trail);
        this.cars.set(v.number, car = { node, trail, x: here[0], y: here[1] });
        node.style.transform = `translate(${here[0]}px, ${here[1]}px)`;
      }
      const sign = `${v.state}${v.home}`;
      if (car.sign === sign) continue;
      car.sign = sign;
      car.node.dataset.state = v.state;
      const goal = v.home ? this.homes.get(v.home) : null;
      cancelAnimationFrame(car.frame);
      if (v.state === "going" && goal) {
        const from = [car.x, car.y], to = [goal.x + 54, goal.y - 14];
        const bend = [(from[0] + to[0]) / 2 + (to[1] - from[1]) * .25, (from[1] + to[1]) / 2 + 26];
        car.trail.setAttribute("d", `M${from}Q${bend} ${to}`);
        car.trail.classList.add("on");
        const long = (24 + v.minutes * 2) * 1000, began = performance.now();
        const step = (now) => {
          const t = calm.matches ? 1 : Math.min(1, (now - began) / long), u = 1 - t;
          car.x = u * u * from[0] + 2 * u * t * bend[0] + t * t * to[0];
          car.y = u * u * from[1] + 2 * u * t * bend[1] + t * t * to[1];
          car.node.style.transform = `translate(${car.x}px, ${car.y}px)`;
          if (t < 1) car.frame = requestAnimationFrame(step);
        };
        car.frame = requestAnimationFrame(step);
      } else {
        car.trail.classList.remove("on");
        if (v.state === "there" && goal) { car.x = goal.x + 54; car.y = goal.y - 14; car.node.style.transform = `translate(${car.x}px, ${car.y}px)`; }
        if (v.state === "free" && !v.home && Math.hypot(car.x - here[0], car.y - here[1]) > 60) { [car.x, car.y] = here; car.node.style.transform = `translate(${car.x}px, ${car.y}px)`; }
      }
    }
  }

  // What somebody just said, over their own house.
  bubble(number, text, ms = 2600) {
    const home = this.homes.get(number);
    if (!home) return;
    const spot = this.root.createSVGPoint();
    [spot.x, spot.y] = [home.x, home.y - 62 * home.size];
    const p = spot.matrixTransform(this.root.getScreenCTM()), box = this.box.getBoundingClientRect();
    const node = el("span", "said-here", text);
    node.style.left = `${Math.min(box.width - 90, Math.max(90, p.x - box.left))}px`;
    node.style.top = `${p.y - box.top}px`;
    this.box.append(node);
    setTimeout(() => node.remove(), ms);
  }

  weather() {
    const g = this.rain.getContext("2d");
    let drops = [], w = 0, h = 0, seen = true, last = 0;
    const size = () => {
      const r = Math.min(devicePixelRatio, 2);
      w = this.box.clientWidth; h = this.box.clientHeight;
      this.rain.width = w * r; this.rain.height = h * r;
      g.setTransform(r, 0, 0, r, 0, 0);
      drops = Array.from({ length: Math.min(150, Math.round(w * h / 7000)) }, () => ({ x: Math.random() * (w + 200), y: Math.random() * h, z: .4 + Math.random() * .6 }));
    };
    new ResizeObserver(size).observe(this.box);
    new IntersectionObserver(([e]) => { seen = e.isIntersecting; }).observe(this.box);
    const draw = (now) => {
      requestAnimationFrame(draw);
      if (!seen || (calm.matches && last)) return;
      const dt = Math.min(50, now - last) / 1000;
      last = now;
      g.clearRect(0, 0, w, h);
      g.lineCap = "round";
      for (const d of drops) {
        d.y += dt * 620 * d.z; d.x -= dt * 210 * d.z;
        if (d.y > h + 20) { d.y = -20; d.x = Math.random() * (w + 200); }
        g.strokeStyle = `rgba(214,220,255,${.2 * d.z})`;
        g.lineWidth = d.z * 1.3;
        g.beginPath(); g.moveTo(d.x, d.y); g.lineTo(d.x + 7 * d.z, d.y - 21 * d.z); g.stroke();
      }
    };
    requestAnimationFrame(draw);
  }
}
