#!/usr/bin/env python3
"""Confere no navegador que a CSP/Trusted Types nao quebraram nada.

Serve a copia local, abre cada pagina no Edge (Playwright) e verifica:
  - nenhuma violacao de CSP/Trusted Types e nenhum erro no console;
  - os scripts do site rodaram (contador chamado, pixel da OpenAI iniciado,
    cardapio montado);
  - depois de uma interacao, Google, Meta e OpenAI baixam o SDK e tentam
    enviar o evento.
Os envios (GA, Meta, OpenAI) e o contador sao interceptados e respondidos
localmente: o teste nao suja as metricas.

    tools/analytics/.venv/Scripts/python.exe tools/seguranca/testar_navegador.py
"""

from __future__ import annotations

import functools
import http.server
import os
import sys
import threading
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
PAGINAS = ["", "en/", "conheca/", "cardapio/", "almoco-executivo/", "como-chegar/", "fish-and-chips/",
           "en/fish-and-chips/", "guia/beira-mar/", "por-do-sol/", "reservas/", "reveillon/", "eventos/",
           "privacidade/", "frutos-do-mar/"]
# Nas vagas, só o GA4 mede a visita e o clique para abrir o e-mail.
VAGAS = {p.parent.relative_to(RAIZ).as_posix() + "/" for p in (RAIZ / "vagas").rglob("index.html")}
PAGINAS.extend(sorted(VAGAS))
SEM_MARKETING = {"privacidade/"} | VAGAS
SEM_PIXEL_META = {"cardapio/"}
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/155.0.0.0 Mobile Safari/537.36")
INTERCEPTADOS = {
    "ga": ("google-analytics.com/g/collect", "analytics.google.com/g/collect",
           "stats.g.doubleclick.net/g/collect"),
    "ads": ("/pagead/", "/ccm/collect", "/ads/ga-audiences"),
    "meta": ("facebook.com/tr",),
    "openai": ("bzr.openai.com/v1/sdk/events",),
    "contador": ("/rest/v1/rpc/register_site_visit",),
}
VIOLACOES_JS = """
window.__violacoes = [];
document.addEventListener('securitypolicyviolation', function (e) {
  window.__violacoes.push(e.violatedDirective + ' ' + (e.blockedURI || '') + ' ' + (e.sample || ''));
});
"""


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def medir_vaga(page, pagina, coletas, ctx):
    """Verifica a requisição real do GA4, interceptada antes de sair do navegador."""
    problemas = []
    destino = "https://www.sirfisher.com.br/" + pagina
    if page.locator('link[rel="canonical"]').get_attribute("href") != destino:
        problemas.append("Canonical da vaga incorreto")
    if page.locator('a[href*="utm_"]').count():
        problemas.append("UTM repassada nos links da página")
    atual = urlparse(page.url)
    if "privado" in atual.query or atual.fragment != "abertas" or len(parse_qsl(atual.query)) != 4:
        problemas.append("A URL deve preservar a âncora e só as quatro UTMs válidas")
    if pagina == "vagas/":
        page.locator("#funcao").select_option(label="Garçom")
    link = page.locator('a[href^="mailto:"]').first
    email = urlparse(link.get_attribute("href"))
    assunto = dict(parse_qsl(email.query)).get("subject")
    if (email.path != "sir.fisher@outlook.com" or not assunto or
            (pagina == "vagas/" and assunto != "Garçom") or
            (pagina == "vagas/auxiliar-de-cozinha/" and assunto != "Auxiliar de Cozinha")):
        problemas.append("Destinatário ou assunto incorreto")
    # Bloqueia apenas a abertura de um aplicativo externo, mantendo o clique real.
    link.evaluate("a => a.addEventListener('click', e => e.preventDefault())")
    link.click()
    page.wait_for_timeout(5500)  # o GA4 pode juntar vários eventos no mesmo POST
    eventos = []
    for req in coletas:
        url = urlparse(req.url)
        dados = dict(parse_qsl(url.query))
        corpo = req.post_data or ""
        bruto = unquote(unquote(req.url + corpo + req.headers.get("referer", ""))).lower()
        if any(x in bruto for x in ("privado", "mailto:", "outlook.com", "garçom", "subject=")):
            problemas.append("O GA4 recebeu dados do e-mail, caminho privado ou parâmetros extras")
        for linha in corpo.splitlines() or [""]:
            hit = dados | dict(parse_qsl(linha))
            eventos.append(hit.get("en"))
            if (hit.get("tid") != "G-F40Z5Y9QT6" or hit.get("dl") != destino or
                    hit.get("dr", "").rstrip("/") != "https://portal.example" or
                    hit.get("npa") != "1" or "doubleclick" in url.netloc):
                problemas.append("Destino, referência ou privacidade incorretos no GA4")
            if hit.get("en") in ("page_view", "clique_curriculo") and (
                    hit.get("cs"), hit.get("cm"), hit.get("cn"), hit.get("cc")) != (
                    "doit", "referral", "recrutamento", "vagas" if pagina == "vagas/" else "auxiliar_de_cozinha"):
                problemas.append("Campanha incorreta no GA4")
    if 'view_search_results' in eventos:
        problemas.append("A vaga gerou um evento de pesquisa com parâmetro da URL")
    if eventos.count("page_view") != 1 or eventos.count("clique_curriculo") != 1:
        problemas.append(f"Esperado um page_view e um clique_curriculo, recebido {eventos}")
    if any(c["name"].startswith(("_gcl_", "_fb", "__oppref", "__obref", "sf_attribution"))
           for c in ctx.cookies()):
        problemas.append("A página de recrutamento gravou identificador de publicidade ou reserva")
    return problemas


