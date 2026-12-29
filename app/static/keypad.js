// A small keypad phone. Used on the home page and as the demo of a phone line.
import { el } from "/common.js";
import { key as beep } from "/sounds.js";

const LETTERS = ["", "abc", "def", "ghi", "jkl", "mno", "pqrs", "tuv", "wxyz", "", "+", ""];

export function makeKeypad({ onKey, onCall, onEnd }) {
  const phone = el("div", "nokia"), screen = el("div", "lcd"), top = el("p", "lcd-top"), main = el("p", "lcd-main"), foot = el("p", "lcd-foot");
  screen.setAttribute("aria-live", "polite");
  screen.append(top, main, foot);
  const button = (name, kind, label, press) => {
    const b = el("button", kind, label);
    b.type = "button";
    b.setAttribute("aria-label", name);
    b.onclick = press;
    return b;
  };
  const calls = el("div", "call-keys"), call = button("Answer", "answer", "", () => onCall?.()), end = button("End call", "end", "", () => onEnd?.());
  call.innerHTML = end.innerHTML = '<svg viewBox="0 0 24 24"><path d="M6.5 3.5l3 4.500-2 2.500c1 2.500 3 4.500 5.500 5.500l2.500-2 4.500 3c0 2.500-2 4-4 4C9.500 20.500 3.500 14 3 7.500c0-2 1.500-4 3.500-4z"/></svg>';
  calls.append(call, el("i", "wheel"), end);
  const keys = el("div", "keys");
  [..."123456789*0#"].forEach((label, i) => {
    const b = button(label, "key", label, () => { beep(label); onKey?.(label); });
    b.append(el("small", "", LETTERS[i]));
    keys.append(b);
  });
  phone.append(el("i", "ear"), screen, calls, keys);
  return { node: phone, write: (a, b, c = "") => { top.textContent = a; main.textContent = b; main.classList.toggle("long", b.length > 80); foot.textContent = c; }, ringing: (on) => phone.classList.toggle("ringing", on) };
}
