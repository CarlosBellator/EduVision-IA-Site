"""Cliente da EduVision-IA API (detecção e leitura de gráficos).

A API encontra os gráficos na imagem (modelo ML1, YOLOv8) e lê os valores e os
rótulos dos eixos com OpenCV + OCR. Não usa serviços de IA externos.

A API roda no Space privado do Hugging Face "CarlosBellator/eduvision-ia-api".

Variáveis de ambiente:
- EDUVISION_API_URL: endereço da API (padrão: o Space acima).
- EDUVISION_API_TOKEN: token enviado como "Authorization: Bearer". Sem ela, usa
  AUTHORIZATION_API, o token do Hugging Face que o site já usava para o Space.
- EDUVISION_API_TIMEOUT: tempo máximo de espera em segundos (padrão 90).
"""
import base64
import json
import os
import uuid

import requests

API_URL = os.environ.get("EDUVISION_API_URL", "https://carlosbellator-eduvision-ia-api.hf.space").rstrip("/")
API_TOKEN = os.environ.get("EDUVISION_API_TOKEN") or os.environ.get("AUTHORIZATION_API", "")
TEMPO_LIMITE = int(os.environ.get("EDUVISION_API_TIMEOUT", "90"))

# Pasta onde ficam os recortes dos gráficos (cada um com a leitura ao lado, em .json).
PASTA_RECORTES = "/tmp/media/temp/results/"


class ErroDaAPI(Exception):
    """A API não respondeu ou respondeu com erro."""


def _cabecalhos():
    return {"Authorization": f"Bearer {API_TOKEN}"} if API_TOKEN else {}


def _enviar(rota, caminho_imagem, params=None):
    try:
        with open(caminho_imagem, "rb") as arquivo:
            resposta = requests.post(
                f"{API_URL}{rota}",
                headers=_cabecalhos(),
                params=params,
                files={"file": (os.path.basename(caminho_imagem), arquivo)},
                timeout=TEMPO_LIMITE,
            )
    except requests.RequestException as erro:
        raise ErroDaAPI(f"Não foi possível acessar a API: {erro}") from erro
    if resposta.status_code != 200:
        raise ErroDaAPI(f"A API respondeu {resposta.status_code}: {resposta.text[:200]}")
    return resposta.json()


def _variaveis(leitura):
    """Converte a leitura da API para o formato que o site usa."""
    return {
        "x_data": leitura.get("x_data", []),
        "y_data": leitura.get("y_data", []),
        "x_axis_label_text": leitura.get("x_axis_label_text", ""),
        "y_axis_label_text": leitura.get("y_axis_label_text", ""),
        "valores_estimados": leitura.get("valores_estimados", False),
        "avisos": leitura.get("avisos", []),
    }


def detectar_graficos(caminho_imagem):
    """Detecta e lê os gráficos da imagem.

    Salva cada recorte em PASTA_RECORTES e devolve a lista de caminhos. A leitura
    de cada gráfico fica num .json ao lado do recorte, para não chamar a API de novo
    quando o usuário escolher o gráfico.
    """
    os.makedirs(PASTA_RECORTES, exist_ok=True)
    dados = _enviar("/processar/", caminho_imagem, params={"incluir_recortes": "true"})
    caminhos = []
    for grafico in dados.get("graficos", []):
        recorte = grafico.get("recorte_jpeg_base64")
        if not recorte:
            continue
        caminho = os.path.join(PASTA_RECORTES, f"{uuid.uuid4()}.jpg")
        with open(caminho, "wb") as arquivo:
            arquivo.write(base64.b64decode(recorte))
        with open(caminho + ".json", "w", encoding="utf-8") as arquivo:
            json.dump(_variaveis(grafico.get("leitura", {})), arquivo, ensure_ascii=False)
        caminhos.append(caminho)
    return caminhos


def ler_grafico(caminho_recorte):
    """Leitura de um gráfico recortado: usa a que veio da detecção ou chama a API."""
    leitura_salva = caminho_recorte + ".json"
    if os.path.exists(leitura_salva):
        with open(leitura_salva, encoding="utf-8") as arquivo:
            return json.load(arquivo)
    return _variaveis(_enviar("/ler-grafico/", caminho_recorte))


def recorte_valido(caminho):
    """Só aceita recortes gerados por detectar_graficos (evita ler outros arquivos do servidor)."""
    pasta = os.path.realpath(PASTA_RECORTES)
    real = os.path.realpath(caminho or "")
    return real.startswith(pasta + os.sep) and real.endswith(".jpg") and os.path.isfile(real)
