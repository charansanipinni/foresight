import { $, connect, el, post, Voice } from "/common.js";
import { Scene } from "/scene.js";
import { lampOn, wake } from "/sounds.js";

const key = location.pathname.split("/").pop();
let view = null, open = 0, talked = new Map(), sound = false;
const card = $("card");
const scene = new Scene($("scene"), { names: true, view: "0 170 1000 600", fit: "xMidYMax meet", onHome: (n) => { open = n; drawHome(); card.showModal(); } });
const call = async (path, body, method) => { try { await post(`/api/drills/${key}${path}`, body, method); return true; } catch (error) { $("where").textContent = error.message; } };
const STATUS = { waiting: "Not asked yet", alarm: "Alarm sounding", asking: "Talking now", moving: "Going to the shelter", staying: "Staying home", safe: "Safe", help: "Needs help", silent: "Not reached" };
const plural = (n, word) => `${n} ${n === 1 ? word : `${word}s`}`;
const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

$("start").onclick = async () => { wake(); sound = true; $("start").disabled = true; await call("/start", { gap: Number($("gap-s").value) }); $("start").disabled = false; };
try { $("gap-s").value = localStorage.gap ?? "60"; } catch { /* private window */ }
$("gap-s").onchange = () => { try { localStorage.gap = $("gap-s").value; } catch { /* private window */ } };
let callsAt = 0;
setInterval(() => {
  const left = Math.max(0, Math.ceil((callsAt - Date.now()) / 1000));
  if (callsAt && $("left")) $("left").textContent = clock(left);
}, 250);
$("drop").onclick = () => call("/drop");
$("net").onclick = () => call("/network", { cut: !view.cut });
$("print").onclick = () => print();
$("delete").onclick = () => {
  const yes = plain("Delete it", "warn", async () => { if (await call("", null, "DELETE")) location.href = "/"; });
  sheet("Delete this drill?", [el("p", "", "Every answer and the list will be erased from this computer. The phones will disconnect. This can't be undone."), actions(yes, plain("Keep it", "", () => card.close()))]);
};
card.onclose = () => { open = 0; };
card.onclick = (e) => { if (e.target === card) card.close(); };

function plain(text, kind, press) { const b = el("button", `plain ${kind}`, text); b.onclick = press; return b; }
function actions(...buttons) { const box = el("div", "act"); box.append(...buttons); return box; }
function sheet(title, nodes) {
  const x = el("button", "x", "×");
  x.setAttribute("aria-label", "Close");
  x.onclick = () => card.close();
  card.replaceChildren(x, el("h2", "", title), ...nodes);
  if (!card.open) card.showModal();
}

// ---------- ask out loud, hear it from the live list
let micLang = "en", asked = 0;
const ear = new Voice({
  send: (wav) => fetchAnswer(`/ask/audio?lang=${micLang}`, wav),
  onChange: (state) => { $("mic").dataset.state = state; if (state === "listening") reply("Listening. Just ask."); if (state === "sending") reply("One moment"); },
  onError: (text) => reply(text),
});
const reply = (text, quiet = true) => { $("reply").hidden = false; $("reply").classList.toggle("wait", quiet); $("reply").textContent = text; };
async function fetchAnswer(path, body) {
  const said = await post(`/api/drills/${key}${path}`, body);
  $("question").value = said.question;
  reply(said.text, false);
  asked = view.log.length;
  if (said.english !== said.text) $("reply").append(el("small", "", said.english));
  ear.say({ text: said.text, lang: said.lang, audio: said.audio });
}
async function ask(text) {
  if (!text.trim()) return $("question").focus();
  ear.unlock(); ear.hushAll();
  $("question").value = text;
  reply("One moment");
  try { await fetchAnswer("/ask", { text }); } catch (error) { reply(error.message); }
}
$("ask-form").onsubmit = (e) => { e.preventDefault(); ask($("question").value); };
for (const b of document.querySelectorAll("[data-ask]")) b.onclick = () => ask(b.dataset.ask);
$("ask-lang").onclick = () => { micLang = micLang === "en" ? "te" : "en"; $("ask-lang").textContent = `Mic: ${micLang === "en" ? "English" : "తెలుగు"}`; };
$("mic").onclick = async () => { if (ear.state === "speaking") { ear.hushAll(); return; } await ear.toggle(); ear.handsFree = false; };

