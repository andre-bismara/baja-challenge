"use strict";
// BAJA CHALLENGE (Android, 1.4.0): game data, track, car physics and AI. Direct port of
// jogo/dados.py, jogo/pista.py, jogo/obstaculos.py and jogo/carro.py (same numbers, same rules).

const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;
const mod = (a, n) => ((a % n) + n) % n;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

// ------------------------------------------------------------------ cars (jogo/dados.py)
const CARROS = {
  gaviao: { nome: "Gavião", tipo: "Cupê clássico", tom: 1.12, motor: "V4 1.6 aspirado", vel_max: 150, acel: 9.5,
    aderencia: 5.5, direcao: 1.05, rpm_marcha_lenta: 900, rpm_max: 7500, marchas: [0.27, 0.44, 0.62, 0.81, 1.0],
    cor: [28, 62, 100], turbo: false },
  touro: { nome: "Touro", tipo: "Fastback 1972", tom: 0.82, motor: "6 cilindros 2.4 aspirado", vel_max: 172, acel: 8.0,
    aderencia: 4.2, direcao: 0.82, rpm_marcha_lenta: 700, rpm_max: 6200, marchas: [0.3, 0.48, 0.66, 0.84, 1.0],
    cor: [110, 55, 20], turbo: false },
  vespa: { nome: "Vespa", tipo: "Compacto outlaw", tom: 1.40, motor: "2 cilindros preparado", vel_max: 134, acel: 11.0,
    aderencia: 6.2, direcao: 1.25, rpm_marcha_lenta: 1400, rpm_max: 10500, marchas: [0.22, 0.36, 0.5, 0.65, 0.82, 1.0],
    cor: [90, 125, 70], turbo: false },
  lobo: { nome: "Lobo", tipo: "Sedã de rali turbo", tom: 1.00, motor: "4 cilindros 2.0 turbo", vel_max: 160, acel: 9.0,
    aderencia: 5.0, direcao: 0.95, rpm_marcha_lenta: 1000, rpm_max: 8000, marchas: [0.26, 0.43, 0.6, 0.8, 1.0],
    cor: [235, 235, 238], turbo: true },
  // 1.5.0 hybrids (same numbers as jogo/dados.py)
  falcao: { nome: "Falcão", tipo: "Cupê esportivo turbo", tom: 1.06, motor: "V4 1.8 turbo", vel_max: 158, acel: 9.9,
    aderencia: 5.3, direcao: 1.0, rpm_marcha_lenta: 950, rpm_max: 7800, marchas: [0.265, 0.435, 0.61, 0.805, 1.0],
    cor: [20, 110, 120], turbo: true },
  onca: { nome: "Onça", tipo: "SUV 4x4", tom: 1.10, motor: "V6 2.0 preparado", vel_max: 152, acel: 10.2,
    aderencia: 5.2, direcao: 1.0, rpm_marcha_lenta: 1000, rpm_max: 8400, marchas: [0.25, 0.4, 0.55, 0.7, 0.85, 1.0],
    cor: [225, 160, 20], turbo: false },
};
const ORDEM_CARROS = ["gaviao", "touro", "vespa", "lobo", "falcao", "onca"];

const PISTAS = {
  dunas: { nome: "Dunas do Sertão", descricao: "Deserto largo e rápido, com dunas suaves.",
    pontos: [[0, 0], [90, -10], [170, 10], [230, 70], [240, 150], [190, 215], [110, 230], [40, 190], [-30, 215],
             [-110, 235], [-185, 180], [-200, 95], [-145, 40], [-75, 25]],
    relevo: [[3.0, 3, 0.0], [1.2, 7, 1.3]], saltos: [[0.55, 1.6, 9]], largura: 16, textura: "dunas",
    cor_barranco: [214, 180, 122], cor_chao: [228, 196, 140], ceu: "sky_sunset", neblina: [240, 200, 150],
    decoracao: "deserto" },
  mata: { nome: "Trilha da Mata", descricao: "Estreita e travada, cheia de curvas e lombadas.",
    pontos: [[0, 0], [70, 0], [125, 35], [135, 95], [95, 140], [45, 135], [15, 175], [40, 230], [105, 240], [160, 205],
             [215, 230], [230, 300], [165, 345], [70, 335], [-15, 310], [-65, 245], [-85, 165], [-70, 80], [-45, 20]],
    relevo: [[1.0, 9, 0.0], [0.8, 4, 2.0]], saltos: [[0.3, 1.2, 7], [0.78, 1.4, 7]], largura: 12, textura: "mata",
    cor_barranco: [95, 110, 55], cor_chao: [70, 120, 50], ceu: "sky_default", neblina: [170, 200, 170],
    decoracao: "floresta" },
  canion: { nome: "Cânion Vermelho", descricao: "Subidas, descidas e saltos entre paredões de pedra.",
    pontos: [[0, 0], [110, 0], [200, -35], [275, 15], [285, 110], [220, 165], [140, 145], [75, 190], [65, 270], [0, 325],
             [-95, 305], [-150, 220], [-125, 135], [-170, 65], [-115, 5]],
    relevo: [[6.0, 2, -1.5708], [1.0, 6, 0.4]], saltos: [[0.18, 2.2, 8], [0.47, 2.0, 8], [0.83, 1.8, 8]], largura: 14,
    textura: "canion", cor_barranco: [150, 85, 55], cor_chao: [160, 80, 50], ceu: "sky_sunset",
    neblina: [220, 150, 110], decoracao: "canion" },
  cidade: { nome: "Neon da Cidade", descricao: "Avenidas à noite entre prédios iluminados, curvas fechadas.",
    pontos: [[0, 0], [110, 0], [190, 0], [235, 35], [240, 100], [205, 140], [150, 150], [120, 185], [125, 245], [95, 285],
             [30, 290], [-20, 255], [-25, 190], [-70, 150], [-130, 140], [-170, 100], [-165, 35], [-110, 0]],
    relevo: [[1.2, 5, 0.0]], saltos: [[0.62, 1.0, 8]], largura: 14, textura: "cidade",
    cor_barranco: [40, 42, 54], cor_chao: [26, 28, 38], ceu: "ceu_cidade", neblina: [24, 28, 56],
    decoracao: "cidade", brilho: 0.52 },
  apocalipse: { nome: "Ruínas do Apocalipse", descricao: "Cidade destruída sob tempestade de raios, asfalto rachado.",
    pontos: [[0, 0], [100, -20], [180, 0], [240, 60], [250, 140], [210, 210], [140, 240], [120, 300], [150, 360], [100, 410],
             [20, 400], [-40, 350], [-30, 280], [-90, 240], [-160, 250], [-210, 200], [-200, 130], [-150, 80], [-90, 60], [-60, 20]],
    relevo: [[3.5, 3, 0.8], [1.5, 8, 2.2]], saltos: [[0.25, 1.8, 8], [0.68, 2.0, 8]], largura: 13, textura: "apocalipse",
    cor_barranco: [66, 54, 46], cor_chao: [72, 56, 46], ceu: "ceu_apocalipse", neblina: [96, 70, 62],
    decoracao: "apocalipse", brilho: 0.72, relampagos: true },
};
const ORDEM_PISTAS = ["dunas", "mata", "canion", "cidade", "apocalipse"];
const VOLTAS = 3, VOLTAS_MIN = 1, VOLTAS_MAX = 10;

