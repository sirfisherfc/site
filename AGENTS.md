# Site público do Sir Fisher

Vale também o `AGENTS.md` da raiz do workspace. Este repositório é público:
nenhuma credencial, dado de cliente ou número interno entra aqui.

## Publicação

- HTML, CSS e JavaScript sem framework. Cada push na `main` publica no
  Cloudflare Pages pela Action "Publicar site" e avisa o IndexNow.
- `tools/deploy/preparar.py` escolhe o que vai ao ar: pastas com
  `index.html`, `assets/` e uma lista fixa de arquivos da raiz. `tools/` e
  este guia ficam de fora.
- O endereço oficial é `https://www.sirfisher.com.br/`. O `pages.dev`
  responde com `noindex`.
- Em um clone novo, ative o pre-commit: `git config core.hooksPath .githooks`.

## Trechos escritos por script

Edite a fonte e rode o script. O pre-commit roda todos, menos o do sol, e
cada um aceita `--verificar`.

| Trecho | Fonte | Script |
| --- | --- | --- |
| Catálogo em `cardapio/` e `en/menu/` | `cardapio/dados/cardapio.json` | `tools/cardapio/prerenderizar.py` |
| Pratos e preços em outras páginas | o mesmo JSON | `tools/cardapio/pratos.py` |
| Rodapé | JSON-LD da home e `GRUPOS`, no script | `tools/rodape/sincronizar_rodape.py` |
| Perguntas frequentes visíveis | `FAQPage` (JSON-LD) da página | `tools/faq/sincronizar_faq.py` |
| `?v=` e CSS embutido | `assets/` | `tools/cache/versionar_assets.py` |
| CSP | blocos `<script>` da página | `tools/seguranca/csp.py` |
| Horários do pôr do sol | `tools/sol/sol.mjs` | `node tools/sol/gerar.mjs` |

O `cardapio.json` é exportado do Supabase por
`gestao/scripts/cardapio/exportar_snapshot.py`. Não edite à mão.

## Antes do commit

```sh
python tools/seo/verificar.py                      # título, sitemap, hreflang, links, JSON-LD
python tools/seguranca/testar_navegador.py         # CSP, erros de script e medição
python tools/acessibilidade/auditar.py sobre/ en/  # páginas alteradas
```

No Git Bash, `auditar.py /` vira um caminho do Windows e a home não é
testada. Use `MSYS_NO_PATHCONV=1` antes do comando.

## Página nova

Título, descrição, canonical, `og:`, trilha em JSON-LD, linha no
`sitemap.xml` com `lastmod`, link no rodapé (`GRUPOS`) e linha no `llms.txt`.
Páginas nos dois idiomas apontam uma para a outra com `hreflang`.

## Regras que já custaram correção

- Link interno vai sem parâmetro. `?lang=en` criava um segundo endereço no
  Google; o cardápio em inglês é `en/menu/`.
- Link para `reservas.sirfisher.com.br` leva `sf_cta` igual ao
  `data-position`. Os valores aceitos estão em
  `tools/analytics/reservation_cta_test.mjs`.
- Texto com prazo usa `data-de` e `data-ate` (dias de Fortaleza, inclusive),
  com o script que já está na home. Vencido, ele some para o visitante e o
  `verificar.py` avisa que o HTML pode ser limpo.
- Aviso mostrado por script fica no começo do `<main>`. No meio da abertura
  da `/conheca/`, ele empurrava a foto (CLS de 0,113 em 25/12/2026).
- O `sizes` de cada foto precisa ser a largura em que ela aparece. Um valor
  maior faz o celular baixar o arquivo maior.
- As fontes "Reserva G" e "Reserva N" têm `size-adjust` medido para a
  Fraunces. Ao trocar a fonte dos títulos, meça de novo.
- `assets/js/google-ads.js` é igual a `reservas/assets/js/google-ads.js`:
  mude os dois juntos.

## Recrutamento

Antes de anunciar, confira os [links dos portais](tools/analytics/README.md#recrutamento).
Use o endereço da vaga na candidatura e o da página geral para divulgação
de várias funções. Só os links publicados fora do site recebem UTMs.
Ao criar uma vaga, mantenha o carregador de `assets/js/vagas-analytics.js`
e a política `strict-origin`. Essas páginas usam apenas o GA4. Ao encerrar,
preserve `/vagas/` e os links dos rodapés.

## Réveillon

A página `/reveillon/` e o atalho `/virada` conservam a memória da festa.
As fotos e o vídeo atuais são da virada para 2027. Atualize os registros,
o texto de agradecimento, o `ImageGallery` e o `llms.txt` após cada edição.
Em `VideoObject.uploadDate`, inclua a hora e o fuso da primeira publicação.

Se a página voltar a divulgar um `Event`, confira a disponibilidade de cada
tipo de mesa antes de incluir a oferta no JSON-LD. Use `https://schema.org/InStock`
para venda aberta com mesa livre, `https://schema.org/SoldOut` para esgotamento
confirmado e `https://schema.org/PreOrder` para pré-venda. Antes da abertura,
o Google aceita `validFrom` futuro. Se a disponibilidade depender do mapa e
a página não acompanhar as mudanças, deixe as ofertas fora do JSON-LD.

Por padrão, `var edicao = null;` em `assets/js/reveillon.js`. Somente depois
de o proprietário confirmar a festa, preencha `{ ano, confirmada: true }`.
O ano é aquele que a festa recebe. A partir de 1º de setembro do ano
anterior, as páginas iniciais voltam a apresentar o atalho da festa e a
página abre o WhatsApp para os interessados. A equipe recebe as mensagens
diretamente, sem cadastro ou reserva automática.

Quando o portal estiver pronto e as datas forem autorizadas, acrescente
`vendas` e `corte` em formato ISO com fuso de Fortaleza (`-03:00`). Nesse
intervalo o link muda para o mapa da edição `reveillon-ANO`. Confira o
slug e os horários com o portal. No instante do corte, a página volta à
galeria e os atalhos das páginas iniciais somem. Se a casa suspender a
divulgação, volte a `null` e publique. Para testar os estados sem criar
reservas, rode `python -X utf8 tools/analytics/reveillon_browser_test.py`.

## Datas para revisar

- 03/01/2027: os avisos de 1º e 2 de janeiro expiram sozinhos. Em manutenção
  posterior, retire os blocos datados e os horários especiais já vencidos.
- 01/02/2027: acaba a pausa do "executivo em dobro". O texto dela continua
  no FAQ da home e do almoço, na faixa da oferta e no `og:description` do
  `almoco-executivo/`.
