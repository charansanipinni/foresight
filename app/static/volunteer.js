import { $, el, post } from "/common.js";
import { alarm } from "/sounds.js";
import { button, join, live, notice, press, token, turnOn, warn } from "/person.js";

const main = $("main"), foot = $("foot");
let view = null, shown = "", reporting = false;
const NEEDS = [["water", "Water in the house"], ["breathing", "Breathing trouble"], ["hurt", "Hurt"], ["walk", "Cannot walk"], ["other", "Something else"]];

// Somebody in trouble who is marked safe, or whom nobody registered.
function report() {
  reporting = true; shown = "";
  const who = el("select"), name = el("input"), people = el("input"), named = el("div", "two"), chips = el("div", "chips");
  who.append(new Option("Not on the list", 0), ...view.homes.map(([n, text]) => new Option(text, n)));
  name.maxLength = 20; name.placeholder = "Family name"; name.setAttribute("aria-label", "Family name"); people.type = "number"; people.min = 1; people.max = 20; people.value = 1; people.inputMode = "numeric"; people.setAttribute("aria-label", "How many people");
  named.append(name, people); who.onchange = () => { named.hidden = who.value !== "0"; };
  let need = "";
  for (const [k, text] of NEEDS) { const b = button(text, "", () => { need = k; for (const c of chips.children) c.setAttribute("aria-pressed", c === b); }); b.setAttribute("aria-pressed", "false"); chips.append(b); }
  const field = (text, ...nodes) => { const l = el("div", "field"); l.append(el("span", "", text), ...nodes); return l; };
  who.setAttribute("aria-label", "Which home");
  main.replaceChildren(el("h1", "", "Who needs help?"), field("Home", who, named), field("What is wrong", chips));
  const send = button("Send help here", "lamp", async () => {
    if (!need) return warn("Choose what is wrong.");
    try { await post(`/api/person/${token}/report`, { home: Number(who.value), name: name.value, people: Number(people.value) || 1, need }); warn(""); back(); } catch (e) { warn(e.message); }
  });
  const back = () => { reporting = false; shown = ""; draw(); };
  foot.replaceChildren(notice, send, button("Go back", "quiet", back));
  for (const n of [send, foot.lastChild]) n.style.marginBottom = "14px";
}

function draw() {
  const { state, home } = view, mark = JSON.stringify([state, home, live.on, view.began]);
  if (reporting && state !== "offered" || mark === shown) return;
  reporting = false;
  shown = mark;
  foot.replaceChildren(notice);
  document.body.dataset.mood = live.on && state === "offered" ? "help" : "";
  const add = (...nodes) => foot.prepend(...nodes.map((n) => { n.style.marginBottom = "14px"; return n; }));
  const place = () => {
    const box = el("div", "coming");
    box.append(el("b", "", home.name), el("p", "big", home.what), el("span", "", `Home ${home.number}, ${home.people} ${home.people === 1 ? "person" : "people"}`));
    return box;
  };
  if (!live.on) {
    main.replaceChildren(el("h1", "", view.name), el("p", "sub", `Volunteer with ${view.vehicle === "auto" ? "an" : "a"} ${view.vehicle}. When a home near you needs help, this phone will ask if you can go.`));
    add(button("I'm ready to help", "lamp", async ({ currentTarget: b }) => { b.disabled = true; try { await turnOn("en"); draw(); } catch (e) { warn(e.message); b.disabled = false; } }));
  } else if (state === "offered") {
    main.replaceChildren(el("h1", "", "Can you go?"), place(), el("p", "sub", `About ${view.minutes} minutes from you.`));
    add(button("Yes, I'm going", "lamp", () => press("1")), button("I can't", "quiet", () => press("2")));
  } else if (state === "going") {
    main.replaceChildren(el("h1", "", "Go to"), place(), el("p", "sub", "Drive slowly. If a road is flooded, turn back and tap the lower button."));
    add(button("I've reached them", "lamp", () => press("reached")), button("I can't make it", "quiet", () => press("drop")));
  } else if (state === "there") {
    main.replaceChildren(el("h1", "", "You're there"), place(), el("p", "sub", home.shelter ? "Take them to the school shelter. Tap only after they are inside." : "Tap only after you have seen them yourself."));
    add(button(home.shelter ? "They are at the shelter" : "They are safe", "lamp", () => press("done")));
  } else {
    main.replaceChildren(el("h1", "", state === "out" ? "Thanks for telling us" : "You're on call"), el("p", "sub", state === "out" ? "Somebody else is going. Stay safe." : "Keep this page open. It will ring when you are needed."));
    if (view.began) add(button("I see somebody in trouble", "quiet", report));
  }
}

join((state) => { view = state; draw(); }, () => { if (live.on) alarm(2); });
