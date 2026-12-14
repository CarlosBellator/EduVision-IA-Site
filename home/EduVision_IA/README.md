# EduVision IA: leitura de gráficos e geração do STL

Esta pasta tem a parte do site que conversa com a EduVision-IA API e monta o gráfico tátil em 3D.

| Arquivo | Função |
|---|---|
| `api_cliente.py` | Envia a foto da questão para a API, salva os recortes de cada gráfico e a leitura (valores, rótulos e avisos) num `.json` ao lado de cada recorte. |
| `graph_creator.py` | `graficoobj()` gera o STL: base, eixos, grade, linha em relevo e números e rótulos em Braille. |

## Fluxo

1. O usuário envia a foto da questão (`home/views.py`, `upload_file`).
2. `api_cliente.detectar_graficos()` chama `/processar/` da API: o modelo YOLOv8 (ONNX) acha os gráficos, e a leitura com OpenCV e OCR extrai valores e unidades. Nenhuma IA generativa é usada.
3. O usuário escolhe um gráfico e confere ou corrige os valores (`process_graph_request`).
4. `graficoobj()` gera o STL na memória, e `generate_graph` envia o arquivo direto ao Supabase Storage.

## API

A API fica no Space privado do Hugging Face `CarlosBellator/eduvision-ia-api`. O código está no projeto EduVision-IA-API.

| Variável | Uso |
|---|---|
| `AUTHORIZATION_API` | Token do Hugging Face com acesso ao Space privado (obrigatória). |
| `EDUVISION_API_URL` | Opcional. Padrão: `https://carlosbellator-eduvision-ia-api.hf.space`. Para desenvolver, aponte para `http://127.0.0.1:7860`. |
| `EDUVISION_API_TOKEN` | Opcional. Substitui `AUTHORIZATION_API`. |
| `EDUVISION_API_TIMEOUT` | Opcional. Tempo máximo de espera em segundos (padrão 90). |

## Modelo 3D

`graficoobj()` ajusta qualquer gráfico a uma área fixa de 120 × 80 mm (a placa inteira fica com cerca de 210 × 116 mm). Se a placa passar de 200 × 200 mm (`LIMITE_PLACA_MM`), a área do gráfico encolhe até caber, sem mudar o tamanho do Braille. O modelo é desenhado em cm e escalado ×10 na exportação, porque os fatiadores leem o STL em mm.

- a origem sempre aparece, e o eixo X fica em y = 0;
- grade e números em valores redondos (passos de 1, 2, 2,5 ou 5 × 10ⁿ, até 8 divisões);
- números em Braille com o valor real e vírgula decimal, precedidos do sinal de número ⠼; no negativo, o sinal de menos vem antes (−16 = ⠤⠼⠁⠋);
- pontos Braille em domo, com 1,5 mm de base e 0,7 mm de altura, 2,5 mm entre pontos e 6 mm entre celas.

Sem `output_folder`, a função devolve o STL em bytes. Com `output_folder`, salva o arquivo e devolve o caminho.
