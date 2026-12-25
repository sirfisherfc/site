import json
import re
import unittest

from pratos import descricao, dinheiro, processar


def prato(id_, centavos=4700, **campos):
    return {"id": id_, "nome": id_.capitalize(), "categoria": "petiscos", "descricao": "Descrição.",
            "preco": {"centavos": centavos}, **campos}


CARDAPIO = {
    "camarao": prato("camarao", porcao={"texto": "6 unidades / 300 g"}),
    "caldo": prato("caldo", 1850),
    "fora": prato("fora", 9900, disponivel=False),
}
PAGINA = """<main>
  <!-- pratos-ld:inicio nome="Pratos" -->
  <!-- pratos-ld:fim -->
  <!-- pratos:inicio estilo=cartoes secao="Mar" ids=camarao,caldo -->
  <!-- pratos:fim -->
  <p>O camarão custa R$ 47.</p>
</main>
"""
VALIDOS = {4700, 1850}


class PratosTest(unittest.TestCase):
    def test_preco(self):
        self.assertEqual(dinheiro(4700), "R$\u00a047")
        self.assertEqual(dinheiro(1850), "R$\u00a018,50")

    def test_descricao_com_acompanhamentos_e_porcao(self):
        p = prato("file", categoria="para-dividir", descritor="para dois", descricao="Filé grelhado.",
                  inclui=["Arroz", "Batata frita ou macaxeira", "Farofa"], porcao={"texto": "300 g / 2 pessoas"})
        self.assertEqual(descricao(p), "Para dois, filé grelhado. Acompanha arroz, batata frita ou macaxeira e farofa. "
                                       "300 g, 2 pessoas.")

    def test_escreve_cartoes_e_dados_estruturados(self):
        novo, avisos, erros = processar("pasta/index.html", PAGINA, CARDAPIO, VALIDOS)
        self.assertEqual((avisos, erros), ([], []))
        self.assertIn('href="../cardapio/#p-camarao"', novo)
        self.assertIn("R$&nbsp;18,50", novo)
        ld = json.loads(re.search(r"ld\+json\">(.*?)</script>", novo, re.S).group(1))
        itens = ld["hasMenuSection"][0]["hasMenuItem"]
        self.assertEqual([i["offers"]["price"] for i in itens], ["47.00", "18.50"])
        self.assertEqual(processar("pasta/index.html", novo, CARDAPIO, VALIDOS)[0], novo)

    def test_pagina_em_ingles(self):
        novo, avisos, erros = processar("en/pasta/index.html", PAGINA, CARDAPIO, VALIDOS)
        self.assertEqual((avisos, erros), ([], []))
        self.assertIn('href="../../en/menu/#p-camarao"', novo)
        self.assertIn("R$&nbsp;18.50", novo)
        self.assertIn('"inLanguage": "en"', novo)
        self.assertTrue(processar("en/a/index.html", PAGINA.replace("R$ 47.", "R$ 47.50."), CARDAPIO, VALIDOS)[2])

    def test_mantem_fim_de_linha(self):
        novo = processar("pasta/index.html", PAGINA.replace("\n", "\r\n"), CARDAPIO, VALIDOS)[0]
        self.assertEqual(novo.count("\n"), novo.count("\r\n"))

    def test_prato_indisponivel_sai_com_aviso(self):
        novo, avisos, erros = processar("a/index.html", PAGINA.replace("ids=camarao,caldo", "ids=camarao,fora,sumiu"),
                                        CARDAPIO, VALIDOS)
        self.assertEqual((len(avisos), erros), (2, []))
        self.assertNotIn("#p-fora", novo)

    def test_secao_vazia_e_preco_velho_param(self):
        self.assertTrue(processar("a/index.html", PAGINA.replace("ids=camarao,caldo", "ids=fora"), CARDAPIO, VALIDOS)[2])
        erros = processar("a/index.html", PAGINA.replace("R$ 47.", "R$&nbsp;46."), CARDAPIO, VALIDOS)[2]
        self.assertIn("preco fora do cardapio atual", erros[0])

    def test_marcador_mal_escrito_para(self):
        self.assertTrue(processar("a/index.html", PAGINA.replace("estilo=cartoes", "estilo=mosaico"), CARDAPIO, VALIDOS)[2])

    def test_pagina_sem_marcadores_fica_igual(self):
        self.assertEqual(processar("a/index.html", "<p>R$ 1</p>", CARDAPIO, VALIDOS), ("<p>R$ 1</p>", [], []))


if __name__ == "__main__":
    unittest.main()