// ------------------------------------------------------------------ obstacles (jogo/obstaculos.py)
const ARVORE = 0, PEDRA = 1;
function obstaculos(indice, saltos) {
  let semente = 1234567 + indice * 7919;
  const sorte = n => { semente = (Math.imul(semente, 1103515245) + 12345) & 0x7FFFFFFF; return (semente >> 16) % n; };
  const saida = [];
  for (let k = 0; k < 72; k++) {
    const u = (k + 0.5) / 72, lado = (k & 1) ? -1 : 1, arvores = [3, 8, 4, 5, 2][indice];
    const lat = lado * (1.22 + sorte(60) / 100);
    saida.push([u, lat, sorte(10) < arvores ? ARVORE : PEDRA]);
  }
  let u = 0.09, k = 0;
  while (u < 0.95) {
    if (saltos.every(s => !(-0.05 < u - s && u - s < 0.06))) {
      const lado = ((k + sorte(3)) & 1) ? -1 : 1;
      saida.push([u, lado * (0.38 + sorte(45) / 100), PEDRA]);
      k++;
    }
    u += [0.085, 0.1, 0.085, 0.09, 0.08][indice];
  }
  return saida.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

// ------------------------------------------------------------------ track (jogo/pista.py)
const ESPACO = 2.0, BARRANCO = 11.0;

function catmullRom(pontos, passos = 40) {
  const n = pontos.length, out = [];
  for (let i = 0; i < n; i++) {
    const p0 = pontos[mod(i - 1, n)], p1 = pontos[i], p2 = pontos[(i + 1) % n], p3 = pontos[(i + 2) % n];
    for (let s = 0; s < passos; s++) {
      const t = s / passos, t2 = t * t, t3 = t2 * t, q = [0, 0];
      for (let c = 0; c < 2; c++)
        q[c] = 0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2 +
                      (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3);
      out.push(q);
    }
  }
  return out;
}

class Pista {
  constructor(dados, indice, assets) {
    this.dados = dados; this.indice = indice;
    this.meia = dados.largura / 2; this.limite = this.meia + BARRANCO;
    // resample the closed curve every ESPACO metres
    const denso = catmullRom(dados.pontos), m = denso.length;
    const acum = [0];
    for (let i = 0; i < m; i++) { const a = denso[i], b = denso[(i + 1) % m]; acum.push(acum[i] + Math.hypot(b[0] - a[0], b[1] - a[1])); }
    const total = acum[m]; this.comprimento = total;
    const n = Math.floor(total / ESPACO); this.n = n;
    this.px = new Float64Array(n); this.pz = new Float64Array(n);
    let j = 0;
    for (let i = 0; i < n; i++) {
      const alvo = i * total / n;
      while (j < m - 1 && acum[j + 1] < alvo) j++;
      const a = denso[j], b = denso[(j + 1) % m], f = (alvo - acum[j]) / ((acum[j + 1] - acum[j]) || 1);
      this.px[i] = a[0] + (b[0] - a[0]) * f; this.pz[i] = a[1] + (b[1] - a[1]) * f;
    }
    // tangent (tx, tz) and right normal (dx, dz)
    this.tx = new Float64Array(n); this.tz = new Float64Array(n); this.dx = new Float64Array(n); this.dz = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const a = mod(i - 1, n), b = (i + 1) % n;
      let x = this.px[b] - this.px[a], z = this.pz[b] - this.pz[a]; const l = Math.hypot(x, z) || 1;
      x /= l; z /= l; this.tx[i] = x; this.tz[i] = z; this.dx[i] = z; this.dz[i] = -x;
    }
    // curvature for the AI
    const ang = Array.from({ length: n }, (_, i) => Math.atan2(this.tx[i], this.tz[i])), cv = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      let d = ang[(i + 1) % n] - ang[i]; d = mod(d + Math.PI, 2 * Math.PI) - Math.PI; cv[i] = Math.abs(d) / ESPACO;
    }
    this.curvatura = new Float64Array(n);
    for (let i = 0; i < n; i++) { let s = 0; for (let k = -3; k <= 3; k++) s += cv[mod(i + k, n)]; this.curvatura[i] = s / 7; }
    // height profile
    const y = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const u = i / n, s = u * total; let v = 0;
      for (const [amp, ondas, fase] of dados.relevo) v += amp * Math.sin(2 * Math.PI * ondas * u + fase);
      for (const [pos, alt, larg] of dados.saltos) {
        const dist = mod(s - pos * total + total / 2, total) - total / 2;
        v += alt * (dist < 0 ? Math.exp(-((dist / larg) ** 2)) : Math.exp(-((dist / (larg * 0.25)) ** 2)));
      }
      y[i] = v;
    }
    const y0 = y[0];
    for (let i = 0; i < n; i++) {
      const s = i / n * total, plano = clamp((Math.min(s, total - s) - 20) / 40, 0, 1);
      y[i] = y0 + (y[i] - y0) * plano;
    }
    let mn = Infinity; for (let i = 0; i < n; i++) mn = Math.min(mn, y[i]);
    this.y = y.map(v => v - mn + 0.05);
    this.rng = Rng(11 + indice);
    this.malhas = [];
    this.construirMalha(assets); this.construirCerca(); this.construirLargada();
    this.construirCenario(); this.construirObstaculos(assets);
  }

  direcaoGraus(i) { i = mod(i, this.n); return deg(Math.atan2(this.tx[i], this.tz[i])); }
  alturaLateral(yc, d) {
    const ad = Math.abs(d);
    if (ad <= this.meia) return yc;
    return yc * (1 - Math.min(1, (ad - this.meia) / BARRANCO));
  }
  // -> {i, lat, h}
  consultar(x, z, dica) {
    const n = this.n; let best = 0, bd = Infinity;
    for (let k = -30; k <= 30; k++) {
      const i = mod(dica + k, n), a = this.px[i] - x, b = this.pz[i] - z, d2 = a * a + b * b;
      if (d2 < bd) { bd = d2; best = i; }
    }
    return this.projetar(best, x, z);
  }
  projetar(i, x, z) {
    let rx = x - this.px[i], rz = z - this.pz[i], ao = rx * this.tx[i] + rz * this.tz[i];
    if (ao < 0) { i = mod(i - 1, this.n); rx = x - this.px[i]; rz = z - this.pz[i]; ao = rx * this.tx[i] + rz * this.tz[i]; }
    const frac = clamp(ao / ESPACO, 0, 1), j = (i + 1) % this.n, lat = rx * this.dx[i] + rz * this.dz[i];
    const yc = this.y[i] * (1 - frac) + this.y[j] * frac;
    return { i, lat, h: this.alturaLateral(yc, lat) };
  }

  // ---- meshes (same colours, layout and texture tiling as the PC)
  construirMalha(assets) {
    const d = this.dados, m = this.meia, W = this.limite, n = this.n;
    const cortes = [-W, -m, -m + 0.9, m - 0.9, m, W];
    const rng = Rng(3), chao = Acc(), via = Acc();
    const vert = (i, off) => { i = mod(i, n); return [this.px[i] + this.dx[i] * off, this.alturaLateral(this.y[i], off), this.pz[i] + this.dz[i] * off]; };
    const tint = (c, v) => [clamp(c[0] + v * 255, 0, 255), clamp(c[1] + v * 255, 0, 255), clamp(c[2] + v * 255, 0, 255)];
    for (let i = 0; i < n; i++) for (let k = 0; k < 5; k++) {
      const o1 = cortes[k], o2 = cortes[k + 1], a = vert(i, o1), b = vert(i + 1, o1), c = vert(i + 1, o2), e = vert(i, o2);
      const v = rng.uniform(-0.05, 0.05);
      if (k === 2) {
        const g = clamp(235 + 200 * v, 0, 255), v0 = i * ESPACO / 6, v1 = (i + 1) * ESPACO / 6;
        via.quad(a, e, c, b, [g, g, g, 255], [[o1 / 6, v0], [o2 / 6, v0], [o2 / 6, v1], [o1 / 6, v1]]);
      } else if (k === 0 || k === 4) chao.quad(a, e, c, b, [...tint(d.cor_barranco, v), 255]);
      else chao.quad(a, e, c, b, (i >> 1) % 2 === 0 ? [200, 40, 35, 255] : [240, 240, 240, 255]);
    }
    this.malhas.push(chao.build(), via.build(assets.tex[d.textura]));
    // ground, 30 m tiles with slight colour variation
    const g = Acc(), r2 = Rng(9), tam = 1800, lad = 30, nt = tam / lad;
    let cx = 0, cz = 0; for (let i = 0; i < n; i++) { cx += this.px[i]; cz += this.pz[i]; } cx /= n; cz /= n;
    for (let i = 0; i < nt; i++) for (let j = 0; j < nt; j++) {
      const x = cx - tam / 2 + i * lad, z = cz - tam / 2 + j * lad, col = [...tint(d.cor_chao, r2.uniform(-0.06, 0.06)), 255];
      g.quad([x, -0.03, z], [x, -0.03, z + lad], [x + lad, -0.03, z + lad], [x + lad, -0.03, z], col);
    }
    this.malhas.push(g.build());
  }

  construirCerca() {
    const a = Acc(), pneu = Prim.cyl(10, 0.45, 0.35);
    for (let i = 0; i < this.n; i += 3) for (const lado of [-1, 1]) {
      const off = lado * (this.limite - 0.4), x = this.px[i] + this.dx[i] * off, z = this.pz[i] + this.dz[i] * off;
      for (let h = 0; h < 2; h++) a.prim(pneu, M4.T(x, h * 0.36, z), h === 0 ? [25, 25, 25, 255] : [230, 230, 230, 255]);
    }
    this.malhas.push(a.build());
  }

  construirLargada() {
    const a = Acc(), y = this.y[0] + 0.03, cx = this.px[0], cz = this.pz[0], dx = this.dx[0], dz = this.dz[0];
    const tx = this.tx[0], tz = this.tz[0], ry = this.direcaoGraus(0), nq = Math.floor(this.dados.largura);
    for (let q = 0; q < nq; q++) for (let b = 0; b < 2; b++) {
      const off = -this.meia + (q + 0.5), al = b - 0.5;
      a.prim(Prim.cube, xf([cx + dx * off + tx * al, y, cz + dz * off + tz * al], [0, ry, 0], [1, 0.02, 1]),
             (q + b) % 2 === 0 ? [255, 255, 255, 255] : [0, 0, 0, 255]);
    }
    for (const lado of [-1, 1]) {
      const off = lado * (this.meia + 1.2);
      a.prim(Prim.cube, xf([cx + dx * off, y + 3, cz + dz * off], null, [0.6, 6, 0.6]), [40, 40, 40, 255]);
    }
    a.prim(Prim.cube, xf([cx, y + 6.2, cz], [0, ry, 0], [this.dados.largura + 3, 1.2, 0.3]), [220, 30, 30, 255]);
    this.malhas.push(a.build());
  }

  livre(x, z, folga) {
    const lim = (this.limite + folga) ** 2;
    for (let i = 0; i < this.n; i++) { const a = this.px[i] - x, b = this.pz[i] - z; if (a * a + b * b <= lim) return false; }
    return true;
  }
  posicoes(qtd, folga, alcance) {
    let xmin = Infinity, zmin = Infinity, xmax = -Infinity, zmax = -Infinity;
    for (let i = 0; i < this.n; i++) {
      xmin = Math.min(xmin, this.px[i]); xmax = Math.max(xmax, this.px[i]); zmin = Math.min(zmin, this.pz[i]); zmax = Math.max(zmax, this.pz[i]);
    }
    const pos = []; let tent = 0;
    while (pos.length < qtd && tent < qtd * 30) {
      tent++;
      const x = this.rng.uniform(xmin - alcance, xmax + alcance), z = this.rng.uniform(zmin - alcance, zmax + alcance);
      if (this.livre(x, z, folga)) pos.push([x, z]);
    }
    return pos;
  }
  construirCenario() {
    const tipo = this.dados.decoracao, r = this.rng, a = Acc();
    const tint = (c, v) => [clamp(c[0] + v * 255, 0, 255), clamp(c[1] + v * 255, 0, 255), clamp(c[2] + v * 255, 0, 255), 255];
    const esfera = (x, y, z, sx, sy, sz, ry, c) => a.prim(Prim.sphere, xf([x, y, z], [0, ry, 0], [sx, sy, sz]), c);
    if (tipo === "deserto") {
      const tronco = Prim.cyl(8, 0.35, 1);
      for (const [x, z] of this.posicoes(140, 3, 90)) {
        const h = r.uniform(2, 4.5), verde = tint([60, 120, 60], r.uniform(-0.1, 0.1));
        a.prim(tronco, xf([x, 0, z], null, [1, h, 1]), verde);
        for (const lado of [-1, 1]) if (r.random() < 0.7) {
          const ah = r.uniform(0.4, 0.7) * h;
          a.prim(Prim.cube, xf([x + lado * 0.6, ah, z], null, [0.9, 0.4, 0.4]), verde);
          a.prim(tronco, xf([x + lado * 1.0, ah, z], null, [0.8, r.uniform(0.8, 1.5), 0.8]), verde);
        }
      }
      for (const [x, z] of this.posicoes(90, 2, 120)) { const s = r.uniform(1, 5);
        esfera(x, 0, z, s * 1.4, s * 0.7, s, r.uniform(0, 360), tint([170, 130, 90], r.uniform(-0.1, 0.05))); }
    } else if (tipo === "floresta") {
      const tronco = Prim.cyl(6, 0.3, 1), copa = Prim.cone(8, 1, 1);
      for (const [x, z] of this.posicoes(320, 2, 80)) {
        const h = r.uniform(5, 11);
        a.prim(tronco, xf([x, 0, z], null, [1, h * 0.4, 1]), [90, 60, 35, 255]);
        const verde = tint([30, 95, 40], r.uniform(-0.08, 0.1));
        for (let k = 0; k < 3; k++) a.prim(copa, xf([x, h * (0.3 + 0.2 * k), z], null, [h * (0.35 - 0.08 * k), h * 0.35, h * (0.35 - 0.08 * k)]), verde);
      }
      for (const [x, z] of this.posicoes(120, 1, 60)) { const s = r.uniform(0.8, 2.2);
        esfera(x, 0.2, z, s * 1.3, s, s * 1.3, 0, tint([50, 110, 45], r.uniform(-0.1, 0.1))); }
    } else if (tipo === "cidade") {
      this.cenarioCidade(a, r);
    } else if (tipo === "apocalipse") {
      this.cenarioApocalipse(a, r);
    } else {
      for (const [x, z] of this.posicoes(70, 6, 140)) {
        const h = r.uniform(12, 45), w = r.uniform(8, 22);
        a.prim(Prim.cube, xf([x, h / 2, z], [0, r.uniform(0, 90), 0], [w, h, w * r.uniform(0.6, 1.4)]), tint([165, 75, 45], r.uniform(-0.12, 0.05)));
        a.prim(Prim.cube, xf([x, h + 0.8, z], [0, r.uniform(0, 90), 0], [w * 1.1, 1.6, w * 1.1]), [190, 110, 70, 255]);
      }
      for (const [x, z] of this.posicoes(110, 2, 90)) { const s = r.uniform(1, 4);
        esfera(x, 0, z, s * 1.3, s * 0.8, s, 0, tint([140, 70, 45], r.uniform(-0.1, 0.05))); }
    }
    this.malhas.push(a.build());
    this.fecharLuzes();
  }

  // ---- night city and ruins (1.5.0): glowing quads (windows, neon, fires, lamp heads) are drawn unlit
  luz(centro, tan, alto, cor) { (this.luzes = this.luzes || []).push([centro, tan, alto, cor]); }
  fecharLuzes() {
    if (!this.luzes || !this.luzes.length) return;
    const L = Acc();
    for (const [[cx, cy, cz], [tx, tz], hh, cor] of this.luzes)
      L.quad([cx - tx, cy - hh, cz - tz], [cx + tx, cy - hh, cz + tz], [cx + tx, cy + hh, cz + tz], [cx - tx, cy + hh, cz - tz], [...cor, 255]);
    this.malhasLuz = (this.malhasLuz || []).concat(L.build());
    this.luzes = [];
  }
  predio(a, r, x, z, w, p, h, cor, ruina) {
    const giro = ruina ? r.uniform(0, 90) : r.uniform(-12, 12), hh = ruina ? h * r.uniform(0.35, 1.0) : h;
    const esc = (c, v) => [clamp(c[0] + v * 255, 0, 255), clamp(c[1] + v * 255, 0, 255), clamp(c[2] + v * 255, 0, 255), 255];
    a.prim(Prim.cube, xf([x, hh / 2, z], [0, giro, 0], [w, hh, p]), [...cor, 255]);
    a.prim(Prim.cube, xf([x, hh + 0.6, z], [0, giro, 0], [w * 1.03, 1.2, p * 1.03]), esc(cor, -0.25));
    if (ruina) for (let k = 0; k < 3; k++)
      a.prim(Prim.cube, xf([x + r.uniform(-w / 3, w / 3), hh + r.uniform(0.4, 2.4), z + r.uniform(-p / 3, p / 3)],
        [r.uniform(-25, 25), r.uniform(0, 90), r.uniform(-25, 25)], [r.uniform(2, w / 2), r.uniform(1, 4), r.uniform(2, p / 2)]), esc(cor, -0.1));
    const c = Math.cos(rad(giro)), s = Math.sin(rad(giro));
    for (const [fx, fz, ancho] of [[0, 1, w], [0, -1, w], [1, 0, p], [-1, 0, p]]) {
      const colunas = Math.max(1, Math.floor(ancho / 3.2)), andares = Math.max(1, Math.floor((hh - 3) / 3.4));
      for (let q = 0; q < andares; q++) for (let b = 0; b < colunas; b++) {
        if (r.random() < (ruina ? 0.9 : 0.45)) continue;
        const u = (b + 0.5) / colunas * ancho - ancho / 2, lx = fx ? fx * (w / 2 + 0.08) : u, lz = fz ? fz * (p / 2 + 0.08) : u;
        const wx = x + lx * c + lz * s, wz = z - lx * s + lz * c, tan = [0.7 * (fz ? c : s), 0.7 * (fz ? -s : c)], k = r.random();
        this.luz([wx, 2.2 + q * 3.4, wz], tan, 0.7, ruina ? [255, 150, 60] : k < 0.6 ? [255, 214, 120] : k < 0.85 ? [150, 205, 255] : [255, 120, 190]);
      }
    }
  }
  cenarioCidade(a, r) {
    const cores = [[46, 50, 66], [58, 52, 72], [40, 56, 70], [66, 60, 62]], tint = (c, v) => c.map(q => clamp(q + v * 255, 0, 255));
    for (const [x, z] of this.posicoes(150, 5, 120))
      this.predio(a, r, x, z, r.uniform(14, 30), r.uniform(14, 30), r.uniform(18, 70), tint(r.choice(cores), r.uniform(-0.08, 0.1)), false);
    for (const [x, z] of this.posicoes(40, 60, 260))
      this.predio(a, r, x, z, r.uniform(24, 40), r.uniform(24, 40), r.uniform(90, 170), r.choice(cores), false);
    const neon = [[255, 60, 160], [60, 220, 255], [255, 200, 60], [120, 255, 120]];
    for (let i = 0; i < this.n; i += 22) {
      const lado = (Math.floor(i / 22) % 2) ? 1 : -1, off = lado * (this.limite + 2.5);
      const x = this.px[i] + this.dx[i] * off, z = this.pz[i] + this.dz[i] * off;
      this.luz([x, 6.5, z], [this.tx[i] * 3.2, this.tz[i] * 3.2], 1.3, r.choice(neon));
      a.prim(Prim.cube, xf([x, 3.2, z], null, [0.4, 6.4, 0.4]), [30, 30, 34, 255]);
    }
  }
  cenarioApocalipse(a, r) {
    const cores = [[92, 84, 80], [110, 96, 84], [78, 74, 76], [104, 80, 68]], tint = (c, v) => c.map(q => clamp(q + v * 255, 0, 255));
    for (const [x, z] of this.posicoes(120, 5, 120))
      this.predio(a, r, x, z, r.uniform(12, 28), r.uniform(12, 28), r.uniform(14, 60), tint(r.choice(cores), r.uniform(-0.1, 0.05)), true);
    const tronco = Prim.cyl(5, 0.3, 1);
    for (const [x, z] of this.posicoes(90, 2, 100)) {
      const h = r.uniform(3, 8);
      a.prim(tronco, xf([x, 0, z], null, [1, h, 1]), [40, 32, 28, 255]);
      for (let k = 0; k < 3; k++) a.prim(tronco, xf([x, h * (0.5 + 0.15 * k), z], [r.uniform(35, 70), r.uniform(0, 360), 0], [0.5, h * 0.4, 0.5]), [44, 36, 30, 255]);
    }
    for (const [x, z] of this.posicoes(40, 2, 100)) {
      const g = r.uniform(0, 360), t = tint([110, 54, 30], r.uniform(-0.15, 0.05));
      a.prim(Prim.cube, xf([x, 0.6, z], [r.uniform(-8, 8), g, r.uniform(-12, 12)], [1.8, 0.9, 4.2]), [...t, 255]);
      a.prim(Prim.cube, xf([x, 1.2, z], [0, g, 0], [1.6, 0.6, 2.0]), [60, 50, 46, 255]);
    }
    for (const [x, z] of this.posicoes(80, 1, 90)) { const s = r.uniform(1, 4);
      a.prim(Prim.sphere, xf([x, 0, z], [0, r.uniform(0, 360), 0], [s * 1.5, s * 0.7, s]), [...tint([96, 84, 76], r.uniform(-0.1, 0.05)), 255]); }
    for (const [x, z] of this.posicoes(14, 40, 230)) for (let g = 0; g < 2; g++)
      this.luz([x, 5, z], [3.5 * Math.cos(g * 1.57), 3.5 * Math.sin(g * 1.57)], 5, [255, 120, 30]);
  }

  construirObstaculos(assets) {
    const tipoCen = this.dados.decoracao, r = Rng(100 + this.indice), a = Acc();
    const cactos = Object.keys(assets.props).filter(k => k.startsWith("cacto")).sort();
    const rochas = Object.keys(assets.props).filter(k => k.startsWith("rocha")).sort();
    this.obstaculos = [];                                    // [x, z, raio, indice, lateral]
    const colocar = (nome, x, y, z, esc, giro) => {
      const p = assets.props[nome]; a.flat(p.pos, p.col, xf([x, y, z], [0, giro, 0], [esc, esc, esc]));
    };
    for (const [u, lat, tipo] of obstaculos(this.indice, this.dados.saltos.map(s => s[0]))) {
      const i = Math.floor(u * this.n) % this.n; let d = lat * this.meia;
      if (Math.abs(lat) > 1) d = (lat > 0 ? 1 : -1) * Math.min(this.limite - 2.5, Math.abs(d) + 0.8);
      const x = this.px[i] + this.dx[i] * d, z = this.pz[i] + this.dz[i] * d;
      if (Math.abs(lat) > 1) {
        let perto = false; const lim = (this.meia + 0.8) ** 2;
        for (let k = 0; k < this.n && !perto; k++) { const p = this.px[k] - x, q = this.pz[k] - z; perto = p * p + q * q < lim; }
        if (perto) continue;
      }
      const y = this.alturaLateral(this.y[i], d), giro = r.uniform(0, 360); let raio;
      if (tipo === ARVORE) {
        if (tipoCen === "cidade" || tipoCen === "apocalipse") {     // lamp post / dead trunk
          raio = 0.45; const alto = tipoCen === "cidade" ? 5.5 : r.uniform(2.5, 4.5);
          a.prim(Prim.cube, xf([x, alto / 2 + y, z], null, [0.28, alto, 0.28]), tipoCen === "cidade" ? [34, 34, 38, 255] : [42, 34, 30, 255]);
          if (tipoCen === "cidade") this.luz([x, y + alto + 0.1, z], [0.5, 0], 0.25, [255, 226, 150]);
        } else if (tipoCen === "floresta") { const esc = r.uniform(0.8, 1.15); raio = 0.55; colocar("arvore0", x, y, z, esc, giro); }
        else { const esc = r.uniform(0.85, 1.2); raio = 0.65; colocar(r.choice(cactos), x, y, z, esc, giro); }
      } else {
        const esc = r.uniform(0.5, 0.75); raio = 0.55 + 1.0 * esc;
        if (tipoCen === "cidade") a.prim(Prim.cube, xf([x, y + 0.45, z], [0, giro, 0], [1.5 * esc + 0.5, 0.9, 1.5 * esc + 0.5]), [120, 120, 128, 255]);
        else colocar(r.choice(rochas), x, y - 0.1, z, esc, giro);
      }
      this.obstaculos.push([x, z, raio, i, d]);
    }
    this.malhas.push(a.build());
    this.fecharLuzes();
  }

  desenhar() {
    for (const m of this.malhas) R.draw(m, null);
    for (const m of this.malhasLuz || []) R.draw(m, null, { unlit: true });
  }
  destruir() { this.malhas.forEach(R.destroyMesh); this.malhas = []; (this.malhasLuz || []).forEach(R.destroyMesh); this.malhasLuz = []; }
}

