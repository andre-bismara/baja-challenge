#!/usr/bin/env python3
"""Procedural textures and skies of the two 1.5.0 tracks (numpy + Pillow, seeded: same files every run).

  jogo/texturas/cidade.png      512x512 wet night asphalt (tileable)
  jogo/texturas/apocalipse.png  512x512 cracked, sun-bleached asphalt with rust and paint remains (tileable)
  jogo/texturas/ceu_cidade.jpg, ceu_apocalipse.jpg   2048x1024 equirectangular skies
Run from the repo root: python3 ferramentas/gerar_cenarios.py
"""
import pathlib
import numpy as np
from PIL import Image, ImageFilter

SAIDA = pathlib.Path(__file__).resolve().parent.parent / "jogo" / "texturas"


def ruido(h, w, beta, rng):
    """Periodic 1/f^beta noise in -1..1 (tileable because it is built in the Fourier domain)."""
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2)
    f[0, 0] = 1
    esp = (rng.normal(size=(h, w)) + 1j * rng.normal(size=(h, w))) / f ** beta
    esp[0, 0] = 0
    r = np.real(np.fft.ifft2(esp))
    return np.clip(r / (r.std() * 3 + 1e-9), -1, 1)      # about +-3 sigma


def rachaduras(n, pontos, rng, largura=1.2):
    """Cracks = edges of a periodic Voronoi diagram (distance to the 2nd nearest seed minus the nearest)."""
    sem = rng.uniform(0, n, size=(pontos, 2))
    ys, xs = np.mgrid[0:n, 0:n]
    xs = (xs + 9 * ruido(n, n, 1.8, rng)) % n            # domain warp: jagged, organic cracks
    ys = (ys + 9 * ruido(n, n, 1.8, rng)) % n
    d = []
    for sx, sy in sem:
        dx = np.minimum(abs(xs - sx), n - abs(xs - sx))
        dy = np.minimum(abs(ys - sy), n - abs(ys - sy))
        d.append(np.hypot(dx, dy))
    d = np.sort(np.stack(d), axis=0)
    borda = d[1] - d[0]
    return np.clip(1 - borda / largura, 0, 1)


def asfalto_cidade(n=512):
    rng = np.random.default_rng(15)
    base = 52 + 9 * ruido(n, n, 1.6, rng)
    grao = 11 * ruido(n, n, 0.15, rng)                    # fine aggregate
    pedras = (rng.random((n, n)) > 0.992) * rng.uniform(18, 40, (n, n))
    g = base + grao + pedras
    # puddles: smooth blobs that turn darker and glossy and pick up neon colours
    poca = np.clip((ruido(n, n, 2.4, rng) - 0.30) * 3.0, 0, 1)
    refl = np.clip(ruido(n, n, 1.1, rng) * 1.4, 0, 1)
    rgb = np.stack([g * 1.0, g * 1.02, g * 1.12], -1)
    rgb *= (1 - 0.35 * poca[..., None])
    neon = np.stack([np.clip(refl * 170, 0, 255), np.clip(refl * 70, 0, 255), np.clip(refl * 150, 0, 255)], -1)
    azul = np.stack([np.clip(refl[::-1] * 30, 0, 255), np.clip(refl[::-1] * 90, 0, 255), np.clip(refl[::-1] * 170, 0, 255)], -1)
    rgb += poca[..., None] * (0.22 * neon + 0.2 * azul)
    # tyre-worn lanes and sealed cracks
    trilha = 0.5 + 0.5 * np.cos(np.linspace(0, 2 * np.pi * 4, n))[None, :]
    rgb *= (0.93 + 0.07 * trilha[..., None])
    c = rachaduras(n, 14, rng, 1.6)
    rgb *= (1 - 0.45 * (c * (0.4 + 0.6 * (ruido(n, n, 1.0, rng) > 0)))[..., None])
    return np.clip(rgb, 0, 255).astype(np.uint8)


