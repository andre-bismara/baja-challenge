"""Car and track data."""

from ursina import color

# ------------------------------------------------------------------ cars
# vel_max in km/h, acel in m/s², aderencia (lateral grip of the car),
# direcao (turning speed). "marchas" gives the fraction of top speed
# at which each gear reaches the rev limit. "tom" is the pitch of the engine
# recording for that car. The 3D models are in jogo/modelos/<key>.npz.
CARROS = {
    "gaviao": dict(
        nome="Gavião", tipo="Cupê clássico", tom=1.12,
        motor="V4 1.6 aspirado",
        vel_max=150, acel=9.5, aderencia=5.5, direcao=1.05,
        rpm_marcha_lenta=900, rpm_max=7500,
        marchas=[0.27, 0.44, 0.62, 0.81, 1.0],
        cor=color.rgb32(28, 62, 100), cor2=color.rgb32(185, 188, 195),
        turbo=False,
    ),
    "touro": dict(
        nome="Touro", tipo="Fastback 1972", tom=0.82,
        motor="6 cilindros 2.4 aspirado",
        vel_max=172, acel=8.0, aderencia=4.2, direcao=0.82,
        rpm_marcha_lenta=700, rpm_max=6200,
        marchas=[0.3, 0.48, 0.66, 0.84, 1.0],
        cor=color.rgb32(110, 55, 20), cor2=color.rgb32(185, 188, 195),
        turbo=False,
    ),
    "vespa": dict(
        nome="Vespa", tipo="Compacto outlaw", tom=1.40,
        motor="2 cilindros preparado",
        vel_max=134, acel=11.0, aderencia=6.2, direcao=1.25,
        rpm_marcha_lenta=1400, rpm_max=10500,
        marchas=[0.22, 0.36, 0.5, 0.65, 0.82, 1.0],
        cor=color.rgb32(90, 125, 70), cor2=color.rgb32(215, 175, 80),
        turbo=False,
    ),
    "lobo": dict(
        nome="Lobo", tipo="Sedã de rali turbo", tom=1.00,
        motor="4 cilindros 2.0 turbo",
        vel_max=160, acel=9.0, aderencia=5.0, direcao=0.95,
        rpm_marcha_lenta=1000, rpm_max=8000,
        marchas=[0.26, 0.43, 0.6, 0.8, 1.0],
        cor=color.rgb32(235, 235, 238), cor2=color.rgb32(215, 25, 25),
        turbo=True,
    ),
    # --- 1.5.0: two hybrids; every number is a blend of the two parents (see ferramentas/hibridos.py)
    "falcao": dict(
        nome="Falcão", tipo="Cupê esportivo turbo", tom=1.06,
        motor="V4 1.8 turbo",
        vel_max=158, acel=9.9, aderencia=5.3, direcao=1.0,
        rpm_marcha_lenta=950, rpm_max=7800,
        marchas=[0.265, 0.435, 0.61, 0.805, 1.0],
        cor=color.rgb32(20, 110, 120), cor2=color.rgb32(235, 140, 30),
        turbo=True, pais=("gaviao", "lobo"),
    ),
    "onca": dict(
        nome="Onça", tipo="Muscle compacto", tom=1.10,
        motor="V6 2.0 preparado",
        vel_max=152, acel=10.2, aderencia=5.2, direcao=1.0,
        rpm_marcha_lenta=1000, rpm_max=8400,
        marchas=[0.25, 0.4, 0.55, 0.7, 0.85, 1.0],
        cor=color.rgb32(225, 160, 20), cor2=color.rgb32(30, 30, 34),
        turbo=False, pais=("touro", "vespa"),
    ),
}

ORDEM_CARROS = ["gaviao", "touro", "vespa", "lobo", "falcao", "onca"]