// ------------------------------------------------------------------ cars (jogo/carro.py)
const GRAVIDADE = 22.0, TEMPO_GIRO = 1.35, ESCALA_VISUAL = 1.10, TEMPO_AVISO_BATIDA = 0.9;   // since 1.5.0: no spin on crash; cars drawn 10% larger

function malhaDoPacote(buf, ref, expandir) {
  const f32 = (r) => new Float32Array(buf, r.o, r.n), u8 = (r) => new Uint8Array(buf, r.o, r.n);
  return { f32, u8 };
}

class Carro {
  constructor(chave, dados, pista, assets, jogador, nomePiloto) {
    this.chave = chave; this.d = dados; this.pista = pista; this.jogador = jogador;
    this.nome_piloto = nomePiloto || dados.nome; this.modelo = assets.carros[chave];
    this.vmax = dados.vel_max / 3.6; this.som = null; this.visivel = true;
    this.ao_trocar_marcha = this.ao_bater = this.ao_pousar = this.ao_soltar_turbo = null;
    this.rodas = this.modelo.eixos.map((e, k) => ({ raio: this.modelo.raios[k], dianteira: this.modelo.frente[k], angulo: 0, giro: 0 }));
    this.posicionar(0, 0);
  }
  posicionar(idx, lateral) {
    const p = this.pista; idx = mod(idx, p.n); this.idx = idx;
    this.x = p.px[idx] + p.dx[idx] * lateral; this.z = p.pz[idx] + p.dz[idx] * lateral; this.y = p.y[idx];
    this.vy = 0; this.no_ar = false; this.h = p.direcaoGraus(idx); this.vx = this.vz = this.vf = this.vl = 0;
    this.rpm = this.d.rpm_marcha_lenta; this.marcha = 1; this.turbo = 0; this.fora = false; this.lateral = lateral;
    this.acel = this.freio = this.dir_in = 0; this.freio_mao = false; this.tempo_ar = 0; this.giro = this.imune = this.aviso_batida = 0;
    this.inclinacao = this.rolagem = 0; this.corpo_rx = this.corpo_rz = this.corpo_y = 0;
    this.atualizarVisual(0);
  }
  prepararCorrida() { this.volta = 0; this.passou_meio = true; this.terminou = false; this.tempo_final = null;
    this.tempos_volta = []; this.inicio_volta = 0; this.parado = 0; }
  get progresso() { return this.volta + this.idx / this.pista.n; }
  voltarParaPista() { this.posicionar(this.idx, 0); }
  torque(frac) { let t = 0.72 + 0.6 * frac - 0.45 * frac * frac; if (this.d.turbo) t *= 0.72 + 0.4 * this.turbo; return t; }

