"use strict";
// BAJA CHALLENGE (Android, 1.4.0): WebGL2 renderer and math. Same look as the PC version
// (jogo/shader.py): flat or smooth lighting, sky reflection, distance fog, left-handed y-up world
// (x right, z forward) and Ursina's rotation conventions.

// ---------------------------------------------------------------- matrices (column-major)
const M4 = {
  id() { return new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]); },
  mul(a, b) {                      // a * b
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
      o[c * 4 + r] = s;
    }
    return o;
  },
  T(x, y, z) { const m = M4.id(); m[12] = x; m[13] = y; m[14] = z; return m; },
  S(x, y, z) { const m = M4.id(); m[0] = x; m[5] = y; m[10] = z; return m; },
  Rx(d) { const a = d * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), m = M4.id();
          m[5] = c; m[6] = s; m[9] = -s; m[10] = c; return m; },
  Ry(d) { const a = d * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), m = M4.id();
          m[0] = c; m[2] = -s; m[8] = s; m[10] = c; return m; },
  // Ursina: positive rotation_z is clockwise seen from the camera
  Rz(d) { const a = -d * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), m = M4.id();
          m[0] = c; m[1] = s; m[4] = -s; m[5] = c; return m; },
  persp(hfovDeg, asp, n, f) {      // left-handed, Ursina fov = horizontal
    const t = Math.tan(hfovDeg * Math.PI / 360) / asp, m = new Float32Array(16);
    m[0] = 1 / (t * asp); m[5] = 1 / t; m[10] = (f + n) / (f - n); m[11] = 1; m[14] = -2 * f * n / (f - n);
    return m;
  },
  look(e, t) {                     // left-handed view matrix
    let z = [t[0] - e[0], t[1] - e[1], t[2] - e[2]];
    const lz = Math.hypot(...z) || 1; z = z.map(v => v / lz);
    let x = [z[2], 0, -z[0]];      // cross(up, z)
    const lx = Math.hypot(...x) || 1; x = x.map(v => v / lx);
    const y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]];
    const m = M4.id();
    m[0] = x[0]; m[4] = x[1]; m[8] = x[2];
    m[1] = y[0]; m[5] = y[1]; m[9] = y[2];
    m[2] = z[0]; m[6] = z[1]; m[10] = z[2];
    m[12] = -(x[0] * e[0] + x[1] * e[1] + x[2] * e[2]);
    m[13] = -(y[0] * e[0] + y[1] * e[1] + y[2] * e[2]);
    m[14] = -(z[0] * e[0] + z[1] * e[1] + z[2] * e[2]);
    return { m, x, y, z };
  },
};
// Entity transform: position, rotation (x, y, z degrees; Ursina HPR order), scale
function xf(p, r, s) {
  let m = M4.T(p[0], p[1], p[2]);
  if (r) { if (r[1]) m = M4.mul(m, M4.Ry(r[1])); if (r[0]) m = M4.mul(m, M4.Rx(r[0])); if (r[2]) m = M4.mul(m, M4.Rz(r[2])); }
  if (s) m = M4.mul(m, M4.S(s[0], s[1], s[2]));
  return m;
}

// ---------------------------------------------------------------- random numbers
function Rng(seed) {
  let a = seed >>> 0;
  const next = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ t >>> 15, t | 1);
                       t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  return { random: next, uniform: (lo, hi) => lo + (hi - lo) * next(),
           choice: arr => arr[Math.floor(next() * arr.length)] };
}

// ---------------------------------------------------------------- renderer
const VS = `#version 300 es
precision highp float;
uniform mat4 uVP; uniform mat4 uM;
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNor;
layout(location=2) in vec4 aCol; layout(location=3) in vec2 aUV;
out vec3 vW; out vec3 vN; out vec4 vC; out vec2 vUV;
void main(){ vec4 w = uM * vec4(aPos, 1.0); vW = w.xyz; vN = mat3(uM) * aNor; vC = aCol; vUV = aUV;
  gl_Position = uVP * w; }`;
