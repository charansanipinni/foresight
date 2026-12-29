// Where the list comes from: a home registers itself, says what help it may need, and names two neighbours.
import { $, el, post } from "/common.js";

const code = location.pathname.split("/").pop(), main = $("main"), foot = $("foot");
const CARE = [["old", "Older person"], ["alone", "I live alone"], ["walk", "Someone can't walk"], ["breath", "Breathing illness"], ["baby", "Pregnant or a baby"]];
const notice = el("p", "notice"); notice.setAttribute("role", "status");
const field = (text, ...nodes) => { const box = el("div", "field"); box.append(el("span", "", text), ...nodes); return box; };
const toggle = (text, on, press) => { const b = el("button", "", text); b.type = "button"; b.setAttribute("aria-pressed", on); b.onclick = () => press(b); return b; };

async function load() {
  const answer = await fetch(`/api/join/${code}`);
  if (!answer.ok) { main.replaceChildren(el("h1", "", "This drill has ended"), Object.assign(el("a", "lamp", "Enter the code"), { href: "/play" })); return; }
  const { homes, place } = await answer.json(), care = new Set();
  let lang = "te", people = 1;
  const name = el("input"); name.maxLength = 20; name.autocomplete = "given-name"; name.setAttribute("aria-label", "Your first name");
  const pick = el("div", "pick");
  for (const [k, word] of [["te", "తెలుగు"], ["en", "English"]]) pick.append(toggle(word, k === lang, (b) => { lang = k; for (const x of pick.children) x.setAttribute("aria-pressed", x === b); }));
  const count = el("div", "count"), shown = el("output", "", "1");
  const step = (sign, by) => { const b = toggle(sign, false, () => { people = Math.max(1, Math.min(20, people + by)); shown.textContent = people; }); b.removeAttribute("aria-pressed"); b.setAttribute("aria-label", by > 0 ? "One more" : "One less"); return b; };
  count.append(step("–", -1), shown, step("+", 1));
  const chips = el("div", "chips");
  for (const [k, word] of CARE) chips.append(toggle(word, false, (b) => { if (!care.delete(k)) care.add(k); b.setAttribute("aria-pressed", care.has(k)); }));
  const choose = (label) => { const s = el("select"); s.setAttribute("aria-label", label); s.append(new Option(label, ""), ...homes.map((h, i) => new Option(h.name, h.number))); return s; };
  const first = choose("First neighbour"), second = choose("Second neighbour");
  const yes = el("input"), agree = el("label", "agree"); yes.type = "checkbox";
  agree.append(yes, el("span", "", "I agree that Foresight may call me before a cyclone, and ask these two neighbours if I don't answer. They never see my health answers."));
  main.replaceChildren(el("h1", "", "Register your home"), el("p", "sub", `It joins the drill in ${place}, and it is deleted with the drill.`), field("Your first name", name), field("Foresight speaks to you in", pick), field("People at home", count), field("Tell us only what you want to", chips), field("Who can check on you if you don't answer?", first, second), agree);
  const go = el("button", "lamp", "Register and get my call");
  go.onclick = async () => {
    const missing = !name.value.trim() ? [name, "Type your first name."] : !first.value || !second.value || first.value === second.value ? [first.value ? second : first, "Choose two different neighbours."] : !yes.checked ? [yes, "Tick the box if you agree."] : null;
    if (missing) { notice.textContent = missing[1]; return missing[0].focus(); }
    go.disabled = true;
    try { location.replace(`/call/${(await post(`/api/join/${code}/register`, { name: name.value, lang, people, care: [...care], neighbours: [Number(first.value), Number(second.value)], agrees: true })).token}`); }
    catch (error) { notice.textContent = error.message; go.disabled = false; }
  };
  foot.replaceChildren(notice, go, el("p", "sub", "In real use this form also takes your phone number, or a village secretariat worker fills it in with you. This drill calls your browser, so it doesn't ask for a number."));
}
load();
