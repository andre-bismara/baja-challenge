"use strict";
// BAJA CHALLENGE (Android, 1.5.0): audio, a port of jogo/audio.py with Web Audio.
// Engine recording, generated effects (jogo/sons.py) and the music files are the PC's own.

const Audio_ = {
  ctx: null, buf: {}, estereo: true, milhas: false, nivel_efeitos: 8, nivel_musica: 8, mudo: false, sem_musica: false,
  musicas: {}, atual: null, tocando: null, pronto: false, t: 99,
};

// Settings that persist (1.5.0): volumes, stereo/mono, mute and km/h-mph are written on every change
// (Android: SharedPreferences through the BajaConfig bridge of MainActivity; elsewhere localStorage),
// nothing to save by hand and they come back when the game is opened again.
const CONFIG_BOOL = ["estereo", "milhas", "mudo", "sem_musica"], CONFIG_NIVEL = ["nivel_efeitos", "nivel_musica"];
function carregarConfig() {
  try {
    const s = (window.BajaConfig ? window.BajaConfig.ler() : localStorage.getItem("baja-config")) || "";
    if (!s) return;
    const d = JSON.parse(s);
    for (const k of CONFIG_BOOL) if (k in d) Audio_[k] = !!d[k];
    for (const k of CONFIG_NIVEL) if (k in d) Audio_[k] = Math.max(0, Math.min(10, d[k] | 0));
  } catch (e) { /* no saved settings */ }
}
function salvarConfig() {
  try {
    const o = {}; for (const k of [...CONFIG_BOOL, ...CONFIG_NIVEL]) o[k] = Audio_[k];
    const s = JSON.stringify(o);
    if (window.BajaConfig) window.BajaConfig.gravar(s); else localStorage.setItem("baja-config", s);
  } catch (e) { /* storage unavailable */ }
}
carregarConfig();

function carregarBinario(url, tipo) {
  return new Promise((ok, erro) => {
    const x = new XMLHttpRequest(); x.open("GET", url); x.responseType = tipo || "arraybuffer";
    x.onload = () => (x.status === 200 || x.status === 0) && x.response ? ok(x.response) : erro(new Error(url + " " + x.status));
    x.onerror = () => erro(new Error(url)); x.send();
  });
}

// Must run from a user gesture (touch / key) so the browser lets the sound start.
function iniciarAudio() {
  if (Audio_.ctx) { Audio_.ctx.resume(); return; }
  const AC = window.AudioContext || window.webkitAudioContext;
  Audio_.ctx = new AC();
  Audio_.mestre = Audio_.ctx.createGain(); Audio_.mestre.connect(Audio_.ctx.destination);
  const nomes = ["motor", "terra", "derrapagem", "vento", "turbo", "blowoff", "batida", "pouso", "cambio", "bipe", "largada", "trovao"];
  Promise.all(nomes.map(n => carregarBinario("pc/som_" + n + ".ogg").then(b => Audio_.ctx.decodeAudioData(b)).then(d => { Audio_.buf[n] = d; })))
    .then(() => { Audio_.pronto = true; });
  for (const n of ["menu", ...ORDEM_PISTAS]) {
    for (const st of [true, false]) {
      const a = new Audio("musica_" + n + (st ? "" : "_mono") + ".ogg"); a.loop = true; a.preload = "auto";
      Audio_.musicas[n + st] = a;
    }
  }
  if (Audio_.pendente !== undefined) Musica.tocar(Audio_.pendente);
}
const volEf = v => Audio_.mudo ? 0 : clamp(v * Audio_.nivel_efeitos / 8, 0, 1);

const Efeitos = {
  tocar(nome, volume = 1, pitch = 1, pan = 0) {
    const a = Audio_; if (!a.ctx || !a.buf[nome]) return;
    const s = a.ctx.createBufferSource(), g = a.ctx.createGain(), p = a.ctx.createStereoPanner();
    s.buffer = a.buf[nome]; s.playbackRate.value = pitch; g.gain.value = volEf(volume);
    p.pan.value = a.estereo ? clamp(pan, -1, 1) : 0;
    s.connect(g); g.connect(p); p.connect(a.mestre); s.start();
  },
};