const FS = `#version 300 es
precision highp float;
uniform sampler2D uTex; uniform float uUseTex; uniform float uSmooth; uniform float uUnlit;
uniform vec3 uCam; uniform vec3 uSun; uniform vec4 uFog; uniform vec2 uFogRange; uniform float uBright; uniform float uFlash;
in vec3 vW; in vec3 vN; in vec4 vC; in vec2 vUV; out vec4 oC;
void main(){
  vec3 v = uCam - vW; vec3 vd = normalize(v);
  vec4 c = vC; if (uUseTex > 0.5) c *= texture(uTex, vUV);
  if (uUnlit < 0.5) {
    vec3 n = uSmooth > 0.5 ? normalize(vN) : normalize(cross(dFdx(vW), dFdy(vW)));
    if (dot(n, vd) < 0.0) n = -n;
    vec3 l = normalize(uSun);
    float dif = max(dot(n, l), 0.0), sky = 0.5 + 0.5 * n.y;
    float luz = uSmooth > 0.5 ? 0.40 + 0.50 * dif + 0.20 * sky : 0.42 + 0.45 * dif + 0.18 * sky;
    c.rgb *= luz * uBright;
    if (uSmooth > 0.5) {
      float e = pow(max(dot(n, normalize(l + vd)), 0.0), 40.0), b = pow(1.0 - max(dot(n, vd), 0.0), 3.0);
      c.rgb += vec3(0.55, 0.55, 0.5) * e * 0.5 + vec3(0.55, 0.68, 0.85) * b * 0.22;
    }
    float t = clamp((length(v) - uFogRange.x) / (uFogRange.y - uFogRange.x), 0.0, 1.0);
    c.rgb = mix(c.rgb, uFog.rgb, t * uFog.a);
    c.rgb = mix(c.rgb, vec3(0.80, 0.84, 1.0), uFlash * 0.6);
  }
  oC = c;
}`;
const VS_SKY = `#version 300 es
out vec2 vP; void main(){ vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); vP = p * 2.0 - 1.0;
  gl_Position = vec4(vP, 0.9999, 1.0); }`;
const FS_SKY = `#version 300 es
precision highp float;
uniform sampler2D uTex; uniform vec3 uX, uY, uZ; uniform vec2 uT; uniform vec4 uF; uniform float uFlash; in vec2 vP; out vec4 oC;
void main(){
  vec3 d = normalize(uZ + vP.x * uT.x * uX + vP.y * uT.y * uY);
  float u = atan(d.x, d.z) / 6.2831853 + 0.5;
  float el = asin(clamp(d.y, -1.0, 1.0)) / 1.5707963;
  vec3 c = texture(uTex, vec2(u, 1.0 - clamp(el, 0.0, 1.0))).rgb;
  // 1.5.0: the far ground is tinted by the fog colour; fade the sky into the same colour at the horizon so no flickering seam shows
  c = mix(c, uF.rgb, (1.0 - smoothstep(-0.02, 0.10, d.y)) * uF.a);
  c = mix(c, vec3(0.80, 0.84, 1.0), uFlash * 0.6);
  oC = vec4(c, 1.0);
}`;

