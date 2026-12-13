"""Gera uma placa pequena para testar a impressão dos pontos Braille.

Usa os mesmos padrões de Braille e o mesmo formato de domo do graph_creator.py.
Medidas em mm. Uso: python scripts/teste_braille.py [saida.stl]

Linhas da placa, de cima para baixo (a marca de orientação fica no canto
superior esquerdo):
  1. ⠼0 a ⠼4
  2. ⠼5 a ⠼9
  3. -16 e 2,5 (sinal de menos e vírgula decimal)
  4. v (m/s), como nas unidades dos eixos
  5. três celas cheias (⠿) com tamanhos diferentes de ponto:
     1,5 x 0,6 mm | 1,5 x 0,7 mm (o do site) | 2,0 x 0,8 mm (NBR 9050)
"""
import ast
import sys
from pathlib import Path

import numpy as np
import trimesh

GRAPH_CREATOR = Path(__file__).resolve().parent.parent / "home" / "EduVision_IA" / "graph_creator.py"

# Mesmas medidas do graph_creator.py, já em mm.
BASE = 3.0
MARGEM = 5.0
RAIO, ALTURA = 0.75, 0.7
DX = DY = 2.5
PASSO_CELA = 6.0
ENTRE_LINHAS = 10.0
ESPACO = PASSO_CELA        # um espaço em branco tem a largura de uma cela


def padroes_braille():
    """Lê o dicionário BRAILLE_PATTERNS do graph_creator.py."""
    arvore = ast.parse(GRAPH_CREATOR.read_text(encoding="utf-8"))
    for no in ast.walk(arvore):
        if isinstance(no, ast.Assign) and any(getattr(a, "id", None) == "BRAILLE_PATTERNS" for a in no.targets):
            return ast.literal_eval(no.value)
    raise RuntimeError("BRAILLE_PATTERNS não encontrado")


def domo(raio_base, altura, passos=8, secoes=24):
    raio_esfera = (raio_base ** 2 + altura ** 2) / (2 * altura)
    z_centro = altura - raio_esfera
    angulo_base = np.arcsin(raio_base / raio_esfera)
    perfil = [[0.0, 0.0]]
    for ang in np.linspace(angulo_base, 0.0, passos + 1):
        perfil.append([raio_esfera * np.sin(ang), z_centro + raio_esfera * np.cos(ang)])
    perfil[-1][0] = 0.0
    return trimesh.creation.revolve(np.array(perfil), sections=secoes)


def cela(padrao, x, y, ponto, raio=RAIO):
    """Pontos de uma cela; (x, y) é o canto inferior esquerdo da cela."""
    malhas = []
    for coluna, linha in padrao:
        p = ponto.copy()
        p.apply_translation([x + raio + coluna * DX, y + raio + linha * DY, BASE])
        malhas.append(p)
    return malhas


def texto(celas, x, y, padroes, ponto):
    malhas = []
    for c in celas:
        if c != " ":
            malhas += cela(padroes[c], x, y, ponto)
        x += PASSO_CELA
    return malhas, x


def numero(t):
    return "-#" + t[1:] if t.startswith("-") else "#" + t


def main(saida):
    padroes = padroes_braille()
    ponto = domo(RAIO, ALTURA)
    linhas = [
        "   ".join(numero(str(d)) for d in range(0, 5)),
        "   ".join(numero(str(d)) for d in range(5, 10)),
        numero("-16") + "   " + numero("2,5"),
        "v (m/s)",
    ]
    # "   " vira um espaço de cela entre os rótulos (cada caractere ' ' = uma cela)
    malhas = []
    y = 0.0
    larguras = []
    for linha in linhas:
        celas = list(linha.replace("   ", " "))
        m, x_fim = texto(celas, 0.0, -y, padroes, ponto)
        malhas += m
        larguras.append(x_fim)
        y += ENTRE_LINHAS

    # Linha 5: celas cheias com três tamanhos de ponto, separadas por duas celas vazias.
    cheia = [[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2]]
    x = 0.0
    for raio, altura in [(0.75, 0.6), (0.75, 0.7), (1.0, 0.8)]:
        malhas += cela(cheia, x, -y, domo(raio, altura), raio)
        x += PASSO_CELA * 3
    larguras.append(x)

    # Base e marca de orientação (triângulo em relevo no canto superior esquerdo).
    limites = np.array([m.bounds for m in malhas])
    xmin, ymin = limites[:, 0, 0].min() - MARGEM, limites[:, 0, 1].min() - MARGEM
    xmax, ymax = limites[:, 1, 0].max() + MARGEM, limites[:, 1, 1].max() + MARGEM + 4
    base = trimesh.creation.box(extents=(xmax - xmin, ymax - ymin, BASE))
    base.apply_translation([(xmin + xmax) / 2, (ymin + ymax) / 2, BASE / 2])
    from shapely.geometry import Polygon
    marca = trimesh.creation.extrude_polygon(
        Polygon([(xmin + 2, ymax - 2), (xmin + 8, ymax - 2), (xmin + 2, ymax - 8)]), 1.0)
    marca.apply_translation([0, 0, BASE])

    modelo = trimesh.util.concatenate([base, marca] + malhas)
    modelo.apply_translation([-xmin, -ymin, 0])
    modelo.export(saida)
    print(f"{saida}: {modelo.extents[0]:.0f} x {modelo.extents[1]:.0f} x {modelo.extents[2]:.1f} mm")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "teste_braille.stl")