def main() -> int:
    alvos = sys.argv[1:] or PAGINAS
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silencioso, directory=str(RAIZ)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    # SITE_BASE=https://www.sirfisher.com.br/ compara com o site publicado.
    base = os.environ.get("SITE_BASE") or f"http://127.0.0.1:{srv.server_address[1]}/"
    falhas = 0
    with sync_playwright() as p:
        # O Pixel da Meta nao envia nada se navigator.webdriver for true.
        navegador = p.chromium.launch(channel="msedge", headless=True,
                                      args=["--disable-blink-features=AutomationControlled"])
        for pagina in alvos:
            ctx = navegador.new_context(viewport={"width": 412, "height": 900}, is_mobile=True, has_touch=True,
                                         user_agent=UA)  # sem "HeadlessChrome": a Meta descarta
            ctx.add_init_script(VIOLACOES_JS)
            vistos, erros, sdks = {k: 0 for k in INTERCEPTADOS}, [], set()
            coletas = []

            def rota(route, req):
                if req.url.endswith('/fn_revoke_advertising_consent'):
                    return route.fulfill(status=200, body='true', content_type='application/json')
                for nome, trechos in INTERCEPTADOS.items():
                    if any(trecho in req.url for trecho in trechos):
                        if nome == 'ads' and urlparse(req.url).path.endswith('.js'):
                            continue
                        vistos[nome] += 1
                        if nome == "ga" and pagina in VAGAS:
                            coletas.append(req)
                        corpo = "123" if nome == "contador" else ""
                        return route.fulfill(status=200, body=corpo, content_type="application/json")
                return route.continue_()

            ctx.route("**/*", rota)
            page = ctx.new_page()
            page.on("console", lambda m: erros.append(m.text[:160]) if m.type == "error" else None)
            page.on("pageerror", lambda e: erros.append("pageerror: " + str(e)[:160]))
            page.on("response", lambda r: erros.append(f"HTTP {r.status}: {r.url[:120]}") if r.status >= 500 else None)
            page.on("request", lambda r: sdks.add(nome) if (nome := next(
                (n for n, t in (("gtag", "googletagmanager.com/gtag/js"), ("fbevents", "fbevents.js"),
                                ("oaiq", "oaiq.min.js")) if t in r.url), None)) else None)
            if pagina in VAGAS:
                conteudo = "vagas" if pagina == "vagas/" else "auxiliar_de_cozinha"
                query = ("?utm_source=doit&utm_medium=referral&utm_campaign=recrutamento"
                         f"&utm_content={conteudo}&utm_term=privado&gclid=privado&q=privado#abertas")
                page.goto(base + pagina + query, wait_until="load",
                          referer="https://portal.example/privado?email=privado")
            else:
                page.goto(base + pagina, wait_until="load")
            page.wait_for_timeout(1500)
            estado = page.evaluate("""() => ({
                oaiq: typeof window.oaiq === 'function',
                itens: document.querySelectorAll('.item').length,
                violacoes: window.__violacoes})""")
            page.mouse.move(100, 200)
            page.mouse.wheel(0, 400)
            page.wait_for_timeout(int(os.environ.get("ESPERA_MS", "6000")))
            if pagina in VAGAS:
                erros.extend(medir_vaga(page, pagina, coletas, ctx))
            estado["violacoes"] = page.evaluate("window.__violacoes")

            problemas = list(estado["violacoes"]) + erros
            if pagina not in SEM_MARKETING:
                antes = {cookie['name'] for cookie in ctx.cookies([base + pagina])}
                if any(name.startswith('_gcl_') or name in {'_fbp','_fbc','__obref','__oppref'} for name in antes):
                    problemas.append('Cookie de publicidade antes de permitir')
                if {'fbevents','oaiq'} & sdks:
                    problemas.append('Pixel publicitario antes de permitir')
                page.locator('.sf-gads-deny').click()
                depois = {cookie['name'] for cookie in ctx.cookies([base + pagina])}
                preservados = {name for name in antes if name.startswith('_ga') or name == 'sf_attribution_v1'}
                if not preservados <= depois:
                    problemas.append('Recusa removeu cookies estatisticos: ' + ', '.join(sorted(preservados - depois)))
                page.locator('.sf-gads-preferences').click()
                page.locator('.sf-gads-allow').click()
                page.wait_for_timeout(4000)
                estado['oaiq'] = page.evaluate('typeof window.oaiq === "function"')
                page.locator('.sf-gads-preferences').click()
                page.locator('.sf-gads-deny').click()
                page.wait_for_timeout(1000)
                finais = {cookie['name'] for cookie in ctx.cookies([base + pagina])}
                if any(name.startswith('_gcl_') or name in {'_fbp','_fbc','__obref','__oppref'} for name in finais):
                    problemas.append('SDK recriou identificador publicitario depois da revogacao')
            if pagina not in SEM_MARKETING:
                esperados = {"gtag", "oaiq"} | (set() if pagina in SEM_PIXEL_META else {"fbevents"})
                faltam = esperados - sdks
                if faltam:
                    problemas.append(f"SDK nao carregou: {sorted(faltam)}")
                if not vistos["ga"]:
                    problemas.append("GA nao enviou evento")
                if not vistos["ads"]:
                    problemas.append("Tag Ads nao tentou enviar sinal de medicao")
                if pagina not in SEM_PIXEL_META and not vistos["meta"]:
                    problemas.append("Meta nao enviou evento")
                if not estado["oaiq"]:
                    problemas.append("atribuicao.js nao iniciou o pixel da OpenAI")
            if pagina in VAGAS:
                if sdks != {"gtag"} or any(total for nome, total in vistos.items() if nome != "ga"):
                    problemas.append("A vaga deve carregar só o GA4, sem publicidade ou contador")
            elif pagina not in ("eventos/", "conheca/") and not vistos["contador"]:
                problemas.append("contador de visitas nao rodou")
            if pagina == "cardapio/" and not estado["itens"]:
                problemas.append("cardapio nao montou os itens")
            rotulo = f"/{pagina:<20}"
            resumo = f"GA {vistos['ga']} · Ads {vistos['ads']} · Meta {vistos['meta']} · OpenAI {vistos['openai']} · contador {vistos['contador']}"
            if problemas:
                falhas += 1
                print(f"{rotulo} FALHOU ({resumo})")
                for x in problemas:
                    print("    " + x)
            else:
                print(f"{rotulo} ok ({resumo})")
            ctx.close()
        navegador.close()
    srv.shutdown()
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