const R = (() => {
  const cv = document.getElementById("g");
  const gl = cv.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" });
  if (!gl) throw new Error("WebGL2 indisponivel");
  const prog = (vs, fs) => {
    const p = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const sh = gl.createShader(t); gl.shaderSource(sh, s); gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh));
      gl.attachShader(p, sh);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {}; const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const nm = gl.getActiveUniform(p, i).name; u[nm] = gl.getUniformLocation(p, nm); }
    return { p, u };
  };
  const P = prog(VS, FS), PS = prog(VS_SKY, FS_SKY);
  const aniso = gl.getExtension("EXT_texture_filter_anisotropic");
  const white = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, white);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255]));
  const state = { cam: [0, 0, 0], fog: [0, 0, 0, 0], fogRange: [150, 900], sun: [0.45, 0.8, -0.35], vp: M4.id(), view: null, fov: 70, bright: 1, flash: 0 };      // bright < 1 = night tracks (1.5.0), flash = lightning 0..1

  function texture(img, repeat) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    const w = repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, w);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE === w ? w : gl.REPEAT);
    if (aniso) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 4);
    return t;
  }

  // Mesh from typed arrays: pos Float32Array(3n), nor Int8Array(3n)|null, col Uint8Array(4n), uv Float32Array(2n)|null
  function mesh(pos, nor, col, uv) {
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    const buf = (data, loc, size, type, norm) => {
      const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, type, norm, 0, 0);
    };
    buf(pos, 0, 3, gl.FLOAT, false);
    if (nor) buf(nor, 1, 3, gl.BYTE, true); else gl.vertexAttrib3f(1, 0, 1, 0);
    buf(col, 2, 4, gl.UNSIGNED_BYTE, true);
    if (uv) buf(uv, 3, 2, gl.FLOAT, false); else gl.vertexAttrib2f(3, 0, 0);
    gl.bindVertexArray(null);
    return { vao, n: pos.length / 3, smooth: !!nor, tex: null };
  }
  function destroyMesh(m) { if (m && m.vao) { gl.deleteVertexArray(m.vao); m.vao = null; } }

  function begin(camPos, target, fov, fogColor, fogA, fogNear, fogFar, clear) {
    const v = M4.look(camPos, target);
    state.view = v; state.fov = fov; state.cam = camPos;
    state.vp = M4.mul(M4.persp(fov, cv.width / cv.height, 0.1, 3000), v.m);
    state.fog = [fogColor[0], fogColor[1], fogColor[2], fogA]; state.fogRange = [fogNear, fogFar];
    gl.viewport(0, 0, cv.width, cv.height);
    gl.clearColor(clear[0], clear[1], clear[2], 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  }
  function sky(tex) {
    if (!tex) return;
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
    gl.useProgram(PS.p);
    const v = state.view, t = Math.tan(state.fov * Math.PI / 360), asp = cv.width / cv.height;
    gl.uniform3fv(PS.u.uX, v.x); gl.uniform3fv(PS.u.uY, v.y); gl.uniform3fv(PS.u.uZ, v.z);
    gl.uniform2f(PS.u.uT, t, t / asp); gl.uniform4fv(PS.u.uF, state.fog); gl.uniform1f(PS.u.uFlash, state.flash);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(PS.u.uTex, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.enable(gl.DEPTH_TEST);
  }
  function use() {
    gl.useProgram(P.p); gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE);
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.uniformMatrix4fv(P.u.uVP, false, state.vp);
    gl.uniform3fv(P.u.uCam, state.cam); gl.uniform3fv(P.u.uSun, state.sun);
    gl.uniform4fv(P.u.uFog, state.fog); gl.uniform2fv(P.u.uFogRange, state.fogRange);
    gl.uniform1i(P.u.uTex, 0);
    gl.uniform1f(P.u.uBright, state.bright); gl.uniform1f(P.u.uFlash, state.flash);
  }
  function draw(m, M, opt) {
    if (!m || !m.vao) return;
    opt = opt || {};
    gl.uniformMatrix4fv(P.u.uM, false, M || M4.id());
    gl.uniform1f(P.u.uSmooth, m.smooth ? 1 : 0);
    gl.uniform1f(P.u.uUnlit, opt.unlit ? 1 : 0);
    gl.uniform1f(P.u.uUseTex, m.tex ? 1 : 0);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, m.tex || white);
    if (opt.offset) { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(-1, -1); }
    gl.bindVertexArray(m.vao); gl.drawArrays(gl.TRIANGLES, 0, m.n);
    if (opt.offset) gl.disable(gl.POLYGON_OFFSET_FILL);
  }
  return { gl, cv, state, texture, mesh, destroyMesh, begin, sky, use, draw };
})();

