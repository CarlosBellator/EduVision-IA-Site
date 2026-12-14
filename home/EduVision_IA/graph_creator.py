import os
import numpy as np # Computação numérica e arrays
from shapely.geometry import LineString, Point, Polygon
import trimesh # Manipulação de objetos 3D 
import trimesh.transformations as tf # Manipulação de objetos 3D




# Maior placa que o site gera, em mm. As mesas mais comuns têm 220 x 220 mm
# (Creality Ender-3 e K1C, Elegoo Neptune 4); a Prusa MK4 tem 250 x 210 mm e as
# Bambu Lab A1 e P1S, 256 x 256 mm. Com 200 mm sobra folga para a saia e o brim.
# A Bambu Lab A1 mini (180 x 180 mm) não cabe: para ela, use 170.
LIMITE_PLACA_MM = (200.0, 200.0)
# Menor área do gráfico aceita ao encolher para caber na mesa (cm).
AREA_MINIMA = (6.0, 4.0)


def graficoobj(valores_grafico, graph_name, output_folder=None, limite_mm=LIMITE_PLACA_MM,
               _area=(12.0, 8.0), _unidade_x_abaixo=False):
    """Gera o STL do gráfico tátil.

    Sem output_folder, devolve o STL em bytes (para enviar direto ao Supabase Storage).
    Com output_folder, salva o arquivo nessa pasta e devolve o caminho.

    Se a placa passar de limite_mm (largura, altura), ela é gerada de novo: primeiro
    com a unidade do eixo X embaixo dos números (em vez de à direita da área) e, se
    ainda não couber, com a área do gráfico menor. O Braille não muda de tamanho.
    """
    # ------------------------
    # CONFIGURAÇÕES GLOBAIS E DO GRÁFICO
    # ------------------------
    # Dados do gráfico (exemplo)
    x_data = [0, 1, 2, 3, 4, 5]
    y_data = [2, 3, 4, 4, 3, 2]
    x_axis_label_text = "t (s)"
    y_axis_label_text = "v (m/s)"

    x_data = valores_grafico.get("x_data")
    y_data = valores_grafico.get("y_data")
    # Nomes dos eixos (para referência e para os rótulos em Braille)

    x_axis_label_text = valores_grafico.get("x_axis_label_text")
    y_axis_label_text = valores_grafico.get("y_axis_label_text")

    # Parâmetros de design (ajuste conforme necessário)
    altura_base_plataforma = 0.30       # Espessura da base principal (3 mm; com 1,4 mm a placa empena e enverga)
    margem_base = 0.5                  # Margem ao redor de TODO o conteúdo na base

    altura_linha_grafico = 0.3         # Altura (espessura) da linha do gráfico extrudada
    largura_linha_grafico = 0.15       # Largura da faixa da linha do gráfico

    # Parâmetros para as "meia bolinhas" (relevos) na linha do gráfico
    diametro_relevo_linha = 0.14        # Diâmetro da base da "bolinha" de relevo
    altura_relevo_linha = diametro_relevo_linha / 2 # Altura da "bolinha" (hemisfério)
    espacamento_relevos_linha = 0.4    # Espaçamento entre os centros dos relevos na linha

    # Tamanho da área do gráfico na placa (mesma unidade das outras medidas).
    # Qualquer gráfico, com valores grandes ou pequenos, é ajustado a esta área.
    LARGURA_AREA_GRAFICO, ALTURA_AREA_GRAFICO = _area  # padrão 12 x 8 cm
    MAX_DIVISOES_X = 8                 # Máximo de divisões da grade em cada eixo
    MAX_DIVISOES_Y = 8

    # Parâmetros da grade
    espessura_grade = 0.05             # Espessura das linhas da grade
    altura_grade = 0.15                # Altura das linhas da grade em relação à base

    # Parâmetros dos eixos (linhas principais)
    # Os eixos (x = 0 e y = 0) ficam bem mais altos e largos que a grade, para o tato
    # achar o zero logo, e mais baixos que a linha do gráfico (3 mm), para não confundir.
    espessura_eixo = 0.12              # Espessura das linhas dos eixos X e Y (1,2 mm)
    altura_eixo = 0.25                 # Altura das linhas dos eixos em relação à base (2,5 mm; a grade tem 1,5 mm)

    # Parâmetros dos pontos Braille. As medidas são desenhadas em cm e o STL sai
    # em mm (ver ESCALA_EXPORTACAO): ponto em domo com 1,5 mm de base e 0,7 mm de
    # altura, 2,5 mm entre os centros dos pontos e 6 mm de uma cela à seguinte.
    altura_ponto_braille = 0.07        # Altura do domo de cada ponto Braille
    raio_ponto_braille = 0.075         # Raio da base do domo
    espacamento_ponto_braille_x = 0.25 # Espaçamento horizontal entre centros de colunas de pontos em uma célula Braille
    espacamento_ponto_braille_y = 0.25 # Espaçamento vertical entre centros de linhas de pontos em uma célula Braille
    espacamento_char_braille = 0.20    # Espaço entre células vizinhas (0,25 + 0,15 + 0,20 = 0,6 cm de passo)

    # O modelo é desenhado em cm, mas os fatiadores leem o STL em mm.
    ESCALA_EXPORTACAO = 10

    # Deslocamento dos rótulos numéricos Braille em relação aos eixos
    offset_rotulos_x_braille = -0.5    # Deslocamento vertical da linha de base dos rótulos do eixo X (negativo = abaixo)
    offset_rotulos_y_braille = -0.5    # Deslocamento horizontal da borda direita dos rótulos do eixo Y (negativo = à esquerda)

    # Espaço livre mínimo entre dois rótulos vizinhos (números ou unidades), para o
    # tato não ler dois rótulos como um só. Se os números de um eixo não couberem,
    # o eixo usa menos divisões.
    folga_rotulos = 0.5                # lado a lado (eixo X e unidades)
    folga_rotulos_vertical = 0.3       # um acima do outro (eixo Y), como entre linhas de texto Braille

    # Deslocamento para os rótulos das unidades dos eixos
    padding_x_axis_unit_label = 0.5    # Espaço após o final da área do gráfico para o rótulo da unidade X
    padding_y_axis_unit_label = 0.5    # Espaço acima do número mais alto do eixo Y para o rótulo da unidade Y


    # Definição dos padrões Braille (UEB Grade 1 para letras e números, alguns símbolos comuns)
    # Coordenadas dos pontos: [coluna, linha], onde coluna 0=esquerda, 1=direita; linha 0=inferior, 1=meio, 2=superior
    BRAILLE_PATTERNS = {
        # Sinal de número ⠼ (pontos 3,4,5,6), posto antes de cada número por _texto_braille_numero
        '#': [[0,0], [1,2], [1,1], [1,0]],
        # Números (os mesmos padrões das letras a-j, precedidos pelo sinal de número)
        '0': [[0,1], [1,2], [1,1]],         # ⠚ (dots 2,4,5) - Padrão para 'j', frequentemente usado para 0 em contextos simples. Standard UEB 0 é igual a j.
        '1': [[0,2]],                       # ⠁ (dot 1)
        '2': [[0,2], [0,1]],                 # ⠃ (dots 1,2)
        '3': [[0,2], [1,2]],                 # ⠉ (dots 1,4)
        '4': [[0,2], [1,2], [1,1]],         # ⠙ (dots 1,4,5)
        '5': [[0,2], [1,1]],                 # ⠑ (dots 1,5)
        '6': [[0,2], [0,1], [1,2]],         # ⠋ (dots 1,2,4)
        '7': [[0,2], [0,1], [1,2], [1,1]], # ⠛ (dots 1,2,4,5)
        '8': [[0,2], [0,1], [1,1]],         # ⠓ (dots 1,2,5)
        '9': [[0,1], [1,2]],                 # ⠊ (dots 2,4)
        # Letras minúsculas
        'a': [[0,2]], 'b': [[0,2], [0,1]], 'c': [[0,2], [1,2]], 'd': [[0,2], [1,2], [1,1]],
        'e': [[0,2], [1,1]], 'f': [[0,2], [0,1], [1,2]], 'g': [[0,2], [0,1], [1,2], [1,1]],
        'h': [[0,2], [0,1], [1,1]], 'i': [[0,1], [1,2]], 'j': [[0,1], [1,2], [1,1]],
        'k': [[0,2], [0,0]], 'l': [[0,2], [0,1], [0,0]], 'm': [[0,2], [0,0], [1,2]],
        'n': [[0,2], [0,0], [1,2], [1,1]], 'o': [[0,2], [0,0], [1,1]],
        'p': [[0,2], [0,1], [0,0], [1,2]], 'q': [[0,2], [0,1], [0,0], [1,2], [1,1]],
        'r': [[0,2], [0,1], [0,0], [1,1]], 's': [[0,1], [0,0], [1,2]],
        't': [[0,1], [0,0], [1,2], [1,1]], 'u': [[0,2], [0,0], [1,0]],
        'v': [[0,2], [0,1], [0,0], [1,0]], 'w': [[0,1], [1,2], [1,1], [1,0]],
        'x': [[0,2], [0,0], [1,2], [1,0]], 'y': [[0,2], [0,0], [1,2], [1,1], [1,0]],
        'z': [[0,2], [0,0], [1,1], [1,0]],
        # Símbolos
        '(': [[0,2], [0,1], [1,0]],         # ⠣ (dots 1,2,6 - UEB opening parenthesis)
        ')': [[0,0], [1,2], [1,1]],         # ⠜ (dots 3,4,5 - UEB closing parenthesis)
        '/': [[0,0], [1,2]],                 # ⠌ (dots 3,4 - UEB slash)
        '.': [[0,1], [1,1], [0,0]],         # ⠲ (dots 2,5,6 - UEB period)
        ',': [[0,1]],                       # ⠂ (dot 2 - UEB comma)
        '-': [[0,0], [1,0]],                 # ⠤ (dots 3,6 - UEB hyphen)
    }
    # Altura total de uma célula Braille (3 linhas de pontos)
    ALTURA_CELULA_BRAILLE_COMPLETA = 2 * espacamento_ponto_braille_y + 2 * raio_ponto_braille
    # Largura base de uma célula Braille (2 colunas de pontos)
    LARGURA_CELULA_BRAILLE_BASE = espacamento_ponto_braille_x + 2 * raio_ponto_braille


    # ------------------------
    # FUNÇÕES AUXILIARES
    # ------------------------

    def _criar_domo(raio_base, altura, passos=8, secoes=24):
        """Calota esférica com base plana em z = 0 (o formato do ponto Braille)."""
        raio_esfera = (raio_base ** 2 + altura ** 2) / (2 * altura)
        z_centro = altura - raio_esfera
        angulo_base = np.arcsin(raio_base / raio_esfera)
        # Perfil (raio, z): do centro da base até a borda e pelo arco até o topo.
        perfil = [[0.0, 0.0]]
        for ang in np.linspace(angulo_base, 0.0, passos + 1):
            perfil.append([raio_esfera * np.sin(ang), z_centro + raio_esfera * np.cos(ang)])
        perfil[-1][0] = 0.0
        return trimesh.creation.revolve(np.array(perfil), sections=secoes)

    domo_braille = _criar_domo(raio_ponto_braille, altura_ponto_braille)

    def criar_ponto_braille(posicao_centro, altura_ponto, raio_ponto, z_base):
        """Cria um ponto Braille em domo apoiado em z_base."""
        ponto = domo_braille.copy()
        ponto.apply_translation([posicao_centro[0], posicao_centro[1], z_base])
        return ponto

    def _calcular_largura_texto_braille(texto_str):
        """Calcula a largura total que um texto em Braille ocupará."""
        if not texto_str:
            return 0
        
        largura_total = 0
        primeiro_char_processado = False
        for char_atual in texto_str.lower():
            if primeiro_char_processado:
                largura_total += espacamento_char_braille
            
            largura_total += LARGURA_CELULA_BRAILLE_BASE
            primeiro_char_processado = True
                
        return largura_total

    def gerar_malhas_braille_para_texto(texto_str, posicao_texto_canto_inferior_esquerdo_xy, z_base_texto):
        """
        Gera malhas 3D para uma string de texto em Braille.
        posicao_texto_canto_inferior_esquerdo_xy: Coordenadas (x,y) do canto inferior esquerdo da primeira célula Braille.
        z_base_texto: Altura Z da base onde o Braille será colocado.
        Retorna uma lista de malhas (pontos).
        """
        malhas_texto_braille = []
        cursor_x = posicao_texto_canto_inferior_esquerdo_xy[0]
        base_y = posicao_texto_canto_inferior_esquerdo_xy[1]

        primeiro_char_processado = False
        for char_atual in texto_str.lower(): 
            if primeiro_char_processado:
                cursor_x += espacamento_char_braille 
            
            if char_atual == ' ':
                cursor_x += LARGURA_CELULA_BRAILLE_BASE
                primeiro_char_processado = True
                continue

            if char_atual in BRAILLE_PATTERNS:
                padrao_pontos = BRAILLE_PATTERNS[char_atual]
                for col_idx, linha_idx in padrao_pontos:
                    x_ponto_abs = cursor_x + (col_idx * espacamento_ponto_braille_x) + raio_ponto_braille 
                    y_ponto_abs = base_y + (linha_idx * espacamento_ponto_braille_y) + raio_ponto_braille
                    
                    ponto_mesh = criar_ponto_braille(
                        (x_ponto_abs, y_ponto_abs),
                        altura_ponto_braille,
                        raio_ponto_braille,
                        z_base_texto
                    )
                    malhas_texto_braille.append(ponto_mesh)
                
                cursor_x += LARGURA_CELULA_BRAILLE_BASE 
                primeiro_char_processado = True
            else:
                print(f"Aviso: Caractere Braille para '{char_atual}' não definido. Tratando como espaço.")
                cursor_x += LARGURA_CELULA_BRAILLE_BASE 
                primeiro_char_processado = True
                
        return malhas_texto_braille

    # ------------------------
    # 1. PREPARAÇÃO DOS DADOS E ESCALA
    # ------------------------
    # Os valores do gráfico podem ser grandes (s = 320 m) ou pequenos (a = 0,5 m/s²).
    # Cada eixo é convertido para um tamanho fixo de placa, com a origem (0, 0) sempre
    # incluída; os números em Braille continuam mostrando os valores reais.
    malhas_elementos_sobre_base = []
    z_superficie_base = altura_base_plataforma # Z onde a superfície da base termina e os elementos começam

    x_dados = np.asarray(x_data, dtype=float)
    y_dados = np.asarray(y_data, dtype=float)

    def _passo_redondo(intervalo, divisoes_max):
        """Passo 1, 2, 2,5 ou 5 x 10^n que divide o intervalo em no máximo divisoes_max partes."""
        if intervalo <= 0:
            return 1.0
        bruto = intervalo / divisoes_max
        potencia = 10 ** np.floor(np.log10(bruto))
        for fator in (1, 2, 2.5, 5, 10):
            if fator * potencia >= bruto - 1e-12:
                return fator * potencia
        return 10 * potencia

    def _marcas(minimo, maximo, divisoes_max):
        passo = _passo_redondo(maximo - minimo, divisoes_max)
        inicio = np.floor(minimo / passo + 1e-9) * passo
        fim = np.ceil(maximo / passo - 1e-9) * passo
        return passo, [round(v, 10) for v in np.arange(inicio, fim + passo / 2, passo)]

    def _formatar(v):
        """Valor do eixo como texto: 320, 2,5, -16 (vírgula decimal, sem zeros sobrando)."""
        texto = f"{v:.6f}".rstrip("0").rstrip(".")
        texto = "0" if texto in ("-0", "") else texto
        return texto.replace(".", ",")

    def _texto_braille_numero(texto):
        """Põe o sinal de número ⠼ antes do número; no negativo, depois do menos (-16 -> -#16).

        A vírgula decimal fica dentro do mesmo número e não repete o sinal (2,5 -> #2,5).
        """
        if texto.startswith("-"):
            return "-#" + texto[1:]
        return "#" + texto

    def _marcas_que_cabem(minimo, maximo, divisoes_max, tamanho_area, tamanho_rotulo, folga):
        """Marcas com o maior número de divisões em que os rótulos vizinhos não se encostam."""
        for divisoes in range(divisoes_max, 0, -1):
            passo, marcas = _marcas(minimo, maximo, divisoes)
            distancia = tamanho_area / (marcas[-1] - marcas[0]) * passo
            tamanhos = [tamanho_rotulo(v) for v in marcas]
            if all((a + b) / 2 + folga <= distancia + 1e-9 for a, b in zip(tamanhos, tamanhos[1:])):
                return passo, marcas
        return passo, marcas

    largura_rotulo = lambda v: _calcular_largura_texto_braille(_texto_braille_numero(_formatar(v)))
    altura_rotulo = lambda v: ALTURA_CELULA_BRAILLE_COMPLETA

    passo_x, marcas_x = _marcas_que_cabem(min(0.0, x_dados.min()), max(0.0, x_dados.max()),
                                          MAX_DIVISOES_X, LARGURA_AREA_GRAFICO, largura_rotulo, folga_rotulos)
    passo_y, marcas_y = _marcas_que_cabem(min(0.0, y_dados.min()), max(0.0, y_dados.max()),
                                          MAX_DIVISOES_Y, ALTURA_AREA_GRAFICO, altura_rotulo, folga_rotulos_vertical)
    min_x_dados, max_x_dados = marcas_x[0], marcas_x[-1]
    min_y_dados, max_y_dados = marcas_y[0], marcas_y[-1]

    escala_x = LARGURA_AREA_GRAFICO / (max_x_dados - min_x_dados)
    escala_y = ALTURA_AREA_GRAFICO / (max_y_dados - min_y_dados)

    def px(v):
        return margem_base + (v - min_x_dados) * escala_x

    def py(v):
        return margem_base + (v - min_y_dados) * escala_y

    pontos_transformados_np = np.column_stack((px(x_dados), py(y_dados)))
    # Pontos repetidos seguidos quebram a faixa da linha.
    manter = np.r_[True, np.any(np.abs(np.diff(pontos_transformados_np, axis=0)) > 1e-9, axis=1)]
    pontos_transformados_np = pontos_transformados_np[manter]
    if len(pontos_transformados_np) < 2:
        pontos_transformados_np = np.vstack([pontos_transformados_np, pontos_transformados_np + [1e-3, 0]])
    linha_principal_transformada_2d = LineString(pontos_transformados_np)

    area_util_x_min, area_util_x_max = px(min_x_dados), px(max_x_dados)
    area_util_y_min, area_util_y_max = py(min_y_dados), py(max_y_dados)
    x_eixo_y = px(0.0)   # o eixo Y passa em x = 0
    y_eixo_x = py(0.0)   # o eixo X passa em y = 0

    # ------------------------
    # 2. LINHA DO GRÁFICO COM RELEVOS (MEIA BOLINHAS)
    # ------------------------
    faixa_2d_linha = linha_principal_transformada_2d.buffer(largura_linha_grafico / 2, cap_style='flat', join_style='round')
    if not faixa_2d_linha.is_empty and isinstance(faixa_2d_linha, Polygon):
        linha_grafico_3d = trimesh.creation.extrude_polygon(faixa_2d_linha, altura_linha_grafico)
        linha_grafico_3d.apply_translation([0, 0, z_superficie_base])
        malhas_elementos_sobre_base.append(linha_grafico_3d)

        raio_relevo = diametro_relevo_linha / 2
        comprimento_total_linha = linha_principal_transformada_2d.length
        if espacamento_relevos_linha > 0:
            num_relevos = int(comprimento_total_linha // espacamento_relevos_linha)
            for i in range(num_relevos + 1):
                ponto_na_linha = linha_principal_transformada_2d.interpolate(i * espacamento_relevos_linha)
                x_relevo, y_relevo = ponto_na_linha.x, ponto_na_linha.y
                relevo_esfera = trimesh.creation.icosphere(subdivisions=2, radius=raio_relevo)
                z_pos_relevo = z_superficie_base + altura_linha_grafico + altura_relevo_linha - raio_relevo
                relevo_esfera.apply_translation([x_relevo, y_relevo, z_pos_relevo])
                malhas_elementos_sobre_base.append(relevo_esfera)
    else:
        print("Aviso: Faixa 2D da linha do gráfico está vazia ou inválida. Linha não será criada.")

    # ------------------------
    # 3. GRADE E EIXOS
    # ------------------------
    def _barra(p0, p1, espessura, altura):
        poligono = LineString([p0, p1]).buffer(espessura / 2, cap_style='flat')
        if not poligono.is_empty and isinstance(poligono, Polygon):
            barra = trimesh.creation.extrude_polygon(poligono, altura)
            barra.apply_translation([0, 0, z_superficie_base])
            malhas_elementos_sobre_base.append(barra)

    # Eixos no zero: o eixo X fica em y = 0 (no meio da placa se houver valores negativos).
    _barra((area_util_x_min, y_eixo_x), (area_util_x_max, y_eixo_x), espessura_eixo, altura_eixo)
    _barra((x_eixo_y, area_util_y_min), (x_eixo_y, area_util_y_max), espessura_eixo, altura_eixo)

    # Grade nas marcações redondas (no máximo ~MAX_DIVISOES linhas por eixo).
    for gx in marcas_x:
        if abs(px(gx) - x_eixo_y) > espessura_eixo:
            _barra((px(gx), area_util_y_min), (px(gx), area_util_y_max), espessura_grade, altura_grade)
    for gy in marcas_y:
        if abs(py(gy) - y_eixo_x) > espessura_eixo:
            _barra((area_util_x_min, py(gy)), (area_util_x_max, py(gy)), espessura_grade, altura_grade)

    # ------------------------
    # 4. RÓTULOS DOS EIXOS EM BRAILLE (NÚMEROS E UNIDADES)
    # ------------------------
    # Números do eixo X abaixo da placa do gráfico; os do eixo Y à esquerda.
    y_baseline_rotulos_x = area_util_y_min + offset_rotulos_x_braille - ALTURA_CELULA_BRAILLE_COMPLETA
    for val_x_dado in marcas_x:
        val_x_str = _texto_braille_numero(_formatar(val_x_dado))
        largura_num_braille = _calcular_largura_texto_braille(val_x_str)
        x_start_num = px(val_x_dado) - (largura_num_braille / 2)
        malhas_elementos_sobre_base.extend(
            gerar_malhas_braille_para_texto(val_x_str, (x_start_num, y_baseline_rotulos_x), z_superficie_base))

    x_right_edge_rotulos_y = area_util_x_min + offset_rotulos_y_braille
    for val_y_dado in marcas_y:
        val_y_str = _texto_braille_numero(_formatar(val_y_dado))
        largura_num_braille = _calcular_largura_texto_braille(val_y_str)
        x_start_num = x_right_edge_rotulos_y - largura_num_braille
        y_start_num = py(val_y_dado) - (ALTURA_CELULA_BRAILLE_COMPLETA / 2)
        malhas_elementos_sobre_base.extend(
            gerar_malhas_braille_para_texto(val_y_str, (x_start_num, y_start_num), z_superficie_base))

    x_axis_label_text = x_axis_label_text or ""
    y_axis_label_text = y_axis_label_text or ""
    if _unidade_x_abaixo:
        # Placa larga demais para a mesa: a unidade do X vai embaixo dos números do
        # eixo, alinhada pela direita com o fim da área.
        largura_x_unit_label = _calcular_largura_texto_braille(x_axis_label_text)
        posicao_x_unit_label = (area_util_x_max - largura_x_unit_label,
                                y_baseline_rotulos_x - ALTURA_CELULA_BRAILLE_COMPLETA - folga_rotulos_vertical)
    else:
        # A unidade do X vai à direita da área, sem encostar no último número do eixo.
        meia_largura_ultimo_x = _calcular_largura_texto_braille(_texto_braille_numero(_formatar(marcas_x[-1]))) / 2
        x_start_x_unit_label = area_util_x_max + max(padding_x_axis_unit_label, meia_largura_ultimo_x + folga_rotulos)
        posicao_x_unit_label = (x_start_x_unit_label, y_eixo_x - ALTURA_CELULA_BRAILLE_COMPLETA / 2)
    malhas_elementos_sobre_base.extend(
        gerar_malhas_braille_para_texto(x_axis_label_text, posicao_x_unit_label, z_superficie_base))

    largura_y_unit_label = _calcular_largura_texto_braille(y_axis_label_text)
    # A unidade do Y vai acima do número mais alto do eixo, alinhada pela direita com os números.
    y_start_y_unit_label = area_util_y_max + ALTURA_CELULA_BRAILLE_COMPLETA / 2 + padding_y_axis_unit_label
    x_start_y_unit_label = x_right_edge_rotulos_y - largura_y_unit_label
    malhas_elementos_sobre_base.extend(
        gerar_malhas_braille_para_texto(y_axis_label_text, (x_start_y_unit_label, y_start_y_unit_label), z_superficie_base))

    # ------------------------
    # 5. CRIAR BASE SÓLIDA AJUSTADA
    # ------------------------
    malhas_finais = []
    if not malhas_elementos_sobre_base:
        print("Nenhum elemento gráfico foi gerado. A base não será criada.")
    else:
        # Calcular limites de todos os elementos sobre a base
        all_mesh_bounds = [m.bounds for m in malhas_elementos_sobre_base if m is not None and hasattr(m, 'bounds') and m.vertices.shape[0] > 0]
        
        if not all_mesh_bounds:
            print("Nenhum elemento com limites válidos foi encontrado. A base não será criada.")
        else:
            min_coords_all = np.min([b[0] for b in all_mesh_bounds], axis=0)
            max_coords_all = np.max([b[1] for b in all_mesh_bounds], axis=0)

            min_ext_x, min_ext_y, _ = min_coords_all
            max_ext_x, max_ext_y, _ = max_coords_all

            # Dimensões do conteúdo total
            conteudo_largura = max_ext_x - min_ext_x
            conteudo_altura = max_ext_y - min_ext_y

            # Dimensões da base final com margem
            base_final_largura = conteudo_largura + 2 * margem_base
            base_final_altura = conteudo_altura + 2 * margem_base

            # Centro do conteúdo (que será o centro da base)
            base_final_centro_x = min_ext_x + conteudo_largura / 2
            base_final_centro_y = min_ext_y + conteudo_altura / 2
            
            base_solida = trimesh.creation.box(extents=(base_final_largura, base_final_altura, altura_base_plataforma))
            base_solida.apply_translation([base_final_centro_x, base_final_centro_y, altura_base_plataforma / 2])
            
            malhas_finais.append(base_solida)
            malhas_finais.extend(malhas_elementos_sobre_base)

    # ------------------------
    # 6. JUNTAR TUDO E EXPORTAR
    # ------------------------
    if malhas_finais:
        modelo_final_combinado = trimesh.util.concatenate(malhas_finais)
        modelo_final_combinado.apply_scale(ESCALA_EXPORTACAO)  # cm -> mm
        if limite_mm:
            # Quanto a placa passa da mesa, em cm (a mesma unidade da área do gráfico).
            sobra = [(e - lim) / ESCALA_EXPORTACAO for e, lim in zip(modelo_final_combinado.extents[:2], limite_mm)]
            if sobra[0] > 0 and not _unidade_x_abaixo:
                return graficoobj(valores_grafico, graph_name, output_folder, limite_mm, _area, True)
            nova = tuple(max(minimo, a - s_ - 0.01) if s_ > 0 else a for a, s_, minimo in zip(_area, sobra, AREA_MINIMA))
            if any(s_ > 0 for s_ in sobra) and nova != tuple(_area):
                return graficoobj(valores_grafico, graph_name, output_folder, limite_mm, nova, _unidade_x_abaixo)
            if any(s_ > 0 for s_ in sobra):
                print(f"Atenção: a placa ({modelo_final_combinado.extents[0]:.0f} x "
                      f"{modelo_final_combinado.extents[1]:.0f} mm) passa de {limite_mm[0]:.0f} x {limite_mm[1]:.0f} mm.")
        if not modelo_final_combinado.is_watertight:
            print("Atenção: O modelo combinado pode não ser 'watertight'. Tentando corrigir...")
            trimesh.repair.fill_holes(modelo_final_combinado)
            trimesh.repair.fix_normals(modelo_final_combinado) # Tentar fix_normals também
            modelo_final_combinado.merge_vertices() # Adicionar merge_vertices
            if modelo_final_combinado.is_watertight:
                print("Correção de 'watertight' bem-sucedida.")
            else:
                print("Não foi possível tornar o modelo 'watertight' automaticamente. Verifique o STL.")
        if output_folder is None:
            return modelo_final_combinado.export(file_type='stl')  # bytes, sem arquivo temporário
        os.makedirs(output_folder, exist_ok=True)
        nome_arquivo_saida = f'{output_folder}/{graph_name}_tatil.stl'
        modelo_final_combinado.export(nome_arquivo_saida)
        print(f"Arquivo STL '{nome_arquivo_saida}' gerado com sucesso!")
        return nome_arquivo_saida  # Retorna o caminho do arquivo 3D gerado
    else:
        print("Nenhuma malha foi gerada para o modelo final. Verifique as configurações e dados.")
        return None  # Retorna None se falhou