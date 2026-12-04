"use strict";
// BAJA CHALLENGE (Android, 1.5.0): game states, HUD, cockpit, menus, input and main loop.
// Port of jogo/jogo.py and jogo/painel.py; the game logic is the PC's, drawn with WebGL2 + a 2D overlay.

const VERSAO = "1.7.0";
const PILOTOS_IA = ["Rita Poeira", "Zé Lameiro", "Duda Turbo", "Caio Cascalho", "Bia Barranco"];
const ui = document.getElementById("u").getContext("2d");
const A = { carros: {}, props: {}, tex: {}, ceus: {} };           // loaded assets
const COR = { laranja: [255, 128, 0], amarelo: [255, 255, 0], branco: [255, 255, 255], cinza: [175, 175, 175],
              verde: [128, 255, 0], vermelho: [255, 0, 0] };
const css = (c, a = 1) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

// ------------------------------------------------------------------ 2D helpers (ui units: y up, 0.5 = top)
const ux = x => 640 + x * 720, uy = y => 360 - y * 720;
function caixa(x, y, w, h, c, a, centro) {               // x,y = top-left (or centre); sizes in ui units
  ui.fillStyle = css(c, a);
  if (centro) ui.fillRect(ux(x - w / 2), uy(y + h / 2), w * 720, h * 720); else ui.fillRect(ux(x), uy(y), w * 720, h * 720);
}
function texto(s, x, y, escala, cor, centro) {
  ui.font = `bold ${Math.round(18 * escala)}px sans-serif`;
  ui.fillStyle = css(cor || COR.branco); ui.textAlign = centro ? "center" : "left"; ui.textBaseline = centro ? "middle" : "top";
  const linhas = String(s).split("\n"), alt = 18 * escala * 1.3;
  linhas.forEach((l, i) => ui.fillText(l, ux(x), uy(y) + (centro ? (i - (linhas.length - 1) / 2) * alt : i * alt)));
}
const fmt = t => { if (t == null) return "--:--.--"; const m = Math.floor(t / 60); return m + ":" + (t - 60 * m).toFixed(2).padStart(5, "0"); };

// ------------------------------------------------------------------ state
const J = {
  estado: "carregando", sel_carro: 0, sel_pista: 0, camera_modo: 0, camera_ant: 0, camera_t: 1, pausa: false, linha_pausa: 0,
  pista: null, carros: [], pilotos: [], jogador: null, piloto_auto: null, t_abertura: 0, carro_abertura: -1,
  cam: [0, 3, -8], olhar: [0, 1, 0], fov: 70, painel_y: -0.6, alvos: [], tempo: 0, contagem: 0, ultimo_bipe: 4, tempo_ja: 0,
  vitrine: null, rodar: 0,
  modo: "livre", voltas: VOLTAS, camp: null,                // free race / championship (1.5.0)
  raios: [], rel_flash: [], trovoes: [], t_rel: 0, rel_espera: 4,
};
const ITENS_PAUSA = ["continuar", "saida", "efeitos", "musica", "unidade", "menu"];
const FOV = [68, 70, 80, 72];
const ar = Audio_;

function modoBotoes() { document.body.className = J.estado === "camp_fim" ? "menu" : J.estado === "corrida" || J.estado === "contagem" || J.estado === "fim" ? "corrida" : J.estado; }

// ------------------------------------------------------------------ assets
function rgbaDeRgb(u8, n) { const o = new Uint8Array(n * 4); for (let i = 0; i < n; i++) { o[i * 4] = u8[i * 3]; o[i * 4 + 1] = u8[i * 3 + 1]; o[i * 4 + 2] = u8[i * 3 + 2]; o[i * 4 + 3] = 255; } return o; }
const carregarImagem = url => new Promise((ok, erro) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => erro(new Error(url)); i.src = url; });

async function carregarAssets(progresso) {
  const [idx, buf] = await Promise.all([carregarBinario("pc/pc.json", "json"), carregarBinario("pc/pc.bin")]);
  const f32 = r => new Float32Array(buf, r.o, r.n), i8 = r => new Int8Array(buf, r.o, r.n), u8 = r => new Uint8Array(buf, r.o, r.n);
  const malha = m => R.mesh(f32(m.p), i8(m.n), rgbaDeRgb(u8(m.c), m.nv));
  const sombra = R.mesh(new Float32Array([-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, -.5, 0, .5, .5, 0, -.5, .5, 0]), null,
                        new Uint8Array(Array(6).fill([0, 0, 0, 90]).flat()), null);
  for (const [k, m] of Object.entries(idx.carros)) {
    const bx = Math.max(...m.eixos.map(e => Math.abs(e[0]))), bz = Math.max(...m.eixos.map(e => Math.abs(e[2])));
    A.carros[k] = { corpoMesh: malha(m.corpo), rodasMesh: m.rodas.map(malha), eixos: m.eixos, raios: m.raios, frente: m.frente,
                    sombra, sx: bx * 2.5, sz: bz * 3.0 };
    progresso && progresso(k);
  }
  for (const [k, p] of Object.entries(idx.props)) A.props[k] = { pos: f32(p.p), col: u8(p.c) };
  for (const n of ORDEM_PISTAS) A.tex[n] = R.texture(await carregarImagem("pc/tex_" + n + ".png"), true);
  for (const n of ["sky_sunset", "sky_default", "ceu_cidade", "ceu_apocalipse"]) A.ceus[n] = R.texture(await carregarImagem("ceu/" + n + ".jpg"), false);
  // showroom floor and plinth
  const v = Acc();
  v.quad([-100, 0, -100], [-100, 0, 100], [100, 0, 100], [100, 0, -100], [200, 165, 110, 255]);
  A.chaoVitrine = v.build();
  const p = Acc(); p.prim(Prim.cube, xf([0, 0.05, 0], null, [7, 0.1, 7]), [60, 60, 65, 255]); A.plataforma = p.build();
}

function desenharModeloParado(chave, x, rotY) {
  const m = A.carros[chave], raiz = xf([x, 0.1, 0], [0, rotY, 0]);
  R.draw(m.corpoMesh, raiz);
  m.eixos.forEach((e, k) => R.draw(m.rodasMesh[k], M4.mul(raiz, xf(e, null)), { offset: true }));
  R.draw(m.sombra, M4.mul(raiz, xf([0, 0.04, 0], [90, 0, 0], [m.sx, m.sz, 1])), { unlit: true });
}

