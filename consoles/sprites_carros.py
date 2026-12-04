"""Renders the 3D car models into small rear-view sprites for the 16-bit consoles."""
import pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

AQUI = pathlib.Path(__file__).resolve().parent
from modelos_limpos import modelo
LARGURA = 1.95        # metres that fill the sprite width (same scale for every car)
SUPER = 10            # drawn bigger, then reduced, to keep thin shapes


def renderizar(nome, tamanho, giro_y=0.0):
    """RGBA sprite `tamanho` x `tamanho`, seen from behind and slightly above;
    `giro_y` turns the car (degrees), for the spinning frames."""
    v, grupos = modelo(nome)
    b = np.radians(giro_y)
    v = v @ np.array([[np.cos(b), 0, -np.sin(b)], [0, 1, 0], [np.sin(b), 0, np.cos(b)]])
    a = np.radians(16)                      # camera pitch
    giro = np.array([[1, 0, 0], [0, np.cos(a), np.sin(a)], [0, -np.sin(a), np.cos(a)]])
    olho = np.array((0.0, np.sin(a), -np.cos(a)))
    luz = np.array((0.35, 0.85, -0.4)); luz /= np.linalg.norm(luz)
    p = v @ giro.T
    tris = []
    for g in grupos:
        for idx, cor in g:
            q = v[idx]
            n = np.cross(q[1] - q[0], q[2] - q[0]) + np.cross(q[2] - q[0], q[-1] - q[0])
            n = n / (np.linalg.norm(n) + 1e-9)
            if n @ olho <= 0:
                continue
            sombra = 0.88 + 0.35 * max(0.0, float(n @ luz))
            tris.append((p[idx][:, 2].mean(), p[idx], tuple(int(min(255, 8 + x * sombra)) for x in cor) + (255,)))
    lado = tamanho * SUPER
    escala = lado / (LARGURA * (1.0 if giro_y == 0 else 1.45))    # room for the side views
    base = min(p[:, 1].min(), 0)
    im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.ellipse([lado * .05, lado * .86, lado * .95, lado - 1], fill=(24, 18, 12, 255))   # shadow
    sobe = SUPER if giro_y == 0 else lado * .12
    for _, q, cor in sorted(tris, key=lambda t: -t[0]):         # far to near
        dr.polygon([(lado / 2 + x * escala, lado - sobe - (y - base) * escala) for x, y, _ in q], fill=cor)
    peq = im.resize((tamanho, tamanho), Image.BOX)
    px = np.array(peq)
    solido = px[..., 3] > 100
    rgb = px[..., :3].astype(float)
    return np.dstack([rgb, np.where(solido, 255, 0)]).astype(np.uint8)


def renderizar_nitido(nome, tamanho, giro_y=0.0):
    """renderizar() with stronger contrast, sharper lights and a dark outline."""
    im = Image.fromarray(renderizar(nome, tamanho * 4, giro_y), "RGBA")
    rgb = im.convert("RGB").filter(ImageFilter.UnsharpMask(2, 90, 2))
    rgb = Image.eval(rgb, lambda v: max(0, min(255, int((v - 110) * 1.18 + 114))))
    rgb = np.array(rgb.resize((tamanho, tamanho), Image.BOX), float)
    solido = np.array(im.split()[3].resize((tamanho, tamanho), Image.BOX)) > 100
    p = np.pad(solido, 1)
    borda = solido & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    if tamanho >= 16:
        rgb[borda] *= .5
    return np.dstack([rgb, np.where(solido, 255, 0)]).astype(np.uint8)


def prop(tipo, pista, tamanho):
    """Roadside object as a small indexed image: 0 transparent, 1 dark and 2 light
    body, 3 dark and 4 light rock/trunk. tipo: 0 tree (or cactus), 1 rock."""
    S = 8
    n = tamanho * S
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    P = lambda *pts: [(x * n, y * n) for x, y in pts]
    if tipo == 1:
        d.polygon(P((.02, 1), (.12, .62), (.55, .36), (.86, .56), (.98, 1)), fill=3)
        d.polygon(P((.12, .62), (.55, .36), (.40, .78), (.10, .88)), fill=4)
    elif pista == 0:                                  # cactus
        d.rectangle([n * .40, n * .04, n * .62, n - 1], fill=1)
        d.rectangle([n * .42, n * .04, n * .50, n - 1], fill=2)
        for x0, x1, y in ((.12, .42, .48), (.60, .90, .34)):
            d.rectangle([n * x0, n * y, n * x1, n * (y + .14)], fill=1)
            xa = x0 if x0 < .4 else x1 - .15
            d.rectangle([n * xa, n * (y - .24), n * (xa + .15), n * (y + .14)], fill=1)
    else:
        d.rectangle([n * .42, n * .68, n * .58, n - 1], fill=3)
        if pista == 1:                                # pine
            d.polygon(P((.04, .80), (.5, .28), (.96, .80)), fill=1)
            d.polygon(P((.14, .56), (.5, .0), (.86, .56)), fill=1)
            d.polygon(P((.14, .56), (.5, .0), (.5, .56)), fill=2)
        else:                                         # dry canyon tree
            d.polygon(P((.02, .45), (.28, .14), (.55, .24), (.80, .08), (.98, .44), (.70, .66), (.30, .64)), fill=1)
            d.polygon(P((.08, .42), (.28, .18), (.55, .28), (.40, .46)), fill=2)
    return np.array(im.resize((tamanho, tamanho), Image.NEAREST))


def indexar(imagens, cores):
    """Quantizes several sprites to one shared palette. Index 0 = transparent.
    Returns (palette of `cores` RGB tuples, list of index arrays)."""
    pix = np.concatenate([im[im[..., 3] > 0][:, :3] for im in imagens])
    tira = Image.fromarray(pix.reshape(1, -1, 3), "RGB")
    pal = tira.quantize(cores, method=Image.Quantize.MEDIANCUT, kmeans=4)
    bruto = pal.getpalette()[:cores * 3]
    paleta = [tuple(bruto[i:i + 3]) for i in range(0, len(bruto), 3)]
    paleta += [(0, 0, 0)] * (cores - len(paleta))
    tab = np.array(paleta, float)
    saida = []
    for im in imagens:
        dist = ((im[..., None, :3].astype(float) - tab[None, None]) ** 2).sum(-1)
        saida.append(np.where(im[..., 3] > 0, dist.argmin(-1) + 1, 0).astype(np.uint8))
    return paleta, saida
