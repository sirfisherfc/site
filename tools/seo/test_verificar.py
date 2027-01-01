import json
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


def erros_ld(dado):
    return erros(CERTA + f'<script type="application/ld+json">{json.dumps(dado)}</script>')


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

    def test_disponibilidade_de_cada_oferta_do_evento(self):
        ofertas = [{"@type": "Offer", "availability": "https://schema.org/" + estado}
                   for estado in ("InStock", "SoldOut", "PreOrder")]
        evento = {"@type": "Event", "offers": ofertas}
        self.assertEqual(erros_ld(evento), [])
        del ofertas[1]["availability"]
        ofertas[2]["availability"] = "https://schema.org/OutOfStock"
        problemas = erros_ld({"@graph": [evento]})
        self.assertEqual(len(problemas), 2)
        self.assertIn("offers[1].availability", problemas[0])
        self.assertIn("offers[2].availability", problemas[1])

    def test_oferta_unica_e_inicio_das_vendas(self):
        oferta = {"@type": "Offer", "validFrom": "2000-11-17"}
        evento = {"@type": "MusicEvent", "offers": oferta}
        self.assertIn("availability", " ".join(erros_ld(evento)))
        oferta["validFrom"] = "2099-11-17T09:00:00-03:00"
        self.assertEqual(erros_ld(evento), [])
        self.assertEqual(erros_ld({"@type": "Event"}), [])
        self.assertEqual(erros_ld({"@type": "MenuItem", "offers": {"@type": "Offer"}}), [])

    def test_video_da_galeria_com_hora_e_fuso(self):
        video = {"@type": "VideoObject", "uploadDate": "2027-01-01T14:12:15-03:00"}
        galeria = {"@type": "ImageGallery", "video": video}
        self.assertEqual(erros_ld(galeria), [])
        for data in ("2027-01-01", "2027-01-01T14:12:15", "data inválida"):
            video["uploadDate"] = data
            self.assertIn("uploadDate", " ".join(erros_ld(galeria)))


if __name__ == "__main__":
    unittest.main()
