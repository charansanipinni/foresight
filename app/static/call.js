// A talking call with Foresight, on a friend's own phone.
import { $, connect, el, post } from "/common.js";
import { lampOn, ring, wake, warning } from "/sounds.js";
import { Call, windows } from "/talk.js";

const token = location.pathname.split("/").pop(), api = (path, body) => post(`/api/person/${token}/${path}`, body);
const main = $("main"), foot = $("foot");
const VEHICLE = { car: "by car", auto: "by auto", bike: "by bike", boat: "by boat" };
const GREEN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6.5 3.5l3 4.5-2 2.5c1 2.5 3 4.5 5.5 5.5l2.5-2 4.5 3c0 2.5-2 4-4 4C9.5 20.5 3.5 14 3 7.5c0-2 1.5-4 3.5-4z"/></svg>';
const MIC = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 15a3.5 3.5 0 0 0 3.5-3.5v-6a3.5 3.5 0 0 0-7 0v6A3.5 3.5 0 0 0 12 15zm6-3.6a1 1 0 0 0-2 0 4 4 0 0 1-8 0 1 1 0 0 0-2 0 6 6 0 0 0 5 5.9V20H9a1 1 0 0 0 0 2h6a1 1 0 0 0 0-2h-2v-2.7a6 6 0 0 0 5-5.9z"/></svg>';
const KEYS = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="currentColor"><circle cx="6" cy="5" r="2"/><circle cx="12" cy="5" r="2"/><circle cx="18" cy="5" r="2"/><circle cx="6" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="18" cy="12" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="12" cy="19" r="2"/><circle cx="18" cy="19" r="2"/></g></svg>';
const memory = `call ${token}`;
const quick = history.state?.quick;  // came from the one button: no choices, no ringing, straight into the call
let opened = false, closable = false;
let view = null, phase = "setup", arm = null, bell = 0, began = 0, tick = 0, mic = false, missed = false, you = "";
const notice = el("p", "notice"); notice.setAttribute("role", "status");
const warn = (text) => { notice.textContent = text; };

const call = new Call({
  send: async (sound) => { const said = await deliver(sound); if (said?.heard) { you = said.heard; captions(); } return said; },
  onState: (state) => { document.body.dataset.voice = state; const s = $("call-state"); if (s) s.textContent = { you: "Listening to you", agent: "Foresight is speaking", thinking: "One moment", listening: call.muted ? "You are muted" : mic ? "Your turn. Just talk" : "Your turn. Use the keys" }[state]; },
  onError: warn, onTalking: () => socket.send("talking"), onNoise: () => socket.send("noise"), onGap: (ms) => socket.send(`gap ${ms}`),
});

/* A weak signal. The lines Foresight needs are already on this phone, sound is sent small, and when speech cannot get through,
   the keys do: one key is a few bytes, and it is sent again until it arrives. */
const kept = new Map();
let weak = false;
async function deliver(sound) {
  const turn = Math.random().toString(36).slice(2);  // the same for a second try, so it is not heard twice
  for (const [rate, limit] of weak ? [[8000, 12000]] : [[16000, 7000], [8000, 12000]]) {
    const from = performance.now();
    try {
      const said = await post(`/api/person/${token}/audio?turn=${turn}`, sound(rate), "POST", limit);
      signal(performance.now() - from > 5000);
      return said;
    } catch (error) {
      if (!["TimeoutError", "AbortError", "TypeError"].includes(error.name)) throw error;  // the server did answer
      signal(true);
    }
  }
  throw new Error("Weak signal. Your voice didn't get through. Press 1 if you are safe, 2 if you need help.");
}
function signal(bad) {
  weak = bad;
  if (bad && $("tones")) $("tones").hidden = false;
  if (!bad) warn("");
}
let pressed = 0;
async function press(n) {
  const mine = ++pressed;
  for (let i = 0; i < 60 && mine === pressed; i++) {
    try { await post(`/api/person/${token}/say`, { text: n }, "POST", 9000); if (i) warn("Your answer reached Foresight."); return; }
    catch (error) {
      if (!["TimeoutError", "AbortError", "TypeError"].includes(error.name)) return warn(error.message);
      signal(true); warn(`No signal. Still sending your answer, ${n}. Keep this page open.`);
      await new Promise((done) => setTimeout(done, 1500));
    }
  }
}

function button(text, kind, press, icon = "") {
  const b = el("button", kind); b.type = "button";
  if (icon) { const i = el("i"); i.innerHTML = icon; b.append(i); }
  b.append(el("span", "", text)); b.onclick = press; return b;
}
function show(name) { phase = name; document.body.dataset.phase = name; document.body.dataset.mood = name === "ended" && view.status === "safe" ? "safe" : ""; draw(); }

