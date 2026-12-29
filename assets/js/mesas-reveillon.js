// Mesma edição e leituras públicas do mapa. O HTML inicial também serve às
// prévias de links e a quem estiver sem conexão com o portal.
(function () {
  'use strict';
  const inicio = Date.parse('2026-12-31T20:00:00-03:00');
  const fim = Date.parse('2027-01-01T02:00:00-03:00');
  const retirar = Date.parse('2027-01-02T00:00:00-03:00');
  if (Date.now() >= retirar) return;
  const api = 'https://lucpxoynpvogkvzepagi.supabase.co/rest/v1/';
  const publica = 'sb_publishable_MrmIRQL5aE7yI_0Tu1jnmQ_CJKyDelF';
  const en = document.documentElement.lang.startsWith('en');
  const original = new Map(Array.from(document.querySelectorAll('[data-rv]'), el => [el, el.textContent]));
  const categorias = document.querySelectorAll('[data-rv-tipo]');
  let avisos = {};
  let emCurso, proxima;

  // O FAQ visível vem do mesmo JSON-LD. Conserve os links e o texto inicial
  // para poder desfazer qualquer estado, inclusive após falha de rede.
  const atualizarDados = [];
  for (const node of document.querySelectorAll('script[type="application/ld+json"]')) {
    let dado;
    try { dado = JSON.parse(node.textContent); } catch { continue; }
    if (dado['@type'] === 'FAQPage') {
      const pergunta = dado.mainEntity.find(q => q['@id']?.endsWith('#mesas-reveillon'));
      if (!pergunta) continue;
      const titulo = Array.from(document.querySelectorAll('summary, h3')).find(h => h.textContent === pergunta.name);
      if (!titulo) continue;
      const resposta = pergunta.acceptedAnswer;
      const base = resposta.text;
      const aviso = document.createTextNode('');
      const direta = !!categorias.length;
      if (direta) titulo.nextElementSibling.prepend(aviso);
      else titulo.nextElementSibling.append(aviso);
      atualizarDados.push(() => {
        const frase = avisos.resumo || '';
        let extra = '';
        if (frase && direta) extra = frase + ' ';
        else if (frase && en) extra = ' New Year’s Eve on 31 December 2026 · ' + frase;
        else if (frase) extra = ' Réveillon de 31/12/2026 · ' + frase;
        if (aviso.data === extra) return;
        aviso.data = extra;
        resposta.text = direta ? extra + base : base + extra;
        node.textContent = JSON.stringify(dado);
      });
    }
    if (dado['@type'] === 'Event') {
      atualizarDados.push(tipos => {
        for (const oferta of dado.offers) {
          const estado = tipos.get(oferta.sku)?.estado;
          if (estado) oferta.availability = 'https://schema.org/' + estado;
          else delete oferta.availability;
        }
        const json = JSON.stringify(dado);
        if (node.textContent !== json) node.textContent = json;
      });
    }
  }

  function exibir() {
    document.querySelectorAll('[data-rv]').forEach(el => {
      const texto = avisos[el.dataset.rv] || original.get(el) || '';
      if (el.textContent !== texto) el.textContent = texto;
    });
  }

  function mostrar(textos, tipos = new Map()) {
    avisos = textos;
    exibir();
    categorias.forEach(el => {
      const tipo = tipos.get(el.dataset.rvTipo);
      const texto = tipo?.livres ? (tipo.livres === 1 ? '1 disponível' : tipo.livres + ' disponíveis')
        : tipo?.estado === 'SoldOut' ? (el.dataset.rvTipo === 'bistro' ? 'Esgotado' : 'Esgotada') : '';
      el.classList.toggle('livre', !!tipo?.livres);
      if (el.textContent !== texto) el.textContent = texto;
    });
    atualizarDados.forEach(atualizar => atualizar(tipos));
  }

  function textos(livres, tipos, esgotado) {
    if (esgotado) return {
      curto: en ? 'Sold out' : 'Mesas esgotadas',
      resumo: en ? "All New Year's Eve tables are booked." : 'As mesas do Réveillon estão esgotadas.',
      oferta: 'Se uma mesa for liberada, ela aparecerá no mapa.'
    };
    const n = livres.length;
    if (!n) return {
      curto: en ? 'Check the map' : 'Ver mapa',
      resumo: en ? 'No tables are available right now.' : 'Não há mesas livres no momento.',
      oferta: 'Nenhuma mesa livre no momento. Acompanhe o mapa.'
    };
    const soUma = n === 1;
    const tipo = soUma && tipos.find(t => t.id === livres[0].type_id);
    const bistro = tipo?.code === 'bistro';
    const lugares = tipo?.included_people;
    const curto = en ? (soUma ? '1 table left' : n + ' tables available')
      : (soUma ? (bistro ? '1 bistrô livre' : '1 mesa livre') : n + ' mesas livres');
    const sub = soUma && lugares
      ? (en ? (bistro ? 'High-top' : 'Table') + ' for ' + lugares + ' · View map'
            : 'Para ' + lugares + ' pessoas · Ver mapa') : '';
    const resumo = en
      ? (soUma ? (bistro ? 'One high-top table' : 'One table') + ' for ' + lugares + ' is available.' : n + ' tables are available.')
      : (soUma ? 'Resta ' + (bistro ? '1 bistrô' : '1 mesa') + ' para ' + lugares + ' pessoas.' : 'Há ' + n + ' mesas livres.');
    return {
      curto, sub, resumo,
      oferta: soUma ? tipo.name + ' ' + livres[0].label + ' para ' + lugares + ' pessoas' : 'Escolha sua mesa no mapa',
      mapa: soUma ? 'Ver ' + (bistro ? 'bistrô' : 'mesa') + ' e fazer pré-reserva' : 'Escolher minha mesa'
    };
  }

  async function ler(caminho, signal, params = {}) {
    const resp = await fetch(api + caminho, {
      signal, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer',
      headers: { apikey: publica, 'Content-Type': 'application/json' }, ...params
    });
    if (!resp.ok) throw new Error('Consulta indisponível');
    return resp.json();
  }

  // A consulta do mapa agrupa bloqueios e reservas. Para anunciar esgotamento
  // exigimos confirmação de cada mesa oferecida, ignorando as bloqueadas.
  function esgotou(mesas, estados) {
    const oferta = mesas.filter(m => estados.get(m.id) !== 'bloqueada');
    return oferta.length > 0 && oferta.every(m => m.state === 'reservada' && estados.get(m.id) === 'reservada');
  }

  function encerrar() {
    const acabou = Date.now() >= fim;
    const curto = en ? (acabou ? 'Event ended' : 'Bookings closed')
      : (acabou ? 'Evento encerrado' : 'Vendas encerradas');
    mostrar({ curto, resumo: curto + '.', oferta: acabou ? 'Obrigado por celebrar com a gente!' : 'Confira sua mesa no mapa.' });
    if (Date.now() >= retirar) {
      document.querySelectorAll('[data-ate="2027-01-01"]').forEach(el => { el.hidden = true; });
      document.querySelectorAll('[data-de="2027-01-02"]').forEach(el => { el.hidden = false; });
    } else {
      proxima = setTimeout(atualizar, (acabou ? retirar : fim) - Date.now());
    }
  }

  async function atualizar() {
    if (document.hidden || emCurso) return;
    clearTimeout(proxima);
    if (Date.now() >= inicio) return encerrar();
    const pedido = emCurso = new AbortController();
    const limite = setTimeout(() => pedido.abort(), 6500);
    try {
      const { event, tables, types } = await ler('rpc/rv_public_event', pedido.signal, {
        method: 'POST', body: JSON.stringify({ p_slug: 'reveillon-2027' })
      });
      if (event?.slug !== 'reveillon-2027' || !event.id || typeof event.sales_open !== 'boolean'
          || !Array.isArray(types) || !Array.isArray(tables) || !tables.length
          || !tables.every(m => m.id && m.label && ['livre','reservada','negociacao','bloqueada'].includes(m.state)
            && types.some(t => t.id === m.type_id && t.name && t.included_people > 0))) throw new Error('Mapa incompleto');
      if (emCurso !== pedido || Date.now() >= inicio) return;
      if (!event.sales_open) {
        mostrar({ curto: en ? 'Bookings closed' : 'Vendas encerradas',
          resumo: en ? 'Bookings for the party are closed.' : 'As vendas para a festa estão encerradas.',
          oferta: 'Confira os detalhes da sua reserva.' });
        return;
      }
      const ativas = tables.filter(m => m.state !== 'bloqueada');
      const livres = ativas.filter(m => m.state === 'livre');
      let estados = new Map();
      if ((categorias.length || !livres.length) && ativas.some(m => m.state === 'reservada')) {
        try {
          const lista = await ler('rv_table_state?select=table_id,state&event_id=eq.' + encodeURIComponent(event.id), pedido.signal);
          estados = new Map(lista.map(linha => [linha.table_id, linha.state]));
        } catch { /* Sem confirmação, não anunciar esgotamento. */ }
      }
      if (emCurso !== pedido || Date.now() >= inicio) return;
      // Uma liberação entre as duas consultas não pode deixar a página
      // anunciando lotação. Sem confirmação, o link do mapa segue visível.
      if (!livres.length && ativas.every(m => m.state === 'reservada')
          && ativas.some(m => !['reservada', 'bloqueada'].includes(estados.get(m.id)))) {
        mostrar({});
        return;
      }
      const porTipo = new Map();
      for (const t of types) {
        const mesas = ativas.filter(m => m.type_id === t.id);
        const n = mesas.filter(m => m.state === 'livre').length;
        porTipo.set(t.code, { livres: n, estado: n ? 'InStock' : esgotou(mesas, estados) ? 'SoldOut' : null });
      }
      mostrar(textos(livres, types, esgotou(ativas, estados)), porTipo);
    } catch {
      if (emCurso === pedido) mostrar({});
    } finally {
      clearTimeout(limite);
      if (emCurso === pedido) {
        emCurso = null;
        proxima = setTimeout(atualizar, Math.min(20000, inicio - Date.now()));
      }
    }
  }

  function pausar() {
    clearTimeout(proxima);
    emCurso?.abort();
    emCurso = null;
    mostrar({});
  }
  document.addEventListener('sf-mesas-exibir', exibir);
  document.addEventListener('visibilitychange', () => document.hidden ? pausar() : atualizar());
  window.addEventListener('pagehide', pausar);
  window.addEventListener('pageshow', e => { if (e.persisted) atualizar(); });
  window.addEventListener('online', atualizar);
  atualizar();
})();
