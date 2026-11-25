"""Verifica a jornada real com API e SDKs simulados, sem pedidos ou coleta externa.

python -X utf8 tools/analytics/eventos_browser_test.py
"""
import json
import mimetypes
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[2]
PUBLISHED = '--published' in sys.argv


def events(page, name):
    return page.evaluate("""name => (window.dataLayer || [])
        .filter(x => x[0] === 'event' && x[1] === name).map(x => x[2])""", name)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for width in [390, 1440]:
            context = browser.new_context(viewport={'width': width, 'height': 1000})
            state = {'quote_error': True, 'submit_error': True, 'quote': 0, 'submit': 0}
            sdk_requests, errors = [], []

            def serve(route):
                req = route.request
                url = urlparse(req.url)
                if url.hostname == 'www.sirfisher.com.br' and req.method == 'GET':
                    if PUBLISHED:
                        return route.continue_()
                    file = (SITE / unquote(url.path).lstrip('/')).resolve()
                    if file.is_relative_to(SITE) and file.is_dir():
                        file = file / 'index.html'
                    if file.is_relative_to(SITE) and file.is_file():
                        return route.fulfill(body=file.read_bytes(), content_type=mimetypes.guess_type(str(file))[0])
                if url.path.endswith('/event-quote'):
                    payload = req.post_data_json
                    action = payload['action']
                    state[action] += 1
                    if state[action + '_error']:
                        return route.fulfill(status=503, json={'error': 'private-error-fixture'})
                    if action == 'quote':
                        return route.fulfill(json={'quoteId': 'private-quote-id', 'availabilityChecked': True,
                            'options': [{'id': tier, 'name': 'Petiscos · ' + tier, 'mainFoods': ['Petiscos'],
                                'additions': [], 'notIncluded': [], 'beverageLabel': 'Sem bebidas',
                                'durationHours': 3, 'pricePerPerson': 100, 'total': 4000}
                                for tier in ['Essencial', 'Equilibrada', 'Completa']]})
                    return route.fulfill(status=201, json={'publicCode': 'EV-TEST-PRIVATE', 'whatsappUrl': ''})
                if url.hostname in ['www.googletagmanager.com', 'connect.facebook.net', 'bzrcdn.openai.com']:
                    sdk_requests.append(req.url)
                    return route.fulfill(body='/* SDK simulado */', content_type='text/javascript')
                return route.abort()

            context.route('**/*', serve)
            context.add_init_script("""window.__violations = [];
                document.addEventListener('securitypolicyviolation', e => window.__violations.push(e.violatedDirective));""")
            page = context.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto('https://www.sirfisher.com.br/eventos/?utm_source=ig&utm_medium=social&email=private-url-fixture')
            page.wait_for_function('() => window.sfGoogleAds && document.querySelector(".sf-gads-deny")')
            assert len(events(page, 'event_form_view')) == 1
            screenshots = SITE.parent / 'gestao/tmp/eventos-auditoria-2026-11-25'
            screenshots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshots / f'eventos-{width}-{"publicado" if PUBLISHED else "local"}.png'))
            assert events(page, 'event_step_view') == [{'send_to': 'G-F40Z5Y9QT6', 'transport_type': 'beacon', 'step_number': 1}]
            page.locator('.sf-gads-deny').click()
            assert page.evaluate('sfGoogleAds.getChoice()') == 'denied'
            page.locator('[name=date]').fill('2026-12-24')
            page.locator('#next-button').click()
            assert events(page, 'event_validation_blocked')[-1]['reason'] == 'closed_date'
            page.locator('[name=date]').fill('2027-02-10')
            page.locator('#next-button').click()
            page.locator('[name=guests]').fill('10')
            page.locator('#next-button').click()
            assert events(page, 'event_validation_blocked')[-1]['reason'] == 'below_guest_limit'
            page.locator('[name=guests]').fill('101')
            page.locator('#next-button').click()
            assert events(page, 'event_validation_blocked')[-1]['reason'] == 'above_guest_limit'
            page.locator('[name=guests]').fill('40')
            page.locator('[name=children]').fill('41')
            page.locator('#next-button').click()
            assert events(page, 'event_validation_blocked')[-1]['reason'] == 'children_exceed_guests'
            page.locator('[name=children]').fill('2')
            page.locator('#next-button').click()
            page.locator('#next-button').click()
            assert [x['step_number'] for x in events(page, 'event_step_view')] == [1, 2, 3, 4]
            assert len(events(page, 'event_form_start')) == 1
            page.locator('#calculate-button').click()
            page.wait_for_function('() => !document.querySelector("#calculate-button").disabled')
            assert len(events(page, 'event_quote_error')) == 1
            assert not events(page, 'event_quote_success')
            state['quote_error'] = False
            page.evaluate("""() => { const f = document.querySelector('#event-form');
                f.dispatchEvent(new Event('submit', {cancelable:true}));
                f.dispatchEvent(new Event('submit', {cancelable:true})); }""")
            page.locator('#results').wait_for(state='visible')
            assert state['quote'] == 2, 'Envio duplo criou simulação duplicada'
            assert len(events(page, 'event_quote_success')) == 1
            page.locator('[data-select=Equilibrada]').click()
            page.locator('[data-select=Equilibrada]').click()
            assert len(events(page, 'event_option_selected')) == 1
            page.locator('#contact-form .submit-button').click()
            assert not events(page, 'event_submit_attempt'), 'Formulário inválido contado como envio'
            page.locator('[name=name]').fill('PRIVATE CUSTOMER FIXTURE')
            page.locator('[name=phone]').fill('85911112222')
            page.locator('[name=acceptedPrivacy]').check()
            page.locator('[name=acceptedEstimate]').check()
            page.locator('#contact-form .submit-button').click()
            page.wait_for_function('() => !document.querySelector("#contact-form .submit-button").disabled')
            assert len(events(page, 'event_submit_error')) == 1
            assert not events(page, 'event_submit_success')
            state['submit_error'] = False
            page.evaluate("""() => { const f = document.querySelector('#contact-form');
                f.dispatchEvent(new Event('submit', {cancelable:true}));
                f.dispatchEvent(new Event('submit', {cancelable:true})); }""")
            page.locator('#success-card').wait_for(state='visible')
            assert state['submit'] == 2, 'Envio duplo criou pedido duplicado'
            assert len(events(page, 'event_submit_success')) == 1
            rows = page.evaluate('() => dataLayer.filter(x => x[0] === "event").map(x => Array.from(x))')
            assert all(x[2]['send_to'] == 'G-F40Z5Y9QT6' for x in rows)
            serialized = json.dumps(rows)
            for private in ['PRIVATE CUSTOMER', '85911112222', 'private-error', 'EV-TEST', 'private-quote', '2027-02-10', 'private-url']:
                assert private not in serialized, 'Conteúdo privado enviado: ' + private
            assert any('googletagmanager.com' in u for u in sdk_requests)
            assert not any('facebook' in u or 'openai' in u for u in sdk_requests), 'Publicidade carregada após recusa'
            assert not page.evaluate('window.__violations'), 'CSP violada'
            assert not errors, errors
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Overflow horizontal'
            # Falha do Analytics também não pode interromper a simulação.
            page.evaluate('() => { window.gtag = () => { throw new Error("blocked analytics"); }; }')
            page.locator('#calculate-button').click()
            page.wait_for_function('() => !document.querySelector("#calculate-button").disabled')
            assert state['quote'] == 3
            assert not errors, errors
            print(f'OK {width}px: etapas, limites, erros, simulação, escolha, envio, duplicação, privacidade, recusa e Analytics bloqueado.')
            context.close()
        browser.close()


if __name__ == '__main__':
    main()