function draw() {
  main.style.textAlign = "";
  if (phase === "setup") return setup();
  if (phase === "warned") {
    const left = Math.max(0, Math.ceil((callsAt - Date.now()) / 1000));
    main.replaceChildren(el("p", "stamp", "PRACTICE DRILL"), el("h1", "", "Cyclone tonight"), el("p", "big", "Bring people and animals inside. Charge your phone. Keep medicines and water close."), Object.assign(el("div", "left"), { id: "left" }));
    $("left").append(el("b", "", clock(left)), el("span", "", "until Foresight calls you. Please pick up."));
    foot.replaceChildren(notice, el("p", "sub", "This is a Foresight practice message, not a government alert."));
    return;
  }
  if (phase === "waiting") {
    main.replaceChildren(el("h1", "", missed ? "You missed the call" : closable ? "Ready for your call" : "Keep this page open"), el("p", "big", missed ? "Foresight calls three times. After that it asks the neighbours you named." : "Your phone will ring when the officer starts the check. Trying it alone? Tap Call me now."), el("p", "sub", `You are ${view.name}. Turn your volume up.`));
    const quietNow = view.status !== "alarm";
    if (closable) main.append(el("p", "sub", "You can close this page now. A call notification will come to this phone."));
    foot.replaceChildren(notice, ...(quietNow && !closable && canRingClosed ? [button("Ring me even when this page is closed", "lamp", ringClosed)] : []),
      ...(quietNow && closable ? [button("Call me in 20 seconds, I'm closing the page", "lamp", async () => { try { await api("call", { after: 20 }); warn("Close the page now. Your phone will ring in 20 seconds."); } catch (error) { warn(error.message); } })] : []),
      ...(quietNow && !missed ? [button("Call me now", view.began && !canRingClosed ? "lamp" : "quiet", again)] : []));
    const last = foot.lastElementChild; if (last?.className === "quiet" && last.previousElementSibling?.className === "lamp") last.style.marginTop = "16px";
  } else if (phase === "ringing") {
    main.replaceChildren(el("p", "caller-kind", "AI assistant, practice drill"), el("h1", "", "Foresight is calling"), el("div", "pulse"));
    foot.replaceChildren(notice, (() => { const box = el("div", "ring-row"); box.append(button("Decline", "hang", () => { quiet(); missed = true; show("waiting"); }, GREEN), button("Accept", "take", accept, GREEN)); return box; })());
  } else if (phase === "call") {
    const wall = el("canvas", "wall"), state = el("p", "call-state"), box = el("div", "captions"); state.id = "call-state"; box.id = "captions"; wall.setAttribute("aria-hidden", "true");
    const top = el("div", "call-top"), time = el("time"); time.id = "time"; top.append(el("b", "", "Foresight"), el("span", "", "AI assistant, drill"), time);
    main.replaceChildren(top, wall, state, box);
    const pad = el("div", "tones"); pad.hidden = mic; pad.id = "tones";
    for (const n of "12345") pad.append(button(n, "", () => { navigator.vibrate?.(14); call.player.hushAll(); you = `Pressed ${n}`; press(n); }));
    const row = el("div", "call-row"), mute = button("Mute", "", () => { call.muted = !call.muted; call.reset(); mute.setAttribute("aria-pressed", call.muted); call.changed(); }, MIC);
    mute.setAttribute("aria-pressed", call.muted); mute.disabled = !mic;
    row.append(mute, button("End", "hang", end, GREEN), button("Keys", "", () => { pad.hidden = !pad.hidden; }, KEYS));
    foot.replaceChildren(notice, pad, row);
    windows(wall, call); call.changed(); captions();
  } else {
    const [title, text] = outcome();
    main.replaceChildren(el("h1", "", title), el("p", "big", text));
    foot.replaceChildren(notice, ...(quick ? [Object.assign(el("a", "quiet", "See the officer's map"), { href: `/officer/${quick.key}` })] : []), button("Call Foresight back", view.status === "safe" ? "quiet" : "lamp", again), el("p", "sub", "This was a practice drill with an AI assistant. In a real emergency call 112."));
  }
}

function outcome() {
  const c = view.coming;
  if (view.status === "safe") return ["Your light is on", "The officer can see that you are safe."];
  if (view.status === "moving") return ["Go to the shelter", "Call back when you reach. Only then does your light come on."];
  if (view.status === "staying") return ["You are staying home", "The officer has your reason, in your words. Foresight may bring you an answer."];
  if (c) return [c.state === "there" ? `${c.name} is at your door` : `${c.name} is coming`, c.state === "there" ? "They will confirm that you are safe." : `${VEHICLE[c.vehicle]}, about ${c.minutes} minutes.`];
  if (view.status === "help") return ["Help is being found", "The officer sees your home in red."];
  return ["Call ended", "You did not finish answering. Foresight never counts silence as safe."];
}

