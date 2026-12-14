import base64
import io
import json
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from PIL import Image

from home.models import grafico, valores_grafico

MEDIA_TESTE = tempfile.mkdtemp()


def png_data_url():
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), 'white').save(buf, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


@override_settings(MEDIA_ROOT=MEDIA_TESTE)
@mock.patch('home.views.graficoobj', return_value=b'solid teste\nendsolid teste\n')
class GenerateGraphTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TESTE, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user('aluno', password='senha-de-teste-123')
        self.client.force_login(self.user)

    def enviar(self, **campos):
        dados = {'x_values': [0, 1, 2], 'y_values': [0, 2, 4], 'x_unit': 't (s)', 'y_unit': 'x (m)',
                 'graph_name': 'Teste'}
        dados.update(campos)
        return self.client.post('/generate_graph/', json.dumps(dados), content_type='application/json')

    def test_caminho_de_arquivo_nao_e_lido(self, gerar):
        with mock.patch('builtins.open', side_effect=AssertionError('não deveria abrir arquivos')):
            for caminho in ['/etc/passwd', '/proc/self/environ', 'setup/settings.py', '../../.env']:
                r = self.enviar(graph_image_base64=caminho)
                self.assertEqual(r.status_code, 400, caminho)
        self.assertFalse(grafico.objects.exists())
        gerar.assert_not_called()

    def test_data_url_que_nao_e_imagem(self, gerar):
        falso = 'data:image/png;base64,' + base64.b64encode(b'SECRET_KEY=abc').decode()
        self.assertEqual(self.enviar(graph_image_base64=falso).status_code, 400)
        self.assertEqual(self.enviar(graph_image_base64='data:image/png;base64,@@@').status_code, 400)
        self.assertFalse(grafico.objects.exists())

    def test_imagem_valida(self, gerar):
        r = self.enviar(graph_image_base64=png_data_url())
        self.assertEqual(r.status_code, 200, r.content)
        g = grafico.objects.get(id=r.json()['graph_id'])
        self.assertTrue(g.imagem.name.endswith('.png'))
        self.assertTrue(g.obj3d.name.endswith('_tatil.stl'))
        self.assertEqual(valores_grafico.objects.filter(grafico=g).count(), 3)

    def test_sem_imagem_usa_a_padrao(self, gerar):
        r = self.enviar()
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(grafico.objects.get().imagem.name, 'graficos/default.png')

    def test_nome_nao_vira_caminho(self, gerar):
        r = self.enviar(graph_name='../../etc/x', graph_image_base64=png_data_url())
        self.assertEqual(r.status_code, 200, r.content)
        g = grafico.objects.get()
        self.assertEqual(g.name, '../../etc/x')
        self.assertNotIn('..', g.imagem.name)
        self.assertNotIn('..', g.obj3d.name)

    def test_valores_invalidos(self, gerar):
        casos = [
            dict(x_values=[0, 'a'], y_values=[1, 2]),
            dict(x_values=['nan', 1], y_values=[1, 2]),
            dict(x_values=[0, 'inf'], y_values=[1, 2]),
            dict(x_values=[0, 1, 2], y_values=[1, 2]),
            dict(x_values=[], y_values=[]),
            dict(x_values='0,1', y_values='1,2'),
            dict(x_values=list(range(201)), y_values=list(range(201))),
        ]
        for caso in casos:
            self.assertEqual(self.enviar(**caso).status_code, 400, caso)
        gerar.assert_not_called()

    def test_json_invalido(self, gerar):
        r = self.client.post('/generate_graph/', 'nao e json', content_type='application/json')
        self.assertEqual(r.status_code, 400)
        r = self.client.post('/generate_graph/', '[1, 2]', content_type='application/json')
        self.assertEqual(r.status_code, 400)

    def test_exige_login(self, gerar):
        self.client.logout()
        r = self.enviar()
        self.assertEqual(r.status_code, 302)
        gerar.assert_not_called()