# ------------------------------------------------------------------ tracks
# pontos: control points (x, z) in metres of a closed curve.
# relevo: list of (amplitude, waves per lap, phase) summed as sine waves.
# saltos: list of (lap position 0..1, height, width in metres).
PISTAS = {
    "dunas": dict(
        nome="Dunas do Sertão",
        descricao="Deserto largo e rápido, com dunas suaves.",
        pontos=[(0, 0), (90, -10), (170, 10), (230, 70), (240, 150), (190, 215),
                (110, 230), (40, 190), (-30, 215), (-110, 235), (-185, 180),
                (-200, 95), (-145, 40), (-75, 25)],
        relevo=[(3.0, 3, 0.0), (1.2, 7, 1.3)],
        saltos=[(0.55, 1.6, 9)],
        largura=16,
        textura="jogo/texturas/dunas.png", cor_pista=color.rgb32(206, 170, 112), cor_chao=color.rgb32(228, 196, 140),
        cor_barranco=color.rgb32(214, 180, 122),
        ceu="sky_sunset", neblina=color.rgb32(240, 200, 150),
        decoracao="deserto",
    ),
    "mata": dict(
        nome="Trilha da Mata",
        descricao="Estreita e travada, cheia de curvas e lombadas.",
        pontos=[(0, 0), (70, 0), (125, 35), (135, 95), (95, 140), (45, 135),
                (15, 175), (40, 230), (105, 240), (160, 205), (215, 230),
                (230, 300), (165, 345), (70, 335), (-15, 310), (-65, 245),
                (-85, 165), (-70, 80), (-45, 20)],
        relevo=[(1.0, 9, 0.0), (0.8, 4, 2.0)],
        saltos=[(0.3, 1.2, 7), (0.78, 1.4, 7)],
        largura=12,
        textura="jogo/texturas/mata.png", cor_pista=color.rgb32(120, 85, 55), cor_chao=color.rgb32(70, 120, 50),
        cor_barranco=color.rgb32(95, 110, 55),
        ceu="sky_default", neblina=color.rgb32(170, 200, 170),
        decoracao="floresta",
    ),
    "canion": dict(
        nome="Cânion Vermelho",
        descricao="Subidas, descidas e saltos entre paredões de pedra.",
        pontos=[(0, 0), (110, 0), (200, -35), (275, 15), (285, 110), (220, 165),
                (140, 145), (75, 190), (65, 270), (0, 325), (-95, 305),
                (-150, 220), (-125, 135), (-170, 65), (-115, 5)],
        relevo=[(6.0, 2, -1.5708), (1.0, 6, 0.4)],
        saltos=[(0.18, 2.2, 8), (0.47, 2.0, 8), (0.83, 1.8, 8)],
        largura=14,
        textura="jogo/texturas/canion.png", cor_pista=color.rgb32(170, 95, 60), cor_chao=color.rgb32(160, 80, 50),
        cor_barranco=color.rgb32(150, 85, 55),
        ceu="sky_sunset", neblina=color.rgb32(220, 150, 110),
        decoracao="canion",
    ),
    "cidade": dict(
        nome="Neon da Cidade",
        descricao="Avenidas à noite entre prédios iluminados, curvas fechadas.",
        pontos=[(0, 0), (110, 0), (190, 0), (235, 35), (240, 100), (205, 140), (150, 150),
                (120, 185), (125, 245), (95, 285), (30, 290), (-20, 255), (-25, 190),
                (-70, 150), (-130, 140), (-170, 100), (-165, 35), (-110, 0)],
        relevo=[(1.2, 5, 0.0)],
        saltos=[(0.62, 1.0, 8)],
        largura=14,
        textura="jogo/texturas/cidade.png", cor_pista=color.rgb32(60, 62, 72), cor_chao=color.rgb32(26, 28, 38),
        cor_barranco=color.rgb32(40, 42, 54),
        ceu="ceu_cidade", neblina=color.rgb32(24, 28, 56),
        decoracao="cidade", brilho=0.52,
    ),
    "apocalipse": dict(
        nome="Ruínas do Apocalipse",
        descricao="Cidade destruída sob tempestade de raios, asfalto rachado.",
        pontos=[(0, 0), (100, -20), (180, 0), (240, 60), (250, 140), (210, 210), (140, 240),
                (120, 300), (150, 360), (100, 410), (20, 400), (-40, 350), (-30, 280),
                (-90, 240), (-160, 250), (-210, 200), (-200, 130), (-150, 80), (-90, 60), (-60, 20)],
        relevo=[(3.5, 3, 0.8), (1.5, 8, 2.2)],
        saltos=[(0.25, 1.8, 8), (0.68, 2.0, 8)],
        largura=13,
        textura="jogo/texturas/apocalipse.png", cor_pista=color.rgb32(88, 80, 74), cor_chao=color.rgb32(72, 56, 46),
        cor_barranco=color.rgb32(66, 54, 46),
        ceu="ceu_apocalipse", neblina=color.rgb32(96, 70, 62),
        decoracao="apocalipse", brilho=0.72, relampagos=True,
    ),
}

ORDEM_PISTAS = ["dunas", "mata", "canion", "cidade", "apocalipse"]

VOLTAS = 3            # default number of laps
VOLTAS_MIN, VOLTAS_MAX = 1, 10   # free race: the player picks the number of laps (1.5.0)
