from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from .documentos import cpf_valido, mascarar_cpf, validar_cpf


class CpfTest(SimpleTestCase):
    def test_cpf_com_digitos_certos_passa(self):
        self.assertTrue(cpf_valido("52998224725"))
        self.assertTrue(cpf_valido("529.982.247-25"))

    def test_digito_errado_nao_passa(self):
        self.assertFalse(cpf_valido("52998224724"))

    def test_todos_iguais_nao_passa(self):
        # 111.111.111-11 "fecha a conta", mas não existe: a Receita não emite.
        self.assertFalse(cpf_valido("11111111111"))

    def test_tamanho_errado_nao_passa(self):
        self.assertFalse(cpf_valido("123"))

    def test_validador_do_model(self):
        validar_cpf("")  # vazio pode: o CPF na nota é opcional
        with self.assertRaises(ValidationError):
            validar_cpf("12345678900")

    def test_mascara_esconde_o_comeco_e_o_fim(self):
        self.assertEqual(mascarar_cpf("52998224725"), "***.982.247-**")
        self.assertEqual(mascarar_cpf(""), "")