// ------------------------------------------------------------------ states
function limparCorrida() {
  zerarRaios();
  for (const c of J.carros) c.som && c.som.parar();
  J.carros = []; J.pilotos = []; J.jogador = null; J.piloto_auto = null;
  if (J.pista) { J.pista.destruir(); J.pista = null; }
  J.pausa = false;
}
// 10 s intro recorded from the PC game (1.7.0); fades are baked into the frames and the sound
const INTRO = { q: [], som: null };
function carregarIntro() {
  return Promise.all(Array.from({ length: 200 }, (_, i) => carregarImagem("intro/q" + String(i).padStart(3, "0") + ".jpg"))).then(q => { INTRO.q = q; });
}
function abrirIntro() {
  J.estado = "intro"; J.t_intro = 0; document.body.className = "abertura";
  INTRO.som = new Audio("intro/intro.ogg");
  INTRO.som.volume = (ar.mudo || ar.sem_musica) ? 0 : clamp(0.62 * ar.nivel_musica / 8, 0, 1);
  INTRO.som.play().catch(() => {});
}
function fecharIntro() { INTRO.som.pause(); INTRO.q = []; abrirAbertura(); }
function abrirAbertura() {
  limparCorrida(); J.estado = "abertura"; J.t_abertura = 0; J.carro_abertura = 0; J.rodar = 0; modoBotoes();
  Musica.tocar("menu");
}
function abrirMenu() {
  limparCorrida(); J.estado = "menu"; J.rodar = 0; modoBotoes(); Musica.tocar("menu");
}
function escolherCarro(i) { J.sel_carro = mod(i, ORDEM_CARROS.length); }
function escolherPista(i) { if (J.modo === "campeonato") return; J.sel_pista = mod(i, ORDEM_PISTAS.length); }
function alternarModo() { J.modo = J.modo === "livre" ? "campeonato" : "livre"; J.camp = null; if (J.modo === "campeonato") J.sel_pista = 0; }
function ciclarVoltas() { J.voltas = J.voltas < VOLTAS_MAX ? J.voltas + 1 : VOLTAS_MIN; }
function mudarVoltas(p) { J.voltas = clamp(J.voltas + p, VOLTAS_MIN, VOLTAS_MAX); }

function iniciarCorrida() {
  limparCorrida();
  const chaveJ = ORDEM_CARROS[J.sel_carro];
  if (J.modo === "campeonato") {                          // same three rivals for all five races
    if (!J.camp) {
      const rivais = ORDEM_CARROS.filter(k => k !== chaveJ).sort(() => Math.random() - 0.5).slice(0, 3), nm = PILOTOS_IA.slice().sort(() => Math.random() - 0.5);
      J.camp = { etapa: 0, pos: {}, tempo: {}, rivais, nomes: Object.fromEntries(rivais.map((k, i) => [k, nm[i]])) };
    }
    J.sel_pista = J.camp.etapa;
  }
  const dados = PISTAS[ORDEM_PISTAS[J.sel_pista]];
  R.state.bright = dados.brilho || 1;
  J.pista = new Pista(dados, J.sel_pista, A); J.pista.chave = ORDEM_PISTAS[J.sel_pista];
  const outros = J.camp ? J.camp.rivais.slice() : ORDEM_CARROS.filter(k => k !== chaveJ).sort(() => Math.random() - 0.5).slice(0, 3);
  const nomes = J.camp ? outros.map(k => J.camp.nomes[k]) : PILOTOS_IA.slice().sort(() => Math.random() - 0.5).slice(0, 3);
  const grid = [[-10, -3.5], [-10, 3.5], [-18, -3.5], [-18, 3.5]], ordem = [...outros.slice(0, 3), chaveJ], hab = [0.95, 0.91, 0.87];
  const n = J.pista.n;
  ordem.forEach((chave, pos) => {
    const jog = chave === chaveJ;
    const c = new Carro(chave, CARROS[chave], J.pista, A, jog, jog ? "Você" : nomes[pos]);
    c.posicionar(mod(n + grid[pos][0], n), grid[pos][1]); c.prepararCorrida();
    c.som = new SomCarro(CARROS[chave], jog); c.som.iniciar();
    c.ao_trocar_marcha = k => { if (k.jogador && k.som) { k.som.trocarMarcha(); Efeitos.tocar("cambio", 0.5); } };
    c.ao_bater = (k, forca) => { if (k.jogador || distCamera(k) < 40) Efeitos.tocar("batida", Math.min(1, forca / 14) * (k.jogador ? 1 : 0.5), 0.9 + Math.random() * 0.2, panDe(k)); };
    c.ao_pousar = (k, forca) => { if (k.jogador) Efeitos.tocar("pouso", Math.min(1, forca / 12), 0.9 + Math.random() * 0.2); };
    c.ao_soltar_turbo = (k, pressao) => { if (k.jogador) Efeitos.tocar("blowoff", pressao * 0.6); };
    J.carros.push(c);
    if (jog) J.jogador = c; else J.pilotos.push(new PilotoIA(c, hab[pos], grid[pos][1]));
  });
  J.tempo = 0; J.contagem = 3.999; J.ultimo_bipe = 4; J.estado = "contagem"; J.centro = ""; modoBotoes();
  Musica.tocar(null);
  J.camera_ant = J.camera_modo; J.camera_t = 1; posicionarCamera(true);
}

// ------------------------------------------------------------------ camera
function poseCamera(modo, c, fwd) {
  const a = [c.x, c.y, c.z], v = (k, y) => [a[0] + fwd[0] * k, a[1] + y, a[2] + fwd[2] * k];
  if (modo === 0) return [v(-9.5, 3.6), v(5, 1.0)];
  if (modo === 1) return [v(-5.0, 2.8), v(4, 1.0)];
  if (modo === 2) return [v(0.3, 1.25), v(20, 1.1)];
  return [v(3.2, 1.5), v(24, 0.9)];
}
const lerp3 = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
function posicionarCamera(inst, dt) {
  const c = J.jogador, h = rad(c.h), fwd = [Math.sin(h), 0, Math.cos(h)];
  dt = dt || 0;
  J.camera_t = inst ? 1 : Math.min(1, J.camera_t + dt / 0.9);
  const e = J.camera_t * J.camera_t * (3 - 2 * J.camera_t);
  const [pa, oa] = poseCamera(J.camera_ant, c, fwd), [pb, ob] = poseCamera(J.camera_modo, c, fwd);
  const des = lerp3(pa, pb, e), olhar = lerp3(oa, ob, e);
  const chao = J.pista.consultar(des[0], des[2], c.idx).h; des[1] = Math.max(des[1], chao + 0.7);
  // view 1 is rigid, view 0 trails softly with the car's velocity added to the target (1.5.0: no lag drift)
  const seguindo = J.camera_modo === 0 && J.camera_t >= 1;
  if (inst || !seguindo) J.cam = des;
  else { des[0] += c.vx / 6; des[2] += c.vz / 6; J.cam = lerp3(J.cam, des, Math.min(1, dt * 6)); }
  J.olhar = olhar;
  const fb = FOV[J.camera_ant] + (FOV[J.camera_modo] - FOV[J.camera_ant]) * e, alvo = fb + Math.min(22, Math.abs(c.vf) * 0.48);
  J.fov += (alvo - J.fov) * Math.min(1, dt * 2);
  c.visivel = Math.hypot(J.cam[0] - c.x, J.cam[1] - c.y, J.cam[2] - c.z) > 3.3;
  const alvoY = J.camera_modo === 2 ? 0 : -0.6;
  J.painel_y = inst ? alvoY : J.painel_y + (alvoY - J.painel_y) * Math.min(1, dt * 5);
}
function distCamera(c) { return Math.hypot(J.cam[0] - c.x, J.cam[1] - c.y, J.cam[2] - c.z); }
function panDe(c) {
  const f = M4.look(J.cam, J.olhar).x, rel = [c.x - J.cam[0], c.y - J.cam[1], c.z - J.cam[2]], d = Math.max(1, Math.hypot(...rel));
  return (rel[0] * f[0] + rel[1] * f[1] + rel[2] * f[2]) / d;
}

