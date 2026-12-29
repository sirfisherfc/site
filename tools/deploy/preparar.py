"""Prepara o conteúdo estático que pode ser publicado no Cloudflare Pages."""

import argparse
from html import unescape
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import parse_qs, urlsplit


RAIZ = Path(__file__).resolve().parents[2]
WHATSAPP = "5585988544274"
CELULAR = re.compile(
    r"(?<!\w)(?:(?:\+?55[ .-]?)?(?:\(\d{2}\)|\d{2})[ .-]?)?"
    r"9[ .-]?\d{4}[ .\u2010\u2011-]?\d{4}(?!\w)"
)
ARQUIVOS_PUBLICOS = {
    "404.html",
    "_headers",
    "_redirects",
    "apple-touch-icon.png",  # Endereço que o iPhone procura sem precisar de link.
    "ed1696d31429991f6623a6aca21321e9.txt",  # Chave pública do IndexNow.
    "favicon.ico",
    "index.html",
    "llms.txt",
    "robots.txt",
    "sitemap.xml",
}


def conferir_atalhos(texto: str) -> None:
    """O agente do Instagram usa estes endereços para evitar digitar o número."""
    regras = [linha.split() for linha in texto.splitlines()
              if linha.strip() and not linha.lstrip().startswith("#")]
    for caminho in ("/whatsapp", "/whatsapp/"):
        destinos = [regra[1:] for regra in regras if regra[0] == caminho]
        if destinos != [[f"https://wa.me/{WHATSAPP}", "302"]]:
            raise ValueError(f"_redirects precisa de uma regra 302 única para {caminho} e o WhatsApp oficial.")


def conferir_contatos(arquivo: Path, texto: str) -> None:
    """Confere os links e, separadamente, os telefones exibidos no site."""
    texto = unescape(texto)
    for url in re.findall(r"""https?://(?:wa\.me/|api\.whatsapp\.com/send)[^"'<>\s]*""", texto, re.I):
        partes = urlsplit(url)
        numeros = parse_qs(partes.query, keep_blank_values=True).get("phone", [])
        if partes.hostname == "wa.me":
            correto = partes.path == f"/{WHATSAPP}" and not numeros
        else:
            correto = numeros == [WHATSAPP]
        if not correto:
            raise ValueError(f"Confira o destino do link de WhatsApp em {arquivo}.")

    # Abrange o telefone do JSON-LD, o rodapé e os textos das perguntas frequentes.
    for telefone in CELULAR.findall(texto):
        if re.sub(r"\D", "", telefone) not in (WHATSAPP, WHATSAPP[2:], WHATSAPP[4:]):
            raise ValueError(f"Confira o número de celular em {arquivo}. O contato oficial é +{WHATSAPP}.")


def preparar(destino: Path) -> None:
    arquivos = {
        Path(nome)
        for nome in subprocess.check_output(["git", "ls-files", "-z"], cwd=RAIZ)
        .decode("utf-8")
        .split("\0")
        if nome
    }
    pastas = {"assets"} | {
        arquivo.parts[0]
        for arquivo in arquivos
        if len(arquivo.parts) > 1 and arquivo.name == "index.html"
        and not arquivo.parts[0].startswith((".", "_"))
        and arquivo.parts[0] != "tools"
    }
    publicos = {
        arquivo for arquivo in arquivos
        if (len(arquivo.parts) == 1 and arquivo.name in ARQUIVOS_PUBLICOS)
        or (len(arquivo.parts) > 1 and arquivo.parts[0] in pastas
            and not any(parte.startswith((".", "_")) for parte in arquivo.parts))
    }
    faltantes = ARQUIVOS_PUBLICOS - {str(arquivo) for arquivo in publicos}
    if faltantes:
        raise ValueError("Arquivos públicos ausentes: " + ", ".join(sorted(faltantes)))

    destino.mkdir(parents=True, exist_ok=True)
    if any(destino.iterdir()):
        raise ValueError("Use um diretório de saída vazio para a publicação.")
    for arquivo in sorted(publicos):
        origem = RAIZ / arquivo
        if origem.resolve() != origem or not origem.is_file():
            raise ValueError(f"Arquivo público inválido: {arquivo}")
        if arquivo == Path("_redirects"):
            conferir_atalhos(origem.read_text(encoding="utf-8"))
        elif arquivo.suffix in {".html", ".js", ".txt", ".json"}:
            conferir_contatos(arquivo, origem.read_text(encoding="utf-8"))
        alvo = destino / arquivo
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origem, alvo)
    print(f"{len(publicos)} arquivos públicos preparados em {destino}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    preparar(parser.parse_args().destino.resolve())