def asfalto_apocalipse(n=512):
    rng = np.random.default_rng(47)
    base = 96 + 16 * ruido(n, n, 1.5, rng)
    grao = 13 * ruido(n, n, 0.2, rng)
    g = base + grao
    rgb = np.stack([g * 1.04, g * 0.98, g * 0.9], -1)                 # dusty, warm grey
    # large cracks and a fine web of small ones, deeper where noise is strong
    grande = rachaduras(n, 9, rng, 3.2)
    fino = rachaduras(n, 70, rng, 1.3)
    prof = 0.55 + 0.45 * np.clip(ruido(n, n, 1.2, rng) * 2, -1, 1)
    rgb *= (1 - 0.82 * grande[..., None] * prof[..., None])
    rgb *= (1 - 0.35 * fino[..., None])
    # rust and soot stains, bleached patches, dirt drifts
    ferrugem = np.clip((ruido(n, n, 2.2, rng) - 0.45) * 2.5, 0, 1)
    rgb += ferrugem[..., None] * np.array([26, 9, -16])
    fuligem = np.clip((ruido(n, n, 2.0, rng) + 0.1) * 1.6, 0, 1)
    rgb *= (1 - 0.28 * fuligem[..., None])
    terra = np.clip((ruido(n, n, 2.6, rng) - 0.5) * 3, 0, 1)
    rgb = rgb * (1 - 0.4 * terra[..., None]) + terra[..., None] * 0.4 * np.array([118, 96, 70])
    # remains of the yellow centre line, broken up by noise
    linha = np.exp(-((np.arange(n) - n // 2) / 5.0) ** 2)[None, :] * np.ones((n, 1))
    desgaste = np.clip(ruido(n, n, 0.6, rng) * 2.5 + 0.1, 0, 1) * (1 - fino) * (np.sin(np.arange(n) / 38.0)[:, None] > -0.2)
    marca = linha * desgaste
    rgb = rgb * (1 - 0.8 * marca[..., None]) + 0.8 * marca[..., None] * np.array([150, 128, 40])
    return np.clip(rgb, 0, 255).astype(np.uint8)


def ceu_cidade(w=2048, h=1024):
    rng = np.random.default_rng(5)
    v = np.linspace(0, 1, h)[:, None]                         # 0 zenith .. 1 nadir
    alt = np.clip(1 - 2 * v, -1, 1)                           # 1 zenith, 0 horizon
    topo, meio, hor = np.array([4, 6, 22.0]), np.array([22, 24, 66.0]), np.array([120, 70, 110.0])
    t = np.clip(alt, 0, 1)
    mix1 = np.clip(1 - t * 1.6, 0, 1) ** 1.5                  # city glow near the horizon
    cor = topo[None, None] * (t[..., None] ** 0.5) + meio[None, None] * (1 - t[..., None] ** 0.5)
    cor = cor * (1 - mix1[..., None]) + hor[None, None] * mix1[..., None]
    img = np.broadcast_to(cor, (h, w, 3)).copy()
    nuvem = ruido(h, w, 2.6, rng)
    img += np.clip(nuvem, 0, 1)[..., None] * np.array([26, 22, 46]) * (t[..., None] * 0.9 + 0.1)
    # stars (only high up)
    estrelas = (rng.random((h, w)) > 0.9987) * (alt > 0.15) * rng.uniform(120, 255, (h, w))
    estrelas = np.array(Image.fromarray(estrelas.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))).astype(float) * 2.6
    img += estrelas[..., None] * np.array([0.9, 0.95, 1.0])
    # moon
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot((xx - w * 0.72) * 0.75, yy - h * 0.20)
    img += np.clip(1 - d / 26, 0, 1)[..., None] * 230 + np.clip(1 - d / 90, 0, 1)[..., None] ** 2 * np.array([30, 34, 50])
    # skyline glow below the horizon (the ground hides it, but the fog fade keeps colours continuous)
    return np.clip(img, 0, 255).astype(np.uint8)


def ceu_apocalipse(w=2048, h=1024):
    rng = np.random.default_rng(23)
    v = np.linspace(0, 1, h)[:, None]
    t = np.clip(1 - 2 * v, 0, 1)
    topo, hor = np.array([26, 20, 24.0]), np.array([150, 82, 56.0])
    cor = topo * (t[..., None] ** 0.6) + hor * (1 - t[..., None] ** 0.6)
    img = np.broadcast_to(cor, (h, w, 3)).copy()
    nuv = ruido(h, w, 2.1, rng) * 0.65 + ruido(h, w, 1.2, rng) * 0.35
    dens = np.clip((nuv + 0.2) * 1.5, 0, 1)
    escuro = np.array([30, 22, 24.0])
    img = img * (1 - 0.8 * dens[..., None]) + escuro * 0.8 * dens[..., None]
    # clouds lit from inside by distant lightning and the burning horizon
    brilho = np.clip(ruido(h, w, 2.5, rng) * 1.2 - 0.3, 0, 1) * dens * 0.8
    img += brilho[..., None] * np.array([110, 70, 90]) * (0.4 + 0.6 * t[..., None])
    return np.clip(img, 0, 255).astype(np.uint8)


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    Image.fromarray(asfalto_cidade()).save(SAIDA / "cidade.png", optimize=True)
    Image.fromarray(asfalto_apocalipse()).save(SAIDA / "apocalipse.png", optimize=True)
    Image.fromarray(ceu_cidade()).save(SAIDA / "ceu_cidade.jpg", quality=88)
    Image.fromarray(ceu_apocalipse()).save(SAIDA / "ceu_apocalipse.jpg", quality=88)
    print("ok")


if __name__ == "__main__":
    main()
