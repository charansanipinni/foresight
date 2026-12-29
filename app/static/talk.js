// A real two-way call. The microphone stays open, so people can interrupt, as they would on a phone.
import { toSmall, Voice } from "/common.js";
import { clean, voice } from "/clean.js";

const FRAME = 0.02;        // seconds per decision
const PAUSE = 0.7;         // this much silence means they have finished. If they go on, the server puts both parts together
const SHORT = 0.6;         // after a few words, such as "yes" or "I'm safe"
const BEFORE = 0.35;       // kept from before the first loud sound, so no word is cut

export class Call {
  constructor({ send, onState, onError, onTalking, onNoise, onGap }) {
    Object.assign(this, { send, onState, onError, onTalking, onNoise, held: [], muted: false, on: false, talking: false, waiting: 0 });
    this.player = new Voice({ send: async () => {}, onChange: () => this.changed(), onError });
    this.player.call = true;
    this.player.onLine = () => { clearTimeout(this.slow); if (this.asked) onGap?.(Math.round(performance.now() - this.asked)); this.asked = 0; };
    this.player.clear = () => new Promise((done) => {
      const look = () => (this.talking ? setTimeout(look, 60) : done());
      look();
    });
  }

  get speaking() { return this.player.state === "speaking" && Boolean(this.player.hush || window.speechSynthesis?.speaking); }
  changed() { this.onState(this.talking ? "you" : this.player.state === "speaking" ? "agent" : this.waiting ? "thinking" : "listening"); }

  // An answer to older words waits while somebody speaks. It is dropped once their new words were heard.
  say(message) {
    if (message.chat && this.talking) return this.held.push(message);
    this.player.say(message);
  }
  resume() {
    const held = this.held; this.held = [];
    if (this.on) for (const m of held) this.player.say(m);
    this.onNoise?.();
  }

  // Must run inside a tap.
  async open() {
    if (navigator.audioSession) navigator.audioSession.type = "play-and-record";
    this.player.unlock();
    const c = this.context = this.player.context;
    this.ears = c.createAnalyser(); this.mouth = c.createAnalyser();
    for (const a of [this.ears, this.mouth]) { a.fftSize = 256; a.smoothingTimeConstant = .72; }
    this.player.out = this.mouth;
    this.mouth.connect(c.destination);
    if (!navigator.mediaDevices) throw new Error("The microphone needs an https link. You can still answer with keys.");
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, voiceIsolation: true, channelCount: 1 } });
    } catch (error) {
      throw new Error(error.name === "NotAllowedError" ? "The microphone is blocked. Allow it in the browser, or answer with keys." : "No microphone found. You can still answer with keys.");
    }
    await c.audioWorklet.addModule("/pcm.js");
    this.node = new AudioWorkletNode(c, "pcm");
    this.source = c.createMediaStreamSource(this.stream);
    const deep = c.createBiquadFilter();  // wind, traffic and handling noise sit below the voice
    deep.type = "highpass"; deep.frequency.value = 110;
    this.source.connect(deep);
    deep.connect(this.ears);
    deep.connect(this.node);
    this.reset();
    let part = [], size = 0;
    this.node.port.onmessage = ({ data }) => {
      part.push(data); size += data.length;
      if (size < c.sampleRate * FRAME) return;
      const frame = new Float32Array(size);
      let at = 0;
      for (const p of part) { frame.set(p, at); at += p.length; }
      part = []; size = 0;
      if (this.on && !this.muted) this.hear(frame, frame.length / c.sampleRate);
    };
  }

  reset() { this.talking = false; this.kept = []; this.loud = 0; this.quiet = 0; this.voiced = 0; this.noise ??= .006; this.levels = []; }

  hear(frame, seconds) {
    const level = Math.sqrt(frame.reduce((s, x) => s + x * x, 0) / frame.length), agent = this.speaking;
    // While the agent speaks, only a clear, steady voice counts, so its own echo does not stop it.
    const loud = level > (agent ? Math.max(.04, this.noise * 6) : Math.max(.011, this.noise * 2.6));
    this.kept.push(frame);
    this.levels.push(level);
    if (this.levels.length > 150) this.levels.shift();
    if (this.talking && this.levels.length === 150 && this.kept.length % 25 === 0) {
      // Rain or a fan that started now: nobody talks three seconds without a gap, so the quietest moments are the noise.
      this.noise = Math.max(this.noise, [...this.levels].sort((a, b) => a - b)[15]);
    }
    if (!this.talking) {
      if (!loud && !agent) this.noise = this.noise * .97 + level * .03;
      this.loud = Math.max(0, this.loud + (loud ? seconds : -seconds / 2));
      while (this.kept.length * seconds > BEFORE + this.loud) this.kept.shift();
      if (this.loud < (agent ? .24 : .09)) return;
      this.talking = true; this.quiet = 0; this.voiced = this.loud; this.since = performance.now();
      this.cut = agent ? this.player.now : null;
      const old = (m) => m.chat || m.question || m.filler;
      this.held.push(...this.player.queue.filter((m) => old(m) && !m.filler));
      this.player.queue = this.player.queue.filter((m) => !old(m));
      if (agent) { this.player.hush?.(); window.speechSynthesis?.cancel(); }
      this.onTalking();
      return this.changed();
    }
    if (loud) { this.voiced += seconds; this.quiet = 0; } else this.quiet += seconds;
    const long = this.kept.length * seconds;
    if (performance.now() - this.since > 8000) { this.since = performance.now(); this.onTalking(); }
    const pause = this.voiced < 1.2 ? SHORT : PAUSE;
    if (this.quiet < pause && long < 25) return;
    const chunks = this.kept, enough = this.voiced > .16, cut = this.cut;
    this.reset();
    const sound = enough && clean(chunks, this.context.sampleRate);
    if (sound && voice(sound, this.context.sampleRate, .1) > .1) this.pass([sound], cut, pause); else { if (cut) this.player.say(cut); this.resume(); this.changed(); }
  }

  async pass(chunks, cut, pause) {
    this.waiting += 1;
    const old = this.held; this.held = [];  // answers to older words: only needed if this was a noise
    this.asked = performance.now() - pause * 1000;  // the moment they stopped speaking
    this.changed();
    clearTimeout(this.slow);
    // If the answer takes long, say "one moment" instead of leaving a silence.
    if (!cut) this.slow = setTimeout(() => { if (this.moment && this.on && this.waiting && !this.talking && this.player.state !== "speaking") this.player.say({ ...this.moment, filler: true }); }, 1100);
    let again = false;
    try { again = !(await this.send((rate) => toSmall(chunks, this.context.sampleRate, rate)))?.heard; }
    catch (error) { again = true; if (!cut) this.onError(error.message); }
    this.waiting -= 1;
    if (again) this.held.unshift(...old);
    if (again && cut && this.on && !this.talking && this.player.state !== "speaking") this.player.say(cut);  // it was only noise: finish the sentence
    if (again && !this.talking && !this.waiting) this.resume();
    this.changed();
  }

  start() { this.reset(); this.on = true; this.changed(); }
  stop() { this.on = false; this.reset(); this.player.hushAll(); }
  close() { this.stop(); this.stream?.getTracks().forEach((t) => t.stop()); }
}

