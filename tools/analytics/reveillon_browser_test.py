"""Testa o Réveillon com os arquivos locais. Bloqueia SDKs e envios externos.

python -X utf8 tools/analytics/reveillon_browser_test.py
"""
from playwright.sync_api import sync_playwright
from google_ads_browser_test import GA, SITE, commands, events, ready, route

BASE = 'https://www.sirfisher.com.br/'
FESTA = BASE + 'reveillon/?utm_source=instagram&utm_medium=social&utm_campaign=reveillon_sir_2027&utm_content=esgotado'


def simular(ctx):
    """Somente dados públicos fictícios. A segunda leitura distingue bloqueios."""
    estado = {'mesa': 'reservada', 'aberto': True, 'api': True, 'confirmacao': True, 'outra': 'reservada'}

    def mapa(r):
        assert r.request.method == 'POST' and r.request.post_data_json == {'p_slug': 'reveillon-2027'}
        if not estado['api']:
            return r.abort()
        return r.fulfill(json={
            'event': {'id': 'festa', 'slug': 'reveillon-2027', 'sales_open': estado['aberto']},
            'types': [
                {'id': 'b', 'name': 'Bistrô', 'code': 'bistro', 'included_people': 2},
                {'id': 'c', 'name': 'Mesa central', 'code': 'central', 'included_people': 4},
                {'id': 'l', 'name': 'Mesa lateral', 'code': 'lateral', 'included_people': 8}
            ],
            'tables': [
                {'id': '1', 'type_id': 'b', 'label': 'B16', 'state': estado['mesa']},
                {'id': '2', 'type_id': 'c', 'label': '12', 'state': estado['outra']},
                {'id': '3', 'type_id': 'l', 'label': '04', 'state': 'reservada'}
            ]
        })

    def confirmar(r):
        assert r.request.method == 'GET' and 'event_id=eq.festa' in r.request.url
        if not estado['confirmacao']:
            return r.abort()
        return r.fulfill(json=[
            {'table_id': '1', 'state': estado['mesa']},
            {'table_id': '2', 'state': estado['outra']},
            {'table_id': '3', 'state': 'bloqueada'}
        ])

    ctx.route('**/rest/v1/rpc/rv_public_event', mapa)
    ctx.route('**/rest/v1/rv_table_state?*', confirmar)
    return estado


