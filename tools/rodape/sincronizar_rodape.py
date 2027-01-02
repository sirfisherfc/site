"""Escreve o rodape comum das paginas do site a partir de uma lista so.

Endereco, telefone e horarios vem do bloco Restaurant (JSON-LD) da home em
portugues; os links vem de GRUPOS, abaixo. O script reescreve o que esta entre

    <!-- rodape:inicio idioma=pt -->             (ou idioma=en)
    <!-- rodape:inicio idioma=pt contador -->    (home: com o contador de visitas)
    <!-- rodape:fim -->

Para mudar o horario ou o endereco, edite o JSON-LD da home. Para incluir uma
pagina no rodape, edite GRUPOS. O visual fica em style.css, entre
/* rodape:inicio */ e /* rodape:fim */; o script copia esse trecho para
eventos.css, que nao carrega o style.css. O cardapio tem rodape proprio.

Uso:
  python tools/rodape/sincronizar_rodape.py              # reescreve o que estiver diferente
  python tools/rodape/sincronizar_rodape.py --verificar  # so confere (CI)
  python tools/rodape/sincronizar_rodape.py --listar     # reescreve e lista os arquivos (pre-commit)
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
FORA = {"tools", "_materiais", "Fotos", "node_modules", ".git", ".github", ".githooks"}
LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
MARCAS = re.compile(
    r"(?P<ind>[ \t]*)<!-- rodape:inicio idioma=(?P<idioma>pt|en)(?P<contador> contador)? -->"
    r"(?P<corpo>.*?)<!-- rodape:fim -->", re.S)

CSS = re.compile(r"/\* rodape:inicio \*/(.*?)/\* rodape:fim \*/", re.S)
CSS_FONTE, CSS_COPIAS = "assets/css/style.css", ("assets/css/eventos.css",)

WHATSAPP = "https://api.whatsapp.com/send?phone={fone}"
INSTAGRAM = "https://www.instagram.com/sirfisherfc"
# As reservas so reconhecem algumas posicoes de botao (sf_cta); "conteudo" e a generica.
RESERVAR_EN = "https://reservas.sirfisher.com.br/?lang=en&sf_cta=conteudo"
MAPA = "https://maps.google.com/?cid=11176340545794629736"
VAGA = "vagas/auxiliar-de-cozinha/"

# Pagina em portugues -> versao em ingles. Quem nao esta aqui leva a home.
TRADUCAO = {"": "en/", "fish-and-chips/": "en/fish-and-chips/", "cardapio/": "en/menu/"}

# (texto, destino, evento de clique). Destino sem https:// e caminho do site.
GRUPOS = {
    "pt": [
        ("Comer e beber", [
            ("Cardápio", "cardapio/", "click_menu"),
            ("Almoço executivo", "almoco-executivo/", None),
            ("Frutos do mar", "frutos-do-mar/", None),
            ("Fish and chips", "fish-and-chips/", None),
        ]),
        ("Sua visita", [
            ("Reservas", "reservas/", None),
            ("Como chegar", "como-chegar/", None),
            ("Eventos e grupos", "eventos/", "click_eventos"),
            ("Sobre o Sir Fisher", "sobre/", None),
        ]),
        ("Beira-Mar", [
            ("Pôr do sol hoje", "por-do-sol/", None),
            ("Jardim Japonês", "jardim-japones/", None),
            ("Guia da Beira-Mar", "guia/beira-mar/", None),
        ]),
        ("Mais", [
            ("Trabalhe conosco", VAGA, None),
            ("Instagram", INSTAGRAM, "click_instagram"),
            ("English", "TRADUCAO", None),
            ("Aviso de privacidade", "privacidade/", None),
        ]),
    ],
    "en": [
        ("Food and drink", [
            ("Menu", "en/menu/", "click_menu"),
            ("Fish and chips", "en/fish-and-chips/", None),
        ]),
        ("Your visit", [
            ("Book a table", RESERVAR_EN, "click_reservation"),
            ("Map and directions", MAPA, "click_maps"),
        ]),
        ("In Portuguese", [
            ("Sunset today", "por-do-sol/", None),
            ("Japanese Garden", "jardim-japones/", None),
            ("Beira-Mar guide", "guia/beira-mar/", None),
            ("Weekday set lunch", "almoco-executivo/", None),
        ]),
        ("More", [
            ("Join our team (in Portuguese)", VAGA, None),
            ("Instagram", INSTAGRAM, "click_instagram"),
            ("Português", "TRADUCAO", None),
            ("Privacy notice (in Portuguese)", "privacidade/", None),
        ]),
    ],
}

TEXTOS = {
    "pt": {
        "casa": "", "lema": "Restaurante na Beira-Mar de Fortaleza", "pais": "",
        "nav": "Páginas do site", "fechado": "Fechado em 24 e 25 de dezembro",
        "dias": ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"],
        "ate": "{} a {}", "e": "{} e {}", "faixa": "{dias}: {abre} às {fecha}",
    },
    "en": {
        "casa": "en/", "lema": "Restaurant on the Fortaleza seafront", "pais": ", Brazil",
        "nav": "Site pages", "fechado": "Closed on 24 and 25 December",
        "dias": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
        "ate": "{} to {}", "e": "{} and {}", "faixa": "{dias}: {abre} to {fecha}",
    },
}
SEMANA = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
POSICAO = "rodape_site"


def restaurante() -> dict:
    """Bloco Restaurant da home em portugues, a fonte dos dados da casa."""
    pagina = (RAIZ / "index.html").read_text(encoding="utf-8")
    for bloco in LD.findall(pagina):
        dado = json.loads(bloco)
        if isinstance(dado, dict) and dado.get("@type") == "Restaurant":
            return dado
    raise SystemExit("erro: index.html sem o bloco Restaurant (JSON-LD)")


def hora(valor: str, idioma: str) -> str:
    """09:00 -> 9h / 9 am; 22:15 -> 22h15 / 10:15 pm."""
    h, m = (int(p) for p in valor.split(":")[:2])
    if idioma == "pt":
        return f"{h}h{m:02d}" if m else f"{h}h"
    minutos = f":{m:02d}" if m else ""
    return f"{h % 12 or 12}{minutos} {'am' if h < 12 else 'pm'}"


def dias(nomes: list[str], idioma: str) -> str:
    """Lista de dias do schema.org -> 'Domingo a quinta', 'Sexta e sabado'."""
    indices = sorted(SEMANA.index(n) for n in nomes)
    if indices != list(range(indices[0], indices[-1] + 1)):
        raise SystemExit("erro: dias de funcionamento nao consecutivos: " + ", ".join(nomes))
    t = TEXTOS[idioma]
    primeiro, ultimo = t["dias"][indices[0]], t["dias"][indices[-1]]
    if len(indices) == 1:
        texto = primeiro
    else:
        texto = t["e" if len(indices) == 2 else "ate"].format(primeiro, ultimo)
    return texto[0].upper() + texto[1:]


def telefone(e164: str, idioma: str) -> str:
    """+5585988544274 -> (85) 98854-4274 / +55 85 98854-4274."""
    numero = re.fullmatch(r"\+55(\d\d)(\d{5})(\d{4})", e164)
    if not numero:
        raise SystemExit("erro: telefone fora do formato +55DDNNNNNNNNN")
    ddd, a, b = numero.groups()
    return f"({ddd}) {a}-{b}" if idioma == "pt" else f"+55 {ddd} {a}-{b}"


def prefixo(nome: str) -> str:
    """Caminho relativo da pasta da pagina ate a raiz. O 404 responde em qualquer
    endereco, entao usa caminhos a partir da raiz."""
    if nome == "404.html":
        return "/"
    niveis = nome.count("/")
    return "../" * niveis or "./"


def ancora(texto: str, destino: str, evento: str | None, nome: str, idioma: str) -> str:
    pagina = nome[: -len("index.html")] if nome.endswith("index.html") else nome
    atributos = []
    if destino == "TRADUCAO":
        if idioma == "pt":
            destino = TRADUCAO.get(pagina, "en/")
            atributos.append('hreflang="en" lang="en"')
        else:
            destino = {v: k for k, v in TRADUCAO.items()}.get(pagina, "")
            atributos.append('hreflang="pt-BR" lang="pt-BR"')
    elif idioma == "en" and not destino.startswith(("https://", "en/")):
        atributos.append('hreflang="pt-BR"')
    if destino.startswith("https://"):
        href = destino
        atributos.append('target="_blank" rel="noopener"')
    else:
        href = prefixo(nome) + destino
        if destino == pagina:
            atributos.append('aria-current="page"')
    if evento:
        posicao = "conteudo" if evento == "click_reservation" else POSICAO
        atributos.append(f'data-evt="{evento}" data-position="{posicao}"')
    return f'<a href="{html.escape(href)}"{"".join(" " + a for a in atributos)}>{html.escape(texto, quote=False)}</a>'


def renderizar(nome: str, idioma: str, contador: bool, casa: dict) -> list[str]:
    """Linhas do rodape, sem a indentacao da pagina."""
    t = TEXTOS[idioma]
    end = casa["address"]
    pagina = nome[: -len("index.html")] if nome.endswith("index.html") else nome
    fone = casa["telephone"]
    whatsapp = ancora(telefone(fone, idioma), WHATSAPP.format(fone=fone.lstrip("+")), "click_whatsapp", nome, idioma)
    marca = "Sir Fisher" if pagina == t["casa"] else f'<a href="{prefixo(nome)}{t["casa"]}">Sir Fisher</a>'
    horarios = [
        t["faixa"].format(dias=dias(f["dayOfWeek"], idioma), abre=hora(f["opens"], idioma), fecha=hora(f["closes"], idioma))
        for f in casa["openingHoursSpecification"]
    ] + [t["fechado"]]
    linhas = [
        '<footer class="foot">',
        '  <div class="foot__flag" aria-hidden="true"></div>',
        '  <div class="foot__grade">',
        '    <div class="foot__casa">',
        f'      <p class="foot__brand">{marca}</p>',
        f'      <p class="foot__lema">{t["lema"]}</p>',
        "      <address>",
        f'        {end["streetAddress"]}, Meireles<br />',
        f'        {end["addressLocality"]} - {end["addressRegion"]}, {end["postalCode"]}{t["pais"]}<br />',
        f"        WhatsApp {whatsapp}",
        "      </address>",
        f'      <p class="foot__horas">{"<br />".join(horarios)}</p>',
        "    </div>",
        f'    <nav class="foot__nav" aria-label="{t["nav"]}">',
    ]
    for titulo, links in GRUPOS[idioma]:
        linhas += ["      <div>", f"        <p>{html.escape(titulo, quote=False)}</p>", "        <ul>"]
        linhas += [f"          <li>{ancora(texto, destino, evento, nome, idioma)}</li>" for texto, destino, evento in links]
        linhas += ["        </ul>", "      </div>"]
    linhas += ["    </nav>", "  </div>"]
    if contador:
        linhas.append('  <p class="foot__counter" data-site-visits hidden></p>')
    return linhas + ["</footer>"]


def processar(nome: str, pagina: str, casa: dict) -> tuple[str, str | None]:
    """Devolve (pagina reescrita, erro)."""
    marcas = list(MARCAS.finditer(pagina))
    if not marcas:
        return pagina, ("marcador de rodape incompleto" if "rodape:inicio" in pagina else None)
    if len(marcas) > 1:
        return pagina, "mais de um par de marcadores de rodape"
    nl = "\r\n" if "\r\n" in pagina else "\n"
    m = marcas[0]
    corpo = nl + "".join(m["ind"] + linha + nl for linha in renderizar(nome, m["idioma"], bool(m["contador"]), casa)) + m["ind"]
    return pagina[: m.start("corpo")] + corpo + pagina[m.end("corpo"):], None


def ler(caminho: Path) -> str:
    with open(caminho, encoding="utf-8", newline="") as f:
        return f.read()


def css_copiado(fonte: str, copia: str) -> str:
    """Folha com o trecho do rodape igual ao da folha principal."""
    trecho, alvo = CSS.search(fonte), CSS.search(copia)
    if not trecho or not alvo:
        raise SystemExit("erro: marcadores /* rodape:inicio */ e /* rodape:fim */ ausentes no CSS")
    nl = "\r\n" if "\r\n" in copia else "\n"
    texto = trecho.group(1).replace("\r\n", "\n").replace("\n", nl)
    return copia[: alvo.start(1)] + texto + copia[alvo.end(1):]


def destinos_ausentes() -> list[str]:
    """Caminhos de GRUPOS e TRADUCAO que nao existem no site."""
    caminhos = {d for grupos in GRUPOS.values() for _, links in grupos for _, d, _ in links}
    caminhos |= set(TRADUCAO) | set(TRADUCAO.values())
    return sorted(c for c in caminhos if c != "TRADUCAO" and not c.startswith("https://")
                  and not (RAIZ / c / "index.html").is_file())


def main() -> int:
    parser = argparse.ArgumentParser(description="Rodape comum das paginas do site.")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--verificar", action="store_true")
    modo.add_argument("--listar", action="store_true")
    args = parser.parse_args()

    casa = restaurante()
    erros = [f"o rodape aponta para {c}, que nao existe" for c in destinos_ausentes()]
    alterados = []
    for caminho in sorted(p for p in RAIZ.rglob("*.html") if not FORA.intersection(p.relative_to(RAIZ).parts)):
        atual = ler(caminho)
        nome = caminho.relative_to(RAIZ).as_posix()
        novo, erro = processar(nome, atual, casa)
        if erro:
            erros.append(f"{nome}: {erro}")
        elif novo != atual:
            alterados.append((caminho, nome, novo))
    fonte = ler(RAIZ / CSS_FONTE)
    for nome in CSS_COPIAS:
        atual = ler(RAIZ / nome)
        novo = css_copiado(fonte, atual)
        if novo != atual:
            alterados.append((RAIZ / nome, nome, novo))
    for e in erros:
        print("erro: " + e, file=sys.stderr)
    if erros:
        return 1
    if args.verificar:
        if alterados:
            print("Rodape diferente do gerado em:\n  " + "\n  ".join(n for _, n, _ in alterados)
                  + "\nRode: python tools/rodape/sincronizar_rodape.py", file=sys.stderr)
            return 1
        print("Rodape em dia.")
        return 0
    for caminho, nome, novo in alterados:
        with open(caminho, "w", encoding="utf-8", newline="") as f:
            f.write(novo)
        print(nome if args.listar else f"atualizado: {nome}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
