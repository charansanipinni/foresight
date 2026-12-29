// The colony at dusk before a cyclone. Every window is a home: dark until somebody answers.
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
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#191b3a"/><stop offset=".3" stop-color="#43305f"/><stop offset=".47" stop-color="#a5485a"/><stop offset=".58" stop-color="#ee8b4e"/><stop offset=".64" stop-color="#ffc47c"/></linearGradient>
  <linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e58a55"/><stop offset=".12" stop-color="#79506a"/><stop offset=".5" stop-color="#22335c"/></linearGradient>
  <linearGradient id="far" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6b3f66"/><stop offset="1" stop-color="#42305c"/></linearGradient>
  <linearGradient id="hill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34294f"/><stop offset=".45" stop-color="#231f42"/><stop offset="1" stop-color="#141530"/></linearGradient>
  <radialGradient id="lamp"><stop offset="0" stop-color="#ffd98f" stop-opacity=".85"/><stop offset=".35" stop-color="#ffb648" stop-opacity=".32"/><stop offset="1" stop-color="#ff9a2e" stop-opacity="0"/></radialGradient>
  <radialGradient id="flare"><stop offset="0" stop-color="#ff5a6a" stop-opacity=".9"/><stop offset=".4" stop-color="#ff2f48" stop-opacity=".3"/><stop offset="1" stop-color="#ff2f48" stop-opacity="0"/></radialGradient>
  <linearGradient id="wall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5a4776"/><stop offset="1" stop-color="#2c2750"/></linearGradient>
  <filter id="soft"><feGaussianBlur stdDeviation="9"/></filter>
</defs>
<rect x="-600" y="-500" width="2200" height="1500" fill="url(#sky)"/>
<g class="storm"><g fill="none" stroke-linecap="round" filter="url(#soft)">
  <path d="M735 92c-10-34 48-52 86-26 46 32 20 104-50 108-92 6-142-78-92-138 58-70 190-62 236 14 54 90-20 196-150 194" stroke="#f3a37c" stroke-opacity=".34" stroke-width="20"/>
  <path d="M842 84c10 34-48 52-86 26-46-32-20-104 50-108 92-6 142 78 92 138-58 70-190 62-236-14" stroke="#1c1c3c" stroke-opacity=".5" stroke-width="26"/></g></g>
<rect x="-600" y="352" width="2200" height="700" fill="url(#sea)"/>
<g class="glint" stroke="#ffd29a" stroke-linecap="round" stroke-width="2" opacity=".5"><path d="M700 362h70M810 362h30M640 370h46M860 372h90M730 380h30M930 386h50"/></g>
<path d="M-600 360c140-40 210-90 330-86 90 4 130-46 230-50 120-6 160 52 260 62 90 8 150 44 260 74z" fill="url(#far)"/>
<path d="M-600 420C-300 330-120 300 60 302c150 2 190-34 330-22 160 14 230 26 350 30 160 6 330 60 860 90v900H-600z" fill="url(#hill)"/>
<g class="paths" fill="none" stroke="#54457a" stroke-opacity=".55" stroke-width="5" stroke-linecap="round" stroke-dasharray="1 11"><path d="M40 470c170-60 260 20 400-20s220-60 480-10M180 580c140-70 260-20 370-60 90-34 190-30 330 0M430 380c60 60 40 120 70 230"/></g>`;

// Four kinds of small houses, so the colony does not look copied.
const HOUSES = [
  `<path d="M-22 0v-24h44V0z" fill="url(#wall)"/><path d="M-25-24h50v-5h-50z" fill="#6d568c"/><path d="M6-29h12v-9H6z" fill="#1b1a38"/>`,
  `<path d="M-23 0v-20h46V0z" fill="url(#wall)"/><path d="M-30-19L0-40l30 21z" fill="#7b4058"/><path d="M-30-19L0-40v21z" fill="#94506a"/>`,
  `<path d="M-19 0v-37h38V0z" fill="url(#wall)"/><path d="M-22-37h44v-4h-44zM-22-19h44v-2h-44z" fill="#6d568c"/><path d="M-14-41v-8M-4-41v-8M-14-47h10" stroke="#8a72a8" stroke-width="1.6" fill="none"/>`,
  `<path d="M-21 0v-17h42V0z" fill="url(#wall)"/><path d="M-29-14C-20-34 20-34 29-14z" fill="#80604f"/><path d="M-29-14C-20-34-4-32 0-30v16z" fill="#977458"/>`];
const WINDOWS = [[[-15, -18], [5, -18]], [[-15, -14], [5, -14]], [[-13, -33], [3, -33], [-13, -14], [3, -14]], [[-14, -12], [4, -12]]];
const PALM = `<path d="M0 0c3-22 9-38 20-52" fill="none" stroke="#17162f" stroke-width="4" stroke-linecap="round"/><g fill="none" stroke="#1b1b38" stroke-width="4" stroke-linecap="round"><path d="M20-52c12-8 28-4 36 8M20-52c14 0 24 10 26 24M20-52c6-14 22-18 34-12M20-52c-4 12 0 24 8 30M20-52c-8-8-18-8-26 0"/></g>`;
const SHELTER = `<circle class="glow" cy="-18" r="78" fill="url(#lamp)"/><ellipse class="spill" cy="4" rx="56" ry="8"/><path d="M-46 0v-26h92V0z" fill="url(#wall)"/><path d="M-50-26h100v-5H-50zM-14-31L0-43l14 12z" fill="#7d6799"/><path d="M0-43v-17" stroke="#c9bfe0" stroke-width="2"/><path d="M1-60l15 5-15 5z" fill="#ffd27a"/><g class="windows">${[-39, -25, 15, 29].map((x) => `<rect x="${x}" y="-18" width="10" height="9" rx="1"/>`).join("")}</g><path d="M-6 0v-16H6V0z" fill="#1b1a38"/><text class="name" y="19"></text>`;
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
    const first = !this.homes.size, palms = !first ? [] : [[70, 520], [300, 372], [446, 616], [955, 500], [806, 366], [-60, 590]].map(([x, y], i) => ({ palm: true, x, y, i }));
    const things = [...homes.filter((h) => !this.homes.has(h.number)).map((h) => { const [x, y] = at(h); return { h, x, y }; }), ...palms].sort((a, b) => a.y - b.y);
    for (const { h, x, y, palm, i } of things) {
      if (palm) {
        const tree = svg("g", { transform: `translate(${x} ${y}) scale(${.75 + y / 1400})` });
        tree.innerHTML = `<g class="palm" style="--d:${i * -.7}s">${PALM}</g>`;
        this.layer.append(tree);
        continue;
      }
      const kind = (h.number * 7) % 4, size = .82 + (y - 330) / 520;
      const node = svg("g", { class: "house", transform: `translate(${x} ${y})`, "data-status": "waiting" });
      node.innerHTML = `<g transform="scale(${size})"><circle class="glow" cy="-14" r="64" fill="url(#lamp)"/><circle class="ring" cy="-14" r="30"/><ellipse class="spill" cx="0" cy="3" rx="36" ry="7"/>${HOUSES[kind]}
        <g class="windows">${WINDOWS[kind].map(([a, b]) => `<rect x="${a}" y="${b}" width="10" height="9" rx="1"/>`).join("")}</g></g>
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
