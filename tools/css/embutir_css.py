#!/usr/bin/env python3
"""Embute o CSS dentro do HTML, minificado, nas paginas que recebem mais gente.

A home e a porta de entrada do QR Code; o por do sol recebe a maior parte das
visitas que vem do Google, quase sempre num celular que nunca abriu o site. Com
o CSS dentro do HTML, a primeira pintura nao espera mais dois arquivos.

Os arquivos de origem continuam em assets/css/, e as outras paginas os carregam
por <link>. Para incluir uma pagina, ponha nela <style id="css-embutido"></style>
no lugar dos <link> e acrescente-a em PAGINAS. Depois de editar um CSS de
origem, rode (o pre-commit tambem roda):

    python tools/css/embutir_css.py             # regrava os blocos
    python tools/css/embutir_css.py --verificar # falha se algum estiver velho
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CSS = RAIZ / "assets" / "css"
PAGINAS = {
    RAIZ / "index.html": (CSS / "style.css", CSS / "desktop.css"),
    RAIZ / "por-do-sol" / "index.html": (CSS / "style.css", CSS / "por-do-sol.css"),
}
BLOCO = re.compile(r'(<style id="css-embutido">)(.*?)(</style>)', re.S)


def minificar(css: str, pagina: Path) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};,>])\s*", r"\1", css)
    css = css.replace(";}", "}")
    # O CSS mora em assets/css/; embutido, os caminhos partem da pagina.
    raiz = "../" * (len(pagina.relative_to(RAIZ).parts) - 1) or "./"
    css = css.replace('url("../', f'url("{raiz}assets/')
    return css.strip()


def gerar(pagina: Path, ler=lambda p: p.read_text(encoding="utf-8")) -> str:
    return "".join(minificar(ler(p), pagina) for p in PAGINAS[pagina])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verificar", action="store_true", help="So confere se o bloco embutido esta atualizado.")
    args = parser.parse_args()

    falhas = 0
    for pagina in PAGINAS:
        nome = pagina.relative_to(RAIZ).as_posix()
        with open(pagina, encoding="utf-8", newline="") as f:
            html = f.read()
        achado = BLOCO.search(html)
        if not achado:
            print(f'{nome} sem <style id="css-embutido">.', file=sys.stderr)
            falhas += 1
            continue
        css = gerar(pagina)
        if achado.group(2) == css:
            print(f"{nome}: CSS embutido em dia.")
        elif args.verificar:
            print(f"{nome}: CSS embutido velho. Rode python tools/css/embutir_css.py", file=sys.stderr)
            falhas += 1
        else:
            with open(pagina, "w", encoding="utf-8", newline="") as f:
                f.write(html[: achado.start(2)] + css + html[achado.end(2):])
            print(f"{nome}: CSS embutido regravado ({len(css)} bytes).")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