// ---------------------------------------------------------------- geometry accumulator
// Collects world-space triangles (position + colour); the PC combines its scenery the same way.
function Acc() {
  const pos = [], col = [], uv = [];
  const tf = (m, p) => [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
                        m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
                        m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]];
  const self = {
    tri(a, b, c, rgba, uvs) {
      pos.push(...a, ...b, ...c);
      for (let i = 0; i < 3; i++) col.push(rgba[0], rgba[1], rgba[2], rgba[3] === undefined ? 255 : rgba[3]);
      if (uvs) uv.push(...uvs);
    },
    quad(a, b, c, d, rgba, uvs) {        // a b c d around the quad
      self.tri(a, b, c, rgba, uvs && [...uvs[0], ...uvs[1], ...uvs[2]]);
      self.tri(a, c, d, rgba, uvs && [...uvs[0], ...uvs[2], ...uvs[3]]);
    },
    prim(tris, m, rgba) {                // unit primitive transformed by m
      for (let i = 0; i < tris.length; i += 9) {
        const a = tf(m, [tris[i], tris[i + 1], tris[i + 2]]), b = tf(m, [tris[i + 3], tris[i + 4], tris[i + 5]]),
              c = tf(m, [tris[i + 6], tris[i + 7], tris[i + 8]]);
        self.tri(a, b, c, rgba);
      }
    },
    flat(p, c3, m) {                     // props: Float32Array corners + one colour per triangle
      for (let i = 0, t = 0; i < p.length; i += 9, t += 3) {
        const a = tf(m, [p[i], p[i + 1], p[i + 2]]), b = tf(m, [p[i + 3], p[i + 4], p[i + 5]]),
              c = tf(m, [p[i + 6], p[i + 7], p[i + 8]]);
        self.tri(a, b, c, [c3[t], c3[t + 1], c3[t + 2], 255]);
      }
    },
    build(tex) {
      const m = R.mesh(new Float32Array(pos), null, new Uint8Array(col), uv.length ? new Float32Array(uv) : null);
      m.tex = tex || null; return m;
    },
  };
  return self;
}

// ---------------------------------------------------------------- Ursina-like primitives (unit size)
const Prim = (() => {
  const cube = () => {
    const v = [[-.5,-.5,-.5],[.5,-.5,-.5],[.5,.5,-.5],[-.5,.5,-.5],[-.5,-.5,.5],[.5,-.5,.5],[.5,.5,.5],[-.5,.5,.5]];
    const f = [[0,1,2,3],[5,4,7,6],[4,0,3,7],[1,5,6,2],[3,2,6,7],[4,5,1,0]], o = [];
    for (const q of f) for (const i of [0, 1, 2, 0, 2, 3]) o.push(...v[q[i]]);
    return o;
  };
  const ring = (res, r, y) => Array.from({ length: res }, (_, i) => [Math.cos(2 * Math.PI * i / res) * r, y, Math.sin(2 * Math.PI * i / res) * r]);
  const cylinder = (res, r, h) => {
    const a = ring(res, r, 0), b = ring(res, r, h), o = [];
    for (let i = 0; i < res; i++) { const j = (i + 1) % res;
      o.push(...a[i], ...a[j], ...b[j], ...a[i], ...b[j], ...b[i]);
      o.push(0, 0, 0, ...a[j], ...a[i]); o.push(0, h, 0, ...b[i], ...b[j]); }
    return o;
  };
  const cone = (res, r, h) => {
    const a = ring(res, r, 0), o = [];
    for (let i = 0; i < res; i++) { const j = (i + 1) % res; o.push(...a[i], ...a[j], 0, h, 0); o.push(0, 0, 0, ...a[j], ...a[i]); }
    return o;
  };
  const sphere = (seg = 10, rings = 6) => {
    const p = (i, j) => { const t = Math.PI * j / rings, s = 2 * Math.PI * i / seg;
      return [0.5 * Math.sin(t) * Math.cos(s), 0.5 * Math.cos(t), 0.5 * Math.sin(t) * Math.sin(s)]; };
    const o = [];
    for (let j = 0; j < rings; j++) for (let i = 0; i < seg; i++) {
      o.push(...p(i, j), ...p(i + 1, j), ...p(i + 1, j + 1), ...p(i, j), ...p(i + 1, j + 1), ...p(i, j + 1));
    }
    return o;
  };
  return { cube: cube(), cyl: (res, r, h) => cylinder(res, r, h), cone: (res, r, h) => cone(res, r, h), sphere: sphere() };
})();
