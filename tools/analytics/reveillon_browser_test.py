"""Verifica as fases do Réveillon com arquivos locais, sem tráfego externo.

python -X utf8 tools/analytics/reveillon_browser_test.py
"""
import json
from playwright.sync_api import sync_playwright
from google_ads_browser_test import SITE, ready, route

BASE = 'https://www.sirfisher.com.br/'
FESTA = BASE + 'reveillon/'
AVISOS = ('', 'en/', 'reservas/', 'como-chegar/', 'conheca/')


def encerrado(browser):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, timezone_id='UTC')
    route(ctx)
    page = ctx.new_page()
    erros, consultas = [], []
    page.on('pageerror', lambda e: erros.append(str(e)))

    def registrar(req):
        if any(termo in req.url for termo in ('/rpc/rv_', '/rv_table_state', '.mp4')):
            consultas.append(req.url.split('?')[0])

    page.on('request', registrar)
    page.clock.set_fixed_time('2027-01-03T02:59:59Z')
    for caminho in (*AVISOS, 'eventos/', 'reveillon/'):
        html = (SITE / caminho / 'index.html').read_text(encoding='utf8').lower()
        for trecho in ('bistrô para 2', 'high-top for 2', 'b16 está livre', 'ver mapa e reservar',
                       'reservas.sirfisher.com.br/reveillon', 'enquete-virada', '"@type": "offer"'):
            assert trecho not in html, (caminho, trecho)
        ready(page, BASE + caminho)
        if caminho in AVISOS:
            assert page.locator('[data-ate="2027-01-02"]:visible').count(), caminho
        assert not page.locator('a[data-evt^="click_reveillon"]').count()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not consultas, (caminho, consultas)

    assert page.locator('main img').count() == 4
    assert page.locator('main [data-evt="click_menu"]').get_attribute('href') == '../cardapio/'
    video = page.locator('video')
    assert video.evaluate("v => v.controls && v.playsInline && !v.autoplay && v.preload === 'none'")
    for largura in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({'width': largura, 'height': 900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if largura >= 700:
            assert page.evaluate("""() => Math.abs(document.querySelector('.album img:last-of-type')
                .getBoundingClientRect().bottom - document.querySelector('video').getBoundingClientRect().bottom) < 2""")
    assert not consultas
    video.evaluate('v => v.play()')
    page.wait_for_function("document.querySelector('video').currentTime > 0")
    assert consultas == [BASE + 'assets/img/reveillon-2027-praia.mp4'], consultas
    ready(page, BASE)
    page.clock.set_fixed_time('2027-01-03T03:00:00Z')
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
    assert not page.locator('[data-ate="2027-01-02"]:visible').count()
    for caminho in AVISOS:
        ready(page, BASE + caminho)
        assert not page.locator('[data-ate="2027-01-02"]:visible').count(), caminho

    ready(page, BASE + 'eventos/')
    page.locator('input[name="date"]').fill('2027-12-31')
    page.locator('#next-button').click()
    mensagem = page.locator('#form-alert').inner_text()
    assert 'Escolha outra data' in mensagem and 'Réveillon' not in mensagem
    assert not erros, erros
    ctx.close()


def futura(browser):
    # A configuração só existe na resposta interceptada por este teste.
    ctx = browser.new_context(timezone_id='UTC')
    route(ctx)
    script = (SITE / 'assets/js/reveillon.js').read_text(encoding='utf8')
    config = {'ano': 2028, 'confirmada': True,
              'vendas': '2027-10-15T09:00:00-03:00', 'corte': '2027-12-31T20:00:00-03:00'}
    ctx.route('**/assets/js/reveillon.js*', lambda r: r.fulfill(
        body=script.replace('var edicao = null;', 'var edicao = ' + json.dumps(config) + ';'),
        content_type='text/javascript'))
    page = ctx.new_page()
    for data, destino in [('2027-09-01T02:59:59Z', None), ('2027-09-01T03:00:00Z', '/whatsapp/'),
                           ('2027-10-15T12:00:00Z', 'https://reservas.sirfisher.com.br/reveillon?evento=reveillon-2028#mapa'),
                           ('2027-12-31T23:00:00Z', None)]:
        page.clock.set_fixed_time(data)
        ready(page, FESTA)
        links = page.locator('#proxima a')
        if destino:
            assert links.get_attribute('href') == destino
        else:
            assert not links.count()
        for caminho in ('', 'en/'):
            ready(page, BASE + caminho)
            assert page.locator('a[href="/reveillon/"]').count() == int(bool(destino)), caminho
    ctx.close()


if __name__ == '__main__':
    regras = [linha.split() for linha in (SITE / '_redirects').read_text().splitlines()]
    for atalho in ('/virada', '/virada/'):
        assert [r for r in regras if r and r[0] == atalho] == [[atalho, FESTA, '302']]
    with sync_playwright() as playwright:
        navegador = playwright.chromium.launch(channel='msedge', headless=True)
        encerrado(navegador)
        futura(navegador)
        navegador.close()
    print('OK: sete páginas, atalhos, avisos em Fortaleza, simulador, galeria, vídeo e próximas fases.')
