"""Testa o Réveillon com os arquivos locais. Bloqueia SDKs e envios externos.

python -X utf8 tools/analytics/reveillon_browser_test.py
"""
from playwright.sync_api import sync_playwright
from google_ads_browser_test import GA, SITE, commands, events, ready, route

BASE = 'https://www.sirfisher.com.br/'
FESTA = BASE + 'reveillon/?utm_source=instagram&utm_medium=social&utm_campaign=reveillon_sir_2027&utm_content=esgotado'


def testar(browser, faixa):
    ctx = browser.new_context(viewport={'width': 375, 'height': 812}, timezone_id='UTC')
    route(ctx)
    page = ctx.new_page()
    page.clock.set_fixed_time('2026-12-29T01:00:00Z')
    ready(page, FESTA)
    assert page.locator('.eyebrow').inner_text().lower() == 'mesas esgotadas'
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
            assert ('esgotadas' in mensagem) == (ano == '2026'), mensagem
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
        for grupo in ('1_2', '3_4', '5_8', '9_mais'):
            testar(navegador, grupo)
        navegador.close()
    print('OK: atalhos, avisos, simulador, virada de data em Fortaleza, cliques e quatro faixas com consentimento.')
