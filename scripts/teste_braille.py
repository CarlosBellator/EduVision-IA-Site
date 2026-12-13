"""Gera placas pequenas para testar a impressão dos pontos Braille.

Usa os mesmos padrões de Braille e o mesmo formato de domo do graph_creator.py.
Medidas em mm. A marca de orientação (triângulo) fica no canto superior esquerdo.

Uso:
  python scripts/teste_braille.py texto [saida.stl]
  python scripts/teste_braille.py tamanhos [saida.stl]

texto: o Braille do site, com os pontos do site (1,5 x 0,7 mm). Linhas:
  1. ⠼0 a ⠼4    2. ⠼5 a ⠼9    3. -16 e 2,5    4. v (m/s)

tamanhos: grade de amostras iguais (⠼47 e uma cela cheia ⠿), mudando só o ponto.
  Linhas (de cima para baixo): diâmetro da base 1,2 | 1,5 | 1,8 | 2,0 mm
  Colunas (da esquerda para a direita): altura 0,5 | 0,7 | 0,9 mm
  O ponto atual do site (1,5 x 0,7 mm) é a amostra da 2ª linha, 2ª coluna.
  A distância entre pontos (2,5 mm) e entre celas (6 mm) é a mesma em todas.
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

DIAMETROS = [1.2, 1.5, 1.8, 2.0]   # linhas da placa de tamanhos
ALTURAS = [0.5, 0.7, 0.9]          # colunas da placa de tamanhos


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


def placa(malhas, saida):
    """Põe a base com margem e a marca de orientação embaixo das malhas e exporta."""
    from shapely.geometry import Polygon
    limites = np.array([m.bounds for m in malhas])
    xmin, ymin = limites[:, 0, 0].min() - MARGEM, limites[:, 0, 1].min() - MARGEM
    xmax, ymax = limites[:, 1, 0].max() + MARGEM, limites[:, 1, 1].max() + MARGEM + 4
    base = trimesh.creation.box(extents=(xmax - xmin, ymax - ymin, BASE))
    base.apply_translation([(xmin + xmax) / 2, (ymin + ymax) / 2, BASE / 2])
    marca = trimesh.creation.extrude_polygon(
        Polygon([(xmin + 2, ymax - 2), (xmin + 8, ymax - 2), (xmin + 2, ymax - 8)]), 1.0)
    marca.apply_translation([0, 0, BASE])
    modelo = trimesh.util.concatenate([base, marca] + malhas)
    modelo.apply_translation([-xmin, -ymin, 0])
    modelo.export(saida)
    print(f"{saida}: {modelo.extents[0]:.0f} x {modelo.extents[1]:.0f} x {modelo.extents[2]:.1f} mm")


def montar_texto(padroes):
    ponto = domo(RAIO, ALTURA)
    linhas = [
        " ".join(numero(str(d)) for d in range(0, 5)),
        " ".join(numero(str(d)) for d in range(5, 10)),
        numero("-16") + " " + numero("2,5"),
        "v (m/s)",
    ]
    malhas = []
    for i, linha in enumerate(linhas):  # cada ' ' é uma cela vazia
        malhas += texto(list(linha), 0.0, -i * ENTRE_LINHAS, padroes, ponto)[0]
    return malhas


def montar_tamanhos(padroes):
    amostra = list(numero("47")) + [" ", "cheia"]
    padroes = dict(padroes, cheia=[[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2]])
    largura_amostra = len(amostra) * PASSO_CELA
    malhas = []
    for i, diametro in enumerate(DIAMETROS):
        for j, altura in enumerate(ALTURAS):
            raio = diametro / 2
            ponto = domo(raio, altura)
            x = j * (largura_amostra + 2 * PASSO_CELA)   # duas celas vazias entre as colunas
            y = -i * (2 * DY + diametro + 6.0)            # 6 mm livres entre as linhas
            for c in amostra:
                if c != " ":
                    malhas += cela(padroes[c], x, y, ponto, raio)
                x += PASSO_CELA
    return malhas


def main(modo, saida):
    padroes = padroes_braille()
    montar = {"texto": montar_texto, "tamanhos": montar_tamanhos}[modo]
    placa(montar(padroes), saida)


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "tamanhos"
    main(modo, sys.argv[2] if len(sys.argv) > 2 else f"teste_braille_{modo}.stl")