// ---------- people who will not leave: one answer reaches every home with the same reason
function drawStaying() {
  const groups = Object.entries(view.reasons).map(([reason, title]) => ({ reason, title, homes: view.homes.filter((h) => h.status === "staying" && h.reason === reason).map((h) => ({ number: h.number, name: h.name, words: h.words, final: h.final, told: Boolean(h.asking) })) })).filter((g) => g.homes.length);
  $("stay-box").hidden = !groups.length;
  $("stay-box").firstChild.textContent = groups.some((g) => g.homes.some((h) => !h.final && !h.told)) ? "Staying home, waiting for your answer" : "Staying home";
  if ($("staying").contains(document.activeElement) && document.activeElement.value) return;  // do not wipe what is being typed
  fill("staying", groups, ({ reason, title, homes }) => {
    const box = el("section", "stay"), open = homes.filter((h) => !h.final && !h.told);
    box.append(el("h3", "", `${title}, ${plural(homes.length, "home")}`));
    for (const h of homes) {
      const q = el("button", "quote"); q.append(`“${h.words}”`, el("small", "", h.final ? `${h.name}, still staying after your answer` : h.told ? `${h.name}, hearing your answer now` : h.name));
      q.onclick = () => { open_(h.number); };
      box.append(q);
    }
    if (!open.length) return box;
    const send = async (body, b) => { b.disabled = true; if (!await call("/answer", { reason, ...body })) b.disabled = false; };
    (view.answers[reason] ?? []).forEach((text, option) => { const b = el("button", "promise", text); b.onclick = () => send({ option }, b); box.append(b); });
    const own = el("form", "own"), input = el("input"), go = el("button", "", "Tell them");
    input.placeholder = "Or type your own answer"; input.maxLength = 300; input.setAttribute("aria-label", `Your answer about: ${title}`);
    own.append(input, go);
    own.onsubmit = (e) => { e.preventDefault(); if (input.value.trim()) { const text = input.value; input.value = ""; send({ text }, go); } };
    box.append(own);
    return box;
  }, "");
}
const open_ = (n) => { open = n; drawHome(); card.showModal(); };

$("join").onclick = () => {
  const box = el("div", "joins"), local = ["localhost", "127.0.0.1"].includes(location.hostname);
  const pick = [...view.homes.filter((h) => [1, 2, 4, 6].includes(h.number)), ...view.volunteers.filter((v) => v.number === 5)];
  const kin = view.homes.find((h) => h.family);
  if (kin) pick.splice(1, 0, { token: kin.family_token, name: kin.family.split(",")[0].replace("daughter ", ""), kin: kin.name });
  for (const p of pick) {
    const page = p.kin ? "family" : p.vehicle ? "volunteer" : p.line === "keypad" ? "keypad" : "home", a = el("a");
    a.href = `/${page}/${p.token}`; a.target = "_blank"; a.rel = "noopener";
    const img = el("img"); img.src = `/api/person/${p.token}/qr.svg`; img.alt = `QR code for ${p.name}`;
    a.append(img, p.name, el("small", "", p.kin ? `${p.kin}'s daughter, watches only` : p.vehicle ? `Volunteer, ${p.vehicle}` : p.line === "keypad" ? "Keypad phone, on screen" : "Home mode"));
    box.append(a);
  }
  const invite = el("div", "invite"), qr = el("img"), words = el("div"), link = el("a", "lamp", "Talk on this computer"), code = el("p", "room"), where = el("p");
  qr.src = `/api/join/${view.join}/qr.svg`; qr.alt = "QR code for friends to join";
  link.href = `/join/${view.join}`; link.target = "_blank"; link.rel = "noopener";
  words.append(el("b", "", "Answer the call yourself"), link, el("p", "", "Or scan the picture with a phone."), code, where);
  const ask = () => fetch(`/api/drills/${key}/invite`).then((r) => r.json()).then(({ room, link: open, ready }) => {
    code.replaceChildren("Code ", el("strong", "", room)); where.replaceChildren();
    if (!ready) {  // a new address takes a minute or two before phones can open it
      where.textContent = "The friends' link is still opening. Scan when this line changes.";
      return setTimeout(() => qr.isConnected && ask(), 4000);
    }
    if (open) { where.append("Or open ", el("strong", "", `${open.replace("https://", "")}/play`), " and type the code."); qr.src += "?again"; }
    else where.textContent = local ? "The friends' link is off, so phones can't scan this yet. Close Foresight and open start-phones.bat." : "One code for everybody. Each friend gets their own call.";
  }).catch(() => {});
  ask();
  invite.append(qr, words);
  sheet("Talk to Foresight", [el("p", "none", "1. Open the call page and pick a home. 2. Come back to this tab and press Start the check. 3. Answer in the call tab and speak."), invite, el("p", "none", "Other screens. Everyone you don't play answers from a script."), box]);
};

