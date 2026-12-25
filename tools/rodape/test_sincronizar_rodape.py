import unittest

import sincronizar_rodape as rodape


class RodapeTest(unittest.TestCase):
    def test_horas_e_dias(self):
        self.assertEqual(rodape.hora("09:00", "pt"), "9h")
        self.assertEqual(rodape.hora("22:15", "pt"), "22h15")
        self.assertEqual(rodape.hora("22:15", "en"), "10:15 pm")
        self.assertEqual(rodape.hora("09:00", "en"), "9 am")
        self.assertEqual(rodape.dias(["Thursday", "Sunday", "Monday", "Tuesday", "Wednesday"], "pt"), "Domingo a quinta")
        self.assertEqual(rodape.dias(["Friday", "Saturday"], "en"), "Friday and Saturday")
        self.assertEqual(rodape.dias(["Monday"], "pt"), "Segunda")
        with self.assertRaises(SystemExit):
            rodape.dias(["Monday", "Friday"], "pt")

    def test_telefone(self):
        self.assertEqual(rodape.telefone("+5511912345678", "pt"), "(11) 91234-5678")
        self.assertEqual(rodape.telefone("+5511912345678", "en"), "+55 11 91234-5678")

    def test_caminhos_relativos(self):
        self.assertEqual(rodape.prefixo("index.html"), "./")
        self.assertEqual(rodape.prefixo("sobre/index.html"), "../")
        self.assertEqual(rodape.prefixo("guia/beira-mar/index.html"), "../../")
        self.assertEqual(rodape.prefixo("404.html"), "/")

    def test_pagina_atual_e_idioma(self):
        self.assertEqual(
            rodape.ancora("Como chegar", "como-chegar/", None, "como-chegar/index.html", "pt"),
            '<a href="../como-chegar/" aria-current="page">Como chegar</a>')
        self.assertEqual(
            rodape.ancora("English", "TRADUCAO", None, "fish-and-chips/index.html", "pt"),
            '<a href="../en/fish-and-chips/" hreflang="en" lang="en">English</a>')
        self.assertEqual(
            rodape.ancora("Português", "TRADUCAO", None, "en/index.html", "en"),
            '<a href="../" hreflang="pt-BR" lang="pt-BR">Português</a>')

    def test_conteudo_igual_ao_da_home(self):
        casa = rodape.restaurante()
        texto = "\n".join(rodape.renderizar("sobre/index.html", "pt", False, casa))
        self.assertIn("Av. Beira Mar, 3421, Meireles", texto)
        self.assertIn("Domingo a quinta: 9h às 22h15<br />Sexta e sábado: 9h às 23h", texto)
        self.assertEqual(rodape.destinos_ausentes(), [])

    def test_processar_exige_um_par_de_marcadores(self):
        casa = rodape.restaurante()
        par = "<!-- rodape:inicio idioma=pt -->\n<!-- rodape:fim -->\n"
        novo, erro = rodape.processar("sobre/index.html", par, casa)
        self.assertIsNone(erro)
        self.assertEqual(rodape.processar("sobre/index.html", novo, casa), (novo, None))
        self.assertIsNotNone(rodape.processar("sobre/index.html", par * 2, casa)[1])
        self.assertIsNotNone(rodape.processar("sobre/index.html", "<!-- rodape:inicio idioma=pt -->", casa)[1])
        self.assertEqual(rodape.processar("cardapio/index.html", "<p>", casa), ("<p>", None))

    def test_css_copiado_preserva_o_resto(self):
        fonte = "a\r\n/* rodape:inicio */\r\n.foot{}\r\n/* rodape:fim */\r\nb"
        copia = "x\n/* rodape:inicio */\n/* rodape:fim */\ny"
        self.assertEqual(rodape.css_copiado(fonte, copia), "x\n/* rodape:inicio */\n.foot{}\n/* rodape:fim */\ny")


if __name__ == "__main__":
    unittest.main()
