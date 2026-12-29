// One code for every friend. Pick a home, and that home's phone is yours.
import { $, el } from "/common.js";

const code = location.pathname.split("/").pop(), main = $("main"), foot = $("foot");
async function load() {
  const answer = await fetch(`/api/join/${code}`);
  if (!answer.ok) { main.replaceChildren(el("h1", "", "This drill has ended"), el("p", "sub", "Another one may be open. Use the same four-digit code."), Object.assign(el("a", "lamp", "Enter the code"), { href: "/play" })); return; }
  const { place, homes } = await answer.json(), list = el("div", "pick-home");
  for (const h of homes) {
    const a = el(h.taken ? "span" : "a", h.taken ? "taken" : "", h.name);
    if (!h.taken) a.href = `/call/${h.token}`;
    a.append(el("small", "", h.taken ? "Someone is here" : h.lang === "te" ? "Speaks Telugu" : "Speaks English"));
    list.append(a);
  }
  main.replaceChildren(el("h1", "", "Who will you be?"), el("p", "sub", `A cyclone is coming to ${place}. Pick a home. Foresight will call you, and you answer in your own way.`), list);
  const own = el("a", "quiet", "Register my own home instead"); own.href = `/register/${code}`;
  foot.replaceChildren(own, el("p", "sub", "This is a practice drill. No real phone number is used."));
}
load();
setInterval(load, 5000);