// ------------------------------------------------------------------ input
let teclas = 0, toque = 0, pulso = 0, anterior = 0;
const mascara = () => teclas | toque | padMask();
function tecla(t) {                       // key events, same names as the PC version
  if (t === "m") { ar.mudo = !ar.mudo; Musica.atualizar(); salvarConfig(); }
  if (t === "n") { ar.sem_musica = !ar.sem_musica; Musica.atualizar(); salvarConfig(); }
  if (J.estado === "carregando") return;
  if (J.pausa) { teclaPausa(t); return; }
  if (J.estado === "intro") { if (t === "enter" || t === "space" || t === "tap") fecharIntro(); return; }
  if (J.estado === "abertura") { if (t === "enter" || t === "space" || t === "tap") abrirMenu(); return; }
  if (J.estado === "menu") {
    if (t === "right arrow" || t === "d") escolherCarro(J.sel_carro + 1);
    else if (t === "left arrow" || t === "a") escolherCarro(J.sel_carro - 1);
    else if (t === "down arrow" || t === "s") escolherPista(J.sel_pista + 1);
    else if (t === "up arrow" || t === "w") escolherPista(J.sel_pista - 1);
    else if (t === "enter" || t === "space") iniciarCorrida();
    else if (t === "tab") alternarModo();
    else if (t === "e") mudarVoltas(1);
    else if (t === "q") mudarVoltas(-1);
    return;
  }
  if (J.estado === "camp_fim") { if (t === "enter") { J.camp = null; abrirMenu(); } return; }
  if (t === "escape" || t === "p") abrirPausa();
  else if (t === "c") { J.camera_ant = J.camera_modo; J.camera_modo = (J.camera_modo + 1) % 4; J.camera_t = 0; Efeitos.tocar("bipe", 0.25); }
  else if (t === "r") { if (J.estado === "fim") { if (!J.camp) iniciarCorrida(); } else if (J.jogador) J.jogador.voltarParaPista(); }
  else if (t === "enter" && J.estado === "fim") {
    if (J.camp) { registrarEtapa(); J.camp.etapa++; if (J.camp.etapa >= ORDEM_PISTAS.length) abrirResultadoCampeonato(); else iniciarCorrida(); }
    else abrirMenu();
  }
}
const BITS = { 1: "left arrow", 2: "right arrow", 4: "up arrow", 8: "down arrow", 128: "enter", 256: "escape", 512: "c", 1024: "r" };
function eventosDeBotoes() {
  const m = mascara(), novos = (m & ~anterior) | pulso; anterior = m; pulso = 0;
  for (const b of [1, 2, 4, 8, 128, 256, 512, 1024]) if (novos & b) { iniciarAudio(); tecla(BITS[b]); }
}
function padMask() {
  let m = 0;
  for (const p of (navigator.getGamepads ? navigator.getGamepads() : [])) {
    if (!p) continue;
    const d = i => p.buttons[i] && p.buttons[i].pressed;
    if (d(14) || p.axes[0] < -0.4) m |= 1; if (d(15) || p.axes[0] > 0.4) m |= 2;
    if (d(12)) m |= 4; if (d(13)) m |= 8; if (d(0) || d(7)) m |= 16; if (d(2) || d(6)) m |= 32;
    if (d(1) || d(5)) m |= 64; if (d(3)) m |= 512; if (d(9)) m |= 128; if (d(8)) m |= 256;
  }
  return m;
}
const KEYS = { ArrowLeft: 1, KeyA: 1, ArrowRight: 2, KeyD: 2, ArrowUp: 4, KeyW: 4, ArrowDown: 8, KeyS: 8, KeyZ: 16, KeyX: 32,
               Space: 64, Enter: 128, Escape: 256, KeyP: 256, KeyC: 512, KeyR: 1024 };
addEventListener("keydown", e => { const b = KEYS[e.code] || 0; teclas |= b; pulso |= b; if (e.code === "KeyM") tecla("m"); if (e.code === "KeyN") tecla("n");
  if (e.code === "Tab") { e.preventDefault(); tecla("tab"); } if (e.code === "KeyQ") tecla("q"); if (e.code === "KeyE") tecla("e"); iniciarAudio(); });
addEventListener("keyup", e => { teclas &= ~(KEYS[e.code] || 0); });
const botoes = [...document.querySelectorAll(".b")];
function lerToques(e) {
  e.preventDefault();
  toque = 0;
  for (const t of e.touches) { const el = document.elementFromPoint(t.clientX, t.clientY); if (el && el.dataset.k) toque |= +el.dataset.k; }
  if (e.type === "touchstart") for (const t of e.changedTouches) {
    const el = document.elementFromPoint(t.clientX, t.clientY);
    if (el && el.dataset.k) pulso |= +el.dataset.k;     // 1.4.1: only a NEW touch pulses; touchmove jitter used to re-fire the menu button and close it again
    else if (el) toqueNaTela(t.clientX, t.clientY);
  }
  for (const b of botoes) b.classList.toggle("on", !!(toque & +b.dataset.k));
  iniciarAudio();
}
for (const n of ["touchstart", "touchmove", "touchend", "touchcancel"]) addEventListener(n, lerToques, { passive: false });
document.getElementById("u").addEventListener("mousedown", e => { toqueNaTela(e.clientX, e.clientY); iniciarAudio(); });
function toqueNaTela(cx, cy) {
  const r = document.getElementById("u").getBoundingClientRect(), x = (cx - r.left) / r.width * 1280, y = (cy - r.top) / r.height * 720;
  if (J.estado === "abertura" || J.estado === "intro") { tecla("tap"); return; }
  for (const a of J.alvos) if (x >= a.x && x <= a.x + a.w && y >= a.y && y <= a.y + a.h) { a.fn(); return; }
}

