"""Testa os botões reais de reserva e os parâmetros de confirmação sem enviar dados."""
from urllib.parse import parse_qs, urlencode, urlparse

from google_ads_browser_test import events, ready, route, sync_playwright

CASES = [
    ('conheca', 'google', 'cpc', 'sf_beira_mar_202612', 'creative_1', 'google_ads'),
    ('cardapio', 'google', 'cpc', 'sf_frutos_mar_202612', 'creative_2', 'google_ads'),
    ('conheca', 'instagram', 'paid_social', 'sf_criativos_jan27', 'ig_mesa', 'meta_ads'),
    ('conheca', 'instagram', 'paid_social', 'sf_criativos_jan27', 'ig_vibe', 'meta_ads'),
    ('por-do-sol', 'chatgpt', 'paid', 'sf_ce_controle', 'mesa_jantar', 'chatgpt_ads'),
    ('por-do-sol', 'chatgpt', 'paid', 'sf_br_viagem', 'janela_orla', 'chatgpt_ads'),
]


def cross(page, path, params, allow):
    ready(page, 'https://www.sirfisher.com.br/' + path + '/?' + urlencode(params))
    page.locator('.sf-gads-allow' if allow else '.sf-gads-deny').click()
    selector = 'a[data-evt="click_reservation"][href^="https://reservas.sirfisher.com.br/"]'
    if 'utm_campaign' in params:
        selector += '[href*="utm_campaign=' + params['utm_campaign'] + '"]'
    link = page.locator(selector).first
    link.wait_for(state='attached', timeout=6000)
    destination = link.get_attribute('href')
    query = parse_qs(urlparse(destination).query)
    if not allow:
        assert not {'utm_id', 'campaign_id', 'ad_id', 'ad_group_id', 'gbraid'} & query.keys(), query
    ready(page, destination)
    booking = page.evaluate("""async () => {
        const m = await import('/assets/js/attribution.js');
        const a = await m.reservationAttribution();
        const test = {id: 'local-only', party_size: 2};
        m.measureReservationConfirmedGA4(test, a);
        m.measureReservationConfirmedGA4(test, a);
        return a;
    }""")
    rows = events(page, 'reservation_confirmed')
    assert len(rows) == 1, rows
    event = rows[0][2]
    assert not {'campaign_id', 'ad_id', 'ad_group_id', 'gbraid', 'reservation_id'} & event.keys()
    assert 'local-only' not in str(event)
    return booking, event


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for allow in [False, True]:
            for path, source, medium, campaign, content, channel in CASES:
                context = browser.new_context(service_workers='block')
                route(context)
                params = dict(utm_source=source, utm_medium=medium, utm_campaign=campaign,
                              utm_content=content, utm_id='123456', ad_group_id='789')
                if source != 'google':
                    params['ad_id'] = '123'
                booking, event = cross(context.new_page(), path, params, allow)
                for key in ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content'):
                    assert params[key] == booking[key], (path, key, booking)
                assert booking['campaign_id'] == ('123456' if allow else None), booking
                assert booking['ad_group_id'] == ('789' if allow else None), booking
                assert booking['ad_id'] == (params.get('ad_id') if allow else None), booking
                assert booking['advertising_consent'] == allow
                assert event['sf_booking_channel'] == channel and event['sf_booking_campaign'] == campaign, event
                context.close()
            context = browser.new_context(service_workers='block')
            route(context)
            booking, event = cross(context.new_page(), 'conheca', {'gbraid': 'test_click'}, allow)
            assert event['sf_booking_channel'] == ('google_ads' if allow else 'unknown'), event
            assert 'sf_booking_campaign' not in event and 'test_click' not in str(booking)
            context.close()
        browser.close()
    print('OK 14/14 percursos locais, com aceite e recusa, sem envio ao GA4 ou ao banco.')


if __name__ == '__main__':
    main()
