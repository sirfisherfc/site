// Só GA4. Não iniciar publicidade nem atribuição de reservas nas vagas.
(function () {
  'use strict';
  var ga = 'G-F40Z5Y9QT6';
  // Cadastrar o identificador de cada portal aqui antes de distribuir o link.
  var portais = [
    'grupos_locais', 'idt_sine_ce', 'doit', 'empregue_me', 'curriculum', 'indeed',
    'sine_fortaleza', 'emprega_brasil', 'trabalha_brasil', 'bne', 'engenha', 'huork',
    'catho', 'infojobs', 'empregare', 'senac_ce', 'ifce', 'abrasel_ce', 'betavagas',
    'grupos_doit', 'unifametro', 'unifor', 'abrasel_vagas', 'anuncy', 'visagio',
    'arroba_empregos', 'contratadoaki', 'alo_vagas', 'anivagas', 'portal_de_vagas',
    'radar_de_empregos', 'vagas_na_regiao', 'vagasjobs', 'conekta_x', 'portalvagas',
    'infochance', 'whatsapp', 'instagram', 'facebook', 'linkedin'
  ];
  var pagina = document.querySelector('link[rel="canonical"]').href;
  var origem = document.referrer ? new URL(document.referrer).origin : '';
  var endereco = new URL(location.href);
  var parametros = endereco.searchParams;
  var portal = parametros.get('utm_source');
  var meio = parametros.get('utm_medium');
  var conteudo = parametros.get('utm_content');
  var campanha = parametros.get('utm_campaign');
  var config = {
    page_location: pagina,
    page_referrer: origem,
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
    allow_enhanced_conversions: false,
    send_page_view: false
  };
  // A pesquisa automática do GA4 pode ler ?q= diretamente da barra de endereço.
  // As páginas de vagas usam só as quatro UTMs e as âncoras locais.
  endereco.search = '';
  if (campanha === 'recrutamento' &&
      portais.includes(portal) &&
      ['referral', 'social', 'email'].includes(meio) &&
      ['auxiliar_de_cozinha', 'vagas', 'perfil'].includes(conteudo)) {
    config.campaign_source = portal;
    config.campaign_medium = meio;
    config.campaign_name = campanha;
    config.campaign_content = conteudo;
    endereco.searchParams.set('utm_source', portal);
    endereco.searchParams.set('utm_medium', meio);
    endereco.searchParams.set('utm_campaign', campanha);
    endereco.searchParams.set('utm_content', conteudo);
  }
  if (endereco.href !== location.href) {
    try {
      history.replaceState(history.state, '', endereco.href);
    } catch {
      // Se o navegador não permitir a limpeza, não iniciar a medição.
      return;
    }
  }

  window.dataLayer = window.dataLayer || [];
  function tag() { window.dataLayer.push(arguments); }
  tag('consent', 'default', {
    ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied'
  });
  tag('set', 'ads_data_redaction', true);
  tag('js', new Date());
  tag('config', ga, config);
  tag('event', 'page_view', {send_to: ga});
  document.querySelectorAll('a[href^="mailto:"]').forEach(function (link) {
    link.addEventListener('click', function () {
      tag('event', 'clique_curriculo', {send_to: ga});
    });
  });
  var script = document.createElement('script');
  script.async = true;
  script.src = 'https://www.googletagmanager.com/gtag/js?id=' + ga;
  document.head.appendChild(script);
})();