// ------------------------------------------------------------------ pause menu
function rotuloPausa(item) {
  const barra = n => "[" + "|".repeat(n) + ".".repeat(10 - n) + "] " + n;
  return { continuar: "Continuar", saida: "Saída de áudio:  " + (ar.estereo ? "Estéreo" : "Mono"),
           efeitos: "Volume dos sons  " + barra(ar.nivel_efeitos), musica: "Volume da música  " + barra(ar.nivel_musica),
           unidade: "Velocidade:  " + (ar.milhas ? "milhas/h (mph)" : "km/h"), menu: "Menu principal" }[item];
}
function abrirPausa() { J.pausa = true; J.linha_pausa = 0; for (const c of J.carros) c.som && c.som.silenciar(); Musica.pausar(); }
function fecharPausa() { J.pausa = false; if (J.estado !== "menu" && J.estado !== "abertura") Musica.retomar(); }
function clicarPausa(i) {
  J.linha_pausa = i; const item = ITENS_PAUSA[i];
  if (item === "continuar") fecharPausa();
  else if (item === "menu") { J.pausa = false; J.camp = null; abrirMenu(); }
  else if (item === "saida" || item === "unidade") ajustarPausa(1);
  else { const k = "nivel_" + item; ar[k] = (ar[k] + 1) % 11; Musica.atualizar(); salvarConfig(); }
}
function ajustarPausa(passo) {
  const item = ITENS_PAUSA[J.linha_pausa];
  if (item === "saida") ar.estereo = !ar.estereo; else if (item === "unidade") ar.milhas = !ar.milhas;
  else if (item === "efeitos" || item === "musica") { const k = "nivel_" + item; ar[k] = clamp(ar[k] + passo, 0, 10); }
  else return;
  Musica.atualizar(); salvarConfig(); Efeitos.tocar("bipe", 0.5);
}
function teclaPausa(t) {
  if (t === "escape" || t === "p") fecharPausa();
  else if (t === "up arrow" || t === "w") J.linha_pausa = mod(J.linha_pausa - 1, ITENS_PAUSA.length);
  else if (t === "down arrow" || t === "s") J.linha_pausa = mod(J.linha_pausa + 1, ITENS_PAUSA.length);
  else if (t === "left arrow" || t === "a") ajustarPausa(-1);
  else if (t === "right arrow" || t === "d") ajustarPausa(1);
  else if (t === "enter" || t === "space") { if (["continuar", "menu", "saida", "unidade"].includes(ITENS_PAUSA[J.linha_pausa])) clicarPausa(J.linha_pausa); }
}

// ------------------------------------------------------------------ championship (1.5.0)
function registrarEtapa() {
  classificacao().forEach((car, i) => {
    (J.camp.pos[car.chave] = J.camp.pos[car.chave] || []).push(i + 1);
    J.camp.tempo[car.chave] = (J.camp.tempo[car.chave] || 0) + (car.terminou ? car.tempo_final : J.tempo);
  });
}
function tabelaCampeonato() {
  const l = Object.entries(J.camp.pos).map(([k, h]) => [k, h.reduce((a, b) => a + b, 0) / h.length, h, h.filter(v => v === 1).length]);
  l.sort((a, b) => a[1] - b[1] || b[3] - a[3] || (J.camp.tempo[a[0]] || 0) - (J.camp.tempo[b[0]] || 0));
  return l;
}
function abrirResultadoCampeonato() {
  limparCorrida(); J.estado = "camp_fim"; J.rodar = 0; modoBotoes(); Musica.tocar("menu");
}
// ------------------------------------------------------------------ lightning (1.5.0, Ruínas do Apocalipse)
function zerarRaios() {
  for (const r of J.raios) r.malhas.forEach(R.destroyMesh);
  J.raios = []; J.rel_flash = []; J.trovoes = []; J.t_rel = 0; J.rel_espera = 2 + Math.random() * 3; R.state.flash = 0;
}
function dispararRaio() {
  const cam = J.cam, fr = [J.olhar[0] - cam[0], J.olhar[2] - cam[2]];
  const yaw = (Math.random() * 2 - 1) * 1.2, c = Math.cos(yaw), s_ = Math.sin(yaw);
  let dx = fr[0] * c - fr[1] * s_, dz = fr[0] * s_ + fr[1] * c; const nn = Math.hypot(dx, dz) || 1;
  const dist = 170 + Math.random() * 350, bx = cam[0] + dx / nn * dist, bz = cam[2] + dz / nn * dist;
  const rnd = (a, b) => a + Math.random() * (b - a), pts = []; let x = bx, z = bz;
  for (let k = 0; k < 15; k++) { pts.push([x, 240 * (1 - k / 14), z]); x += rnd(-14, 14); z += rnd(-14, 14); }
  const ramos = [[pts, 1.1]];
  for (let f = 0; f < 2; f++) {
    const i0 = 3 + Math.floor(Math.random() * 7), r_ = []; let x2 = pts[i0][0], z2 = pts[i0][2];
    for (let k = 0; k < 6; k++) { r_.push([x2, pts[i0][1] - k * 16, z2]); x2 += rnd(8, 22) * (Math.random() < 0.5 ? -1 : 1); z2 += rnd(8, 22) * (Math.random() < 0.5 ? -1 : 1); }
    ramos.push([r_, 0.6]);
  }
  const L = Acc(), lx = -(bz - cam[2]) / dist, lz = (bx - cam[0]) / dist;   // ribbon is perpendicular to the view direction
  for (const [r, w] of ramos) for (let k = 0; k + 1 < r.length; k++) {
    const a = r[k], b = r[k + 1], wa = w * (1 + a[1] / 240), wb = w * (1 + b[1] / 240);
    L.quad([a[0] - lx * wa, a[1], a[2] - lz * wa], [a[0] + lx * wa, a[1], a[2] + lz * wa], [b[0] + lx * wb, b[1], b[2] + lz * wb], [b[0] - lx * wb, b[1], b[2] - lz * wb], [235, 228, 255, 255]);
  }
  J.raios.push({ malhas: [].concat(L.build()), t: 0.42 });
  J.t_rel = 0; J.rel_flash = [[0, 0.85, 0.14], [0.15, 0.3, 0.10], [0.24, 1.0, 0.22]];
  J.trovoes.push([dist / 260, Math.max(0.25, 1 - dist / 650)]);
}
function tickRaios(dt) {
  const ativo = !!(J.pista && J.pista.dados.relampagos) && ["contagem", "corrida", "fim"].includes(J.estado);
  if (ativo) { J.rel_espera -= dt; if (J.rel_espera <= 0) { dispararRaio(); J.rel_espera = 3.5 + Math.random() * 5.5; } }
  J.t_rel += dt; let f = 0;
  for (const [ts, fo, dur] of J.rel_flash) if (J.t_rel >= ts) f = Math.max(f, fo * Math.max(0, 1 - (J.t_rel - ts) / dur));
  R.state.flash = f;
  for (const r of J.raios.slice()) { r.t -= dt; if (r.t <= 0) { r.malhas.forEach(R.destroyMesh); J.raios.splice(J.raios.indexOf(r), 1); } }
  for (const t of J.trovoes.slice()) { t[0] -= dt; if (t[0] <= 0) { Efeitos.tocar("trovao", t[1], 0.85 + Math.random() * 0.2); J.trovoes.splice(J.trovoes.indexOf(t), 1); } }
}

