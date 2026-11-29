from decimal import Decimal
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from contas.models import Usuario
from estoque.models import Produto

from .models import Fornecedor, NotaFiscal, cnpj_valido

SENHA = "Senha-forte-123"
EXEMPLO = (Path(__file__).resolve().parent.parent / "docs" / "exemplo-nfe.xml").read_bytes()


def arquivo(conteudo=EXEMPLO):
    return SimpleUploadedFile("nota.xml", conteudo, content_type="text/xml")


class CnpjTest(APITestCase):
    def test_digitos_verificadores(self):
        self.assertTrue(cnpj_valido("11.222.333/0001-81"))
        self.assertFalse(cnpj_valido("11.222.333/0001-82"))
        # Todos os dígitos iguais passam na conta, mas a Receita não aceita.
        self.assertFalse(cnpj_valido("11111111111111"))


class ImportarNfeTest(APITestCase):
    def setUp(self):
        self.estoquista = Usuario.objects.create_user(
            email="carlos@a.com", password=SENHA, papel=Usuario.Papel.ESTOQUISTA
        )
        self.arroz = Produto.objects.create(
            nome="Arroz 5kg", codigo_barras="7890000000001", preco=Decimal("27.90")
        )
        self.feijao = Produto.objects.create(
            nome="Feijão 1kg", codigo_barras="7890000000002", preco=Decimal("8.49")
        )
        self.client.force_authenticate(self.estoquista)

    def enviar(self, rota, conteudo=EXEMPLO):
        return self.client.post(reverse(rota), {"arquivo": arquivo(conteudo)}, format="multipart")

    def test_previa_nao_grava_nada(self):
        resposta = self.enviar("nota-previa")

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(resposta.data["numero"], "1234")
        self.assertFalse(resposta.data["fornecedor"]["cadastrado"])
        itens = resposta.data["itens"]
        self.assertEqual(itens[0]["produto"]["nome"], "Arroz 5kg")
        self.assertIsNone(itens[2]["produto"])  # o macarrão ainda não existe
        self.assertEqual(itens[2]["preco_sugerido"], "4.42")  # 3,40 + 30%
        self.assertFalse(NotaFiscal.objects.exists())
        self.assertFalse(Fornecedor.objects.exists())

    def test_importar_da_entrada_atualiza_o_custo_e_cria_o_que_falta(self):
        resposta = self.enviar("nota-importar")

        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resposta.data["produtos_novos"], 1)
        self.arroz.refresh_from_db()
        self.assertEqual(self.arroz.estoque, 10)
        self.assertEqual(self.arroz.custo, Decimal("21.40"))
        macarrao = Produto.objects.get(codigo_barras="7890000000008")
        self.assertEqual(macarrao.estoque, 24)
        self.assertEqual(Fornecedor.objects.get().cnpj, "11222333000181")

    def test_a_mesma_nota_nao_entra_duas_vezes(self):
        self.enviar("nota-importar")

        resposta = self.enviar("nota-importar")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)
        self.arroz.refresh_from_db()
        self.assertEqual(self.arroz.estoque, 10)

    def test_xml_com_armadilha_e_recusado(self):
        # "Bilhão de risadas": entidades que se multiplicam até travar o servidor.
        bomba = b"""<?xml version="1.0"?>
<!DOCTYPE lol [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;">]>
<nfeProc>&lol2;</nfeProc>"""

        resposta = self.enviar("nota-previa", bomba)

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_arquivo_que_nao_e_nfe(self):
        resposta = self.enviar("nota-previa", b"isso nao e xml")

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_caixa_nao_importa_nota(self):
        bia = Usuario.objects.create_user(email="bia@a.com", password=SENHA)
        self.client.force_authenticate(bia)

        self.assertEqual(self.enviar("nota-previa").status_code, status.HTTP_403_FORBIDDEN)

    def test_cadastrar_fornecedor_com_cnpj_invalido_da_400(self):
        resposta = self.client.post(
            reverse("fornecedor-list"),
            {"nome": "Teste", "cnpj": "11222333000182"},
            format="json",
        )

        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)
