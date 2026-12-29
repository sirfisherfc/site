"""Relatório agregado do Réveillon. Acesso somente de leitura ao GA4."""
import argparse
from datetime import date, datetime, timedelta

from perfil_qr import FORTALEZA, PROPERTY, aggregate, session, string_filter


PUBLICACAO = date(2026, 12, 28)
SITE = ['www.sirfisher.com.br', 'sirfisher.com.br']
MAPA = 'reservas.sirfisher.com.br'
METRICAS = ['sessions', 'totalUsers', 'screenPageViews']
FAIXAS = {'1_2': '1 ou 2', '3_4': '3 ou 4', '5_8': '5 a 8', '9_mais': '9 ou mais'}
CLIQUES = {
    'click_reveillon': 'Mapa pelo link antigo da página da festa',
    'click_reveillon_mapa': 'Mapa pelo novo link',
    'click_reveillon_programacao': 'Programação',
    'click_reveillon_regras': 'Orientações para quem reservou',
    'click_reservation': 'Reserva para outro dia',
    'click_whatsapp': 'WhatsApp',
    'click_maps': 'Rota até o restaurante',
    'click_menu': 'Cardápio',
}
PORTAL = {
    'reveillon_sold_out_view': 'Exibições do aviso de mesas esgotadas',
    'reveillon_prebooking': 'Pré-reservas registradas no GA4',
}


def lista(campo, valores):
    return {'filter': {'fieldName': campo, 'inListFilter': {'values': list(valores)}}}


def relatorio(cliente, inicio, fim):
    if fim < inicio:
        raise ValueError('A data final deve ser igual ou posterior à inicial.')
    avisos = []
    if inicio <= PUBLICACAO:
        avisos.append('Os novos cliques, o aviso no mapa e a enquete começaram na noite de '
                      '28/12/2026 em Fortaleza. Antes disso faltava essa medição.')
    if fim >= datetime.now(FORTALEZA).date() - timedelta(days=2):
        avisos.append('O Google ainda pode atualizar os dias recentes.')

    def consultar(filtros, dimensoes, metricas):
        resultado = aggregate(cliente, inicio, fim, dimensoes, metricas,
                              {'andGroup': {'expressions': filtros}})
        meta = resultado['metadata']
        if meta.get('subjectToThresholding') or meta.get('samplingMetadatas') or meta.get('dataLossFromOtherRow'):
            avisos.append('O GA4 indicou possível limitação de cobertura, amostragem ou agrupamento de linhas.')
        if resultado['rowCount'] > len(resultado['rows']):
            avisos.append('O GA4 devolveu só parte das linhas.')
        return [([v['value'] for v in linha.get('dimensionValues', [])],
                 [int(v['value']) for v in linha['metricValues']]) for linha in resultado['rows']]

    def visitas(filtros):
        linhas = consultar(filtros, [], METRICAS)
        return linhas[0][1] if linhas else None

    def contagens(filtros, dimensao, metrica):
        return {d[0]: m[0] for d, m in consultar(filtros, [dimensao], [metrica])}

    caminhos = lista('pagePath', ['/reveillon', '/reveillon/', '/reveillon.html', '/reveillon/index.html'])
    site = [lista('hostName', SITE), caminhos]
    portal = [string_filter('hostName', MAPA), caminhos]
    ambos = [lista('hostName', SITE + [MAPA]), caminhos]
    story = site + [string_filter('sessionSource', 'instagram'), string_filter('sessionMedium', 'social'),
                    string_filter('sessionCampaignName', 'reveillon_sir_2027'),
                    string_filter('sessionManualAdContent', 'esgotado')]
    linhas = [f'Réveillon Sir | GA4 {PROPERTY.split("/")[-1]} | {inicio} a {fim} | Fortaleza',
              '', 'Visitas                         Sessões   Usuários   Visualizações']
    # O GA4 calcula a união em uma consulta própria. Um visitante pode usar as duas páginas.
    for nome, filtros in [('Site e portal juntos', ambos), ('Página da festa', site),
                          ('Portal de mesas', portal), ('Story de mesas esgotadas', story)]:
        valores = visitas(filtros)
        numeros = f'{valores[0]:>8}{valores[1]:>11}{valores[2]:>16}' if valores else '   sem dados'
        linhas.append(f'{nome:<31}' + numeros)
    linhas.append('O próprio GA4 calcula os usuários e as sessões do conjunto.')

    canais = contagens(ambos, 'sessionDefaultChannelGroup', 'sessions')
    linhas.extend(['', 'Sessões por canal de origem nas duas páginas'])
    linhas.extend(f'{n:>6}  {canal}' for canal, n in sorted(canais.items(), key=lambda par: -par[1]))
    if not canais:
        linhas.append('O GA4 não devolveu canais para este intervalo.')

    pesquisa = {'reveillon_grupo_' + chave: texto + ' pessoas' for chave, texto in FAIXAS.items()}
    eventos = contagens(site + [lista('eventName', [*CLIQUES, *pesquisa])], 'eventName', 'eventCount')
    mapa = contagens(portal + [lista('eventName', PORTAL)], 'eventName', 'eventCount')
    for titulo, nomes, valores in [('Cliques na página da festa', CLIQUES, eventos),
                                   ('Portal de mesas', PORTAL, mapa),
                                   ('Enquete opcional sobre a próxima virada', pesquisa, eventos)]:
        linhas.extend(['', titulo])
        if any(chave in valores for chave in nomes):
            linhas.extend(f'{valores.get(chave, "—"):>6}  {nome}' for chave, nome in nomes.items())
        else:
            linhas.append('O GA4 não devolveu eventos para este bloco.')

    linhas.extend(['', 'Leitura dos números', *dict.fromkeys(avisos),
                   'O traço indica ausência de registro. Cliques e respostas podem incluir quem já reservou.',
                   'A enquete desta edição ficou programada até 01/01/2027.',
                   'A enquete descreve apenas quem permitiu publicidade e escolheu uma faixa.'])
    return '\n'.join(linhas)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=date.fromisoformat, required=True, metavar='AAAA-MM-DD')
    parser.add_argument('--end', type=date.fromisoformat, required=True, metavar='AAAA-MM-DD')
    args = parser.parse_args()
    try:
        print(relatorio(session(), args.start, args.end))
    except (ValueError, RuntimeError) as erro:
        parser.error(str(erro))
