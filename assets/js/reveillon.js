// Preencher apenas para uma edição confirmada. Formato e validação em AGENTS.md.
(function () {
  'use strict';
  var edicao = null;
  if (!edicao || edicao.confirmada !== true || !Number.isInteger(edicao.ano)) return;

  var ano = edicao.ano;
  var inicio = Date.parse((ano - 1) + '-09-01T00:00:00-03:00');
  var fim = Date.parse(ano + '-01-01T00:00:00-03:00');
  var vendas = Date.parse(edicao.vendas);
  var corte = Date.parse(edicao.corte);
  var mapa = vendas >= inicio && vendas < corte && corte <= fim;
  // Um intervalo incompleto ou inválido não deve reativar a divulgação.
  if ((edicao.vendas || edicao.corte) && !mapa) return;
  var limite = mapa ? corte : fim;
  var proxima = document.querySelector('#proxima');
  var texto = proxima && proxima.textContent;
  var chamada = document.querySelector('.links__label');
  var en = document.documentElement.lang === 'en';
  var link = document.createElement('a');
  var timer;

  function atualizar() {
    clearTimeout(timer);
    var agora = Date.now();
    link.remove();
    if (proxima) proxima.textContent = texto;
    if (!(agora < limite)) return;
    var abrirMapa = mapa && agora >= vendas;
    var alvo = agora < inicio ? inicio : mapa && agora < vendas ? vendas : limite;
    timer = setTimeout(atualizar, Math.min(alvo - agora, 2147483647));
    if (agora < inicio) return;
    if (proxima) {
      proxima.textContent = 'Réveillon ' + ano + ' confirmado. ';
      link.href = abrirMapa ? 'https://reservas.sirfisher.com.br/reveillon?evento=reveillon-' + ano + '#mapa' : '/whatsapp/';
      link.textContent = abrirMapa ? 'Consultar mesas no mapa' : 'Tenho interesse na festa';
      link.dataset.evt = abrirMapa ? 'click_reveillon_mapa' : 'click_whatsapp';
      link.dataset.position = 'abertura';
      proxima.appendChild(link);
    } else if (chamada) {
      link.href = '/reveillon/';
      link.hreflang = 'pt-BR';
      link.className = 'link-row';
      link.dataset.evt = 'click_reveillon';
      link.dataset.position = 'rodape';
      link.textContent = en ? "New Year's Eve " + (ano - 1) + ' (in Portuguese)' : 'Réveillon ' + ano + ' no Sir Fisher';
      chamada.after(link);
    }
  }

  atualizar();
  window.addEventListener('pageshow', atualizar);
})();
