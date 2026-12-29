// Sounds made in the page. The alarm is our own two-note pattern, on purpose unlike any official alert.
let context;
export function wake() { context ??= new AudioContext(); context.resume(); return context; }

function tone(from, length, notes, kind = "sine", loud = .3) {
  const gain = context.createGain();
  gain.connect(context.destination);
  gain.gain.setValueAtTime(0, from);
  gain.gain.linearRampToValueAtTime(loud, from + .012);
  gain.gain.setValueAtTime(loud, from + length - .03);
  gain.gain.linearRampToValueAtTime(0, from + length);
  for (const note of notes) {
    const o = context.createOscillator();
    o.type = kind; o.frequency.value = note; o.connect(gain); o.start(from); o.stop(from + length);
  }
}

export function alarm(seconds = 3) {
  wake();
  navigator.vibrate?.(Array.from({ length: Math.ceil(seconds * 2) }, () => [300, 200]).flat());
  for (let t = 0; t < seconds; t += .5) tone(context.currentTime + t, .42, t % 1 ? [660, 1320] : [990, 1980], "triangle", .42);
}

// The warning before a call: long buzzes and a low, slow three-note chime.
export function warning() {
  wake();
  navigator.vibrate?.([900, 250, 900, 250, 900, 250, 1400]);
  for (let i = 0; i < 3; i++) [392, 523, 659].forEach((n, k) => tone(context.currentTime + i * 1.5 + k * .3, .5, [n, n * 2], "triangle", .34));
}

export function ring() {  // an ordinary phone ring, one burst
  wake();
  navigator.vibrate?.([400, 200, 400]);
  for (const start of [0, .5]) for (let i = 0; i < 10; i++) tone(context.currentTime + start + i * .04, .036, [i % 2 ? 1180 : 940], "square", .1);
}

const ROWS = [697, 770, 852, 941], COLUMNS = [1209, 1336, 1477];
export function key(label) {
  wake();
  navigator.vibrate?.(14);
  const place = "123456789*0#".indexOf(label);
  if (place >= 0) tone(context.currentTime, .12, [ROWS[Math.floor(place / 3)], COLUMNS[place % 3]], "sine", .16);
}

export function lampOn() { wake(); tone(context.currentTime, .16, [523], "sine", .1); tone(context.currentTime + .1, .3, [784], "sine", .1); }
