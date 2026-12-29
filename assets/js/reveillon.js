// Enquete opcional. A marca expira ao fim de 01/01 em Fortaleza e não contém
// a faixa escolhida. Cada faixa tem seu próprio evento no relatório do GA4.
(function () {
  'use strict';
  var secao = document.getElementById('proxima-virada');
  var enquete = document.getElementById('enquete-virada');
  var fim = new Date('2027-01-02T00:00:00-03:00');
  var marca = 'sf_enquete_virada_2027=1';

  function respondeu() {
    return document.cookie.split(/;\s*/).indexOf(marca) !== -1;
  }

  function atualizar() {
    var autorizado = window.sfGoogleAds && window.sfGoogleAds.getChoice() === 'granted' &&
      typeof window.gtag === 'function' && !window['ga-disable-G-F40Z5Y9QT6'];
    try {
      secao.hidden = !autorizado || Date.now() >= fim || !navigator.cookieEnabled ||
        (!enquete.hidden && respondeu());
    } catch (e) { secao.hidden = true; }
  }

  enquete.addEventListener('click', function (ev) {
    var faixa = ev.target.value;
    if (['1_2', '3_4', '5_8', '9_mais'].indexOf(faixa) === -1) return;
    atualizar();
    if (secao.hidden || secao.parentElement.hidden || enquete.hidden) return;
    enquete.hidden = true;
    var aviso = secao.querySelector('[role="status"]');
    try {
      var restante = Math.ceil((fim - Date.now()) / 1000);
      document.cookie = marca + '; Path=/reveillon/; Max-Age=' + restante + '; SameSite=Lax; Secure';
      if (respondeu()) {
        window.gtag('event', 'reveillon_grupo_' + faixa);
        aviso.textContent = 'Obrigado! Sua resposta ajuda a planejar a próxima edição.';
        return;
      }
    } catch (e) { /* Cookies bloqueados ou medição indisponível. */ }
    aviso.textContent = 'Não foi possível registrar a resposta neste navegador.';
  });

  window.addEventListener('sf-advertising-consent', atualizar);
  window.addEventListener('pageshow', atualizar);
  window.addEventListener('focus', atualizar);
  atualizar();
})();
