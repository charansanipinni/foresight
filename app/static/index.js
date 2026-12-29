import { $, post } from "/common.js";
import { Scene } from "/scene.js";
import { makeKeypad } from "/keypad.js";
import { lampOn } from "/sounds.js";
import "/onecall.js";
import "/rings.js";

for (const id of ["go", "go2", "go3"]) $(id).onclick = async ({ currentTarget }) => {
  currentTarget.disabled = true;
  if (location.hostname.endsWith("trycloudflare.com")) { location.href = "/play"; return; }  // friends join, only the laptop starts drills
  try { location.href = `/officer/${(await post("/api/drills")).key}${id === "go3" ? "#phones" : ""}`; }
  catch (error) { currentTarget.disabled = false; currentTarget.textContent = error.message; }
};
addEventListener("pageshow", () => { for (const id of ["go", "go2", "go3"]) $(id).disabled = false; });

// ---------- the colony answers, one window at a time
const spots = [[27, 47], [47, 62], [58, 70], [36, 38], [69, 44], [40, 74], [78, 66], [85, 55], [57, 33], [18, 63], [72, 27], [29, 81]];
const homes = spots.map(([x, y], i) => ({ number: i + 1, name: `Home ${i + 1}`, x, y, status: "waiting" }));
const cars = [{ number: 1, name: "Anitha", vehicle: "car", x: 47, y: 46, state: "free", home: 0, minutes: 0 }, { number: 2, name: "Ganesh", vehicle: "boat", x: 66, y: 86, state: "free", home: 0, minutes: 0 }];
const scene = new Scene($("scene"), { view: innerWidth < 900 && innerHeight > 480 ? "200 -250 400 860" : "-190 -40 1190 640" });
const set = (n, status) => { homes[n - 1].status = status; scene.show(homes); };
const car = (n, state, home = 0) => { Object.assign(cars[n - 1], { state, home, minutes: -8 }); scene.move(cars); };
const story = [
  [.6, () => homes.forEach((h) => set(h.number, "alarm"))],
  [2.2, () => homes.forEach((h) => set(h.number, "asking"))],
  [1, () => { set(4, "safe"); scene.bubble(4, "Yes, all of us"); }], [.7, () => set(10, "safe")],
  [.8, () => { set(8, "safe"); }], [.6, () => set(12, "safe")],
  [.9, () => { set(1, "help"); scene.bubble(1, "I can't breathe well"); }], [1.2, () => car(1, "going", 1)],
  [.6, () => set(11, "safe")], [.7, () => { set(9, "safe"); scene.bubble(9, "Safe!"); }], [.7, () => set(6, "safe")],
  [.5, () => { set(7, "silent"); scene.bubble(7, "No answer. Asking next door"); }], [1.6, () => set(5, "safe")],
  [1.4, () => car(2, "going", 7)], [1, () => { set(2, "safe"); }], [.7, () => { set(3, "safe"); scene.bubble(3, "Neighbour: they are fine"); }],
  [3, () => { car(1, "there", 1); set(1, "safe"); }], [2, () => { car(2, "there", 7); set(7, "safe"); }],
  [7, () => { homes.forEach((h) => { h.status = "waiting"; }); scene.show(homes); car(1, "free"); car(2, "free"); }],
];
scene.show(homes); scene.move(cars);
if (matchMedia("(prefers-reduced-motion: reduce)").matches) homes.forEach((h) => set(h.number, h.number === 1 ? "help" : h.number === 7 ? "silent" : "safe"));
else (async () => { for (;;) for (const [wait, step] of story) { await new Promise((r) => setTimeout(r, wait * 1000)); step(); } })();

// ---------- try it
let step = "ringing";
const say = (lead, pane, mood = "") => { $("lead").textContent = lead; $("pane").textContent = pane; $("window").dataset.is = mood; };
const pad = makeKeypad({
  onCall() {
    if (step !== "ringing" && step !== "done") return;
    step = "asked"; pad.ringing(false);
    pad.write("On call: Foresight, AI", "This is a drill. Safe ah?", "1 safe    2 help");
    say("It speaks the question aloud on a real screen. Press 1 or 2.", "Listening…");
  },
  onKey(key) {
    if (step === "asked" && key === "1") {
      step = "done"; pad.write("Thank you", "Good. Stay inside, away from windows.", "Call ended"); lampOn();
      say("That is all it takes. The officer sees your home light up.", "Safe", "safe");
    } else if (step === "asked" && key === "2") {
      step = "need"; pad.write("What is wrong?", "1 breathing  2 water inside  3 cannot walk", "4 something else");
      say("One more question, so the right vehicle comes.", "Needs help", "help");
    } else if (step === "need" && "1234".includes(key)) {
      const who = { 1: "Anitha is coming by car", 2: "Ganesh is coming by boat", 3: "Ravi is coming by auto", 4: "Kiran is coming by bike" }[key];
      step = "done"; pad.write("Help is on the way", `${who}. About 5 minutes.`, "Stay on this phone");
      say("The vehicle depends on the problem. Breathing trouble never gets a bike.", who, "help");
    }
  },
  onEnd() { reset(); },
});
function reset() {
  step = "ringing"; pad.ringing(!matchMedia("(prefers-reduced-motion: reduce)").matches);
  pad.write("Incoming call", "Foresight drill", "Green key to answer");
  say("Press the green key to answer. This is how it works for someone without a smartphone.", "Dark, until you answer");
}
$("phone").append(pad.node);
reset();

// The small menu appears after the first screen and marks where you are.
const links = [...document.querySelectorAll("#pill a")];
const covered = new Set();  // it stays away from the first screen and the call story, which fill the window
const cover = new IntersectionObserver((all) => { for (const e of all) covered[e.isIntersecting ? "add" : "delete"](e.target); $("pill").classList.toggle("on", !covered.size); }, { rootMargin: "0px 0px -30% 0px" });
for (const id of ["scene", "onecall"]) cover.observe($(id));
const watch = new IntersectionObserver((all) => { for (const e of all) links.find((a) => a.hash === `#${e.target.id}`).classList.toggle("here", e.isIntersecting); }, { rootMargin: "-50% 0px -49% 0px" });
for (const a of links) watch.observe(document.querySelector(a.hash));
