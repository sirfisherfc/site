"""Escreve pratos do cardapio (foto, descricao, porcao e preco) em outras paginas.

A fonte e cardapio/dados/cardapio.json: quando um preco muda la, as paginas que
citam o prato mudam junto no proximo commit. O script reescreve o que esta entre

    <!-- pratos:inicio estilo=cartoes secao="Camarão" ids=newcastle,caldo-de-peixe -->
    <!-- pratos:fim -->

  estilo=cartoes  foto grande (.menu, o mesmo cartao do almoco executivo)
  estilo=lista    linha com foto pequena (.pratos)

e, se a pagina tiver os marcadores abaixo, o Menu (JSON-LD) com as mesmas secoes:

    <!-- pratos-ld:inicio nome="Peixes e frutos do mar do Sir Fisher" -->
    <!-- pratos-ld:fim -->

Nas paginas de en/, nome e descricao vem do dicionario do cardapio em ingles
(localizar_snapshot.cjs) e os links vao para en/menu/.

Prato retirado do cardapio ou indisponivel sai da pagina, com um aviso. Os
precos escritos a mao no resto da pagina (texto e FAQ) sao conferidos: cada
"R$ 47" precisa ser preco atual de algum prato do cardapio ou do almoco
executivo; se nao for, o script para e diz qual trecho corrigir.

Uso:
  python tools/cardapio/pratos.py              # reescreve o que estiver diferente
  python tools/cardapio/pratos.py --verificar  # so confere (CI)
  python tools/cardapio/pratos.py --listar     # reescreve e lista os arquivos (pre-commit)
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
FORA = {"tools", "_materiais", "Fotos", "node_modules", ".git", ".github", ".githooks"}
SITE = "https://www.sirfisher.com.br/"
IMG = RAIZ / "assets" / "img"

LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
BLOCO = re.compile(
    r'(?P<ind>[ \t]*)<!-- pratos:inicio estilo=(?P<estilo>cartoes|lista)(?: secao="(?P<secao>[^"]*)")? '
    r"ids=(?P<ids>[a-z0-9,-]+) -->(?P<corpo>.*?)<!-- pratos:fim -->", re.S)
BLOCO_LD = re.compile(
    r'(?P<ind>[ \t]*)<!-- pratos-ld:inicio nome="(?P<nome>[^"]*)" -->(?P<corpo>.*?)<!-- pratos-ld:fim -->', re.S)
PRECO = re.compile(r"R\$(?:\s|&nbsp;)*(\d+(?:[,.]\d\d)?)(?!\d)")

# O nome do cardapio usa travessao; fora dele, fica por extenso.
NOMES = {"sir-fisher-fish-n-chips": "Fish and chips Sir Fisher", "london-fish-n-chips": "Fish and chips London"}
NOMES_EN = {"sir-fisher-fish-n-chips": "Sir Fisher fish and chips", "london-fish-n-chips": "London fish and chips"}
# A foto mostra um copo; o texto alternativo do cardapio diz cumbuca.
ALTS = {"caldo-de-peixe": "Caldo de peixe cremoso, com cheiro-verde, servido em copo"}
# O dicionario em ingles usa so o nome do prato como texto alternativo.
ALTS_EN = {
    "sir-fisher-fish-n-chips": "Panko-breaded fish fillets and chips on a board with a small Union Jack",
    "london-fish-n-chips": "Beer-battered fish served with chips",
    "fisher-burger": "Fisher Burger: breaded fish in a brioche bun",
}

LARGURAS = (240, 340, 440, 480, 660, 800, 1200)
TAMANHOS = {
    "cartoes": "(min-width:1184px) 360px, (min-width:1000px) calc((100vw - 104px) / 3), "
               "(min-width:700px) calc((100vw - 84px) / 2), (max-width:460px) calc(100vw - 44px), 416px",
    "lista": "96px",
}


def produtos() -> dict[str, dict]:
    dados = json.loads((RAIZ / "cardapio" / "dados" / "cardapio.json").read_text(encoding="utf-8"))
    return {p["id"]: p for p in dados["produtos"]}


def produtos_en() -> dict[str, dict]:
    """O mesmo cardapio, com nome, descricao e porcao em ingles."""
    fonte = (RAIZ / "cardapio" / "dados" / "cardapio.json").read_text(encoding="utf-8")
    saida = subprocess.run(["node", str(Path(__file__).with_name("localizar_snapshot.cjs"))], input=fonte,
                           encoding="utf-8", stdout=subprocess.PIPE, check=True).stdout
    return {p["id"]: p for p in json.loads(saida)["dados"]["produtos"]}


def dinheiro(centavos: int, en: bool = False) -> str:
    """4500 -> R$ 45 (espaco que nao quebra); 4550 -> R$ 45,50 (R$ 45.50 em ingles)."""
    reais, resto = divmod(centavos, 100)
    return f"R$\u00a0{reais}" + (f"{'.' if en else ','}{resto:02d}" if resto else "")


def nome(p: dict, en: bool = False) -> str:
    return (NOMES_EN if en else NOMES).get(p["id"], p["nome"])


def descricao(p: dict, en: bool = False) -> str:
    """Descricao do cardapio, com o que acompanha e a porcao."""
    texto = p.get("descricao") or ("" if en else p.get("detalhe")) or ""
    if p.get("descritor") and texto:
        texto = p["descritor"][0].upper() + p["descritor"][1:] + ", " + texto[0].lower() + texto[1:]
    # Os acompanhamentos ainda nao tem traducao no dicionario do cardapio.
    if p["categoria"] == "para-dividir" and p.get("inclui") and not en:
        itens = [i[0].lower() + i[1:] for i in p["inclui"]]
        texto += " Acompanha " + ", ".join(itens[:-1]) + " e " + itens[-1] + "."
    porcao = (p.get("porcao") or {}).get("texto")
    if porcao:
        texto += " " + porcao.replace(" / ", ", ") + "."
    return texto.strip()


def versao(arquivo: Path) -> str:
    """Mesmo hash do tools/cache/versionar_assets.py para imagens."""
    return hashlib.sha256(arquivo.read_bytes()).hexdigest()[:10]


def candidatas(base: str, ext: str, estilo: str) -> list[int]:
    existentes = [w for w in LARGURAS if (IMG / f"{base}-{w}.{ext}").is_file()]
    if estilo == "lista":
        # 96 px em telas de densidade ate 3.
        pequenas = [w for w in existentes if w <= 480]
        return pequenas or existentes[:1]
    return [w for w in existentes if w >= 440] or existentes


def figura(p: dict, estilo: str, prefixo: str, ind: str, en: bool = False) -> list[str]:
    foto = p.get("foto")
    if not foto or not foto.get("base"):
        return []
    base = foto["base"]

    def endereco(w: int, ext: str) -> str:
        return f"{prefixo}assets/img/{base}-{w}.{ext}?v={versao(IMG / f'{base}-{w}.{ext}')}"

    linhas = [f"{ind}<picture>"]
    for ext in ("avif", "webp"):
        conjunto = ", ".join(f"{endereco(w, ext)} {w}w" for w in candidatas(base, ext, estilo))
        linhas.append(f'{ind}  <source type="image/{ext}" srcset="{conjunto}" sizes="{TAMANHOS[estilo]}" />')
    largura = candidatas(base, "jpg", estilo)[0]
    classe = ' class="menu__img"' if estilo == "cartoes" else ""
    medida = (440, 342) if estilo == "cartoes" else (96, 96)
    alt = html.escape((ALTS_EN if en else ALTS).get(p["id"], foto["alt"]), quote=True)
    linhas.append(f'{ind}  <img{classe} src="{endereco(largura, "jpg")}" alt="{alt}" '
                  f'width="{medida[0]}" height="{medida[1]}" loading="lazy" decoding="async" />')
    return linhas + [f"{ind}</picture>"]


def renderizar(itens: list[dict], estilo: str, prefixo: str, en: bool = False) -> list[str]:
    texto = lambda s: html.escape(s, quote=False)
    linhas = ['<div class="menu">' if estilo == "cartoes" else '<ul class="pratos">']
    for p in itens:
        link = (f'<a href="{prefixo}{"en/menu" if en else "cardapio"}/#p-{p["id"]}" data-evt="click_menu" '
                f'data-position="pratos">{texto(nome(p, en))}</a>')
        preco = dinheiro(p["preco"]["centavos"], en).replace("\u00a0", "&nbsp;")
        if estilo == "cartoes":
            linhas += ['  <article class="menu__item">'] + figura(p, estilo, prefixo, "    ", en) + [
                '    <div class="menu__body">',
                f'      <h3 class="menu__name">{link}</h3>',
                f'      <span class="menu__price">{preco}</span>',
                f'      <p class="menu__desc">{texto(descricao(p, en))}</p>',
                "    </div>", "  </article>"]
        else:
            linhas += ['  <li class="prato">'] + figura(p, estilo, prefixo, "    ", en) + [
                f'    <h3 class="prato__nome">{link}</h3>',
                f'    <span class="prato__preco">{preco}</span>',
                f'    <p class="prato__desc">{texto(descricao(p, en))}</p>',
                "  </li>"]
    return linhas + ["</div>" if estilo == "cartoes" else "</ul>"]


def menu_ld(titulo: str, url: str, secoes: list[tuple[str, list[dict]]], en: bool = False) -> dict:
    def item(p: dict) -> dict:
        saida = {"@type": "MenuItem", "name": nome(p, en), "description": descricao(p, en)}
        base = (p.get("foto") or {}).get("base")
        if base:
            maior = [w for w in LARGURAS if (IMG / f"{base}-{w}.jpg").is_file()][-1]
            saida["image"] = f"{SITE}assets/img/{base}-{maior}.jpg"
        saida["offers"] = {"@type": "Offer", "price": f'{p["preco"]["centavos"] / 100:.2f}', "priceCurrency": "BRL"}
        return saida

    return {"@context": "https://schema.org", "@type": "Menu", "@id": url + "#pratos", "name": titulo,
            "inLanguage": "en" if en else "pt-BR", "url": url,
            "hasMenuSection": [{"@type": "MenuSection", "name": s, "hasMenuItem": [item(p) for p in itens]}
                               for s, itens in secoes]}


def precos_validos(cardapio: dict[str, dict]) -> set[int]:
    """Precos do cardapio e do almoco executivo, em centavos."""
    validos = {p["preco"]["centavos"] for p in cardapio.values() if p["preco"].get("centavos")}
    almoco = (RAIZ / "almoco-executivo" / "index.html").read_text(encoding="utf-8")
    for bloco in LD.findall(almoco):
        dado = json.loads(bloco)
        if dado.get("@type") == "Menu":
            for item in dado["hasMenuSection"]["hasMenuItem"]:
                validos.add(round(float(str(item["offers"]["price"])) * 100))
    return validos


def processar(caminho: str, pagina: str, cardapio: dict[str, dict], validos: set[int]) -> tuple[str, list[str], list[str]]:
    """Devolve (pagina reescrita, avisos, erros)."""
    if "<!-- pratos" not in pagina:
        return pagina, [], []
    avisos, erros, secoes = [], [], []
    nl = "\r\n" if "\r\n" in pagina else "\n"
    prefixo = "../" * caminho.count("/") or "./"
    en = caminho.startswith("en/")

    def bloco(m: re.Match) -> str:
        itens = []
        for i in m["ids"].split(","):
            p = cardapio.get(i)
            if not p or p.get("disponivel") is False or not p["preco"].get("centavos"):
                avisos.append(f"{i} saiu do cardapio ou esta sem preco; retirado da pagina")
            else:
                itens.append(p)
        if not itens:
            erros.append(f"nenhum prato disponivel em ids={m['ids']}")
            return m.group(0)
        if m["secao"]:
            secoes.append((m["secao"], itens))
        corpo = "".join(m["ind"] + linha + nl for linha in renderizar(itens, m["estilo"], prefixo, en))
        return m.group(0)[: m.start("corpo") - m.start()] + nl + corpo + m["ind"] + "<!-- pratos:fim -->"

    novo, n = BLOCO.subn(bloco, pagina)
    if n != pagina.count("<!-- pratos:inicio"):
        erros.append("marcador pratos:inicio fora do formato esperado")

    def bloco_ld(m: re.Match) -> str:
        url = SITE + caminho.removesuffix("index.html")
        dado = json.dumps(menu_ld(m["nome"], url, secoes, en), ensure_ascii=False, indent=2)
        corpo = "".join(m["ind"] + linha + nl for linha in
                        ['<script type="application/ld+json">', *dado.split("\n"), "</script>"])
        return m.group(0)[: m.start("corpo") - m.start()] + nl + corpo + m["ind"] + "<!-- pratos-ld:fim -->"

    novo = BLOCO_LD.sub(bloco_ld, novo)
    escrito_a_mao = BLOCO_LD.sub("", BLOCO.sub("", novo))
    for m in PRECO.finditer(escrito_a_mao):
        if round(float(m.group(1).replace(",", ".")) * 100) not in validos:
            trecho = " ".join(re.sub(r"<[^>]+>", " ", escrito_a_mao[max(0, m.start() - 60): m.end() + 10]).split())
            erros.append(f'preco fora do cardapio atual: "...{trecho}"')
    return novo, avisos, erros


def main() -> int:
    parser = argparse.ArgumentParser(description="Pratos do cardapio escritos em outras paginas.")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--verificar", action="store_true")
    modo.add_argument("--listar", action="store_true")
    args = parser.parse_args()

    cardapio = produtos()
    validos = precos_validos(cardapio)
    ingles = None
    erros, alterados = [], []
    for arquivo in sorted(p for p in RAIZ.rglob("*.html") if not FORA.intersection(p.relative_to(RAIZ).parts)):
        with open(arquivo, encoding="utf-8", newline="") as f:
            atual = f.read()
        caminho = arquivo.relative_to(RAIZ).as_posix()
        if caminho.startswith("en/") and "<!-- pratos" in atual and ingles is None:
            ingles = produtos_en()
        novo, avisos, problemas = processar(caminho, atual, ingles if caminho.startswith("en/") else cardapio, validos)
        for a in avisos:
            print(f"aviso: {caminho}: {a}", file=sys.stderr)
        erros += [f"{caminho}: {p}" for p in problemas]
        if not problemas and novo != atual:
            alterados.append((arquivo, caminho, novo))
    for e in erros:
        print("erro: " + e, file=sys.stderr)
    if erros:
        return 1
    if args.verificar:
        if alterados:
            print("Pratos diferentes do cardapio em:\n  " + "\n  ".join(c for _, c, _ in alterados)
                  + "\nRode: python tools/cardapio/pratos.py", file=sys.stderr)
            return 1
        print("Pratos em dia com o cardapio.")
        return 0
    for arquivo, caminho, novo in alterados:
        with open(arquivo, "w", encoding="utf-8", newline="") as f:
            f.write(novo)
        print(caminho if args.listar else f"atualizado: {caminho}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