// ------------------------------------------------------------------ simulation
function atualizar(dt) {
  eventosDeBotoes();
  if (J.estado === "carregando" || J.pausa) return;
  if (J.estado === "intro") { J.t_intro += dt; if (J.t_intro * 20 >= INTRO.q.length) fecharIntro(); return; }
  Musica.passo(dt);
  if (J.estado === "abertura") {
    J.t_abertura += dt; J.rodar += 55 * dt;
    J.carro_abertura = Math.floor(J.t_abertura / 5) % ORDEM_CARROS.length; return;
  }
  if (J.estado === "menu" || J.estado === "camp_fim") { J.rodar += 30 * dt; return; }
  if (!J.jogador) return;
  const pode = J.estado !== "contagem";
  if (J.estado === "contagem") {
    J.contagem -= dt; const n = Math.ceil(J.contagem);
    if (n < J.ultimo_bipe && n >= 1) { J.ultimo_bipe = n; Efeitos.tocar("bipe", 0.7); }
    J.centro = String(Math.max(1, n));
    if (J.contagem <= 0) { J.estado = "corrida"; Efeitos.tocar("largada", 0.8); Musica.tocar(J.pista.chave); J.centro = "JÁ!"; J.tempo_ja = 1; }
  } else {
    J.tempo += dt;
    if (J.tempo_ja > 0) { J.tempo_ja -= dt; if (J.tempo_ja <= 0 && J.estado === "corrida") J.centro = ""; }
  }
  controlesJogador(dt);
  for (const p of J.pilotos) {
    if (pode) p.controlar(dt, J.tempo); else { p.c.acel = Math.random() < 0.3 ? 0.3 : 0; p.c.freio = 0; p.c.dir_in = 0; }
  }
  if (J.piloto_auto && pode) J.piloto_auto.controlar(dt, J.tempo);
  for (const c of J.carros) c.atualizar(dt, J.tempo, pode);
  colisoes(); verificarChegada(); posicionarCamera(false, dt); atualizarSons(dt); tickRaios(dt);
}
function controlesJogador(dt) {
  const c = J.jogador; if (J.piloto_auto) return;
  const m = mascara(), acel = (m & 4) || (m & 16) ? 1 : 0, freio = (m & 8) || (m & 32) ? 1 : 0;
  const alvo = ((m & 2) ? 1 : 0) - ((m & 1) ? 1 : 0);
  c.acel = acel; c.freio = freio;
  c.dir_in += (alvo - c.dir_in) * Math.min(1, dt * (alvo !== 0 ? 5 : 7));
  c.freio_mao = !!(m & 64);
}
function colisoes() {
  const cs = J.carros;
  for (let i = 0; i < cs.length; i++) for (let j = i + 1; j < cs.length; j++) {
    const a = cs[i], b = cs[j], dx = b.x - a.x, dz = b.z - a.z, d2 = dx * dx + dz * dz;
    if (d2 > 0.0001 && d2 < 2.6 * 2.6 && Math.abs(a.y - b.y) < 2) {
      const d = Math.sqrt(d2), nx = dx / d, nz = dz / d, sobre = (2.6 - d) / 2;
      a.x -= nx * sobre; a.z -= nz * sobre; b.x += nx * sobre; b.z += nz * sobre;
      const rel = (a.vx - b.vx) * nx + (a.vz - b.vz) * nz;
      if (rel > 0) {
        const imp = rel * 0.8; a.vx -= nx * imp; a.vz -= nz * imp; b.vx += nx * imp; b.vz += nz * imp;
        if (rel > 3 && (a.jogador || b.jogador)) Efeitos.tocar("batida", Math.min(1, rel / 12) * 0.8, 1 + Math.random() * 0.25);
      }
    }
  }
}
function classificacao() {
  return J.carros.slice().sort((a, b) => {
    const ka = a.terminou ? [0, a.tempo_final] : [1, -a.progresso], kb = b.terminou ? [0, b.tempo_final] : [1, -b.progresso];
    return ka[0] - kb[0] || ka[1] - kb[1];
  });
}
function verificarChegada() {
  for (const c of J.carros) if (!c.terminou && c.volta > J.voltas) { c.terminou = true; c.tempo_final = J.tempo; if (c.jogador) fimDeCorrida(); }
}
function fimDeCorrida() {
  J.estado = "fim"; J.piloto_auto = new PilotoIA(J.jogador, 0.8, 0); J.jogador.freio_mao = false;
  const pos = classificacao().indexOf(J.jogador) + 1;
  J.centro = pos > 1 ? `${pos}º LUGAR!` : "VITÓRIA!"; J.centroEscala = 4;
}
function atualizarSons(dt) {
  for (const c of J.carros) {
    if (!c.som) continue;
    if (c.jogador) {
      let derr = c.no_ar ? 0 : Math.abs(c.vl);
      if (c.freio_mao && Math.abs(c.vf) > 4) derr = Math.max(derr, 6);
      c.som.atualizar(dt, c.rpm, c.acel, 1, c.no_ar ? 0 : Math.abs(c.vf), derr, c.fora, c.turbo);
    } else {
      const vol = Math.max(0, 1 - distCamera(c) / 140) ** 2 * 0.7;
      c.som.atualizar(dt, c.rpm, c.acel, vol, 0, 0, false, 0, panDe(c));
    }
  }
}

// ------------------------------------------------------------------ drawing: 3D
function cena3D() {
  const e = J.estado;
  R.state.bright = 1; R.state.flash = e === "corrida" || e === "contagem" || e === "fim" ? R.state.flash : 0;
  if (e === "abertura" || e === "menu" || e === "camp_fim") {
    const ab = e === "abertura", chave = ORDEM_CARROS[ab ? J.carro_abertura : J.sel_carro], x = ab ? 0 : 1.9;
    R.begin(ab ? [0, 2.6, -8.2] : [0, 3.4, -12.5], ab ? [0, 1, 0] : [0, 2.2, 0], 50, [0, 0, 0], 0, 150, 900, [0.4, 0.5, 0.7]);
    R.sky(A.ceus.sky_sunset); R.use();
    R.draw(A.chaoVitrine, null); R.draw(A.plataforma, M4.T(ab ? 0 : 1.9, 0, 0));
    desenharModeloParado(chave, x, J.rodar);
  } else if (J.pista && J.jogador) {
    R.state.bright = J.pista.dados.brilho || 1;
    const n = J.pista.dados.neblina.map(v => v / 255);
    R.begin(J.cam, J.olhar, J.fov, n, 1, 120, 700, n);
    R.sky(A.ceus[J.pista.dados.ceu]); R.use();
    J.pista.desenhar();
    for (const c of J.carros) c.desenhar();
    for (const r of J.raios) for (const m of r.malhas) R.draw(m, null, { unlit: true });
  } else { R.begin([0, 1, -5], [0, 1, 0], 60, [0, 0, 0], 0, 150, 900, [0, 0, 0]); }
}

