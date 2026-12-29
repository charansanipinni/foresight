// Takes the background noise down before the voice leaves the phone, and tells a voice from a noise.
// Gentle on purpose: speech recognition copes with a little noise, but not with a voice that was filtered too hard.
const SIZE = 1024, HOP = SIZE / 2, FLOOR = .32;  // no part of the sound is lowered by more than about 10 dB
const WINDOW = Float32Array.from({ length: SIZE }, (_, i) => Math.sin(Math.PI * (i + .5) / SIZE));

function fft(re, im, back) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; }
  }
  for (let len = 2; len <= n; len <<= 1) {
    const a = (back ? 2 : -2) * Math.PI / len, half = len / 2;
    for (let k = 0; k < half; k++) {
      const c = Math.cos(a * k), s = Math.sin(a * k);
      for (let i = k; i < n; i += len) {
        const x = re[i + half] * c - im[i + half] * s, y = re[i + half] * s + im[i + half] * c;
        re[i + half] = re[i] - x; im[i + half] = im[i] - y; re[i] += x; im[i] += y;
      }
    }
  }
  if (back) for (let i = 0; i < n; i++) { re[i] /= n; im[i] /= n; }
}

const loudness = (x, from, to) => { let s = 0; for (let i = from; i < to; i++) s += x[i] * x[i]; return Math.sqrt(s / Math.max(1, to - from)); };

/** Seconds of real voice. The throat gives a regular beat of 70 to 400 a second. Breath, wind, rain and clatter do not. */
export function voice(input, rate, enough = Infinity) {
  const step = Math.max(1, Math.round(rate / 8000)), low = rate / step, n = Math.floor(input.length / step), x = new Float32Array(n);
  for (let i = 0; i < n; i++) { let s = 0; for (let j = 0; j < step; j++) s += input[i * step + j]; x[i] = s / step; }
  const size = Math.round(low * .04), hop = Math.round(low * .02), top = Math.round(low / 70), least = Math.round(low / 400);
  let found = 0;
  for (let at = 0; at + size + top < n; at += hop) {
    if (loudness(x, at, at + size) < .004) continue;
    let best = 0;
    for (let lag = least; lag <= top; lag++) {
      let same = 0, a = 1e-9, b = 1e-9;
      for (let i = at; i < at + size; i++) { same += x[i] * x[i + lag]; a += x[i] * x[i]; b += x[i + lag] * x[i + lag]; }
      best = Math.max(best, same / Math.sqrt(a * b));
    }
    if (best > .6) found += hop / low;
    if (found > enough) break;
  }
  return found;
}

/** Joins the pieces, lowers a steady noise (fan, rain, traffic) if there is one, and lifts a quiet voice. */
export function clean(chunks, rate) {
  const size = chunks.reduce((n, c) => n + c.length, 0);
  let x = new Float32Array(size), at = 0;
  for (const c of chunks) { x.set(c, at); at += c.length; }
  const levels = [];
  for (let i = 0; i + HOP <= size; i += HOP) levels.push(loudness(x, i, i + HOP));
  const order = [...levels].sort((a, b) => a - b), quiet = order[Math.floor(order.length * .1)] ?? 0, loud = order[Math.floor(order.length * .9)] ?? 0;
  if (levels.length > 12 && quiet > .002 && loud < quiet * 10) x = lower(x, levels, quiet);  // a clear voice is left exactly as it is
  let peak = 0;
  for (const v of x) peak = Math.max(peak, Math.abs(v));
  const lift = peak > .01 && peak < .35 ? Math.min(4, .35 / peak) : 1;
  return lift > 1 ? x.map((v) => v * lift) : x;
}

function lower(x, levels, quiet) {
  const bins = HOP + 1, noise = new Float32Array(bins), out = new Float32Array(x.length + SIZE), gain = new Float32Array(bins).fill(1);
  const re = new Float32Array(SIZE), im = new Float32Array(SIZE), power = new Float32Array(bins);
  const take = (at) => { for (let i = 0; i < SIZE; i++) { re[i] = (x[at + i] ?? 0) * WINDOW[i]; im[i] = 0; } fft(re, im); };
  let used = 0;
  levels.forEach((level, i) => {  // the quietest moments show what the noise alone sounds like
    if (level > quiet * 1.35 || (levels[i + 1] ?? level) > quiet * 1.35) return;
    take(i * HOP);
    for (let b = 0; b < bins; b++) noise[b] += re[b] * re[b] + im[b] * im[b];
    used += 1;
  });
  if (!used) return x;
  for (let b = 0; b < bins; b++) noise[b] /= used;
  for (let at = -HOP; at < x.length; at += HOP) {
    take(at);
    for (let b = 0; b < bins; b++) power[b] = re[b] * re[b] + im[b] * im[b];
    for (let b = 0; b < bins; b++) {
      const near = (power[Math.max(0, b - 1)] + power[b] + power[Math.min(bins - 1, b + 1)]) / 3;
      const goal = Math.max(FLOOR, Math.sqrt(Math.max(0, 1 - 1.5 * noise[b] / (near + 1e-12))));
      gain[b] = goal > gain[b] ? goal : gain[b] * .6 + goal * .4;  // opens at once, closes slowly: word ends stay
    }
    for (let b = 0; b < SIZE; b++) { const g = gain[b <= HOP ? b : SIZE - b]; re[b] *= g; im[b] *= g; }
    fft(re, im, true);
    for (let i = 0; i < SIZE; i++) if (at + i >= 0) out[at + i] += re[i] * WINDOW[i];
  }
  return out.subarray(0, x.length);
}
