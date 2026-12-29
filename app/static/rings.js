// What happens when nobody picks up. It plays by itself until somebody answers.
import { $, el } from "/common.js";

const steps = [
  ["Call 1", "The phone rings", "They pick up on the first call. Most homes should end here."],
  ["Call 2", "It rings again", "They were outside, or asleep. The second call reaches them."],
  ["Call 3", "One last try", "They pick up on the third call. Nobody had to go out in the rain."],
  ["Neighbour 1", "Three calls missed. Something may be wrong", "The neighbour they named has seen them. A person said so, so the light comes on."],
  ["Neighbour 2", "The first neighbour hasn't seen them", "The second neighbour they named knows where they are."],
  ["The door", "Nobody knows. A volunteer goes", "The volunteer sees them with their own eyes, and only then marks them safe."],
];
const row = $("rings"), title = $("rings-title"), text = $("rings-text"), answer = $("rings-answer");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let at = 0, done = false, timer = 0, seen = false;

for (const [name] of steps) { const li = el("li"); li.append(el("i"), el("span", "", name)); row.append(li); }
function draw() {
  [...row.children].forEach((li, i) => { li.dataset.is = i === at ? done ? "lit" : "now" : i < at ? "missed" : ""; });
  title.textContent = done ? "Answered" : steps[at][1];
  text.textContent = done ? steps[at][2] : at < 3 ? "No answer yet." : at < 5 ? "Foresight asks only the people this home chose." : "The nearest free volunteer whose vehicle can do the job.";
  answer.textContent = done ? "Start again" : at < 3 ? "Pick up the phone" : at < 5 ? "Yes, I've seen them" : "They are safe";
}
function play() {
  clearInterval(timer);
  if (!calm && seen && !done) timer = setInterval(() => { if (at < steps.length - 1) { at += 1; draw(); } else clearInterval(timer); }, 2400);
}
answer.onclick = () => { if (done) { at = 0; done = false; } else done = true; draw(); play(); };
new IntersectionObserver(([e]) => { seen = e.isIntersecting; play(); }, { threshold: .5 }).observe(row);
draw();
