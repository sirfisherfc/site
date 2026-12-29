"""Testa o Réveillon com os arquivos locais. Bloqueia SDKs e envios externos.

python -X utf8 tools/analytics/reveillon_browser_test.py
"""
from playwright.sync_api import sync_playwright
from google_ads_browser_test import GA, SITE, commands, events, ready, route

BASE = 'https://www.sirfisher.com.br/'
FESTA = BASE + 'reveillon/?utm_source=instagram&utm_medium=social&utm_campaign=reveillon_sir_2027&utm_content=esgotado'


def testar_sem_consultas(browser):
    """A disponibilidade fica no portal. As seis páginas só encaminham ao mapa."""
    ctx = browser.new_context(viewport={'width': 360, 'height': 800}, timezone_id='UTC')
    route(ctx)
    page = ctx.new_page()
    erros, consultas = [], []
    page.on('pageerror', lambda e: erros.append(str(e)))

    def registrar(req):
        if '/rpc/rv_' in req.url or '/rv_table_state' in req.url or 'mesas-reveillon.js' in req.url:
            consultas.append(req.url.split('?')[0])

    page.on('request', registrar)
    page.clock.install(time='2026-12-29T17:00:00Z')
    for caminho in ('', 'en/', 'reservas/', 'eventos/', 'como-chegar/', 'reveillon/'):
        html = (SITE / caminho / 'index.html').read_text(encoding='utf8').lower()
        assert not any(t in html for t in ('mesas esgotadas', 'vendas encerradas', 'sold out',
                                            'schema.org/soldout', 'schema.org/instock', 'mesas-reveillon.js'))
        ready(page, BASE + caminho)
        if caminho in ('', 'en/'):
            card = page.locator('.link-row[data-evt="click_reveillon"]')
            assert ('High-top for 2' if caminho else 'Bistrô para 2') in card.inner_text()
        if caminho == 'reveillon/':
            assert 'B16' in page.locator('.offer:visible').inner_text()
            assert 'pré-reserva' in page.locator('[data-evt="click_reveillon_mapa"]').inner_text()
        else:
            assert page.locator('[data-evt="click_reveillon"]:visible').count()
        page.clock.fast_forward(65000)
        page.evaluate("""() => {
            window.dispatchEvent(new Event('online'));
            document.dispatchEvent(new Event('visibilitychange'));
            window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}));
        }""")
        page.clock.fast_forward(25000)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not consultas, (caminho, consultas)
    assert not erros, erros
    ctx.close()


def testar(browser, faixa):
    ctx = browser.new_context(viewport={'width': 375, 'height': 812}, timezone_id='UTC')
    route(ctx)
    page = ctx.new_page()
    page.clock.set_fixed_time('2026-12-29T01:00:00Z')
    ready(page, FESTA)
    assert 'Bistrô' in page.locator('.eyebrow').text_content()
    assert page.locator('.eyebrow').bounding_box()['y'] < 500
    assert page.locator('a[data-evt="click_reveillon_mapa"]').get_attribute('href').endswith('#mapa')
    enquete = page.locator('#proxima-virada')
    assert enquete.is_hidden()
    page.locator('.sf-gads-deny').click()
    assert enquete.is_hidden()
    page.locator('.sf-gads-preferences').click()
    page.locator('.sf-gads-allow').click()
    assert enquete.is_visible()
    assert not any(c['name'] == 'sf_enquete_virada_2027' for c in ctx.cookies())
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for destino in ('programacao', 'regras'):
        evento = 'click_reveillon_' + destino
        page.locator('.offer a[data-evt="' + evento + '"]').click()
        assert len(events(page, evento)) == 1
    botao = enquete.locator('button[value="' + faixa + '"]')
    botao.click()
    botao.dispatch_event('click')
    assert 'Obrigado!' in enquete.locator('[role="status"]').inner_text()
    respostas = [c for c in commands(page) if c and c[0] == 'event' and c[1].startswith('reveillon_grupo_')]
    assert respostas == [['event', 'reveillon_grupo_' + faixa, {'send_to': GA}]], respostas
    marca = next(c for c in ctx.cookies() if c['name'] == 'sf_enquete_virada_2027')
    assert marca['value'] == '1' and marca['secure'] and marca['path'] == '/reveillon/'
    ready(page, FESTA)
    assert enquete.is_hidden()
    if faixa == '1_2':
        ready(page, BASE + 'eventos/')
        for ano in ('2026', '2027'):
            page.locator('input[name="date"]').fill(ano + '-12-31')
            page.locator('#next-button').click()
            mensagem = page.locator('#form-alert').inner_text()
            assert 'esgotadas' not in mensagem
            assert ('Ver mesas e programação' in mensagem) == (ano == '2026'), mensagem
            assert 'Escolha outra data' in mensagem
        page.clock.set_fixed_time('2027-01-02T02:59:59Z')
        ready(page, FESTA)
        assert page.locator('.eyebrow').is_visible()
        page.clock.set_fixed_time('2027-01-02T03:00:00Z')
        ready(page, FESTA)
        assert page.locator('.eyebrow').is_hidden() and enquete.is_hidden()
        assert page.locator('.offer:visible').inner_text().startswith('Esta festa já aconteceu')
        for caminho in ('', 'en/', 'reservas/', 'eventos/'):
            ready(page, BASE + caminho)
            assert not page.locator('a[data-evt="click_reveillon"]:visible').count()
    ctx.close()


if __name__ == '__main__':
    regras = [linha.split() for linha in (SITE / '_redirects').read_text().splitlines()]
    for atalho in ('/virada', '/virada/'):
        assert [r for r in regras if r and r[0] == atalho] == [[atalho, FESTA, '302']]
    with sync_playwright() as playwright:
        navegador = playwright.chromium.launch(channel='msedge', headless=True)
        testar_sem_consultas(navegador)
        for grupo in ('1_2', '3_4', '5_8', '9_mais'):
            testar(navegador, grupo)
        navegador.close()
    print('OK: seis páginas sem consultas de mesas, atalhos, avisos, simulador, virada de data em Fortaleza, cliques e quatro faixas com consentimento.')