def testar_disponibilidade(browser):
    ctx = browser.new_context(viewport={'width': 360, 'height': 800}, timezone_id='UTC')
    route(ctx)
    estado = simular(ctx)
    page = ctx.new_page()
    erros = []
    page.on('pageerror', lambda e: erros.append(str(e)))
    page.clock.install(time='2026-12-29T17:00:00Z')

    def esperar(trecho, seletor='[data-rv="resumo"]'):
        page.wait_for_function(
            '([sel, t]) => document.querySelector(sel)?.textContent.includes(t)',
            arg=[seletor, trecho], timeout=3500)

    def ofertas():
        return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('script[type="application/ld+json"]')]
            .map(s => JSON.parse(s.textContent)).find(d => d['@type'] === 'Event').offers
            .map(o => [o.sku, o.availability?.split('/').pop() || null]))""")

    def atualizar(**valores):
        estado.update(valores)
        page.evaluate("window.dispatchEvent(new Event('online'))")

    for caminho in ('', 'en/', 'reservas/', 'eventos/', 'como-chegar/', 'reveillon/'):
        ingles = caminho == 'en/'
        estado['mesa'] = 'reservada'
        html = (SITE / caminho / 'index.html').read_text(encoding='utf8').lower()
        assert all(s not in html for s in ('mesas esgotadas', 'vendas encerradas', 'sold out', 'schema.org/soldout'))
        ready(page, BASE + caminho)
        festa = caminho == 'reveillon/'
        seletor = '.eyebrow' if festa else '[data-rv="resumo"]'
        esperar('booked' if ingles else 'esgotadas', seletor)
        if caminho == 'eventos/':
            page.locator('input[name="date"]').fill('2026-12-31')
            page.locator('#next-button').click()
            esperar('esgotadas', '#form-alert')
        if festa:
            assert ofertas() == {'lateral': None, 'central': 'SoldOut', 'bistro': 'SoldOut'}
        estado['mesa'] = 'livre'
        page.clock.fast_forward(21000)
        esperar('high-top' if ingles else 'bistrô', seletor)
        if caminho in ('', 'en/'):
            esperar('1 table left' if ingles else '1 bistrô livre', '.link-row [data-rv="curto"]')
            esperar('for 2' if ingles else '2 pessoas', '.link-row [data-rv="sub"]')
        if caminho == 'eventos/':
            esperar('bistrô', '#form-alert')
            assert 'Escolha outra data' in page.locator('#form-alert').inner_text()
        if caminho in ('', 'en/', 'eventos/', 'reveillon/'):
            texto = page.evaluate("""() => [...document.querySelectorAll('script[type="application/ld+json"]')]
                .map(s => JSON.parse(s.textContent)).find(d => d['@type'] === 'FAQPage').mainEntity
                .find(q => q['@id']?.endsWith('#mesas-reveillon')).acceptedAnswer.text""")
            assert ('high-top' if ingles else 'bistrô') in texto
            assert page.get_by_text(texto, exact=True).count() == 1
        if festa:
            esperar('B16 para 2 pessoas', '[data-rv="oferta"]')
            esperar('pré-reserva', '[data-rv="mapa"]')
            assert ofertas() == {'lateral': None, 'central': 'SoldOut', 'bistro': 'InStock'}
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        estado['mesa'] = 'reservada'
        page.clock.fast_forward(21000)
        esperar('booked' if ingles else 'esgotadas', seletor)
        if festa:
            esperar('Ver mapa', '[data-rv="mapa"]')
            assert ofertas()['bistro'] == 'SoldOut'
    atualizar(confirmacao=False)
    esperar('Mapa das mesas', '.eyebrow')
    assert not any(ofertas().values())
    atualizar(confirmacao=True, mesa='negociacao')
    esperar('Nenhuma mesa livre', '[data-rv="oferta"]')
    assert ofertas()['bistro'] is None
    atualizar(mesa='livre', outra='livre')
    esperar('2 mesas livres', '.eyebrow')
    atualizar(mesa='reservada')
    esperar('Mesa central 12 para 4 pessoas', '[data-rv="oferta"]')
    atualizar(aberto=False)
    esperar('Vendas encerradas', '.eyebrow')
    assert not any(ofertas().values())
    atualizar(api=False)
    esperar('Mapa das mesas', '.eyebrow')
    atualizar(api=True, aberto=True, mesa='livre', outra='reservada')
    esperar('1 bistrô livre', '.eyebrow')
    page.clock.fast_forward(54 * 3600 * 1000)
    esperar('Vendas encerradas', '.eyebrow')
    assert not any(ofertas().values())
    assert not erros, erros
    ctx.close()


def testar(browser, faixa):
    ctx = browser.new_context(viewport={'width': 375, 'height': 812}, timezone_id='UTC')
    route(ctx)
    simular(ctx)
    page = ctx.new_page()
    page.clock.set_fixed_time('2026-12-29T01:00:00Z')
    ready(page, FESTA)
    page.wait_for_function("document.querySelector('.eyebrow').textContent === 'Mesas esgotadas'", timeout=3500)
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
        page.wait_for_function("document.querySelector('[data-rv=resumo]').textContent.includes('esgotadas')", timeout=3500)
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
        testar_disponibilidade(navegador)
        for grupo in ('1_2', '3_4', '5_8', '9_mais'):
            testar(navegador, grupo)
        navegador.close()
    print('OK: disponibilidade nas seis páginas, falhas, reabertura, atalhos, avisos, simulador, virada de data em Fortaleza, cliques e quatro faixas com consentimento.')