// ------------------------------------------------------------------ drawing: 2D (menus, HUD, cockpit)
function botao(x, y, w, h, rotulo, cor, esc, fn, corTexto) {          // centre x,y in ui units
  caixa(x, y, w, h, cor, 1, true); texto(rotulo, x, y, esc, corTexto || COR.branco, true);
  J.alvos.push({ x: ux(x - w / 2), y: uy(y + h / 2), w: w * 720, h: h * 720, fn });
}
function telaAbertura() {
  texto("BAJA CHALLENGE", 0, 0.4, 4.2, COR.laranja, true);
  texto("Rali de terra 3D", 0, 0.31, 1.3, COR.branco, true);
  if (Math.floor(J.t_abertura * 2) % 2 === 0) texto("APERTE START  (Enter)", 0, -0.3, 2.2, COR.amarelo, true);
  texto(`Copyright 2026  ·  versão ${VERSAO}`, 0, -0.45, 1.0, COR.cinza, true);
}
function telaMenu() {
  const lar = 1280 / 720, sel = [230, 120, 30], neutro = [20, 20, 20], camp = J.modo === "campeonato";
  caixa(-0.87, 0.48, 0.48, 0.88, [0, 0, 0], 0.43);
  texto("BAJA CHALLENGE", -0.84, 0.46, 1.95, COR.laranja);
  texto(`Rali de terra 3D  ·  versão ${VERSAO}`, -0.83, 0.37, 1.2);
  botao(-0.63, 0.31, 0.42, 0.05, camp ? "MODO: CAMPEONATO (5 pistas)" : "MODO: CORRIDA LIVRE", camp ? [150, 60, 160] : [40, 90, 150], 0.75, alternarModo);
  texto("CARRO  (toque ou setas)", -0.84, 0.255, 1.0, COR.cinza);
  ORDEM_CARROS.forEach((k, i) => { const c = CARROS[k];
    botao(-0.63, 0.21 - i * 0.046, 0.42, 0.04, `${c.nome}  ·  ${c.tipo}`, i === J.sel_carro ? sel : neutro, 0.7, () => escolherCarro(i)); });
  texto(camp ? "PISTAS  (ordem fixa)" : "PISTA  (toque ou setas)", -0.84, -0.05, 1.0, COR.cinza);
  ORDEM_PISTAS.forEach((k, i) => botao(-0.63, -0.095 - i * 0.046, 0.42, 0.04, PISTAS[k].nome, camp ? [30, 30, 30] : (i === J.sel_pista ? sel : neutro), 0.7, () => escolherPista(i)));
  botao(-0.745, -0.37, 0.2, 0.05, camp ? `${J.voltas} por prova` : `${J.voltas} voltas`, [40, 40, 40], 0.75, ciclarVoltas);
  botao(-0.52, -0.37, 0.21, 0.05, "CORRER", [230, 120, 30], 1.0, iniciarCorrida, COR.branco);
  const xf_ = lar / 2 - 0.62;
  caixa(xf_ - 0.02, 0.46, 0.6, 0.36, [0, 0, 0], 0.59);
  const c = CARROS[ORDEM_CARROS[J.sel_carro]], p = PISTAS[ORDEM_PISTAS[J.sel_pista]];
  const barra = (v, a, b) => { const n = clamp(Math.round(10 * (v - a) / (b - a)), 1, 10); return "[" + "=".repeat(n) + " ".repeat(10 - n) + "]"; };
  texto(`${c.nome} — ${c.tipo}\nMotor: ${c.motor}\nVelocidade  ${barra(c.vel_max, 110, 180)}  ${Math.round(c.vel_max * (ar.milhas ? 0.621371 : 1))} ${ar.milhas ? "mph" : "km/h"}\n` +
        `Aceleração  ${barra(c.acel, 6.5, 11.5)}\nAderência   ${barra(c.aderencia, 3.5, 6.5)}\nDireção     ${barra(c.direcao, 0.7, 1.3)}\n\n` +
        (camp ? `Campeonato: 5 provas (${J.voltas} voltas cada)\nVence quem tiver a melhor média de posição.` : `Pista: ${p.nome}\n${p.descricao}  ${J.voltas} voltas`), xf_, 0.44, 0.95);
  caixa(0, -0.43, lar, 0.08, [0, 0, 0], 0.59, true);
  texto("Setas: carro e pista    TAB: modo    Q/E: voltas    START: correr    Na corrida: ACEL, FREIO, MÃO, CAM (4 vistas), VOLTAR\nMENU: pausa e áudio", -0.84, -0.42, 0.8, COR.cinza);
}
function telaCampFim() {
  const chaveJ = ORDEM_CARROS[J.sel_carro], tab = J.camp ? tabelaCampeonato() : [];
  if (!tab.length) { J.camp = null; abrirMenu(); return; }
  const lugar = tab.findIndex(l => l[0] === chaveJ) + 1;
  caixa(-0.87, 0.48, 1.05, 0.92, [0, 0, 0], 0.59);
  texto("CAMPEONATO" + (lugar === 1 ? "  -  CAMPEÃO!" : ""), -0.84, 0.455, 2.0, lugar === 1 ? COR.amarelo : COR.laranja);
  texto("Vence quem tiver a melhor média de posição nas 5 pistas.", -0.84, 0.37, 0.9, COR.cinza);
  texto("Pos  Piloto            Carro      " + ORDEM_PISTAS.map((_, i) => "P" + (i + 1)).join("  ") + "   Média", -0.84, 0.31, 1.0, COR.cinza);
  tab.forEach(([k, m, h], i) => texto(`${i + 1}º   ${(k === chaveJ ? "Você" : J.camp.nomes[k] || k).padEnd(16)}  ${CARROS[k].nome.padEnd(9)}  ${h.map(v => v + "º").join("  ")}   ${m.toFixed(2)}`,
    -0.84, 0.25 - i * 0.065, 1.1, k === chaveJ ? COR.amarelo : COR.branco));
  texto(lugar === 1 ? "Você é o campeão! Melhor média nas 5 pistas." : `Você terminou o campeonato em ${lugar}º lugar. Tente de novo!`, -0.84, -0.06, 1.3, lugar === 1 ? COR.amarelo : COR.branco);
  texto("START: menu principal", -0.84, -0.2, 1.0, COR.cinza);
}
function telaPausa() {
  caixa(0, -0.02, 0.9, 0.72, [0, 0, 0], 0.84, true);
  texto("PAUSA", 0, 0.28, 2.4, COR.laranja, true);
  texto("Setas/toque: escolher e ajustar    START: confirmar    MENU: voltar", 0, -0.31, 0.8, COR.cinza, true);
  ITENS_PAUSA.forEach((it, i) => botao(0, 0.17 - i * 0.075, 0.72, 0.065, rotuloPausa(it), i === J.linha_pausa ? [180, 90, 20] : [30, 30, 30], 0.8, () => clicarPausa(i)));
}
function hud() {
  const c = J.jogador, cls = classificacao(), vel = Math.abs(c.vf) * 3.6 * (ar.milhas ? 0.621371 : 1), dentro = J.painel_y > -0.25;
  caixa(-0.88, 0.49, 0.5, 0.245, [0, 0, 0], 0.47);
  texto(`Volta ${clamp(c.volta, 1, J.voltas)}/${J.voltas}`, -0.86, 0.47, 1.4);
  texto(`Posição ${cls.indexOf(c) + 1}/${cls.length}`, -0.86, 0.41, 1.4);
  const tv = c.volta >= 1 ? J.tempo - c.inicio_volta : 0;
  texto(`Tempo ${fmt(J.tempo)}   Volta ${fmt(tv)}`, -0.86, 0.35, 1.1);
  texto(`Melhor volta ${fmt(c.tempos_volta.length ? Math.min(...c.tempos_volta) : null)}`, -0.86, 0.31, 1.0, COR.cinza);
  texto(J.camp ? `Campeonato: prova ${J.camp.etapa + 1}/${ORDEM_PISTAS.length}  ·  ${J.pista.dados.nome}` : J.pista.dados.nome, -0.86, 0.275, 0.85, COR.laranja);
  if (!dentro) {
    caixa(-0.30, -0.29, 0.62, 0.17, [0, 0, 0], 0.47);
    texto(`${vel.toFixed(0).padStart(3)} ${ar.milhas ? "mph" : "km/h"}`, -0.28, -0.31, 3);
    texto(c.marcha === 0 ? "R" : String(c.marcha), 0.16, -0.31, 3, COR.laranja);
    caixa(-0.28, -0.4425, 0.42, 0.025, [0, 0, 0], 0.59);
    const frac = c.rpm / c.d.rpm_max;
    caixa(-0.28, -0.4425, 0.42 * clamp(frac, 0, 1), 0.025, frac > 0.9 ? COR.vermelho : frac > 0.75 ? COR.amarelo : COR.verde, 1);
    texto(`${c.rpm.toFixed(0).padStart(5)} rpm`, 0.15, -0.415, 0.8, COR.cinza);
    texto("marcha", 0.16, -0.385, 0.7, COR.cinza);
  }
  if (J.centro) texto(J.centro, 0, 0.12, J.estado === "fim" ? J.centroEscala : 6, COR.laranja, true);
  let aviso = "";
  if (c.aviso_batida > 0) aviso = "Batida!"; else if (c.fora && !c.no_ar && J.estado === "corrida") aviso = "Fora da pista!";
  else if (c.no_ar && c.tempo_ar > 0.35) aviso = `No ar! ${c.tempo_ar.toFixed(1)}s`;
  else if (c.volta >= 1 && c.volta === J.voltas && J.estado === "corrida") aviso = "Última volta!";
  if (aviso) texto(aviso, 0, -0.05, 1.4, COR.branco, true);
  minimapa();
  if (J.painel_y > -0.59) cockpit(c, vel);
  if (J.estado === "fim") {
    caixa(0, -0.13, 0.9, 0.36, [0, 0, 0], 0.67, true);
    texto("RESULTADO", 0, 0.02, 1.4, COR.laranja, true);
    cls.forEach((car, i) => {
      const cor = car.jogador ? COR.amarelo : COR.branco, y = -0.04 - i * 0.05, t = car.terminou ? fmt(car.tempo_final) : "correndo...";
      const cols = [[-0.4, `${i + 1}º`], [-0.33, car.nome_piloto], [-0.08, car.d.nome], [0.15, t]];
      if (J.camp) { const h = J.camp.pos[car.chave] || []; if (h.length === J.camp.etapa) cols.push([0.31, `média ${((h.reduce((q, w) => q + w, 0) + i + 1) / (h.length + 1)).toFixed(2)}`]); }
      cols.forEach(([x, s]) => texto(s, x, y, 1.1, cor));
    });
    texto(J.camp ? (J.camp.etapa + 1 >= ORDEM_PISTAS.length ? "START: ver o resultado do campeonato" : "START: próxima prova") : "START: menu     VOLTAR: correr de novo", 0, -0.28, 1.0, COR.cinza, true);
  }
}
function minimapa() {
  const p = J.pista; let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (let i = 0; i < p.n; i++) { x0 = Math.min(x0, p.px[i]); x1 = Math.max(x1, p.px[i]); z0 = Math.min(z0, p.pz[i]); z1 = Math.max(z1, p.pz[i]); }
  const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2, esc = 0.26 / Math.max(x1 - x0, z1 - z0), mx = 0.35, my = 0.32;   // top centre: the touch pads cover the PC's bottom-right corner
  caixa(mx, my, 0.31, 0.31, [0, 0, 0], 0.43, true);
  ui.strokeStyle = "#fff"; ui.lineWidth = 3; ui.beginPath();
  for (let i = 0; i <= p.n; i += 2) { const k = i % p.n, X = ux(mx + (p.px[k] - cx) * esc), Y = uy(my + (p.pz[k] - cz) * esc); i ? ui.lineTo(X, Y) : ui.moveTo(X, Y); }
  ui.closePath(); ui.stroke();
  for (const c of J.carros) {
    ui.fillStyle = c.jogador ? "#fff" : css(c.d.cor); ui.beginPath();
    ui.arc(ux(mx + (c.x - cx) * esc), uy(my + (c.z - cz) * esc), c.jogador ? 7.9 : 5.8, 0, 7); ui.fill();
  }
}

