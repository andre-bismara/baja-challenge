"""Trees and rocks you can crash into: the same layout on every platform."""

ARVORE, PEDRA = 0, 1


def obstaculos(indice, saltos):
    """Solid objects of track number `indice`, sorted by lap position:
    [(lap position 0..1, lateral position in road half-widths, kind)].
    |lateral| < 1 is on the road (rocks only); larger values are beside it."""
    semente = 1234567 + indice * 7919

    def sorte(n):
        nonlocal semente
        semente = (semente * 1103515245 + 12345) & 0x7FFFFFFF
        return (semente >> 16) % n

    saida = []
    # beside the road: a tree or rock every few metres, on alternating sides
    for k in range(72):
        u = (k + 0.5) / 72
        lado = -1 if k & 1 else 1
        arvores = (3, 8, 4, 5, 2)[indice]             # out of 10 (city: lamp posts, ruins: dead trees)
        saida.append((u, lado * (1.22 + sorte(60) / 100), ARVORE if sorte(10) < arvores else PEDRA))
    # on the road: rocks leaving a clear line, away from the start and the jumps
    u = 0.09
    k = 0
    while u < 0.95:
        if all(not (-0.05 < u - s < 0.06) for s in saltos):
            lado = -1 if (k + sorte(3)) & 1 else 1
            saida.append((u, lado * (0.38 + sorte(45) / 100), PEDRA))
            k += 1
        u += (0.085, 0.1, 0.085, 0.09, 0.08)[indice]
    return sorted(saida)
