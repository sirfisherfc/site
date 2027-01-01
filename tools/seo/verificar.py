"""Confere, sem rede, o que o buscador le em cada pagina do site.

  - um <title>, uma descricao e um <h1> por pagina, com tamanho razoavel e sem
    repetir os de outra pagina;
  - canonical e og:url no endereco da propria pagina; imagem de
    compartilhamento existente;
  - sitemap com todas as paginas indexaveis e nenhuma outra;
  - hreflang reciproco, com a propria pagina no conjunto;
  - links internos que levam a um arquivo e a uma ancora existentes, sem
    parametro (?lang=en divide a pagina em dois enderecos no Google);
  - <img> com alt, width e height; JSON-LD valido, com a trilha terminando na
    propria pagina, disponibilidade das ofertas de eventos e data dos videos.

Trecho com data-ate vencido ja some sozinho para quem visita; aqui sai so um
aviso de que o HTML pode ser limpo.

Uso: python tools/seo/verificar.py     # lista os problemas e sai com 1 se houver
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

RAIZ = Path(__file__).resolve().parents[2]
FORA = {"tools", "_materiais", "Fotos", "node_modules", ".git", ".github", ".githooks"}
SITE = "https://www.sirfisher.com.br/"
TITULO, DESCRICAO = (15, 70), (70, 200)
FORTALEZA = timezone(timedelta(hours=-3))
DISPONIBILIDADES = ("https://schema.org/InStock", "https://schema.org/SoldOut", "https://schema.org/PreOrder")


class Leitor(HTMLParser):
    """Guarda so o que a conferencia usa."""

    def __init__(self) -> None:
        super().__init__()
        self.metas, self.links, self.ancoras, self.imagens, self.ids = {}, [], [], [], set()
        self.titulos, self.h1, self.ld, self.prazos = [], 0, [], []
        self._texto = None

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if a.get("id"):
            self.ids.add(a["id"])
        if a.get("data-ate"):
            self.prazos.append(a["data-ate"])
        if tag == "meta":
            self.metas.setdefault(a.get("name") or a.get("property") or "", []).append(a.get("content", ""))
        elif tag == "link":
            self.links.append(a)
        elif tag == "a" and "href" in a:
            self.ancoras.append(a["href"])
        elif tag == "img":
            self.imagens.append(a)
        elif tag == "h1":
            self.h1 += 1
        # O <title> dos SVG tambem se chama title: vale o primeiro, do <head>.
        elif tag == "title" and not self.titulos or tag == "script" and a.get("type") == "application/ld+json":
            self._texto = (tag, [])

    def handle_data(self, dado):
        if self._texto:
            self._texto[1].append(dado)

    def handle_endtag(self, tag):
        if self._texto and self._texto[0] == tag:
            (self.titulos if tag == "title" else self.ld).append("".join(self._texto[1]).strip())
            self._texto = None


def ler(caminho: Path) -> Leitor:
    leitor = Leitor()
    leitor.feed(caminho.read_text(encoding="utf-8"))
    return leitor


def arquivo_da(url: str) -> Path:
    """Arquivo local servido no endereco (o Cloudflare entrega index.html nas pastas)."""
    caminho = unquote(urlsplit(url).path).lstrip("/")
    return RAIZ / (caminho + "index.html" if not caminho or caminho.endswith("/") else caminho)


def como_lista(valor) -> list:
    return valor if isinstance(valor, list) else [valor]


def objetos_ld(valor):
    """Inclui itens dentro de @graph, listas e propriedades como ImageGallery.video."""
    for item in como_lista(valor):
        if isinstance(item, dict):
            yield item
            for filho in item.values():
                if isinstance(filho, (dict, list)):
                    yield from objetos_ld(filho)


def data_iso(valor) -> datetime | None:
    try:
        return datetime.fromisoformat(valor)
    except (TypeError, ValueError):
        return None


def conferir_ofertas(evento: dict) -> list[str]:
    erros = []
    for i, oferta in enumerate(como_lista(evento.get("offers", []))):
        if not isinstance(oferta, dict):
            erros.append(f"Evento com oferta inválida em offers[{i}]")
            continue
        # O Google admite validFrom sem disponibilidade até a abertura das vendas.
        if "availability" not in oferta:
            inicio = data_iso(oferta.get("validFrom"))
            if inicio and not inicio.tzinfo:
                inicio = inicio.replace(tzinfo=FORTALEZA)
            if inicio and inicio > datetime.now(FORTALEZA):
                continue
        if oferta.get("availability") not in DISPONIBILIDADES:
            erros.append(f"Confira offers[{i}].availability do evento. Informe a disponibilidade "
                         "confirmada ou retire a oferta do JSON-LD.")
    return erros


def conferir_pagina(url: str, p: Leitor, paginas: dict[str, Leitor], sitemap: set[str]) -> list[str]:
    erros = []

    def exigir(condicao: bool, texto: str) -> None:
        if not condicao:
            erros.append(texto)

    indexavel = not any("noindex" in r for r in p.metas.get("robots", []))
    canonicos = [l["href"] for l in p.links if l.get("rel") == "canonical"]
    exigir(len(p.titulos) == 1 and p.titulos[0] != "", "falta <title>")
    exigir((url in sitemap) == indexavel, "indexavel fora do sitemap" if indexavel else "noindex dentro do sitemap")
    if indexavel:
        exigir(p.h1 == 1, f"{p.h1} <h1>, deveria ter um")
        titulo, descricoes = "".join(p.titulos[:1]), p.metas.get("description", [])
        exigir(TITULO[0] <= len(titulo) <= TITULO[1], f"titulo com {len(titulo)} caracteres")
        exigir(len(descricoes) == 1, f"{len(descricoes)} descricoes")
        for d in descricoes:
            exigir(DESCRICAO[0] <= len(d) <= DESCRICAO[1], f"descricao com {len(d)} caracteres")
        exigir(canonicos == [url], f"canonical {canonicos}, esperado {url}")
        exigir(p.metas.get("og:url", [url]) == [url], f"og:url {p.metas.get('og:url')}")
        # Sem twitter:image, o X usa a og:image.
        for imagem in p.metas.get("og:image", ["(ausente)"]) + p.metas.get("twitter:image", []):
            exigir(imagem.startswith(SITE) and arquivo_da(imagem).is_file(), f"imagem de compartilhamento: {imagem}")

    idiomas = {l["hreflang"]: l["href"] for l in p.links if l.get("rel") == "alternate" and "hreflang" in l}
    if idiomas:
        exigir(url in idiomas.values(), "hreflang sem a propria pagina")
        for destino in set(idiomas.values()):
            outro = paginas.get(destino)
            volta = {l["hreflang"]: l["href"] for l in outro.links if "hreflang" in l} if outro else None
            exigir(volta == idiomas, f"hreflang sem reciproca em {destino}")

    for href in p.ancoras:
        alvo = urljoin(url, href)
        partes = urlsplit(alvo)
        if not alvo.startswith(SITE):
            continue
        arquivo = arquivo_da(alvo)
        exigir(arquivo.is_file(), f"link quebrado: {href}")
        # "?lang=pt" desfaz a escolha de ingles salva no aparelho.
        if indexavel and arquivo.name == "index.html" and partes.query != "lang=pt":
            exigir(not partes.query, f"link interno com parametro: {href}")
        destino = paginas.get(SITE + partes.path.lstrip("/"))
        if partes.fragment and destino:
            # "#p-<prato>" abre a ficha por JavaScript: vale se a lista do cardapio tem o prato.
            prato = partes.fragment.startswith("p-")
            existe = f"#{partes.fragment}" in destino.ancoras if prato else unquote(partes.fragment) in destino.ids
            exigir(existe, f"ancora inexistente: {href}")

    for i in p.imagens:
        nome = i.get("src", "").split("?")[0]
        exigir("alt" in i, f"imagem sem alt: {nome}")
        exigir("width" in i and "height" in i, f"imagem sem width/height: {nome}")

    for bloco in p.ld:
        try:
            dado = json.loads(bloco)
        except ValueError as e:
            erros.append(f"JSON-LD invalido: {e}")
            continue
        for item in objetos_ld(dado):
            tipos = como_lista(item.get("@type", []))
            if "BreadcrumbList" in tipos:
                fim = item["itemListElement"][-1].get("item", url)
                exigir(fim == url, f"trilha termina em {fim}")
            if any(isinstance(t, str) and t.endswith("Event") for t in tipos):
                erros.extend(conferir_ofertas(item))
            if "VideoObject" in tipos:
                data = data_iso(item.get("uploadDate"))
                exigir(data is not None and data.tzinfo is not None,
                       "Informe a data, a hora e o fuso da publicação do vídeo em uploadDate.")
    return erros


def main() -> int:
    paginas = {}
    for arquivo in sorted(RAIZ.rglob("*.html")):
        relativo = arquivo.relative_to(RAIZ)
        # Fora: ferramentas, 404 (sem endereco proprio) e arquivos de verificacao do Google.
        if FORA.intersection(relativo.parts) or arquivo.name != "index.html":
            continue
        paginas[SITE + relativo.as_posix().removesuffix("index.html")] = ler(arquivo)

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sitemap = [e.text.strip() for e in ET.parse(RAIZ / "sitemap.xml").iterfind(".//s:loc", ns)]
    erros = {url: conferir_pagina(url, p, paginas, set(sitemap)) for url, p in paginas.items()}
    erros["sitemap.xml"] = [f"endereco sem pagina: {u}" for u in sitemap if u not in paginas]
    erros["sitemap.xml"] += [f"endereco repetido: {u}" for u in {u for u in sitemap if sitemap.count(u) > 1}]
    llms = re.findall(r"\]\((https://www\.sirfisher\.com\.br/[^)]*)\)", (RAIZ / "llms.txt").read_text(encoding="utf-8"))
    erros["llms.txt"] = [f"endereco sem pagina: {u}" for u in llms if u not in paginas]
    for campo, valor in (("titulo", lambda p: p.titulos), ("descricao", lambda p: p.metas.get("description", []))):
        vistos = {}
        for url, p in paginas.items():
            for texto in valor(p):
                if texto in vistos:
                    erros[url].append(f"{campo} igual ao de {vistos[texto]}")
                vistos.setdefault(texto, url)

    total = 0
    for onde, lista in erros.items():
        for e in dict.fromkeys(lista):
            print(f"{onde.replace(SITE, '/')}: {e}", file=sys.stderr)
            total += 1
    hoje = datetime.now(FORTALEZA).date().isoformat()
    for url, p in paginas.items():
        for prazo in sorted({d for d in p.prazos if d < hoje}):
            print(f"aviso: {url.replace(SITE, '/')}: trecho com prazo ate {prazo} ja venceu e pode sair do HTML")
    if total:
        return 1
    print(f"SEO das paginas em dia: {len(paginas)} paginas, {len(sitemap)} no sitemap.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