  atualizar(dt, tempoCorrida, podeAndar) {
    if (dt <= 0) return;
    dt = Math.min(dt, 1 / 30);
    const d = this.d, p = this.pista, travado = !podeAndar, freio = travado ? 0 : this.freio;
    if (this.giro > 0) { this.girar(dt, tempoCorrida); return; }
    this.imune = Math.max(0, this.imune - dt); this.aviso_batida = Math.max(0, this.aviso_batida - dt);
    const acel = freio > 0.05 ? 0 : this.acel, ax = this.x, az = this.z;
    let h = rad(this.h), fx = Math.sin(h), fz = Math.cos(h), rx = Math.cos(h), rz = -Math.sin(h);
    let vf = this.vx * fx + this.vz * fz, vl = this.vx * rx + this.vz * rz;
    let q = p.consultar(this.x, this.z, this.idx);
    this.fora = Math.abs(q.lat) > p.meia;
    const rl = d.rpm_marcha_lenta, redline = d.rpm_max, marchas = d.marchas;
    const faixa = this.marcha === 0 ? marchas[0] * this.vmax : marchas[this.marcha - 1] * this.vmax;
    let alvoRpm = rl + Math.abs(vf) / faixa * (redline - rl);
    const finalG = this.marcha === marchas.length;
    if (finalG) alvoRpm = rl + 0.72 * (redline - rl);
    if (acel > 0 && (Math.abs(vf) < 3 || this.no_ar)) {
      const livre = this.no_ar || travado;
      alvoRpm = Math.max(alvoRpm, rl + acel * (livre ? 0.95 : 0.5) * (redline - rl));
    }
    this.rpm += (alvoRpm - this.rpm) * Math.min(1, dt * (alvoRpm > this.rpm ? 9 : 6));
    this.rpm = Math.max(rl * 0.95, Math.min(redline * 1.01, this.rpm));
    if (this.rpm >= redline && acel > 0 && !finalG) this.rpm = redline * (0.97 + 0.03 * Math.random());

    if (this.marcha >= 1 && !this.no_ar) {
      const vrel = Math.abs(vf) / this.vmax;
      if (this.marcha < marchas.length && vrel > 0.95 * marchas[this.marcha - 1] && acel > 0.2) {
        this.marcha++; if (this.ao_trocar_marcha) this.ao_trocar_marcha(this);
      } else if (this.marcha > 1 && vrel < 0.8 * marchas[this.marcha - 2]) this.marcha--;
    }
    if (d.turbo) {
      const alvo = acel * Math.min(1, Math.max(0, (this.rpm - rl) / (redline * 0.55))), antes = this.turbo;
      this.turbo += (alvo - this.turbo) * Math.min(1, dt * (alvo > this.turbo ? 1.6 : 5));
      if (antes > 0.55 && acel < 0.1 && this.ao_soltar_turbo) { this.ao_soltar_turbo(this, antes); this.turbo = 0.15; }
    }
    const aderencia = d.aderencia * (this.fora ? 0.7 : 1);
    if (travado) vf = vl = 0;
    else if (!this.no_ar) {
      const topo = this.vmax * (this.fora ? 0.72 : 1);
      if (acel > 0 && this.marcha >= 1) {
        const fm = (marchas[0] / marchas[this.marcha - 1]) ** 0.55, frac = (this.rpm - rl) / (redline - rl);
        let a = d.acel * this.torque(frac) * fm * Math.max(0, 1 - (Math.max(vf, 0) / topo) ** 2);
        if (vf > topo) a = -2;
        vf += a * acel * dt;
      }
      if (freio > 0) {
        if (vf > 0.8 && this.marcha >= 1) vf = Math.max(0, vf - 20 * freio * dt);
        else { this.marcha = 0; vf = Math.max(-8, vf - 6 * freio * dt); }
      } else if (this.marcha === 0) {
        if (vf < -0.3) vf = Math.min(0, vf + (12 * acel + 1.5) * dt); else this.marcha = 1;
      }
      let arr = 0.5 + (this.fora ? 2.2 : 0) + 0.00035 * vf * vf;
      if (acel === 0 && freio === 0) arr += 1.2;
      if (this.freio_mao) arr += 5;
      if (Math.abs(vf) < arr * dt) vf = 0; else vf -= Math.sign(vf) * arr * dt;
      const g = this.freio_mao ? aderencia * 0.3 : aderencia * (freio > 0.05 ? 3.2 : acel === 0 ? 2.5 : 2.0);
      vl *= Math.exp(-g * dt);
      const vel = Math.abs(vf);
      let taxa = 95 * d.direcao * Math.min(1, vel / 5) / (1 + vel / 38);
      if (this.freio_mao) taxa *= 1.45;
      const sentido = vf >= 0 ? 1 : -1;
      if (freio > 0.05) taxa *= 1.2;
      this.h += this.dir_in * taxa * dt * sentido;
    } else { this.h += this.dir_in * 20 * dt; this.tempo_ar += dt; }

    h = rad(this.h); fx = Math.sin(h); fz = Math.cos(h); rx = Math.cos(h); rz = -Math.sin(h);
    this.vx = fx * vf + rx * vl; this.vz = fz * vf + rz * vl; this.vf = vf; this.vl = vl;
    this.x += this.vx * dt; this.z += this.vz * dt;
    q = p.consultar(this.x, this.z, q.i);
    let idx = q.i, lateral = q.lat, chao = q.h;
    const lim = p.limite - 1.2;                              // tyre barrier
    if (Math.abs(lateral) > lim) {
      const sinal = lateral > 0 ? 1 : -1, exc = Math.abs(lateral) - lim, nx = p.dx[idx] * sinal, nz = p.dz[idx] * sinal;
      this.x -= nx * exc; this.z -= nz * exc;
      const vn = this.vx * nx + this.vz * nz;
      if (vn > 0) {
        this.vx -= 1.5 * vn * nx; this.vz -= 1.5 * vn * nz; this.vx *= 0.75; this.vz *= 0.75;
        if (vn > 4 && this.ao_bater) this.ao_bater(this, vn);
      }
      lateral = sinal * lim;
    }
    if (this.imune <= 0 && !travado && this.y - chao < 1.2) {
      if (this.baterObstaculo(ax, az)) { q = p.consultar(this.x, this.z, idx); idx = q.i; lateral = q.lat; chao = q.h; }
    }
    const yPrev = this.y, yPred = this.y + this.vy * dt;
    if (this.no_ar) {
      this.vy -= GRAVIDADE * dt;
      if (yPred <= chao) {
        if (this.vy < -5 && this.ao_pousar) this.ao_pousar(this, -this.vy);
        this.y = chao; this.vy = 0; this.no_ar = false; this.tempo_ar = 0;
      } else this.y = yPred;
    } else if (yPred - chao > 0.12 && this.vy > 2) { this.no_ar = true; this.y = yPred; this.vy -= GRAVIDADE * dt; }
    else { this.y = chao; this.vy = Math.max(-15, Math.min(15, (chao - yPrev) / dt)); }
    this.lateral = lateral;
    this.contarVolta(idx, tempoCorrida); this.idx = idx;
    this.atualizarVisual(dt);
  }