function setup() {
  let lang = arm?.lang ?? view.lang;
  const name = el("input"), field = el("label", "field", "Your first name, if you like"), pick = el("div", "pick");
  name.maxLength = 20; name.autocomplete = "given-name"; field.append(name);
  for (const [code, word] of [["te", "తెలుగు"], ["en", "English"]]) {
    const b = button(word, "", () => { lang = code; for (const x of pick.children) x.setAttribute("aria-pressed", x === b); });
    b.setAttribute("aria-pressed", lang === code); pick.append(b);
  }
  main.replaceChildren(el("h1", "", `You are ${view.name}`), el("p", "sub", "Foresight will call this phone. Answer and just talk, in your own words. You can interrupt it any time."), field, pick);
  const go = button("I'm ready, call me", "lamp", async () => {
    go.disabled = true; warn(""); wake();
    try { await call.open(); mic = view.voice; if (!mic) warn("Listening is off on this computer. Use the keys."); } catch (error) { mic = false; warn(error.message); }
    try {
      arm = { lang, talk: mic, player: name.value.trim() };
      opened = true;
      await api("arm", arm); remember();
      const awake = () => navigator.wakeLock?.request("screen").catch(() => {});
      awake(); document.addEventListener("visibilitychange", () => { if (!document.hidden) awake(); });
      show("waiting"); if (view.status === "alarm") incoming(); else if (view.calls_in) warned(view.calls_in, true); else if (quick && !view.began) await post(`/api/drills/${quick.key}/start`, {});
    } catch (error) { warn(error.message); go.disabled = false; }
  });
  if (quick && !arm) { lang = quick.lang; main.replaceChildren(el("h1", "", "Calling you"), el("p", "big", "Allow the microphone, then just talk."), el("div", "pulse")); foot.replaceChildren(notice); return go.onclick(); }
  foot.replaceChildren(notice, go, el("p", "sub", "Foresight is an AI. It listens only during the call. Your voice is sent to Sarvam to be understood and is not saved. The officer's screen shows what you say."));
}

/* Ringing while the page is closed: a notification from the browser. Tapping it opens this page, already set up. */
const canRingClosed = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
const remember = () => { try { localStorage.setItem(memory, JSON.stringify({ arm, closable })); } catch { /* private window */ } };
async function ringClosed(e) {
  const b = e.currentTarget; b.disabled = true; warn("");
  try {
    if (await Notification.requestPermission() !== "granted") throw new Error("Notifications are blocked. Allow them for this site in the browser's settings, or keep this page open.");
    const worker = await navigator.serviceWorker.register("/sw.js"); await navigator.serviceWorker.ready;
    const { key } = await (await fetch("/api/push")).json();
    const bytes = Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
    const { endpoint, keys } = (await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes })).toJSON();
    await api("push", { endpoint, keys });
    closable = true; remember(); draw();
  } catch (error) { warn(error.message); b.disabled = false; }
}
async function comeBack() {  // opened again, for example from the notification
  let last = null; try { last = JSON.parse(localStorage.getItem(memory)); } catch { /* start fresh */ }
  if (!last?.arm) return false;
  ({ arm, closable } = last); mic = arm.talk;
  show("waiting");
  try { await api("arm", arm); } catch (error) { warn(error.message); }
  return true;
}

function captions() {
  const box = $("captions");
  if (!box) return;
  const c = view.coming, last = view.last;
  const says = last?.who === "Foresight" ? last.text : "";
  const agent = says || box.dataset.agent || ""; box.dataset.agent = agent;
  const a = el("p", "agent", agent); a.lang = view.lang;
  box.replaceChildren(...(c ? [el("p", "chip", c.state === "there" ? `${c.name} is at your door` : `${c.name} is coming ${VEHICLE[c.vehicle]}, about ${c.minutes} minutes`)] : view.status === "safe" ? [el("p", "chip lit", "Your light is on")] : []), a, ...(you ? [el("p", "you", you)] : []));
}

const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
let callsAt = 0, count = 0;
function warned(seconds, loud) {
  if (!arm || phase === "call") return;
  missed = false; callsAt = Date.now() + seconds * 1000;
  if (loud) { warning(); navigator.wakeLock?.request("screen").catch(() => {}); }
  show("warned"); clearInterval(count);
  count = setInterval(() => { const b = $("left")?.firstChild; if (phase !== "warned") clearInterval(count); else if (b) b.textContent = clock(Math.max(0, Math.ceil((callsAt - Date.now()) / 1000))); }, 250);
}

