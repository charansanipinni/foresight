// A practice drill that plays in the page itself, on the picture of the colony. Nobody is called.
import { $, el } from "/common.js";

const PLACES = [  // the real windows in the picture, on a 1600 by 900 grid
  [[7, 673, 38, 35], [85, 670, 14, 24]], [[174, 672, 36, 36], [227, 677, 34, 31], [288, 669, 11, 24]], [[341, 679, 35, 29], [395, 679, 34, 29], [455, 669, 8, 22]], [[495, 680, 36, 29], [551, 679, 35, 30]],
  [[877, 681, 34, 28], [930, 681, 34, 28]], [[1044, 678, 33, 29], [1097, 679, 33, 28]], [[1204, 674, 33, 29], [1255, 675, 32, 28]], [[1348, 657, 18, 35], [1394, 671, 34, 32], [1444, 674, 31, 29]],
  [[1530, 664, 16, 26], [1588, 672, 12, 31]], [[33, 852, 26, 48], [93, 820, 19, 41]], [[568, 829, 8, 22]], [[1316, 872, 19, 28]],
];
export const homes = PLACES.map((windows) => {
  const x = windows.reduce((n, w) => n + w[0] + w[2] / 2, 0) / windows.length, y = windows.reduce((n, w) => n + w[1] + w[3] / 2, 0) / windows.length;
  const node = el("div", "home"), says = el("q");
  Object.assign(node.style, { left: `${x / 16}%`, top: `${y / 9}%` });
  for (const [a, b, w, h] of windows) { const u = el("u"); u.style.cssText = `left:calc(var(--u)*${a - x});top:calc(var(--u)*${b - y});width:calc(var(--u)*${w});height:calc(var(--u)*${h})`; node.append(u); }
  node.append(says); $("homes").append(node);
  return { x, y, node, says, windows };
});
const world = $("world"), panel = $("panel");
export const show = (n, is) => { if (homes[n].node.dataset.is !== is) homes[n].node.dataset.is = is; };
const say = (n, text) => { homes[n].says.textContent = text; homes[n].says.classList.toggle("on", !!text); };

// Point the camera: x and y are places in the picture (0 to 1), zoom 1 fills the window, "at" is where on screen the place lands.
export function look(x, y, zoom, at = .5) {
  const w = world.offsetWidth, h = world.offsetHeight, vw = innerWidth, vh = $("stage").clientHeight;
  const fit = (place, size, view, a) => Math.min(0, Math.max(view - size * zoom, view * a - size * zoom * place)) - (view - size) / 2;
  world.style.setProperty("--u", `${w / 1600}px`); world.style.setProperty("--un", 1 / zoom);
  world.style.transform = `translate(${fit(x, w, vw, .5)}px, ${fit(y, h, vh, at)}px) scale(${zoom})`;
}
const to = (n, zoom) => look(homes[n].x / 1600, homes[n].y / 900, zoom, innerWidth < 820 ? .72 : .42);

let run = 0, on = false;
export const running = () => on;
const wait = async (s, mine) => { await new Promise((r) => setTimeout(r, s * 1000)); if (mine !== run) throw "stopped"; };
const safe = () => { $("safe").textContent = homes.filter((h) => h.node.dataset.is === "safe").length; };
function tell(title, text = "", choices = [], seconds = 0) {
  const row = el("div", "row"); panel.replaceChildren(el("h3", "", title)); if (text) panel.append(el("p", "", text));
  if (!choices.length) return;
  panel.append(row);
  return new Promise((done) => {
    choices.forEach(([label, value, kind = "quiet"], i) => { const b = el(value.startsWith?.("/") ? "a" : "button", kind, label); if (b.tagName === "A") b.href = value; else b.onclick = () => done(value); row.append(b); if (!i) b.focus({ preventScroll: true }); });
    if (seconds) { const bar = el("div", "bar"), i = el("i"); i.style.animationDuration = `${seconds}s`; bar.append(i); panel.append(bar); setTimeout(() => done(""), seconds * 1000); }
  });
}
const YOU = 3, HELP = { breath: ["car", "Anitha", "I can't breathe"], water: ["boat", "Ganesh", "Water is coming in"], walk: ["auto", "Ravi", "I can't walk"] };

