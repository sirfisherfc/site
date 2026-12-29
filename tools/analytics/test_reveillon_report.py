"""Confere a consulta agregada e a apresentação sem acessar o GA4."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

import reveillon_report as rel


def resposta(*linhas):
    return {'metadata': {}, 'rowCount': len(linhas), 'rows': [
        {'dimensionValues': [{'value': nome}] if nome else [],
         'metricValues': [{'value': str(n)} for n in contagens]}
        for nome, *contagens in linhas]}


class Relatorio(TestCase):
    @patch('reveillon_report.aggregate')
    def test_usuarios_conjuntos_e_enquete(self, consulta):
        consulta.side_effect = [
            resposta(('', 12, 9, 28)), resposta(('', 10, 8, 18)), resposta(('', 7, 6, 10)),
            resposta(('', 1, 1, 1)), resposta(('Organic Social', 6)),
            resposta(('click_reveillon_mapa', 4), ('reveillon_grupo_3_4', 2)),
            resposta(('reveillon_sold_out_view', 5)),
        ]
        texto = rel.relatorio(None, date(2026, 12, 29), date(2026, 12, 31))
        self.assertIn('Site e portal juntos 12 9 28', ' '.join(texto.split()))
        self.assertIn('4  Mapa pelo novo link', texto)
        self.assertIn('2  3 ou 4 pessoas', texto)
        self.assertIn('5  Exibições do aviso', texto)
        self.assertIn('6  Organic Social', texto)
        self.assertEqual(rel.PROPERTY, 'properties/353205396')
        for chamada in consulta.call_args_list:
            self.assertIn(chamada.args[3], ([], ['sessionDefaultChannelGroup'], ['eventName']))
            self.assertIn('pagePath', str(chamada.args[5]))

    @patch('reveillon_report.aggregate', return_value=resposta())
    def test_sem_eventos_antes_da_publicacao(self, consulta):
        texto = rel.relatorio(None, date(2026, 12, 14), date(2026, 12, 20))
        self.assertIn('28/12/2026', texto)
        self.assertIn('sem dados', texto)
        self.assertIn('não devolveu eventos', texto)

    def test_intervalo_invertido(self):
        with self.assertRaises(ValueError):
            rel.relatorio(None, date(2026, 12, 31), date(2026, 12, 28))