function quiet() { clearInterval(bell); bell = 0; }
function incoming() {
  if (!arm || phase === "call") return;
  if (quick && !began) { you = ""; ring(); return void setTimeout(accept, 900); }
  quiet(); missed = false; you = ""; ring(); bell = setInterval(ring, 2000); show("ringing");
}
async function accept() {
  quiet(); warn("");
  if (!opened) {  // this page was opened by the notification, so sound and microphone start with this tap
    opened = true; wake();
    try { await call.open(); mic = view.voice; } catch (error) { mic = false; warn(error.message); }
  }
  began = Date.now(); show("call"); if (mic) call.start();
  clearInterval(tick);
  const time = () => { const s = Math.floor((Date.now() - began) / 1000), t = $("time"); if (t) t.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  let still = 0;  // half seconds without a sound from either side
  time(); tick = setInterval(() => {
    time();
    still = call.player.state === "speaking" || call.player.queue.length || call.talking || call.waiting || call.held.length ? 0 : still + 1;
    if (view.over && still >= 5 || still >= 100) end();  // all is said, so the call ends by itself
  }, 500);
  for (let i = 0; i < 20 && phase === "call"; i++) {
    try { await post(`/api/person/${token}/answered`, {}, "POST", 8000); break; }
    catch (error) { if (!["TimeoutError", "AbortError", "TypeError"].includes(error.name)) { warn(error.message); break; } signal(true); await new Promise((done) => setTimeout(done, 1000)); }
  }
}
function end() { clearInterval(tick); call.stop(); show("ended"); }
async function again() { try { warn(""); await api("call"); } catch (error) { warn(error.message); } }

let lost = false, joining = 0;
async function rejoin() {  // the signal is back: tell Foresight, so it carries on or calls again at once
  const mine = ++joining;
  while (mine === joining) {
    try { return await post(`/api/person/${token}/arm`, arm, "POST", 10000); }
    catch { await new Promise((done) => setTimeout(done, 1500)); }
  }
}
/* The lines for this call are fetched one by one, beside the live connection, so they never delay the ring. */
const wanted = [];
let fetching = false;
async function hold(message) {
  if (message) wanted.push(message);
  if (fetching) return;
  fetching = true;
  while (wanted.length) {
    const line = wanted[0];
    if (!kept.has(line.text)) {
      if (weak && phase === "call") { await new Promise((done) => setTimeout(done, 1000)); continue; }  // the talk comes first
      try {
        const got = await fetch(`/api/person/${token}/line/${line.id}?lang=${line.lang}`, { signal: AbortSignal.timeout(60000) });
        if (got.ok) {
          const bytes = new Uint8Array(await got.arrayBuffer());
          let raw = ""; for (let i = 0; i < bytes.length; i += 8192) raw += String.fromCharCode(...bytes.subarray(i, i + 8192));
          kept.set(line.text, btoa(raw));
        }
      } catch { await new Promise((done) => setTimeout(done, 2000)); continue; }
    }
    if (line.moment && kept.has(line.text)) call.moment = { type: "say", text: line.text, lang: line.lang, audio: kept.get(line.text) };
    if (kept.has(line.text)) socket.send(`kept ${line.id}`);
    wanted.shift();
  }
  fetching = false;
}
const socket = connect("person", token, {
  onState(state) {
    const before = view; view = state;
    if (!before) { comeBack().then((yes) => { if (!yes) draw(); }); return; }
    if (phase === "ringing" && state.status !== "alarm" && state.status !== "asking") { quiet(); missed = true; show("waiting"); }
    else if (phase === "waiting" && JSON.stringify([before.status, before.began]) !== JSON.stringify([state.status, state.began])) draw();
    else if (phase === "ended") show("ended");
    if (phase === "call") { captions(); if (before.status !== "safe" && state.status === "safe") lampOn(); }
  },
  onSay(message) { if (message.type === "alarm") incoming(); else if (message.type === "warning") warned(message.seconds, true); else if (message.type === "keep") hold(message); else if (phase === "call") call.say({ ...message, audio: message.audio || kept.get(message.text) }); },
  onStatus(ok, text = "") {
    warn(text);
    if (ok && lost && arm) rejoin();
    lost = !ok;
    if (text.startsWith("This link")) { call.close(); main.replaceChildren(el("h1", "", "This drill has ended"), Object.assign(el("a", "lamp", "Enter the code again"), { href: "/play" })); foot.replaceChildren(); }
  },
});