export async function startDrill({ calm, sound }) {
  const mine = ++run; on = true;
  document.body.classList.add("drilling"); scrollTo({ top: 0, behavior: "instant" });
  $("hud").hidden = false; homes.forEach((_, i) => { show(i, ""); say(i, ""); }); safe();
  const lit = (n, words = "") => { show(n, "safe"); say(n, words); sound?.lampOn(); safe(); if (words) setTimeout(() => { if (mine === run) say(n, ""); }, 2600); };
  const small = innerWidth < 820, zoom = small ? 1.5 : 2.3;
  const wide = () => look(.5, .8, small ? 1 : 1.12, .6);
  try {
    wide(); tell("A cyclone is coming tonight", "This is a sample drill in your browser. Nobody is really called."); await wait(3.4, mine);
    sound?.alarm(1.5); homes.forEach((_, i) => show(i, "calling")); tell("Foresight calls all 12 homes at once"); await wait(2.6, mine);
    for (const [n, words] of [[4, "Yes, all of us"], [1, ""], [6, "Safe"], [9, ""], [5, ""]]) { lit(n, words); await wait(.75, mine); }
    await wait(.8, mine);

    to(YOU, zoom); sound?.ring(); tell("This one is your home"); await wait(1.7, mine);
    let answer = await tell("“This is a drill. Safe ah?”", "Answer for this home. Or say nothing, and see what happens.", [["We are safe", "yes", "lamp"], ["I need help", "no"]], 12); if (mine !== run) return;
    if (answer === "no") {
      show(YOU, "help");
      const need = await tell("“What is wrong?”", "Each problem needs a different vehicle.", [["I can't breathe", "breath"], ["Water is coming in", "water"], ["I can't walk", "walk"]]); if (mine !== run) return;
      const [vehicle, who, words] = HELP[need]; say(YOU, words);
      tell("Foresight asks the nearest free person", `Only someone with ${vehicle === "auto" ? "an auto" : `a ${vehicle}`} can do this one.`); await wait(3, mine);
      tell(`${who} is coming by ${vehicle}`, "If the vehicle breaks down, the next person is asked straight away."); say(YOU, `${who}: 4 minutes`); await wait(3.2, mine);
      tell(`${who} is at the door`, "A person has seen you, so the light comes on."); lit(YOU, `${who}: they are okay`); await wait(3, mine);
    } else if (answer === "yes") { lit(YOU, "We are safe"); tell("Your window lights up", "The officer sees it at the same moment."); await wait(3, mine); }
    else {
      show(YOU, "silent"); say(YOU, "No answer"); tell("No answer is never counted as safe", "It calls twice more, then asks a neighbour you chose."); await wait(4, mine);
      say(YOU, "Neighbour: I just saw them"); tell("Your neighbour Ganga has seen you", "A person said so. That is enough."); await wait(2.4, mine); lit(YOU, ""); await wait(2, mine);
    }
    say(YOU, "");

    to(8, zoom * .8); show(8, "silent"); say(8, "No answer"); tell("Another home is silent", "Three calls missed. Neither neighbour has seen Yesu Babu, who lives alone."); await wait(4.4, mine);
    tell("Kiran goes to the door"); say(8, "Kiran is on the way"); await wait(3, mine); lit(8, "Kiran: he was asleep"); tell("Found, safe, asleep", "Only now does the window light."); await wait(3, mine);

    wide(); for (const n of [0, 2, 7, 10, 11]) { if (homes[n].node.dataset.is !== "safe") { lit(n); await wait(.5, mine); } }
    await wait(.9, mine);
    const next = await tell("Every light is on", "Each one means a person said yes. Now talk to Foresight yourself: it can call your phone.", [["Let it call me", "call", "lamp"], ["Run it again", "again"]]); if (mine !== run) return;
    if (next === "again") return startDrill({ calm, sound });
    stopDrill(); $("talk").scrollIntoView({ behavior: calm ? "auto" : "smooth" });
  } catch (error) { if (error !== "stopped") throw error; }
}
export function stopDrill() {
  run += 1; on = false; document.body.classList.remove("drilling"); $("hud").hidden = true;
  homes.forEach((_, i) => { show(i, ""); say(i, ""); }); dispatchEvent(new Event("scroll"));
}
let wide0 = innerWidth;  // a phone hiding its address bar is not a turn
addEventListener("resize", () => { if (innerWidth !== wide0) { wide0 = innerWidth; if (on) stopDrill(); } });