function drawHome() {
  const h = view.homes[open - 1], talk = el("ul", "talk");
  for (const s of h.lines) {
    const li = el("li");
    li.append(el("b", "", s.who), s.text);
    if (s.english && s.english !== s.text) li.append(el("small", "", s.english));
    talk.append(li);
  }
  const names = [h.neighbour, h.second].filter(Boolean).map((n) => view.homes[n - 1]);
  const trust = el("ol", "trust");
  for (const n of names) { const li = el("li", "", n.name); li.append(el("small", "", h.asked.includes(n.number) ? "Asked about them" : "Not asked")); trust.append(li); }
  const line = { home: "Home mode", keypad: "Keypad phone", none: `No phone, asked through ${view.homes[h.neighbour - 1].name}` }[h.line];
  sheet(h.name, [
    el("p", "", `${STATUS[h.status]}${h.what ? `: ${h.what.toLowerCase()}, urgency ${h.urgency} of 100` : ""}. ${h.note}`),
    el("p", "none", [`Home ${h.number}`, plural(h.people, "person").replace("persons", "people"), h.care, h.supplies, h.low ? "Sea water can reach this house" : "", h.family ? `Family update goes to ${h.family}` : "", line].filter(Boolean).join(". ") + "."),
    ...(names.length ? [el("h3", "", "Neighbours they named"), trust] : []), ...(h.source ? [el("p", "none", `${h.source}.`)] : []),
    ...(view.began && h.line !== "none" ? [actions(plain(h.armed ? `Call ${h.player || h.name} again` : "Call this home again", "", () => { call(`/call/${h.number}`); card.close(); }))] : []),
    ...(view.began ? [actions(plain("Mark safe", "", () => { call(`/home/${h.number}`, { status: "safe" }); card.close(); }), plain("Mark needs help", "warn", () => { call(`/home/${h.number}`, { status: "help" }); card.close(); }))] : []), talk]);
}

function caseOf(h) {
  const b = el("button", `case${h.need && h.need !== "door" ? "" : " ask"}`);
  b.append(el("i", "", h.need ? String(h.urgency) : h.status === "silent" ? "?" : "…"), el("b", "", h.name), el("span", "", h.what || (h.status === "alarm" && h.tries > 1 ? `Calling again, ${h.tries} of ${view.calls}` : STATUS[h.status])), el("small", "", h.note || h.care));
  b.onclick = () => { open = h.number; drawHome(); };
  return b;
}
// Only touch a list when it changed, so rows do not blink.
function fill(id, items, make, empty) {
  const box = $(id), mark = JSON.stringify(items);
  if (box.dataset.mark === mark) return;
  box.dataset.mark = mark;
  box.replaceChildren(...(items.length ? items.map(make) : [el("p", "none", empty)]));
}

// Which part of the colony is worst hit. Decided by fixed rules on the server, from the answers so far.
const RANK = ["red", "orange", "green"], LEVELS = { red: "Red", orange: "Orange", green: "Green" };
function drawAreas() {
  const areas = (view.areas ?? []).filter((a) => LEVELS[a.level]).map(({ name, level, why, worst }) => ({ name, level, why, worst })).sort((a, b) => b.worst - a.worst || RANK.indexOf(a.level) - RANK.indexOf(b.level));
  $("area-box").hidden = !areas.length;
  fill("areas", areas, (a) => { const li = el("li", a.level); li.append(el("i", "", LEVELS[a.level]), el("b", "", a.name), el("span", "", a.why)); if (a.worst) li.append(el("em", "", "Worst hit")); return li; }, "");
}

