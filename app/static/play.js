// A friend types the four digits. They stay the same, whichever drill is open.
import { $, el, post } from "/common.js";

const main = $("main"), foot = $("foot"), form = el("form", "code-form"), input = el("input"), note = el("p", "notice"), go = el("button", "lamp", "Join");
note.setAttribute("role", "status");
input.inputMode = "numeric"; input.maxLength = 4; input.pattern = "[0-9]{4}"; input.autocomplete = "off"; input.setAttribute("aria-label", "Four-digit code"); input.placeholder = "0000";
form.append(input, note, go);
form.onsubmit = async (e) => {
  e.preventDefault();
  if (!/^\d{4}$/.test(input.value)) { note.textContent = "Type the four digits."; return input.focus(); }
  go.disabled = true; note.textContent = "";
  try {
    const answer = await fetch(`/api/room/${input.value}`), data = await answer.json();
    if (!answer.ok) throw new Error(data.detail);
    location.href = `/join/${data.join}`;
  } catch (error) { note.textContent = error.message; go.disabled = false; input.select(); }
};
input.oninput = () => { input.value = input.value.replace(/\D/g, ""); if (input.value.length === 4) form.requestSubmit(); };
addEventListener("pageshow", () => { go.disabled = false; });
const start = el("button", "lamp", "Start a live drill"), said = el("p", "notice");
said.setAttribute("role", "status"); start.type = "button";
start.onclick = async () => {
  start.disabled = true; said.textContent = "";
  try { location.href = `/officer/${(await post("/api/drills")).key}#phones`; }
  catch (error) { said.textContent = error.message; start.disabled = false; }
};
addEventListener("pageshow", () => { start.disabled = false; });
main.replaceChildren(el("h1", "", "Safe ah?"), el("p", "sub", "Talk to Foresight, an AI assistant, in a practice drill. Open the officer's map on this computer, then answer the call yourself."), start, said,
  el("p", "sub", "Joining a friend's drill? Type their four-digit code."), form);
foot.replaceChildren(el("p", "sub", "This is not a real warning. In a real emergency call 112."));
