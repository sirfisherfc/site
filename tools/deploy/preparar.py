"""Prepara o conteúdo estático que pode ser publicado no Cloudflare Pages."""

import argparse
from pathlib import Path
import shutil
import subprocess


RAIZ = Path(__file__).resolve().parents[2]
ARQUIVOS_PUBLICOS = {
    "404.html",
    "_headers",
    "apple-touch-icon.png",  # Endereço que o iPhone procura sem precisar de link.
    "ed1696d31429991f6623a6aca21321e9.txt",  # Chave pública do IndexNow.
    "favicon.ico",
    "index.html",
    "llms.txt",
    "robots.txt",
    "sitemap.xml",
}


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
        alvo = destino / arquivo
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origem, alvo)
    print(f"{len(publicos)} arquivos públicos preparados em {destino}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    preparar(parser.parse_args().destino.resolve())