// Cockpit (jogo/painel.py): console-pixel layout, 240 px high; one design per car.
const ESTILOS = {
  gaviao: { dash: [30, 32, 40], trim: [176, 180, 190], face: [14, 16, 22], agulha: [255, 140, 30], aro: [96, 94, 104], gdx: 66, gr: 26, R: 58, W: 9, raios: 3, luzes: false, grades: false },
  touro: { dash: [56, 36, 22], trim: [214, 108, 30], face: [24, 16, 12], agulha: [255, 200, 60], aro: [128, 88, 58], gdx: 70, gr: 28, R: 62, W: 12, raios: 2, luzes: false, grades: true },
  vespa: { dash: [30, 46, 34], trim: [236, 188, 62], face: [12, 20, 14], agulha: [236, 188, 62], aro: [92, 104, 92], gdx: 56, gr: 22, R: 54, W: 8, raios: 4, luzes: false, grades: false },
  falcao: { dash: [18, 40, 44], trim: [235, 140, 30], face: [10, 16, 18], agulha: [255, 170, 50], aro: [78, 90, 92], gdx: 64, gr: 25, R: 55, W: 10, raios: 3, luzes: true, grades: false },
  onca: { dash: [36, 30, 22], trim: [225, 160, 20], face: [16, 14, 10], agulha: [255, 210, 60], aro: [110, 92, 60], gdx: 62, gr: 24, R: 58, W: 11, raios: 2, luzes: false, grades: true },
  lobo: { dash: [22, 22, 26], trim: [218, 28, 30], face: [10, 10, 14], agulha: [255, 70, 50], aro: [70, 70, 78], gdx: 62, gr: 25, R: 52, W: 10, raios: 3, luzes: true, grades: false },
};
const RAIOS = { 2: [0, 180], 3: [0, 180, 270], 4: [0, 90, 180, 270] };
function cockpit(c, vel) {
  const e = ESTILOS[c.chave], W = 1280 / 3;
  ui.save(); ui.translate(640, -J.painel_y * 720); ui.scale(3, 3);
  const rect = (x, y, w, h, cor) => { ui.fillStyle = css(cor); ui.fillRect(x, y, w, h); };
  const poli = (pts, cor) => { ui.fillStyle = css(cor); ui.beginPath(); pts.forEach(([x, y], i) => i ? ui.lineTo(x, y) : ui.moveTo(x, y)); ui.closePath(); ui.fill(); };
  const circ = (x, y, r, cor) => { ui.fillStyle = css(cor); ui.beginPath(); ui.arc(x, y, r, 0, 7); ui.fill(); };
  const tx = (s, x, y, esc, cor) => { ui.font = `bold ${6 * esc}px sans-serif`; ui.fillStyle = css(cor || COR.branco); ui.textAlign = "center"; ui.textBaseline = "middle"; ui.fillText(s, x, y); };
  rect(-W / 2, 0, W, 10, [14, 14, 16]); rect(-22, 0, 44, 16, [8, 8, 10]); rect(-20, 0, 40, 14, [70, 90, 110]);
  const forma = [[-W / 2, 210], [-W / 2 + 40, 192], [W / 2 - 40, 192], [W / 2, 210], [W / 2, 260], [-W / 2, 260]];
  poli(forma, e.trim); poli(forma.map(([x, y]) => [x, y < 240 ? y + 3 : y]), e.dash);
  if (e.grades) for (let i = 0; i < 3; i++) { rect(-W / 2 + 18, 206 + i * 5, 40, 2, [6, 6, 8]); rect(W / 2 - 58, 206 + i * 5, 40, 2, [6, 6, 8]); }
  poli([[-108, 222], [-100, 172], [-76, 164], [76, 164], [100, 172], [108, 222]], e.trim);
  poli([[-106, 222], [-98, 174], [-76, 166], [76, 166], [98, 174], [106, 222]], e.dash);
  const mostrador = (x, y, r, n, vermelhoDe, valor) => {
    circ(x, y, r + 3, e.trim); circ(x, y, r + 1, e.dash); circ(x, y, r, e.face);
    for (let k = 0; k <= n; k++) {
      const ang = -135 + 270 * k / n; ui.save(); ui.translate(x, y); ui.rotate(rad(ang));
      ui.fillStyle = k >= vermelhoDe ? "#f00" : "#ebebeb"; ui.fillRect(-0.6, -(r - 3.5) - 2.5, 1.2, 5); ui.restore();
    }
    ui.save(); ui.translate(x, y); ui.rotate(rad(-135 + 270 * valor)); rect(-1, -(r - 3), 2, r - 3, e.agulha); ui.restore();
    circ(x, y, 3, e.trim);
  };
  const maximo = ar.milhas ? 150 : 240;
  mostrador(-e.gdx, 192, e.gr, 12, 9999, Math.min(1, vel / maximo));
  mostrador(e.gdx, 192, e.gr, 9, 7, Math.min(1, c.rpm / 10000));
  tx(vel.toFixed(0).padStart(3), -e.gdx, 192 + e.gr * 0.62, 0.9); tx(ar.milhas ? "mph" : "km/h", -e.gdx, 199, 0.55, [200, 200, 210]);
  rect(-11, 166, 22, 17, e.trim); rect(-10, 167, 20, 15, e.face); tx(c.marcha === 0 ? "R" : String(c.marcha), 0, 175, 1.5, e.agulha);
  if (e.luzes) for (let i = 0; i < 8; i++) {
    const acesa = c.rpm / c.d.rpm_max * 9 > i;
    rect(-36 + i * 9, 154, 7, 5, acesa ? (i < 5 ? [40, 220, 80] : i < 7 ? [250, 210, 40] : [240, 40, 30]) : [30, 30, 34]);
  }
  ui.save(); ui.translate(0, 240); ui.rotate(rad(c.dir_in * 100));
  ui.strokeStyle = css(e.aro); ui.lineWidth = e.W; ui.beginPath(); ui.arc(0, 0, e.R - e.W / 2, 0, 7); ui.stroke();
  for (const a of RAIOS[e.raios]) {
    const r = rad(a), L = e.R - e.W + 3;
    ui.lineWidth = e.raios === 2 ? 6 : 4; ui.beginPath(); ui.moveTo(0, 0); ui.lineTo(Math.cos(r) * L, -Math.sin(r) * L); ui.stroke();
  }
  rect(-1.5, -(e.R) - 1, 3, e.W + 2, e.agulha);
  circ(0, 0, 14, e.trim); circ(0, 0, 11, e.aro); circ(0, 0, 5, e.trim);
  ui.restore(); ui.restore();
}

