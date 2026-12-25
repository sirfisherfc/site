import unittest

from verificar import SITE, Leitor, conferir_pagina

URL = SITE + "sobre/"
CERTA = """<head><title>Sobre o restaurante | Sir Fisher</title>
<meta name="description" content="Uma descrição com tamanho suficiente para aparecer inteira no resultado da busca." />
<link rel="canonical" href="https://www.sirfisher.com.br/sobre/" />
<meta property="og:image" content="https://www.sirfisher.com.br/assets/img/favicon.png" /></head>
<body><h1>Sobre</h1><svg><title>ícone</title></svg><h2 id="casa">Casa</h2>
<a href="#casa">Casa</a><a href="../cardapio/">Cardápio</a><img src="a.jpg" alt="" width="1" height="1" /></body>"""


def erros(html, sitemap=(URL,)):
    pagina = Leitor()
    pagina.feed(html)
    return conferir_pagina(URL, pagina, {URL: pagina}, set(sitemap))


class VerificarTest(unittest.TestCase):
    def test_pagina_certa(self):
        self.assertEqual(erros(CERTA), [])

    def test_cada_defeito_aparece(self):
        for velho, novo, esperado in (
            ("<h1>Sobre</h1>", "", "<h1>"),
            ('rel="canonical" href="https://www.sirfisher.com.br/sobre/"', 'rel="canonical" href="/x/"', "canonical"),
            ('href="#casa"', 'href="#nao-ha"', "ancora inexistente"),
            ('href="../cardapio/"', 'href="../nao-ha/"', "link quebrado"),
            ('href="../cardapio/"', 'href="../cardapio/?lang=en"', "link interno com parametro"),
            ('alt="" width="1" height="1"', "", "imagem sem alt"),
            ("favicon.png", "nao-ha.png", "imagem de compartilhamento"),
            ("</head>", '<link rel="alternate" hreflang="en" href="https://www.sirfisher.com.br/en/" /></head>', "hreflang"),
            ("</head>", '<script type="application/ld+json">{"a": }</script></head>', "JSON-LD invalido"),
        ):
            self.assertIn(velho, CERTA)
            self.assertIn(esperado, " | ".join(erros(CERTA.replace(velho, novo))))

    def test_sitemap_acompanha_o_noindex(self):
        self.assertIn("indexavel fora do sitemap", erros(CERTA, ()))
        self.assertIn("noindex dentro do sitemap", erros(CERTA.replace("</head>", '<meta name="robots" content="noindex" /></head>')))


if __name__ == "__main__":
    unittest.main()