function draw() {
  const { homes, volunteers, began, ended, log, said } = view;
  scene.show(homes); scene.zones(view.areas); drawAreas(); scene.players(homes); scene.move(volunteers);
  const count = (...s) => homes.filter((h) => s.includes(h.status)).length;
  const safe = count("safe"), help = count("help"), moving = count("moving"), stay = count("staying"), rest = homes.length - safe - help - moving - stay;
  scene.gather(homes.filter((h) => h.sheltered && h.status === "safe").reduce((n, h) => n + h.people, 0));
  $("mic").hidden = $("ask-lang").hidden = !view.voice;
  drawStaying();
  if (asked && log.length > asked) { asked = 0; $("reply").append(el("small", "", "Things have changed since this answer. Ask again.")); }
  $("tally").replaceChildren(...[["safe", safe, "safe"], ["help", help, help === 1 ? "needs help" : "need help"], ...(moving ? [["moving", moving, "on the way"]] : []), ...(stay ? [["stay", stay, "staying home"]] : []), ["rest", rest, began ? "still asking" : "homes to ask"]].map(([k, n, text]) => {
    const div = el(k === "stay" ? "button" : "div", `t-${k}`); if (k === "stay") div.onclick = () => $("stay-box").scrollIntoView({ behavior: "smooth" }); div.append(el("b", "", String(n)), el("span", "", text)); return div; }));
  callsAt = view.calls_in ? Date.now() + view.calls_in * 1000 : 0;
  $("start").hidden = Boolean(began && !ended && !callsAt);
  $("start").textContent = callsAt ? "Call them now" : ended ? "Run it again" : "Start the check";
  $("gap").hidden = Boolean(began && !ended);
  $("net").hidden = !began && !view.cut || Boolean(ended);
  $("net").textContent = view.cut ? "Repair the network" : "Cut the network";
  $("outage").hidden = !view.outage;
  if (!$("doors")) { const b = el("button", "", "Print the door list"); b.id = "doors"; b.onclick = () => print(); $("outage").append(b); }
  if (view.outage) $("outage-text").textContent = `${plural(homes.filter((h) => h.status === "silent").length, "home")} went silent together. Volunteers visit the ones at most risk first.`;
  $("drop").hidden = !volunteers.some((v) => v.state === "going");
  const row = (h) => ({ number: h.number, name: h.name, need: h.need, urgency: h.urgency, what: h.what, status: h.status, note: h.note, care: h.care, tries: h.tries });
  fill("help", homes.filter((h) => h.need).sort((a, b) => b.urgency - a.urgency).map(row), caseOf, began ? "Nobody right now." : "People who need help will appear here, most urgent on top.");
  fill("asking", homes.filter((h) => !h.need && !["safe", "staying"].includes(h.status)).map(row), caseOf, "Nobody is left to ask.");
  const home = (v) => homes[v.home - 1]?.name.replace(" family", "");
  const where = (v) => ({ free: v.vehicle, offered: "being asked", going: `to ${home(v)}`, there: `with ${home(v)}`, out: "off the road" })[v.state];
  fill("crew", volunteers.map((v) => ({ name: v.name, state: v.state, where: where(v) })), (v) => { const li = el("li", v.state === "out" ? "out" : v.state === "free" ? "" : "busy"); li.append(v.name, el("span", "", v.where)); return li; }, "");
  fill("log", [...log].reverse(), ([t, text, kind]) => { const li = el("li", kind); li.append(el("time", "", clock(t)), el("span", "", text)); return li; }, "Nothing yet.");
  const box = $("said");
  if (callsAt) box.replaceChildren(el("b", "", "Practice warning sent to every phone"), Object.assign(el("p", "count-down", clock(Math.ceil(view.calls_in))), { id: "left" }), el("small", "", "until Foresight starts calling"));
  else if (ended) box.replaceChildren(el("b", "", stay ? "Everybody has been heard" : "All lights are on"), el("p", "", log.at(-1)[1]));
  else if (said) box.replaceChildren(el("b", "", said.who), el("p", "", said.english || said.text), ...(said.english && said.english !== said.text ? [el("small", "", said.text)] : []));
  else box.replaceChildren(el("p", "", "The storm is a few hours away. Start the check when you are ready."));
  for (const h of homes) {
    const own = h.lines.filter((s) => s.who !== "Foresight"), mine = own.at(-1), before = talked.get(h.number);
    if (mine && before !== undefined && before !== mine.text + own.length) scene.bubble(h.number, mine.english || mine.text, 4200);
    talked.set(h.number, mine ? mine.text + own.length : "");
  }
  if (open && card.open) drawHome();
  drawSheet();
}

function drawSheet() {
  const table = el("table"), head = el("tr"), body = el("tbody");
  for (const t of ["Home", "People", "Status", "Need", "Who is going", "Note"]) head.append(el("th", "", t));
  table.append(el("thead")); table.firstChild.append(head);
  for (const h of [...view.homes].sort((a, b) => b.urgency - a.urgency || (a.status === "safe") - (b.status === "safe") || a.number - b.number)) {
    const tr = el("tr");
    for (const t of [`${h.number}. ${h.name}`, String(h.people), STATUS[h.status], h.what, h.volunteer ? view.volunteers[h.volunteer - 1].name : "", h.status === "safe" ? h.note : h.status === "staying" ? `“${h.words}” ${h.final ? "Heard your answer, still staying." : ""}` : h.care]) tr.append(el("td", "", t));
    body.append(tr);
  }
  table.append(body);
  $("sheet").replaceChildren(el("h1", "", `${view.place}: cyclone check (drill)`), el("p", "", `Printed ${new Date().toLocaleString("en-IN")}. Contains private details. Destroy after use.`), table);
}

connect("officer", key, {
  onState(state) {
    const lit = view && state.homes.some((h, i) => h.status === "safe" && view.homes[i].status !== "safe");
    view = state;
    if (location.hash === "#phones") { history.replaceState(null, "", location.pathname); $("join").click(); }
    $("where").textContent = `${view.place}, practice drill`;
    if (lit && sound) lampOn();
    draw();
  },
  onStatus: (ok, text) => {
    if (ok) return;
    $("where").textContent = text;
    if (text.startsWith("This link")) $("said").replaceChildren(el("b", "", "This drill was deleted"), Object.assign(el("a", "lamp", "Start a new one"), { href: "/" }));
  },
});
