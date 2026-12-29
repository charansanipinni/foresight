// One tap, and the call begins. A code for a friend's drill and the officer's map come second.
import { $, el, post } from "/common.js";

const main = $("main"), foot = $("foot"), note = el("p", "notice"), choice = el("div", "ring-now");
note.setAttribute("role", "status");
const busy = (yes) => { for (const b of document.querySelectorAll("button")) b.disabled = yes; };
for (const [lang, words] of [["en", "Talk in English"], ["te", "తెలుగులో మాట్లాడండి"]]) {
  const b = el("button", "lamp", words); b.lang = lang;
  b.onclick = async () => {
    busy(true); note.textContent = "Calling you. Please allow the microphone.";
    try {
      const { key, token } = await post("/api/quick");
      history.replaceState({ quick: { key, lang } }, "", `/call/${token}`);
      await import("/call.js");  // the same page goes on, so this one tap also starts the sound
    } catch (error) { note.textContent = error.message; busy(false); }
  };
  choice.append(b);
}

const form = el("form", "code-form"), input = el("input"), go = el("button", "quiet", "Join"), more = el("details"), map = el("button", "quiet", "Open the officer's map");
input.inputMode = "numeric"; input.maxLength = 4; input.pattern = "[0-9]{4}"; input.autocomplete = "off"; input.setAttribute("aria-label", "Four-digit code"); input.placeholder = "0000";
form.append(input, go);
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
map.type = "button";
map.onclick = async () => { busy(true); try { location.href = `/officer/${(await post("/api/drills")).key}#phones`; } catch (error) { note.textContent = error.message; busy(false); } };
addEventListener("pageshow", () => busy(false));
more.append(el("summary", "", "Other ways to join"), el("p", "sub", "A friend's drill: type their four-digit code."), form, map);
main.replaceChildren(el("h1", "", "Safe ah?"), el("p", "big", "Foresight, an AI assistant, calls you now. Just talk. The call ends by itself."), choice, note);
foot.replaceChildren(el("p", "sub", "A practice drill, not a real warning. In a real emergency call 112. Your voice is sent to Sarvam to be understood and is not saved."), more);