/* The call is drawn as a wall of small windows. They light up with the voice: lamp yellow for Foresight, sky blue for you. */
export function windows(canvas, call) {
  const g = canvas.getContext("2d"), COLS = 13, ROWS = 9, bins = new Uint8Array(128), heat = new Float32Array(COLS);
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const draw = (now) => {
    if (!canvas.isConnected) return;
    requestAnimationFrame(draw);
    const r = Math.min(devicePixelRatio, 2), w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * r)) { canvas.width = Math.round(w * r); canvas.height = Math.round(h * r); }
    g.setTransform(r, 0, 0, r, 0, 0);
    g.clearRect(0, 0, w, h);
    const you = call.talking, from = you ? call.ears : call.mouth;
    if (from) from.getByteFrequencyData(bins);
    const cw = w / COLS, ch = h / ROWS, wait = call.waiting > 0 && !you;
    for (let x = 0; x < COLS; x++) {
      const near = Math.abs(x - (COLS - 1) / 2), bin = 2 + Math.round(near * 4.2);
      const goal = wait ? .18 + .16 * Math.sin(now / 160 - near) : Math.min(1, (bins[bin] / 255) * (1.25 - near * .05));
      heat[x] += (goal - heat[x]) * (calm ? .06 : goal > heat[x] ? .5 : .14);
      for (let y = 0; y < ROWS; y++) {
        const far = Math.abs(y - (ROWS - 1) / 2) / ((ROWS - 1) / 2), lit = Math.max(0, Math.min(1, (heat[x] - far * .8) * 4 + .12));
        g.fillStyle = you ? `rgba(150,205,255,${.07 + lit * .93})` : `rgba(255,${196 + 26 * lit},${110 + 60 * lit},${.07 + lit * .93})`;
        if (lit > .5) { g.shadowColor = you ? "#7fc0ff" : "#ffb648"; g.shadowBlur = 16 * lit; } else g.shadowBlur = 0;
        g.beginPath(); g.roundRect(x * cw + cw * .17, y * ch + ch * .13, cw * .66, ch * .74, 3); g.fill();
      }
    }
    g.shadowBlur = 0;
  };
  requestAnimationFrame(draw);
}
