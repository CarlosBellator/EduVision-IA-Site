import uuid
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.http import JsonResponse, FileResponse, Http404, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.files.base import ContentFile
import json
import os
import shutil
import mimetypes
import base64
import binascii
import io
import logging
import math
import urllib.parse

from django.utils.text import slugify
from PIL import Image, UnidentifiedImageError

from contas.models import userProfile
from home.EduVision_IA.api_cliente import ErroDaAPI, detectar_graficos, ler_grafico, recorte_valido
from home.EduVision_IA.graph_creator import graficoobj
from home.models import grafico, valores_grafico

logger = logging.getLogger(__name__)


def robots_txt(request):
    """
    Instruções para os robôs de busca (Googlebot e outros).
    """
    base_url = settings.SITE_URL

    content = f"""User-agent: *
Allow: /
Allow: /login/
Allow: /cadastro/
Disallow: /admin/
Disallow: /conta/
Disallow: /app/
Disallow: /process_graph_request/
Disallow: /upload/
Disallow: /generate_graph/
Disallow: /download_graph_3d/

Sitemap: {base_url}/sitemap.xml
"""
    return HttpResponse(content.strip(), content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    """
    Mapa do site XML para indexação pelo Google Search Console.
    """
    base_url = settings.SITE_URL

    xml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:schemaLocation="http://www.sitemaps.org/schemas/sitemap/0.9
        http://www.sitemaps.org/schemas/sitemap/0.9/sitemap.xsd">
    <url>
        <loc>{base_url}/</loc>
        <changefreq>weekly</changefreq>
        <priority>1.0</priority>
    </url>
    <url>
        <loc>{base_url}/login/</loc>
        <changefreq>monthly</changefreq>
        <priority>0.8</priority>
    </url>
    <url>
        <loc>{base_url}/cadastro/</loc>
        <changefreq>monthly</changefreq>
        <priority>0.8</priority>
    </url>
</urlset>"""
    return HttpResponse(xml_content.strip(), content_type="application/xml; charset=utf-8")


def inicio(request):
    if request.user.is_authenticated:
        return redirect('home')
    return render(request, 'publico/inicio.html')


# Create your views here.
@login_required
def index(request):
    # Detecta user agent para mobile
    try:
        user_profile = userProfile.objects.get(user_id=request.user.id)
    except userProfile.DoesNotExist:
        user_profile = None
    context = {
        'user_profile': user_profile,
        'graph_history': grafico.objects.filter(user=request.user).order_by('-data_criacao')
    }
    print(f'context: {context}')
    user_agent = request.META.get('HTTP_USER_AGENT', '').lower()
    is_mobile = any(device in user_agent for device in ['mobile', 'android', 'iphone'])
    if is_mobile:
        return render(request, 'home/index-mobile.html',context)
    else:
        return render(request, 'home/index-desktop.html',context)


def process_graph(graph_path):
    return ler_grafico(graph_path)


ERRO_API = (
    'Não conseguimos ler o gráfico automaticamente agora. '
    'Digite os valores manualmente ou tente novamente em alguns instantes.'
)

@login_required
@require_http_methods(["POST"])
def upload_file(request):
    try:
        if 'file' not in request.FILES:
            return JsonResponse({
                'success': False,
                'error': 'Nenhum arquivo foi enviado'
            }, status=400)
        
        uploaded_file = request.FILES['file']
        # Verificar se é uma imagem
        if not uploaded_file.content_type.startswith('image/'):
            return JsonResponse({
                'success': False,
                'error': 'Apenas arquivos de imagem são permitidos'
            }, status=400)
        
        # Verificar tamanho do arquivo (máximo 10MB)
        max_size = 10 * 1024 * 1024  # 10MB
        if uploaded_file.size > max_size:
            return JsonResponse({
                'success': False,
                'error': 'Arquivo muito grande. Máximo permitido: 10MB'
            }, status=400)
        
        # Criar diretório de uploads se não existir
        upload_dir = os.path.join('/tmp','media', 'temp', 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        
        # Gerar nome único para o arquivo
        import uuid
        file_extension = os.path.splitext(uploaded_file.name)[1]
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        file_path = os.path.join(upload_dir, unique_filename)
        
        # Salvar arquivo
        with open(file_path, 'wb+') as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)
        try:
            list_graphs = detectar_graficos(file_path)
        except ErroDaAPI as e:
            print(f'Erro na EduVision-IA API: {e}')
            return JsonResponse({'success': False, 'error': ERRO_API}, status=502)
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)
        graph_counter = len(list_graphs)
        print(f'graph_counter: {graph_counter}')
        if graph_counter == 0:
            return JsonResponse({'success': False, 'error': 'Nenhum gráfico foi detectado...'}, status=422)
        elif graph_counter == 1:
            graph_values_dict = process_graph(list_graphs[0])
            try:
                with open(list_graphs[0], "rb") as image_file:
                    encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
                    file_base64 = f"data:image/jpeg;base64,{encoded_string}"
            except Exception as e:
                print(f"Erro ao converter imagem: {e}")
                file_base64 = ""
            return JsonResponse({
                'success': True,
                'message': 'Apenas um gráfico detectado...',
                'file_path': file_base64,
                'file_base64': file_base64,
                'variaveis': graph_values_dict,
            })
            
        graphs_base64 = []
        for path in list_graphs:
            try:
                with open(path, "rb") as image_file:
                    encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
                    # Adiciona o prefixo necessário para o HTML entender que é uma imagem
                    graphs_base64.append(f"data:image/jpeg;base64,{encoded_string}")
            except Exception as e:
                print(f"Erro ao converter imagem: {e}")
        # -----------------------------------------------------
                
        return JsonResponse({
            'success': True,
            'message': 'Arquivo enviado com sucesso',
            'file_name': uploaded_file.name,
            'file_size': uploaded_file.size,
            'graphs_list': list_graphs, # Mantém a lista original para usar depois
            'graphs_base64': graphs_base64, # Nova lista com as imagens convertidas
            'graph_counter': graph_counter
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro interno do servidor: {str(e)}'
        }, status=500)    




@login_required
@require_http_methods(["POST"])    
def process_graph_request(request):
    try:
        data = json.loads(request.body)
        graph_path = data.get('graph_path')
        if not recorte_valido(graph_path):
            return JsonResponse({
                'success': False,
                'error': 'Caminho do gráfico inválido'
            }, status=400)
        graph_values_dict = process_graph(graph_path)

        return JsonResponse({
            'success': True,
            'message': 'Gráfico processado com sucesso',
            'variaveis': graph_values_dict
             
        })
    except ErroDaAPI as e:
        print(f'Erro na EduVision-IA API: {e}')
        return JsonResponse({'success': False, 'error': ERRO_API}, status=502)
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro interno do servidor: {str(e)}'
        }, status=500)

# Limites do gerador de STL: mais pontos ou valores enormes não fazem sentido num
# gráfico de questão e só servem para travar a função.
MAX_PONTOS = 200
MAX_IMAGEM = 10 * 1024 * 1024  # 10 MB, o mesmo limite do upload
FORMATOS_IMAGEM = {'PNG': 'png', 'JPEG': 'jpg', 'WEBP': 'webp', 'GIF': 'gif'}


class EntradaInvalida(ValueError):
    pass


def _numeros(valores, nome):
    """Lista de números finitos (sem NaN nem infinito)."""
    if not isinstance(valores, list) or not valores:
        raise EntradaInvalida(f'Valores de {nome} são obrigatórios')
    try:
        numeros = [float(v) for v in valores]
    except (TypeError, ValueError):
        raise EntradaInvalida(f'Valores de {nome} inválidos: use só números')
    if not all(math.isfinite(v) for v in numeros):
        raise EntradaInvalida(f'Valores de {nome} inválidos: use só números')
    return numeros


def _imagem_do_data_url(data_url):
    """Bytes e extensão de uma imagem enviada como data URL base64.

    Só aceita data URL: o campo nunca é tratado como caminho de arquivo. O
    conteúdo precisa ser uma imagem PNG, JPEG, WebP ou GIF de verdade (conferido
    pelo Pillow), e a extensão vem do conteúdo, não do que o navegador declarou.
    """
    if not isinstance(data_url, str) or not data_url.startswith('data:image/') or ';base64,' not in data_url:
        raise EntradaInvalida('Imagem do gráfico inválida')
    _, dados = data_url.split(';base64,', 1)
    if len(dados) > MAX_IMAGEM * 4 // 3 + 4:
        raise EntradaInvalida('Imagem do gráfico muito grande')
    try:
        conteudo = base64.b64decode(dados, validate=True)
        with Image.open(io.BytesIO(conteudo)) as img:
            formato = img.format
            img.verify()
    except (binascii.Error, UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise EntradaInvalida('Imagem do gráfico inválida')
    if formato not in FORMATOS_IMAGEM:
        raise EntradaInvalida('Formato de imagem não aceito')
    return conteudo, FORMATOS_IMAGEM[formato]


def _texto(valor, padrao, limite):
    return (str(valor).strip() if valor is not None else '')[:limite] or padrao


@login_required
@require_http_methods(["POST"])
def generate_graph(request):
    try:
        try:
            data = json.loads(request.body)
            if not isinstance(data, dict):
                raise EntradaInvalida('Requisição inválida')
            x_values_float = _numeros(data.get('x_values'), 'X')
            y_values_float = _numeros(data.get('y_values'), 'Y')
            if len(x_values_float) != len(y_values_float):
                raise EntradaInvalida('X e Y precisam ter a mesma quantidade de valores')
            if len(x_values_float) > MAX_PONTOS:
                raise EntradaInvalida(f'No máximo {MAX_PONTOS} pontos por gráfico')
            imagem = data.get('graph_image_base64')
            imagem = _imagem_do_data_url(imagem) if imagem else None
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Requisição inválida'}, status=400)
        except EntradaInvalida as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)

        graph_name = _texto(data.get('graph_name'), 'Gráfico sem nome', 100)
        graph_description = _texto(data.get('graph_description'), '', 2000)
        x_axis_label_text = _texto(data.get('x_unit'), '', 100)
        y_axis_label_text = _texto(data.get('y_unit'), '', 100)
        graph_values = {
            'x_data': x_values_float,
            'y_data': y_values_float,
            'x_axis_label_text': x_axis_label_text,
            'y_axis_label_text': y_axis_label_text,
        }

        # O nome dos arquivos no Storage não usa o texto do usuário (que pode ter
        # "/" ou "..")
        unique_graph_name = f"{slugify(graph_name)[:50] or 'grafico'}_{uuid.uuid4()}"
        # O STL é gerado na memória e enviado direto ao Supabase Storage (sem /tmp).
        stl_bytes = graficoobj(graph_values, unique_graph_name)

        novo_grafico = grafico(
            user=request.user,
            name=graph_name,
            descricao=graph_description,
            x_axis_label=x_axis_label_text,
            y_axis_label=y_axis_label_text,
        )

        if imagem:
            conteudo, extensao = imagem
            novo_grafico.imagem.save(f"{unique_graph_name}.{extensao}", ContentFile(conteudo), save=False)
        else:
            novo_grafico.imagem = 'graficos/default.png'

        if stl_bytes:
            novo_grafico.obj3d.save(f"{unique_graph_name}_tatil.stl", ContentFile(stl_bytes), save=False)
        else:
            novo_grafico.obj3d = 'objetos3d/default.obj'

        novo_grafico.save()
        valores_grafico.objects.bulk_create([
            valores_grafico(grafico=novo_grafico, x_data=x_val, y_data=y_val)
            for x_val, y_val in zip(x_values_float, y_values_float)
        ])

        return JsonResponse({
            'success': True,
            'message': 'Gráfico gerado com sucesso',
            'graph_id': novo_grafico.id
        })

    except Exception:
        logger.exception('Erro ao gerar o gráfico')
        return JsonResponse({
            'success': False,
            'error': 'Erro interno do servidor ao gerar o gráfico'
        }, status=500)

@login_required
@require_http_methods(["GET"])
def download_graph_3d(request, graph_id):
    try:
        # Buscar o gráfico pelo ID e verificar se pertence ao usuário
        graph = grafico.objects.get(id=graph_id, user=request.user)
        
        # Verificar se o arquivo 3D existe no banco
        if not graph.obj3d:
            raise Http404("Arquivo 3D não encontrado")
        # Pega a URL pública original (com o código gigante)
        file_url = graph.obj3d.url
        
        # Descobre a extensão original do arquivo (.stl ou .obj)
        file_extension = os.path.splitext(graph.obj3d.name)[1]
        
        # Cria um nome limpo baseado apenas no nome que o utilizador escolheu
        # Substituímos espaços por underlines para evitar problemas no download
        safe_name = graph.name.replace(' ', '_')
        download_filename = f"{safe_name}{file_extension}"
        
        # Codifica o nome para garantir que acentos (ex: Gráfico_1) não quebram o link
        encoded_filename = urllib.parse.quote(download_filename)
        
        # O Supabase permite forçar um novo nome de ficheiro na hora de baixar
        # adicionando o parâmetro ?download=novo_nome no final do link
        if '?' in file_url:
            final_url = f"{file_url}&download={encoded_filename}"
        else:
            final_url = f"{file_url}?download={encoded_filename}"
        
        # Com o Supabase Storage, redirecionamos direto para a URL da nuvem!
        # Isso tira o peso do Vercel e usa a velocidade do Supabase
        return redirect(final_url)
        
    except grafico.DoesNotExist:
        raise Http404("Gráfico não encontrado")
    except Exception as e:
        raise Http404(f"Erro ao acessar arquivo: {str(e)}")