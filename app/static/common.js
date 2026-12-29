export const $ = (id) => document.getElementById(id);

export function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== "") node.textContent = text;
  return node;
}

export async function post(path, body, method = "POST", limit = 0) {
  const audio = body instanceof Blob;
  const response = await fetch(path, {
    method, signal: limit ? AbortSignal.timeout(limit) : undefined,
    headers: audio ? { "Content-Type": "audio/wav" } : { "Content-Type": "application/json" },
    body: audio ? body : JSON.stringify(body ?? {}),
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    throw new Error(typeof detail === "string" ? detail : "Something went wrong. Please try again.");
  }
  return response.json();
}

// Keeps a live connection and reconnects by itself.
export function connect(kind, key, { onState, onSay, onStatus = () => {} }) {
  let wait = 1000, live, heard = 0, again = 0;
  const open = () => {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${scheme}://${location.host}/ws/${kind}/${key}`);
    clearTimeout(again); live = socket; heard = Date.now();
    socket.onopen = () => { wait = 1000; onStatus(true); };
    socket.onmessage = ({ data }) => {
      const message = JSON.parse(data);
      heard = Date.now();
      if (message.type === "pong") return;
      if (message.type === "state") onState(message);
      else onSay?.(message);
    };
    socket.onclose = ({ code }) => {
      if (socket !== live) return;  // already replaced
      if (code === 4404) return onStatus(false, "This link is not valid.");
      onStatus(false, "Connection lost. Reconnecting…");
      again = setTimeout(open, wait);
      wait = Math.min(wait * 2, 5000);
    };
  };
  open();
  // A dead radio link often looks open for minutes. Ask every 6 seconds, and connect again after 20 without a word.
  const fresh = () => { const old = live; live = null; old?.close(); onStatus(false, "Connection lost. Reconnecting…"); open(); };
  setInterval(() => {
    if (live?.readyState === 1) live.send("ping");
    if (live?.readyState < 2 && Date.now() - heard > 20000) fresh();
  }, 6000);
  addEventListener("online", () => { if (live?.readyState !== 1 || Date.now() - heard > 7000) fresh(); });
  return { send: (text) => { if (live?.readyState === 1) live.send(text); } };
}

const RATE = 16000;

export function toWav(chunks, inputRate) {
  const input = new Float32Array(chunks.reduce((n, c) => n + c.length, 0));
  let at = 0;
  for (const c of chunks) { input.set(c, at); at += c.length; }
  const step = inputRate / RATE;
  const length = Math.floor(input.length / step);
  const view = new DataView(new ArrayBuffer(44 + length * 2));
  const text = (o, s) => [...s].forEach((ch, i) => view.setUint8(o + i, ch.charCodeAt(0)));
  text(0, "RIFF"); view.setUint32(4, 36 + length * 2, true); text(8, "WAVEfmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, RATE, true); view.setUint32(28, RATE * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, "data"); view.setUint32(40, length * 2, true);
  for (let i = 0; i < length; i++) {
    const from = Math.floor(i * step), to = Math.max(from + 1, Math.floor((i + 1) * step));
    let sum = 0;
    for (let j = from; j < to; j++) sum += input[j];
    const sample = Math.max(-1, Math.min(1, sum / (to - from)));
    view.setInt16(44 + i * 2, sample * 32767, true);
  }
  return new Blob([view], { type: "audio/wav" });
}

// The same sound in a quarter of the size, so it gets through on a weak signal. app/small.py unpacks it.
const STEPS = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767];
const MOVE = [-1, -1, -1, -1, 2, 4, 6, 8];
export function toSmall(chunks, inputRate, rate = RATE) {
  const size = chunks.reduce((n, c) => n + c.length, 0), input = new Float32Array(size);
  let at = 0;
  for (const c of chunks) { input.set(c, at); at += c.length; }
  const step = inputRate / rate, length = Math.floor(size / step) & ~1, out = new Uint8Array(6 + length / 2);
  out.set([83, 65, 70, 69, rate & 255, rate >> 8]);
  let value = 0, index = 0;
  for (let i = 0; i < length; i++) {
    const from = Math.floor(i * step), to = Math.max(from + 1, Math.floor((i + 1) * step));
    let sum = 0;
    for (let j = from; j < to; j++) sum += input[j];
    let left = Math.round(Math.max(-1, Math.min(1, sum / (to - from))) * 32767) - value, code = 0, change = STEPS[index] >> 3;
    if (left < 0) { code = 8; left = -left; }
    for (const [bit, part] of [[4, STEPS[index]], [2, STEPS[index] >> 1], [1, STEPS[index] >> 2]]) if (left >= part) { code |= bit; left -= part; change += part; }
    value = Math.max(-32768, Math.min(32767, code & 8 ? value - change : value + change));
    index = Math.max(0, Math.min(88, index + MOVE[code & 7]));
    out[6 + (i >> 1)] |= i & 1 ? code << 4 : code;
  }
  return new Blob([out], { type: "audio/wav" });
}

const CODES = { te: "te-IN", en: "en-IN" };

const BREATH = 0.16; // seconds between two sentences

// Where the voice really starts and stops, in seconds.
function edges(buffer) {
  const data = buffer.getChannelData(0), rate = buffer.sampleRate, step = Math.floor(rate / 200);
  const loud = (i) => { for (let k = i; k < i + step && k < data.length; k++) if (Math.abs(data[k]) > 0.012) return true; return false; };
  let a = 0, b = data.length - step;
  while (a < b && !loud(a)) a += step;
  while (b > a && !loud(b)) b -= step;
  if (a >= b) return [0, buffer.duration];
  return [Math.max(0, a / rate - 0.03), Math.min(buffer.duration, (b + step) / rate + 0.06)];
}

/* Tap once to talk. It stops by itself after a pause, sends the clip, and opens
   the microphone again when the agent has finished speaking. */
export class Voice {
  constructor({ send, onChange, onError }) {
    Object.assign(this, { send, onChange, onError });
    this.state = "idle"; // idle, speaking, listening, sending
    this.handsFree = false;
    this.queue = [];
    this.lineEnd = 0; // when the last sound ends, on the audio clock
  }

  set(state) {
    this.state = state;
    // iPhones: speak even when the ringer is off, and let the microphone work after it.
    if (navigator.audioSession && !this.call) navigator.audioSession.type = state === "listening" ? "play-and-record" : "playback";
    this.onChange(state);
  }

  // Call from a tap, so later playback is allowed by the browser.
  unlock() {
    this.context ??= new AudioContext();
    this.context.resume();
  }

  // A key was pressed or the call moved on: stop talking, stop listening.
  hushAll() {
    this.queue = [];
    this.hush?.();
    window.speechSynthesis?.cancel();
    if (this.state === "listening") this.stop(false);
  }

  async say(message) {
    // Decoded as it arrives, so the next line is ready before this one ends.
    if (message.audio) {
      this.context ??= new AudioContext();
      const bytes = Uint8Array.from(atob(message.audio), (c) => c.charCodeAt(0));
      message.sound = this.context.decodeAudioData(bytes.buffer).catch(() => null);
    }
    this.queue.push(message);
    this.arrived?.();
    if (this.playing) return;
    this.playing = true;
    if (this.state === "listening") this.stop(false);
    this.set("speaking");
    while (this.queue.length) {
      await this.clear?.();  // somebody is talking: wait until they finish
      const next = this.queue.shift();
      if (!next) break;
      this.now = next;
      if (!next.filler) this.onLine?.();
      await this.playOne(next);
      // The rest of this line is still being made: keep the microphone closed.
      if (next.more && !this.queue.length) {
        await new Promise((done) => { this.arrived = done; setTimeout(done, 5000); });
      }
    }
    this.playing = false;
    if (this.state === "speaking") this.set("idle");
    if (this.handsFree && this.state === "idle") this.listen();
  }

  // Plays without the silence around it, a breath after whatever was said last.
  async sound(buffer) {
    if (this.context.state !== "running") {
      await Promise.race([this.context.resume(), new Promise((done) => setTimeout(done, 400))]);
      if (this.context.state !== "running") return;
    }
    const [from, to] = edges(buffer);
    const source = this.context.createBufferSource(), gain = this.context.createGain();
    source.buffer = buffer;
    source.connect(gain).connect(this.out ?? this.context.destination);
    const at = Math.max(this.context.currentTime + 0.01, this.lineEnd + BREATH), end = at + to - from;
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(1, at + 0.008);
    gain.gain.setValueAtTime(1, end - 0.03);
    gain.gain.linearRampToValueAtTime(0, end);
    this.lineEnd = end;
    await new Promise((done) => {
      const limit = setTimeout(done, (end - this.context.currentTime) * 1000 + 1500);
      source.onended = () => { clearTimeout(limit); done(); };
      this.hush = () => { source.stop(); this.lineEnd = this.context.currentTime; };
      source.start(at, from, to - from);
    });
    this.hush = null;
  }

  async playOne({ text, lang, sound }) {
    const buffer = await sound;
    if (buffer) return this.sound(buffer);
    await new Promise((done) => {
      const voice = window.speechSynthesis?.getVoices().find((v) => v.lang.replace("_", "-").startsWith(lang));
      if (!voice) return done();
      const limit = setTimeout(done, 30000);
      const speech = new SpeechSynthesisUtterance(text);
      speech.lang = CODES[lang];
      speech.voice = voice;
      speech.onend = speech.onerror = () => { clearTimeout(limit); done(); };
      speechSynthesis.speak(speech);
    });
  }

  async toggle() {
    navigator.vibrate?.(15);
    this.unlock();
    if (this.state === "listening") return this.stop(true);
    if (this.state === "speaking") { this.hush?.(); window.speechSynthesis?.cancel(); return; }
    if (this.state === "idle") { this.handsFree = true; await this.listen(); }
  }

  async listen() {
    if (this.state !== "idle") return;
    this.set("listening");
    try {
      if (!navigator.mediaDevices) throw new DOMException("", "InsecureContext");
      this.context ??= new AudioContext();
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
      if (!this.ready) { await this.context.audioWorklet.addModule("/pcm.js"); this.ready = true; }
    } catch (error) {
      this.handsFree = false;
      this.release();
      this.set("idle");
      this.onError({ NotAllowedError: "Please allow the microphone, or press a key.",
        NotFoundError: "No microphone found. Please press a key.",
        InsecureContext: "The microphone needs an https link. Please press a key." }[error.name]
        ?? "Could not start the microphone. Please press a key.");
      return;
    }
    if (this.state !== "listening") return this.release();
    this.source = this.context.createMediaStreamSource(this.stream);
    this.node = new AudioWorkletNode(this.context, "pcm");
    this.chunks = [];
    let noise = 0.01, heard = 0, quiet = 0, total = 0;
    this.node.port.onmessage = ({ data }) => {
      const seconds = data.length / this.context.sampleRate;
      const level = Math.sqrt(data.reduce((s, x) => s + x * x, 0) / data.length);
      this.chunks.push(data);
      total += seconds;
      const loud = level > Math.max(0.012, noise * 2.5);
      if (loud) { heard += seconds; quiet = 0; } else { quiet += seconds; noise = noise * 0.98 + level * 0.02; }
      this.onLevel?.(Math.min(1, level * 8));
      if (heard > 0.25 && quiet > 0.75) this.stop(true);
      else if (total > 28) this.stop(heard > 0.25);
      else if (total > 12 && heard < 0.25) { this.handsFree = false; this.stop(false); }
    };
    this.source.connect(this.node);
  }

  release() {
    this.source?.disconnect();
    if (this.node) this.node.port.onmessage = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.source = this.node = this.stream = null;
  }

  async stop(sendIt) {
    if (this.state !== "listening") return;
    const chunks = this.chunks ?? [];
    this.chunks = [];
    this.release();
    if (!sendIt || !chunks.length) return this.set("idle");
    this.set("sending");
    try {
      await this.send(toWav(chunks, this.context.sampleRate));
    } catch (error) {
      this.onError(error.message);
    }
    if (this.state === "sending") this.set("idle");
  }
}