  baterObstaculo(ax, az) {
    const mx = this.x - ax, mz = this.z - az, m2 = mx * mx + mz * mz;
    for (const [ox, oz, raio, , ] of this.pista.obstaculos) {
      if (Math.abs(ox - this.x) > 6 || Math.abs(oz - this.z) > 6) continue;
      const alcance = raio + 1.05, t = m2 > 1e-9 ? clamp(((ox - ax) * mx + (oz - az) * mz) / m2, 0, 1) : 1;
      const px = ax + mx * t, pz = az + mz * t, dd = Math.hypot(px - ox, pz - oz);
      if (dd >= alcance) continue;
      const forca = Math.hypot(this.vx, this.vz), h = rad(this.h), rx = Math.cos(h), rz = -Math.sin(h);
      // natural bump (1.5.0): see jogo/carro.py; the heading never changes, so the screen does not spin
      const nx = dd > 1e-3 ? (px - ox) / dd : rx, nz = dd > 1e-3 ? (pz - oz) / dd : rz;
      this.x = ox + nx * (alcance + 0.05); this.z = oz + nz * (alcance + 0.05);
      const vn = this.vx * nx + this.vz * nz;
      if (vn < 0) { this.vx -= 1.25 * vn * nx; this.vz -= 1.25 * vn * nz; }
      const kick = Math.min(3, 0.25 * forca) * (nx * rx + nz * rz >= 0 ? 1 : -1);
      this.vx = this.vx * 0.8 + rx * kick; this.vz = this.vz * 0.8 + rz * kick;
      this.vf = Math.max(-1.5, (this.vx * Math.sin(h) + this.vz * Math.cos(h)) * 0.7); this.vl = this.vx * rx + this.vz * rz; this.vy = 0;
      this.imune = 0.3;
      if (forca >= 3) { this.aviso_batida = TEMPO_AVISO_BATIDA; if (this.ao_bater) this.ao_bater(this, Math.max(10, forca)); }
      return true;
    }
    return false;
  }
  girar(dt, tempo) {
    this.giro = Math.max(0, this.giro - dt);
    const f = this.giro / TEMPO_GIRO;
    this.h = this.h_final - this.giro_total * f * f;
    this.rpm += (this.d.rpm_marcha_lenta - this.rpm) * Math.min(1, dt * 5);
    this.marcha = 1; this.turbo = 0;
    const q = this.pista.consultar(this.x, this.z, this.idx);
    this.y = q.h; this.no_ar = false; this.lateral = q.lat;
    this.contarVolta(q.i, tempo); this.idx = q.i;
    if (this.giro === 0) { this.h = this.h_final; this.imune = 1.6; }
    this.atualizarVisual(dt);
  }
  contarVolta(novo, tempo) {
    const n = this.pista.n;
    if (this.volta === undefined) return;
    if (0.4 * n < novo && novo < 0.6 * n) this.passou_meio = true;
    if (this.idx > 0.85 * n && novo < 0.15 * n && this.passou_meio) {
      this.passou_meio = false;
      if (this.volta >= 1) this.tempos_volta.push(tempo - this.inicio_volta);
      this.inicio_volta = tempo; this.volta++;
    } else if (this.idx < 0.15 * n && novo > 0.85 * n) { this.volta--; this.passou_meio = true; }
  }
  altura(x, z) { return this.pista.consultar(x, z, this.idx).h; }
  atualizarVisual(dt) {
    const h = rad(this.h), fx = Math.sin(h), fz = Math.cos(h), rx = Math.cos(h), rz = -Math.sin(h);
    if (!this.no_ar) {
      const yf = this.altura(this.x + fx * 1.4, this.z + fz * 1.4), yb = this.altura(this.x - fx * 1.4, this.z - fz * 1.4);
      const yr = this.altura(this.x + rx * 0.9, this.z + rz * 0.9), yl = this.altura(this.x - rx * 0.9, this.z - rz * 0.9);
      const ap = -deg(Math.atan2(yf - yb, 2.8)), ar = -deg(Math.atan2(yr - yl, 1.8)), k = dt ? Math.min(1, dt * 12) : 1;
      this.inclinacao += (ap - this.inclinacao) * k; this.rolagem += (ar - this.rolagem) * k;
    } else this.inclinacao += (6 - this.inclinacao) * Math.min(1, dt * 1.2);
    this.corpo_rz = clamp(-this.dir_in * Math.abs(this.vf) * 0.12, -6, 6);
    this.corpo_rx = this.no_ar ? 0 : -this.acel * 1.5 + this.freio * 2;
    this.corpo_y = (this.fora && !this.no_ar && dt) ? 0.03 * Math.sin(this.x * 3.1 + this.z * 2.7) : 0;
    for (const r of this.rodas) {
      r.giro = (r.giro + clamp(this.vf * dt / r.raio * 57.3, -17, 17)) % 360;
      if (r.dianteira) { const alvo = this.dir_in * 18 / (1 + Math.abs(this.vf) / 45); r.angulo += (alvo - r.angulo) * (dt ? Math.min(1, dt * 4) : 1); }
    }
  }
  desenhar() {
    if (!this.visivel) return;
    const raiz = xf([this.x, this.y, this.z], [this.inclinacao, this.h, this.rolagem], [ESCALA_VISUAL, ESCALA_VISUAL, ESCALA_VISUAL]), m = this.modelo;
    R.draw(m.corpoMesh, M4.mul(raiz, xf([0, this.corpo_y, 0], [this.corpo_rx, 0, this.corpo_rz])));
    m.eixos.forEach((e, k) => {
      const r = this.rodas[k];
      R.draw(m.rodasMesh[k], M4.mul(raiz, M4.mul(xf(e, [0, r.angulo, 0], [0.97, 0.97, 0.97]), M4.Rx(r.giro))), { offset: true });
    });
    R.draw(m.sombra, M4.mul(raiz, xf([0, 0.04, 0], [90, 0, 0], [m.sx, m.sz, 1])), { unlit: true });
  }
}

