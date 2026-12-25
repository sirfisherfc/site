#!/usr/bin/env python3
"""Escreve o catalogo do cardapio direto no HTML em portugues e ingles.

O cardapio.js desenha a lista a partir do bloco CARDAPIO-DADOS. Quem le a
pagina sem executar JavaScript (Semrush, Bing em parte, os robos de busca de
IA) via so o esqueleto: sem h1, 68 palavras e nenhum prato ou preco. Este
script grava, entre os marcadores CATALOGO-ESTATICO dentro do <main>, a mesma
marcacao que o cardapio.js monta. Quando o script roda, troca o
conteudo do <main> por uma copia igual: nada pisca nem muda de lugar, e a
foto nao e baixada de novo (o versionar_assets.py pula este bloco para os
enderecos continuarem iguais aos do script).

Textos fixos e icones de alergeno sao lidos do proprio cardapio.js, para nao
existirem duas copias. Roda no .githooks/pre-commit (antes do versionar_assets
e do csp.py) e e conferido no workflow verificar-assets. Uso manual:

    python tools/cardapio/prerenderizar.py              # atualiza
    python tools/cardapio/prerenderizar.py --verificar  # so confere
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "cardapio" / "index.html"
PAGINA_EN = RAIZ / "en" / "menu" / "index.html"
SCRIPT = RAIZ / "assets" / "js" / "cardapio.js"
LOCALIZADOR = Path(__file__).with_name("localizar_snapshot.cjs")
URL_PT = "https://www.sirfisher.com.br/cardapio/"
URL_EN = "https://www.sirfisher.com.br/en/menu/"

DADOS = re.compile(r'<script type="application/json" id="cardapio-dados">(.*?)</script>', re.S)
BLOCO = re.compile(r"(<!-- CATALOGO-ESTATICO:INICIO -->)(.*?)(\n[ \t]*<!-- CATALOGO-ESTATICO:FIM -->)", re.S)
TEXTO_JS = r"'((?:[^'\\]|\\.)*)'"
CSP = re.compile(r'<meta http-equiv="Content-Security-Policy" content="[^"]*" />')


def objeto_js(fonte: str, nome: str, chave: str) -> dict[str, str]:
    """Pares chave: 'texto' de um objeto literal do cardapio.js (so linhas simples)."""
    corpo = re.search(r"var " + nome + r" = \{(.*?)\n  \};", fonte, re.S)
    if not corpo:
        sys.exit(f"prerenderizar: {nome} nao encontrado em assets/js/cardapio.js")
    pares = re.findall(r"^\s*" + chave + r":\s*" + TEXTO_JS + r",?\s*$", corpo.group(1), re.M)
    return {k: v.replace("\\'", "'") for k, v in pares}


def esc(texto) -> str:
    if texto is None:
        return ""
    return (str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


class Catalogo:
    """Renderiza o catálogo inicial com a mesma estrutura do cardapio.js."""

    def __init__(self, fonte_js: str, traducao=None):
        self.ingles = traducao is not None
        self.ui = traducao["ui"] if self.ingles else objeto_js(fonte_js, "UI_PT", r"(\w+)")
        self.glifos = objeto_js(fonte_js, "GLIFOS", r"'([^']+)'")
        self.descricoes = (traducao["alergenosDescricao"] if self.ingles else
                           objeto_js(fonte_js, "DESCRICOES_ALERGENOS", r"'([^']+)'"))
        self.rotulos = traducao["alergenos"] if self.ingles else {}
        self.assets = "../../assets/" if self.ingles else "../assets/"
        if self.ingles:
            self.glifos = {rotulo: svg.replace("../assets/", self.assets)
                           for rotulo, svg in self.glifos.items()}
        faltando = {"verDetalhes", "semEstoque", "contem", "legendaTitulo", "legendaIntro",
                    "legendaAviso", "voltarTopo"} - set(self.ui)
        if faltando or not self.glifos:
            sys.exit(f"prerenderizar: textos ausentes no cardapio.js: {sorted(faltando) or 'GLIFOS'}")

    def dinheiro(self, centavos) -> str:
        if centavos is None:
            return ""
        valor = f"{centavos / 100:.2f}"
        return "R$ " + (valor if self.ingles else valor.replace(".", ","))

    def nome_original(self, produto) -> str:
        texto = produto.get("nome_original") if self.ingles else None
        return f'<p class="item__original" lang="pt-BR">{esc(texto)}</p>' if texto else ""

    def brasao(self) -> str:
        return ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5l-8-3z"/>'
                '<path d="M8.5 12c1.5-2 3.5-3 5-3s2.5.6 2.5 1.5-1 1.5-2.5 1.5-3.5 1-5 3"/></svg>')

    def foto(self, p) -> str:
        classe = "item__foto"
        if not p.get("foto"):
            aviso = "No photo of this dish yet" if self.ingles else "Ainda sem foto deste prato"
            return (f'<div class="{classe} {classe}--vazia" role="img" '
                    f'aria-label="{aviso}">{self.brasao()}</div>')
        f = p["foto"]
        if f.get("url"):
            return (f'<div class="{classe}"><img src="{esc(f["url"])}" alt="{esc(f.get("alt") or "")}" '
                    'loading="lazy" decoding="async"></div>')
        base = self.assets + "img/" + f["base"] + "-"
        larguras = f["larguras"]
        candidatas = [240, 440] + [w for w in larguras if w > 440]  # igual ao cardapio.js

        def conj(ext):
            return ", ".join(f"{base}{w}.{ext} {w}w" for w in candidatas)

        return (f'<div class="{classe}"><picture>'
                f'<source type="image/avif" srcset="{esc(conj("avif"))}" sizes="112px">'
                f'<source type="image/webp" srcset="{esc(conj("webp"))}" sizes="112px">'
                f'<img src="{esc(base + str(larguras[0]) + ".jpg")}" alt="{esc(f["alt"])}" '
                f'loading="lazy" decoding="async" width="{larguras[0]}" height="{larguras[0]}">'
                '</picture></div>')

    def preco(self, p) -> str:
        if p["preco"]["tipo"] in ("ausente", "faixa"):
            return ""
        return f'<span class="item__preco">{self.dinheiro(p["preco"]["centavos"])}</span>'

    @staticmethod
    def porcao(p) -> str:
        texto = (p.get("porcao") or {}).get("texto")
        return f'<span class="item__porcao">{esc(texto)}</span>' if texto else ""

    def selos(self, p) -> str:
        selos = []
        if not p["disponivel"]:
            selos.append(f'<span class="selo selo--esgotado">{esc(self.ui["semEstoque"])}</span>')
        for a in p["adicionais"]:
            selos.append(f'<span class="selo selo--adicional">{esc(a["nome"])} + '
                         f'{self.dinheiro(a["preco_centavos"])}</span>')
        return "".join(selos)

    def alergenos(self, p) -> str:
        a = p.get("alimentar")
        if not a or not a.get("declarados"):
            return ""
        partes = []
        for rotulo in a["declarados"]:
            glifo = self.glifos.get(rotulo, '<circle cx="12" cy="12" r="8"/>')
            nome = self.rotulos.get(rotulo, rotulo)
            partes.append(f'<span class="item__alergeno" title="{esc(self.ui["contem"] + " " + nome)}">'
                          '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                          f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{glifo}</svg>'
                          f'<span class="visivel-so-leitor">{esc(self.ui["contem"] + " " + nome)}</span></span>')
        return '<div class="item__alergenos">' + "".join(partes) + "</div>"

    def variantes(self, p) -> str:
        if not p["variantes"]:
            return ""
        return ('<ul class="variantes">' + "".join(
            f'<li><b>{esc(v["nome"])}</b><span>{self.dinheiro(v["preco_centavos"])}</span></li>'
            for v in p["variantes"]) + "</ul>")

    @staticmethod
    def abertura(p, tipo) -> str:
        return (f'<li class="item item--{tipo}{"" if p["disponivel"] else " item--indisponivel"}" '
                f'id="item-{esc(p["id"])}"><a class="item__link" href="#p-{esc(p["id"])}">')

    def prato(self, p) -> str:
        return (self.abertura(p, "prato") + self.foto(p) +
                '<div class="item__texto">'
                f'<h3 class="item__nome">{esc(p["nome"])}</h3>' +
                self.nome_original(p) +
                (f'<p class="item__descritor">{esc(p["descritor"])}</p>' if p.get("descritor") else "") +
                (f'<p class="item__descricao">{esc(p["descricao"])}</p>' if p.get("descricao") else "") +
                '<div class="item__dados">' + self.preco(p) + self.porcao(p) + "</div>" +
                self.alergenos(p) + self.variantes(p) +
                '<div class="item__rodape">' + self.selos(p) +
                f'<span class="item__abrir">{esc(self.ui["verDetalhes"])}'
                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>'
                "</span></div></div></a></li>")

    def bebida(self, p) -> str:
        medida = []
        texto_porcao = (p.get("porcao") or {}).get("texto")
        if texto_porcao:
            medida.append(esc(texto_porcao))
        if p.get("descritor") and p["descritor"] != (texto_porcao or ""):
            medida.append(esc(p["descritor"]))
        if p.get("descricao"):
            medida.append(esc(p["descricao"]))
        if not p["disponivel"]:
            medida.insert(0, f'<b>{esc(self.ui["semEstoque"])}</b>')
        return (self.abertura(p, "bebida") +
                f'<h3 class="item__nome">{esc(p["nome"])}</h3>' + self.preco(p) +
                self.nome_original(p) +
                (f'<p class="item__medida">{" · ".join(medida)}</p>' if medida else "") +
                self.alergenos(p) + self.variantes(p) + "</a></li>")

    def extra(self, p) -> str:
        return (self.abertura(p, "extra") +
                f'<h3 class="item__nome">{esc(p["nome"])}</h3>' + self.preco(p) +
                self.nome_original(p) +
                (f'<p class="item__descricao">{esc(p["descritor"])}</p>' if p.get("descritor") else "") +
                self.alergenos(p) + "</a></li>")

    def secao(self, cat, produtos) -> str:
        item, lista = {"beber": (self.bebida, "lista--bebidas"),
                       "extras": (self.extra, "lista--extras")}.get(cat.get("grupo"), (self.prato, "lista--pratos"))
        da_cat = [p for p in produtos if p["categoria"] == cat["id"]]
        if not da_cat:
            return ""

        def ul(itens):
            return f'<ul class="lista {lista}">' + "".join(item(p) for p in itens) + "</ul>"

        if cat.get("subgrupos"):
            corpo = ""
            for sub in cat["subgrupos"]:
                do_sub = [p for p in da_cat if p.get("subgrupo") == sub["id"]]
                if do_sub:
                    corpo += f'<h3 class="subgrupo">{esc(sub["nome"])}</h3>' + ul(do_sub)
            soltos = [p for p in da_cat if not p.get("subgrupo")]
            if soltos:
                corpo += ul(soltos)
        else:
            corpo = ul(da_cat)
        return (f'<section class="secao" id="c-{esc(cat["id"])}" '
                f'aria-labelledby="t-{esc(cat["id"])}" data-categoria="{esc(cat["nome"])}">'
                '<div class="secao__cabeca">'
                f'<h2 id="t-{esc(cat["id"])}">{esc(cat["nome"])}</h2>' +
                (f'<p class="secao__resumo">{esc(cat["resumo"])}</p>' if cat.get("resumo") else "") +
                "</div>" + corpo + "</section>")

    def legenda(self) -> str:
        itens = "".join(
            '<div class="legenda-alergenos__item">'
            '<span class="legenda-alergenos__icone" aria-hidden="true">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{glifo}</svg>'
            "</span>"
            '<div class="legenda-alergenos__info">'
            f"<strong>{esc(self.rotulos.get(rotulo, rotulo))}</strong>" +
            (f"<small>{esc(self.descricoes[rotulo])}</small>" if self.descricoes.get(rotulo) else "") +
            "</div></div>"
            for rotulo, glifo in self.glifos.items())
        return ('<section class="legenda-alergenos" id="legenda-alergenos" aria-labelledby="t-legenda-alergenos">'
                '<div class="legenda-alergenos__cabeca">'
                f'<h2 id="t-legenda-alergenos">{esc(self.ui["legendaTitulo"])}</h2>'
                f'<p>{esc(self.ui["legendaIntro"])}</p>'
                "</div>"
                f'<div class="legenda-alergenos__grid">{itens}</div>'
                f'<div class="legenda-alergenos__aviso">{self.ui["legendaAviso"]}</div>'
                "</section>")

    def voltar_topo(self) -> str:
        return ('<a class="voltar-topo" href="#topo" id="btn-voltar-topo">'
                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m18 15-6-6-6 6"/></svg>'
                f"{esc(self.ui['voltarTopo'])}</a>")

    def html(self, dados) -> str:
        # Mesma sequencia de desenharCatalogo(); quebras de linha so entre blocos.
        blocos = [self.secao(c, dados["produtos"]) for c in dados["categorias"]]
        return "\n".join(b for b in blocos if b) + "\n" + self.legenda() + self.voltar_topo()


def traduzir_html(pagina: str, traducao: dict) -> str:
    ui = traducao["ui"]
    pagina = pagina.replace('<html lang="pt-BR">', '<html lang="en" data-lang="en" data-menu-language="en">', 1)
    pagina = pagina.replace("../assets/", "../../assets/")
    pagina = pagina.replace(URL_PT, URL_EN)
    pagina = pagina.replace('"name": "Cardápio"', '"name": "Menu"')
    pagina = pagina.replace('"item": "https://www.sirfisher.com.br/"', '"item": "https://www.sirfisher.com.br/en/"')
    pagina = re.sub(r"<title>[^<]*</title>", lambda _: f"<title>{esc(ui['titulo'])}</title>", pagina, count=1)
    pagina = pagina.replace('property="og:locale" content="pt_BR"', 'property="og:locale" content="en_US"')
    metadados = {
        "description": ui["descricao"], "og:title": ui["titulo"], "og:description": ui["descricao"],
        "twitter:title": ui["titulo"], "twitter:description": ui["descricao"],
        "og:image:alt": "Friends at a Sir Fisher table with the Fortaleza seafront in the background",
    }
    pagina = re.sub(r'(<meta (?:name|property)="([^"]+)" content=")[^"]*(")',
                    lambda m: m[1] + esc(metadados[m[2]]) + m[3] if m[2] in metadados else m[0], pagina)
    pagina = re.sub(r'<!-- Idioma:.*?</script>',
                    '<script>try { localStorage.setItem("sf-lang", "en"); } catch (e) {}</script>',
                    pagina, count=1, flags=re.S)
    pagina = re.sub(r'[ \t]*<!-- Dados estruturados do cardápio\..*?<!-- MENU-JSONLD:FIM -->\n', '', pagina, flags=re.S)
    pagina = re.sub(r'(\bdata-i18n="(\w+)">)[^<]*', lambda m: m[1] + esc(ui[m[2]]), pagina)
    for atributo, chave in (("aria-label", "aria"), ("placeholder", "placeholder")):
        padrao = rf'({atributo}=")[^"]*("[^>]*\bdata-i18n-{chave}="(\w+)")'
        pagina = re.sub(padrao, lambda m: m[1] + esc(ui[m[3]]) + m[2], pagina)
    categorias = {c["id"]: c["nome"] for c in traducao["dados"]["categorias"]}
    pagina = re.sub(r'(data-cat="([^"]+)"[^>]*>)[^<]*',
                    lambda m: m[1] + esc(categorias[m[2]]) if m[2] in categorias else m[0], pagina)
    pagina = re.sub(r'<a id="trocar-idioma"[^>]*>[^<]*</a>',
                    '<a id="trocar-idioma" href="../../cardapio/?lang=pt" hreflang="pt-BR" lang="pt-BR" '
                    'data-evt="click_menu_lang" data-position="cardapio_cabecalho">Cardápio em português →</a>',
                    pagina, count=1)
    pagina = re.sub(r'<noscript>.*?</noscript>',
                    '<noscript>\n    <div class="estado-falha" style="margin:16px 12px">\n'
                    '      <p>Use JavaScript to search or open dish details. You can read the full menu above.</p>\n'
                    '    </div>\n  </noscript>', pagina, count=1, flags=re.S)
    pagina = pagina.replace('<footer class="rodape" id="rodape"></footer>',
                            '<footer class="rodape" id="rodape"><div class="rodape__links">'
                            '<a href="../">Restaurant page</a>'
                            '<a href="https://reservas.sirfisher.com.br/?sf_cta=cardapio_rodape&amp;lang=en" '
                            'data-evt="click_reservation" data-position="cardapio_rodape">Book a table</a>'
                            '</div></footer>')
    return pagina


def renderizar_bloco(pagina: str, conteudo: str) -> str:
    bloco = BLOCO.search(pagina)
    if not bloco:
        raise ValueError("marcadores CATALOGO-ESTATICO ausentes no cardapio")
    nl = "\r\n" if "\r\n" in pagina else "\n"
    return pagina[:bloco.start(2)] + nl + conteudo.replace("\n", nl) + pagina[bloco.end(2):]


def main() -> int:
    parser = argparse.ArgumentParser(description="Catalogo do cardapio escrito no HTML.")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--verificar", action="store_true")
    modo.add_argument("--listar", action="store_true")
    args = parser.parse_args()

    with open(PAGINA, encoding="utf-8", newline="") as f:
        atual = f.read()
    dados_m = DADOS.search(atual)
    if not dados_m:
        print("prerenderizar: bloco cardapio-dados ausente em cardapio/index.html", file=sys.stderr)
        return 1
    fonte = SCRIPT.read_text(encoding="utf-8")
    dados = json.loads(dados_m[1])
    try:
        traducoes = subprocess.run(["node", str(LOCALIZADOR)], input=dados_m[1],
                                    encoding="utf-8", stdout=subprocess.PIPE, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as erro:
        print(f"prerenderizar: falha ao ler o dicionario em ingles com Node.js ({erro})", file=sys.stderr)
        return 1
    traducao = json.loads(traducoes.stdout)
    atual_en = PAGINA_EN.read_text(encoding="utf-8") if PAGINA_EN.exists() else ""

    pt = renderizar_bloco(atual, Catalogo(fonte).html(dados))
    # O snapshot cru fica intacto. O mesmo JavaScript aplica o dicionário e as
    # atualizações de estoque ao carregar, nos dois endereços.
    en = renderizar_bloco(atual.replace("\r\n", "\n"), "")
    en_sem_dados = DADOS.sub('<script type="application/json" id="cardapio-dados"></script>', en, count=1)
    en = traduzir_html(en_sem_dados, traducao)
    en = DADOS.sub(lambda _: dados_m[0], en, count=1)
    en = renderizar_bloco(en, Catalogo(fonte, traducao).html(traducao["dados"]))
    csp = CSP.search(atual_en)
    if csp:
        # A próxima etapa, csp.py, gera e valida os hashes específicos da rota.
        en = CSP.sub(lambda _: csp[0], en, count=1)

    mudaram = [(pagina, novo) for pagina, anterior, novo in (
        (PAGINA, atual, pt), (PAGINA_EN, atual_en, en),
    ) if novo != anterior]
    if args.verificar and mudaram:
        nomes = ", ".join(pagina.relative_to(RAIZ).as_posix() for pagina, _ in mudaram)
        print(f"Catalogo estatico desatualizado: {nomes}.\n"
              "Rode: python tools/cardapio/prerenderizar.py", file=sys.stderr)
        return 1
    for pagina, novo in mudaram:
        with pagina.open("w", encoding="utf-8", newline="") as arquivo:
            arquivo.write(novo)
        nome = pagina.relative_to(RAIZ).as_posix()
        print(nome if args.listar else f"{nome} atualizado.")
    if not args.listar and not mudaram:
        print("Catalogo estatico do cardapio em dia em portugues e ingles.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
