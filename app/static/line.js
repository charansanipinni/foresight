// The keypad phone: an on-screen stand-in for an ordinary phone line. The call itself is the real engine.
import { $, el } from "/common.js";
import { makeKeypad } from "/keypad.js";
import { ring } from "/sounds.js";
import { api, button, join, live, notice, press, turnOn, voice, warn } from "/person.js";

let view = null, bell = 0;
const main = $("main");
const HINT = { need: "1 breath 2 water 3 walk 4 other", neighbour: "1 safe  2 help  3 not seen", self: "1 safe      2 help", move: "1 yes      2 no", again_move: "1 yes      2 no", food: "1 yes      2 no", short: "1 rice 2 water 3 medicine", why: "1 cattle 2 theft 3 walk 4 ride 5 other", reached: "1 reached   2 help" };
const pad = makeKeypad({
  onCall: async () => { if (!bell) return; quiet(); try { await api("answered"); } catch (error) { warn(error.message); } },
  onKey: (key) => { if (live.on && !bell && view?.status !== "waiting" && "12345".includes(key)) press(key); },
  onEnd: () => { voice.hushAll(); quiet(); draw(); },
});

function quiet() { clearInterval(bell); bell = 0; pad.ringing(false); }

function draw() {
  if (!live.on || !view) return;
  if (bell && view.status !== "alarm") quiet();
  if (bell) return pad.write("Incoming call", "Foresight drill", "Green key to answer");
  const { asking, status, coming } = view, said = view.last?.text ?? "";
  if (status === "waiting") return pad.write(view.name, new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: false }), "No calls");
  if (status === "alarm") return pad.write(view.name, "1 missed call", "It will ring again");
  if (asking) return pad.write("Foresight, drill", said, HINT[asking.split(":")[0]] ?? HINT.self);
  if (coming) return pad.write(coming.state === "there" ? "Help is here" : "Help is coming", `${coming.name}, ${coming.vehicle}${coming.state === "there" ? "" : `, ${coming.minutes} min`}`, "1 if safe now");
  if (status === "staying") return pad.write("Staying home", said, "1 go now    2 help");
  pad.write(status === "safe" ? "Marked safe" : "Finding help", said, status === "safe" ? "2 if you need help" : "1 if safe now");
}

function onAlarm() {
  if (!live.on || bell) return;
  view.status = "alarm";
  ring(); pad.ringing(true);
  bell = setInterval(ring, 2000);
  draw();
}

const start = button("Switch this phone on", "lamp", async () => {
  start.disabled = true;
  try { await turnOn(view.lang); live.mic = view.voice; start.remove(); if (view.status === "alarm") onAlarm(); draw(); }
  catch (error) { warn(error.message); start.disabled = false; }
});
pad.write("", "", "");
main.append(pad.node, start, notice, el("aside", "", "Shown on screen for the demo. It uses the same questions and keys a real keypad phone would, but no phone network."));
join((state) => { view = state; draw(); }, onAlarm);