// ------------------------------------------------------------------ main loop
function quadro(agora) {
  const dt = Math.min(0.05, (agora - J.ultimo) / 1000); J.ultimo = agora;
  if (J.rodando) {
    try { atualizar(dt); } catch (e) { J.erro = String(e && e.stack || e); }
    ui.clearRect(0, 0, 1280, 720); J.alvos = [];
    try {
      if (J.estado === "carregando") { R.begin([0, 1, -5], [0, 1, 0], 60, [0, 0, 0], 0, 1, 2, [0, 0, 0]); texto("Carregando...", 0, 0, 2, COR.branco, true); }
      else if (J.estado === "intro") ui.drawImage(INTRO.q[Math.min(INTRO.q.length - 1, Math.floor(J.t_intro * 20))], 0, 0, 1280, 720);
      else {
        cena3D();
        if (J.estado === "abertura") telaAbertura(); else if (J.estado === "menu") telaMenu(); else if (J.estado === "camp_fim") telaCampFim(); else hud();
        if (J.pausa) telaPausa();
      }
    } catch (e) { J.erro = String(e && e.stack || e); }
    if (J.erro) { texto("ERRO: " + J.erro.slice(0, 300), -0.85, 0.2, 0.7, COR.vermelho); }
  }
  requestAnimationFrame(quadro);
}
function appPause() { if (J.estado === "intro") INTRO.som.pause(); J.rodando = false; toque = teclas = pulso = 0; if (Audio_.ctx) Audio_.ctx.suspend(); Musica.pausar(); if (J.estado === "corrida" || J.estado === "contagem") J.pausa = true; }
function appResume() { if (J.estado === "intro") INTRO.som.play().catch(() => {}); J.rodando = true; J.ultimo = performance.now(); if (Audio_.ctx) Audio_.ctx.resume(); if (!J.pausa) Musica.retomar(); }
function appBack() { pulso |= 256; }

J.rodando = true; J.ultimo = performance.now(); modoBotoes();
requestAnimationFrame(quadro);
carregarAssets().then(carregarIntro).then(() => { iniciarAudio(); abrirIntro(); window.__pronto = true; }).catch(e => { J.erro = String(e && e.stack || e); });
