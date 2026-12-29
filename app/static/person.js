// What the three phones share: the link's token, the voice, and staying awake.
import { $, connect, el, post, Voice } from "/common.js";

export const token = location.pathname.split("/").pop();
export const api = (path, body) => post(`/api/person/${token}/${path}`, body);
export const notice = el("p", "notice");
notice.setAttribute("role", "status");
export const warn = (text) => { notice.textContent = text; };

export function button(text, kind, press, small = "") {
  const b = el("button", kind, text);
  b.type = "button";
  if (small) b.append(el("small", "", small));
  b.onclick = press;
  return b;
}

export const hearing = el("p", "hearing");
const WORDS = { listening: "Listening. Just speak.", speaking: "Speaking", sending: "One moment", idle: "Tap the light to speak" };
export const orb = el("button", "orb");
orb.type = "button";
export const voice = new Voice({
  send: (wav) => api("audio", wav),
  onChange: (state) => {
    orb.dataset.state = state;
    orb.style.setProperty("--level", 0);
    orb.setAttribute("aria-label", hearing.textContent = WORDS[state]);
    if (state === "listening") warn("");
  },
  onError: warn,
});
voice.onLevel = (level) => orb.style.setProperty("--level", level);
orb.onclick = () => voice.toggle();
orb.dataset.state = "idle";

export async function press(key) {
  navigator.vibrate?.(20);
  voice.hushAll();
  warn("");
  try { await api("say", { text: key }); } catch (error) { warn(error.message); }
}

// Must run inside a tap: it opens the sound, the microphone and the wake lock.
export async function turnOn(lang) {
  voice.unlock();
  const awake = async () => { try { await navigator.wakeLock?.request("screen"); } catch { /* the phone may refuse on low battery */ } };
  awake();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) awake(); });
  await api("arm", { lang });
  live.on = lang;
}

export const live = { on: "" };
export function join(onState, onAlarm) {
  let lost = false;
  connect("person", token, {
    onState,
    onSay: (message) => {
      if (message.type === "alarm") return onAlarm();
      if (message.type !== "say") return;
      if (!live.on) return;
      voice.handsFree = live.mic ?? false;
      voice.say(message);
    },
    onStatus: (ok, text = "") => {
      warn(text);
      if (ok && lost && live.on) api("arm", { lang: live.on });  // the server forgot us while we were away
      lost = !ok;
      if (text.startsWith("This link")) $("main").replaceChildren(el("h1", "", "This drill has ended"), el("p", "sub", "Ask the officer for a new link."));
    },
  });
}
