// Home mode: once the owner turns it on, this phone rings, picks up and talks by itself.
import { $, el } from "/common.js";
import { alarm, lampOn } from "/sounds.js";
import { api, button, hearing, join, live, notice, orb, press, turnOn, voice, warn } from "/person.js";

let lang = "", view = null, ringing = false, shown = "";
const main = $("main"), foot = $("foot");
const TE = { safe: "నేను క్షేమం", help: "సహాయం కావాలి", breathing: "ఊపిరి ఆడటం లేదు", water: "ఇంట్లోకి నీళ్ళు", walk: "నడవలేను", other: "వేరే సమస్య", fine: "వాళ్ళు క్షేమం", bad: "వాళ్ళకి సహాయం కావాలి", unseen: "చూడలేదు", come: "వస్తాం", no: "రాలేము", animals: "పశువులు ఉన్నాయి", theft: "దొంగల భయం", elder: "నడవలేని వాళ్ళు ఉన్నారు", ride: "బండి లేదు", reached: "షెల్టర్ కి చేరాం" };
const COME = [["1", "Yes, we will go", TE.come, "yes"], ["2", "No, we can't", TE.no]];
const ANSWERS = {
  need: [["1", "Trouble breathing", TE.breathing], ["2", "Water inside", TE.water], ["3", "Cannot walk", TE.walk], ["4", "Something else", TE.other]],
  neighbour: [["1", "They are safe", TE.fine, "yes"], ["2", "They need help", TE.bad, "bad"], ["3", "Haven't seen them", TE.unseen]],
  food: [["1", "Yes, we have enough", "సరిపడా ఉన్నాయి", "yes"], ["2", "No, something is short", "తక్కువగా ఉన్నాయి", "bad"]],
  short: [["1", "Rice", "బియ్యం"], ["2", "Drinking water", "తాగే నీళ్ళు"], ["3", "Medicines", "మందులు"]],
  move: COME, again_move: COME,
  why: [["1", "Our animals", TE.animals], ["2", "Fear of theft", TE.theft], ["3", "Somebody can't walk", TE.elder], ["4", "No vehicle", TE.ride], ["5", "Another reason", TE.other]],
  reached: [["1", "We reached the shelter", TE.reached, "yes"], ["2", "We need help", TE.help, "bad"]],
  self: [["1", "I am safe", TE.safe, "yes"], ["2", "I need help", TE.help, "bad"]],
};
const VEHICLE = { car: "by car", auto: "by auto", bike: "by bike", boat: "by boat" };

function answers(rows) {
  const box = el("div", "answers");
  for (const [key, text, te, kind = ""] of rows) {
    const b = button("", kind, () => press(key));
    const words = el("span", "", text);
    if (lang === "te") { const t = el("small", "", te); t.lang = "te"; t.style.cssText = "display:block;font-weight:600;font-size:1.1rem"; words.append(t); }
    b.append(el("kbd", "", key), words);
    box.append(b);
  }
  return box;
}

function draw() {
  const { asking, status } = view, s = ringing ? "alarm" : !live.on ? "setup" : status === "alarm" ? "alarm" : asking ? `ask-${asking}` : status;
  const mark = JSON.stringify([s, lang, view.last?.text, view.coming]);
  if (mark === shown) return;
  shown = mark;
  document.body.dataset.mood = s === "alarm" ? "alarm" : asking ? "" : live.on ? status : "";
  const said = el("p", "big", view.last?.text ?? "");
  said.lang = view.lang;
  foot.replaceChildren(notice);
  if (s === "setup") {
    lang ||= view.lang;
    const pick = el("div", "pick");
    for (const [code, name] of [["te", "తెలుగు"], ["en", "English"]]) {
      const b = button(name, "", () => { lang = code; draw(); });
      b.setAttribute("aria-pressed", lang === code);
      pick.append(b);
    }
    main.replaceChildren(el("h1", "", `${view.name}'s home`), el("p", "sub", "Leave this phone on charge in the house. When a cyclone check starts, it sounds an alarm, then talks and listens by itself. Nobody has to pick it up."), pick);
    foot.prepend(button("Turn on home mode", "lamp", async ({ currentTarget: b }) => {
      b.disabled = true;
      try { await turnOn(lang); live.mic = view.voice; if (view.status === "alarm") onAlarm(); draw(); }
      catch (error) { warn(error.message); b.disabled = false; }
    }));
    if (view.family) main.append(el("p", "sub", `Only your ${view.family} gets a family link. It shows that you are safe, never your health details.`));
    foot.append(el("p", "sub", "You can turn it off any time by closing this page."));
  } else if (s === "alarm") {
    main.replaceChildren(el("h1", "", "DRILL"), el("p", "big", "Cyclone check. This is a practice alarm."), el("p", "sub", "It will start talking by itself."));
  } else if (s === "waiting") {
    const clock = el("p", "clock");
    const tick = () => { clock.textContent = new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: false }); };
    tick(); clearInterval(draw.clock); draw.clock = setInterval(tick, 5000);
    main.replaceChildren(clock, el("p", "big", "Home mode is on"), el("p", "sub", "Keep this page open and the volume up. It will speak when the officer starts a check."));
    main.style.textAlign = "center";
  } else if (asking && !(asking === "reached" && status === "moving")) {
    main.replaceChildren(...(view.voice ? [orb, hearing] : []), said);
    foot.prepend(answers(ANSWERS[asking.split(":")[0]] ?? ANSWERS.self));
  } else if (status === "moving") {
    main.replaceChildren(el("h1", "", "Go to the school shelter"), said, el("p", "sub", "Carry this phone. You are marked safe only after you tell us you reached."));
    foot.prepend(answers(ANSWERS.reached));
  } else if (status === "staying") {
    main.replaceChildren(el("h1", "", "You are staying home"), said, el("p", "sub", "The officer knows your reason. You can change your mind at any time."));
    foot.prepend(answers([["1", "We will go now", TE.come, "yes"], ["2", "I need help", TE.help, "bad"]]));
  } else if (status === "safe") {
    main.replaceChildren(el("h1", "", "Your light is on."), said, ...(view.family ? [el("p", "sub", `Your ${view.family} can see that you are safe.`)] : []));
    foot.prepend(button("Something changed. I need help", "quiet", () => press("2")));
  } else {
    const c = view.coming, box = el("div", "coming");
    if (c) box.append(el("b", "", c.state === "there" ? `${c.name} is here` : `${c.name} is coming`), el("span", "", c.state === "there" ? "They will confirm you are safe." : `${VEHICLE[c.vehicle]}, about ${c.minutes} minutes`));
    main.replaceChildren(el("h1", "", c ? "Help is on the way" : status === "silent" ? "We could not hear you" : "Finding someone"), ...(c ? [box] : []), said);
    foot.prepend(answers([["1", "I am safe now", TE.safe, "yes"], ...(status === "silent" ? [["2", "I need help", TE.help, "bad"]] : [])]));
    foot.append(el("p", "sub", "In a real emergency call 112."));
  }
  if (s !== "waiting") { main.style.textAlign = ""; clearInterval(draw.clock); }
}

async function onAlarm() {
  if (!live.on || ringing) return;
  ringing = true;
  voice.hushAll();
  draw();
  alarm(3.5);
  await new Promise((done) => setTimeout(done, 3800));
  ringing = false;
  try { await api("answered"); } catch (error) { warn(error.message); }
  draw();
}

join((state) => {
  if (live.on && view && view.status !== "safe" && state.status === "safe") lampOn();
  view = state;
  draw();
}, onAlarm);
