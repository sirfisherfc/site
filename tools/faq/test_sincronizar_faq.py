import unittest

from sincronizar_faq import texto_com_links


class LinksFaqTest(unittest.TestCase):
    def test_enderecos_e_pontuacao(self):
        self.assertEqual(
            texto_com_links("Acesse reservas.sirfisher.com.br ou sirfisher.com.br/eventos/; confira."),
            'Acesse <a href="https://reservas.sirfisher.com.br">reservas.sirfisher.com.br</a> ou '
            '<a href="https://www.sirfisher.com.br/eventos/">sirfisher.com.br/eventos/</a>; confira.',
        )

    def test_contatos_e_seguranca(self):
        texto = 'contato@sirfisher.com.br; WhatsApp (85) 98854-4274; <script>'
        self.assertEqual(
            texto_com_links(texto),
            '<a href="mailto:contato@sirfisher.com.br">contato@sirfisher.com.br</a>; '
            'WhatsApp <a href="https://wa.me/5585988544274">(85) 98854-4274</a>; '
            '&lt;script&gt;',
        )

    def test_query_e_telefone_internacional(self):
        texto = 'sirfisher.com.br/cardapio/?lang=en e +55 85 98854-4274.'
        self.assertEqual(
            texto_com_links(texto),
            '<a href="https://www.sirfisher.com.br/cardapio/?lang=en">sirfisher.com.br/cardapio/?lang=en</a> e '
            '<a href="https://wa.me/5585988544274">+55 85 98854-4274</a>.',
        )

    def test_preco_nao_quebra_de_linha(self):
        self.assertEqual(texto_com_links('Custa R$ 47 ou R$ 4,50.'), 'Custa R$&nbsp;47 ou R$&nbsp;4,50.')


if __name__ == '__main__':
    unittest.main()