const Musica = {
  tocar(nome) {
    const a = Audio_; a.pendente = nome;
    if (a.tocando) { a.tocando.pause(); }
    a.atual = nome; a.t = 0; a.tocando = nome ? a.musicas[nome + a.estereo] : null;
    if (a.tocando) { this.atualizar(); a.tocando.currentTime = 0; a.tocando.play().catch(() => {}); }
  },
  atualizar() {
    const a = Audio_; if (!a.tocando) return;
    const novo = a.musicas[a.atual + a.estereo];
    if (novo !== a.tocando) {
      const t = a.tocando.currentTime; a.tocando.pause(); a.tocando = novo;
      novo.addEventListener("loadedmetadata", () => { novo.currentTime = t; }, { once: true });
      try { novo.currentTime = t; } catch (e) { /* metadata not loaded yet */ }
      novo.play().catch(() => {});
    }
    // 1.5.0: songs mastered with a pocket for the engine; the opening is 50% louder and eases down over ~12 s
    const intro = a.atual === "menu" ? 1 : 1 + 0.5 * Math.exp(-a.t / 12);
    a.tocando.volume = (a.mudo || a.sem_musica) ? 0 : clamp(0.62 * intro * a.nivel_musica / 8, 0, 1);
  },
  passo(dt) { const a = Audio_; if (a.tocando && a.t < 40) { a.t += dt; this.atualizar(); } },
  pausar() { if (Audio_.tocando) Audio_.tocando.pause(); },
  retomar() { if (Audio_.tocando) Audio_.tocando.play().catch(() => {}); },
};

// One car's engine: the recorded loop played faster or slower with the revs, plus tyre, wind and turbo loops.
class SomCarro {
  constructor(carro, jogador) {
    this.jogador = jogador; this.tom = carro.tom; this.lenta = carro.rpm_marcha_lenta; this.maximo = carro.rpm_max;
    this.carga = 0; this.corte = 0; this.fontes = []; this.extras = {}; this.ativo = false; this.turboTem = !!carro.turbo;
  }
  laco(nome) {
    const a = Audio_, s = a.ctx.createBufferSource(), g = a.ctx.createGain(), p = a.ctx.createStereoPanner();
    s.buffer = a.buf[nome]; s.loop = true; g.gain.value = 0; s.connect(g); g.connect(p); p.connect(a.mestre); s.start();
    this.fontes.push(s); return { s, g, p };
  }
  iniciar() {
    if (!Audio_.ctx || !Audio_.pronto) return;
    this.motor = this.laco("motor");
    if (this.jogador) {
      for (const n of ["terra", "derrapagem", "vento"]) this.extras[n] = this.laco(n);
      if (this.turboTem) this.extras.turbo = this.laco("turbo");
    }
    this.ativo = true;
  }
  parar() { for (const s of this.fontes) { try { s.stop(); } catch (e) { /* already stopped */ } } this.fontes = []; this.ativo = false; }
  atualizar(dt, rpm, acelerador, volume = 1, vel = 0, derrapagem = 0, fora = false, turbo = 0, pan = 0) {
    if (!this.ativo) { if (Audio_.pronto && Audio_.ctx) this.iniciar(); return; }
    const a = Audio_, set = (x, v) => { x.g.gain.value = volEf(v); };
    this.motor.p.pan.value = this.jogador || !a.estereo ? 0 : clamp(pan, -1, 1);
    this.carga += (acelerador - this.carga) * Math.min(1, dt * 10);
    this.corte = Math.max(0, this.corte - dt);
    const carga = this.carga * (this.corte > 0 ? 0.15 : 1);
    const giro = clamp((rpm - this.lenta) / (this.maximo - this.lenta), 0, 1.05);
    this.motor.s.playbackRate.value = clamp(this.tom * (0.6 + 0.95 * giro), 0.3, 3);
    set(this.motor, this.jogador ? (0.35 + 0.65 * carga) * (0.7 + 0.3 * giro) * 0.62 * volume : 0.55 * volume);
    if (!this.jogador) return;
    const kmh = vel * 3.6, e = this.extras;
    e.terra.s.playbackRate.value = 0.6 + Math.min(1.2, kmh / 120); set(e.terra, Math.min(1, kmh / 60) * (fora ? 0.55 : 0.3));
    e.derrapagem.s.playbackRate.value = 0.8 + Math.min(0.5, derrapagem / 20);
    set(e.derrapagem, Math.min(1, Math.max(0, derrapagem - 2) / 8) * 0.6);
    e.vento.s.playbackRate.value = 0.7 + kmh / 300; set(e.vento, (kmh / 170) ** 2 * 0.28);
    if (e.turbo) { e.turbo.s.playbackRate.value = 0.55 + 0.6 * turbo; set(e.turbo, turbo ** 2 * 0.22); }
  }
  silenciar() { for (const x of [this.motor, ...Object.values(this.extras)]) if (x) x.g.gain.value = 0; }
  trocarMarcha() { this.corte = 0.09; }
}