// ------------------------------------------------------------------ AI (PilotoIA)
class PilotoIA {
  constructor(carro, habilidade, faixa) { this.c = carro; this.hab = habilidade; this.faixa = faixa; this.fase = Math.random() * 6.28; }
  controlar(dt, tempo) {
    const c = this.c, p = c.pista, v = Math.max(Math.abs(c.vf), 1), olhar = 3 + Math.floor(v * 0.45 / ESPACO);
    const alvo = (c.idx + olhar) % p.n;
    let faixa = this.faixa + 1.5 * Math.sin(tempo * 0.2 + this.fase);
    faixa = clamp(faixa, -p.meia + 2, p.meia - 2);
    for (const [, , raio, i, dl] of p.obstaculos) {
      const frente = mod(i - c.idx, p.n);
      if (frente < 6 + v * 1.1 / ESPACO && Math.abs(faixa - dl) < raio + 2.2) faixa = dl - Math.sign(dl || 1) * (raio + 2.4);
    }
    const tx = p.px[alvo] + p.dx[alvo] * faixa, tz = p.pz[alvo] + p.dz[alvo] * faixa;
    const ang = deg(Math.atan2(tx - c.x, tz - c.z)), diff = mod(ang - c.h + 180, 360) - 180;
    c.dir_in = clamp(diff / 22, -1, 1);
    const jan = 10 + Math.floor(v * 1.2 / ESPACO); let curv = 0;
    for (let k = 0; k < jan; k++) curv = Math.max(curv, p.curvatura[mod(c.idx + 2 + k, p.n)]);
    const aLat = 6.5 + c.d.aderencia * 0.9;
    let vSeg = Math.sqrt(aLat / Math.max(curv, 1e-4)) * this.hab;
    vSeg = Math.min(vSeg, c.vmax * this.hab);
    if (Math.abs(diff) > 50) vSeg = Math.min(vSeg, 8);
    if (c.vf > vSeg + 1.5) { c.acel = 0; c.freio = Math.min(1, (c.vf - vSeg) / 6); }
    else { c.acel = c.vf < vSeg ? 1 : 0.4; c.freio = 0; }
    c.freio_mao = false;
    if (c.vf < 1) { c.parado += dt; if (c.parado > 3) { c.voltarParaPista(); c.parado = 0; } } else c.parado = 0;
  }
}
