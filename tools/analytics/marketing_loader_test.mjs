// deno test tools/analytics/marketing_loader_test.mjs
const PAGINAS = ['index.html', 'en/index.html', 'conheca/index.html', 'almoco-executivo/index.html',
  'cardapio/index.html', 'como-chegar/index.html', 'en/fish-and-chips/index.html', 'fish-and-chips/index.html',
  'guia/beira-mar/index.html', 'jardim-japones/index.html', 'por-do-sol/index.html', 'reservas/index.html',
  'en/menu/index.html', 'sobre/index.html', 'reveillon/index.html', 'frutos-do-mar/index.html']
  .map((p) => '../../' + p);

async function blocoMarketing(pagina) {
  const html = await Deno.readTextFile(new URL(pagina, import.meta.url));
  return [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)]
    .map((m) => m[1])
    .filter((s) => /sfAfterFirstPaint|gtag\('config'|fbq\('init'/.test(s))
    .join('\n');
}

function setup(block, readyState = 'loading', search = '') {
  const listeners = new Map();
  const timers = [];
  const scripts = [];
  const dataLayer = [];
  const frames = [];
  const window = {
    location: { search, href: 'https://www.sirfisher.com.br/eventos/' + search },
    requestAnimationFrame(callback) { frames.push(callback); },
    dataLayer,
    addEventListener(name, callback) { listeners.set(name, callback); },
    removeEventListener(name) { listeners.delete(name); },
  };
  const document = {
    referrer: 'https://www.google.com/search?q=private-fixture',
    readyState,
    createElement() { return {}; },
    head: { appendChild(script) { scripts.push(script.src); } },
    getElementsByTagName() { return [{ parentNode: { insertBefore(script) { scripts.push(script.src); } } }]; },
  };
  const setTimeout = (callback, ms) => { const t = { callback, ms, ativo: true }; timers.push(t); return t; };
  const clearTimeout = (t) => { if (t) t.ativo = false; };
  new Function('window', 'document', 'setTimeout', 'clearTimeout', 'fbq', 'dataLayer', 'location', block)(
    window, document, setTimeout, clearTimeout, (...args) => window.fbq(...args), dataLayer, window.location);
  const disparar = (ms) => timers.filter((t) => t.ativo && t.ms === ms).forEach((t) => { t.ativo = false; t.callback(); });
  return { listeners, timers, scripts, window, dataLayer, disparar, frames };
}

const paidBlock = await blocoMarketing('../../conheca/index.html');
const eventBlock = await blocoMarketing('../../eventos/index.html');
for (const search of ['', '?utm_source=ig&utm_medium=social&utm_campaign=eventos&utm_id=campaign-1&email=private-fixture#phone']) {
  Deno.test(`eventos: visita curta, origem e URL limpa ${search}`, () => {
    const s = setup(eventBlock, 'loading', search);
    if (s.scripts.length) throw new Error('SDK antes da pintura');
    s.frames.shift()(); s.frames.shift()();
    if (s.scripts.length !== 1) throw new Error('Visita curta não foi medida');
    s.disparar(1000);
    if (s.scripts.length !== 1) throw new Error('SDK duplicado');
    const config = s.dataLayer.find(x => x[0] === 'config' && x[1] === 'G-F40Z5Y9QT6')[2];
    if (config.page_location !== 'https://www.sirfisher.com.br/eventos/' ||
        config.page_referrer !== 'https://www.google.com/search') throw new Error('URL privada enviada');
    if (search && (config.campaign_source !== 'ig' || config.campaign_medium !== 'social' ||
        config.campaign_name !== 'eventos' || config.campaign_id !== 'campaign-1')) throw new Error('Origem perdida');
  });
}
Deno.test('eventos: aba em segundo plano mede no teto de 1 segundo', () => {
  const s = setup(eventBlock);
  s.disparar(1000);
  if (s.scripts.length !== 1) throw new Error('Visita sem frame não foi medida');
});
for (const search of ['?utm_source=chatgpt&utm_medium=paid', '?oppref=test-click']) {
  Deno.test(`pagina do anuncio: ${search} mede depois da pintura antes do load`, () => {
    const s = setup(paidBlock, 'loading', search);
    if (s.scripts.length) throw new Error('SDK antes da pintura');
    s.frames.shift()();
    if (s.scripts.length) throw new Error('SDK antes da primeira pintura');
    s.frames.shift()();
    if (s.scripts.length !== 1) throw new Error('Nao mediu trafego pago sem load');
    s.disparar(1000);
    if (s.scripts.length !== 1) throw new Error('SDK duplicado');
    let executed = false;
    s.window.sfAfterFirstPaint(() => { executed = true; });
    if (!executed) throw new Error('Pixel OpenAI tardio ficou bloqueado');
  });
}

Deno.test('pagina do anuncio: teto de 1 s mede campanha em aba sem animacao', () => {
  const s = setup(paidBlock, 'loading', '?utm_medium=cpc');
  s.disparar(1000);
  if (s.scripts.length !== 1) throw new Error('Campanha nao medida no teto');
  s.frames.shift()(); s.frames.shift()();
  if (s.scripts.length !== 1) throw new Error('SDK duplicado');
});

for (const pagina of PAGINAS) {
  const block = await blocoMarketing(pagina);

  // O cardapio nao tem o Pixel da Meta: so o gtag entra.
  const pixel = block.includes("fbq('init'");
  const sdks = pixel ? 2 : 1;

  Deno.test(`${pagina}: visita paga mede uma vez, sem esperar clique ou load`, () => {
    for (const query of ['?gclid=fixture', '?gbraid=fixture', '?wbraid=fixture', '?oppref=fixture',
        '?utm_medium=paid_social', '?utm_medium=cpc', '?utm_medium=paid']) {
      const s = setup(block, 'loading', query);
      if (s.scripts.length) throw new Error('SDK antes da pintura');
      s.disparar(1000);
      if (s.scripts.length !== sdks) throw new Error('Nao mediu a chegada ' + query);
      s.frames.shift()(); s.frames.shift()();
      s.disparar(15000);
      if (s.scripts.length !== sdks) throw new Error('Mediu a visita duas vezes');
    }
  });

  Deno.test(`${pagina}: enfileira eventos e so baixa SDKs 7 s depois do load`, () => {
    const s = setup(block);
    if (s.scripts.length) throw new Error('SDK baixado antes do load');
    if (s.dataLayer.length !== 6 || (pixel && s.window.fbq.queue.length !== 2)) throw new Error('Perdeu a fila inicial');
    const consent = Array.from(s.dataLayer[0]);
    if (consent[0] !== 'consent' || consent[1] !== 'default' ||
      ['ad_storage', 'ad_user_data', 'ad_personalization'].some((key) => consent[2][key] !== 'denied')) {
      throw new Error('Publicidade nao iniciou com consentimento negado antes da configuracao');
    }
    s.listeners.get('load')();
    if (s.scripts.length) throw new Error('SDK baixado junto com o load');
    s.disparar(7000);
    if (s.scripts.length !== sdks) throw new Error(`Esperava ${sdks} SDK(s), veio ${s.scripts}`);
    s.disparar(15000);
    if (s.scripts.length !== sdks) throw new Error('SDK duplicado');
  });

  Deno.test(`${pagina}: primeira interacao antecipa os SDKs sem duplicar`, () => {
    const s = setup(block);
    if (pixel) s.window.fbq('track', 'Contact');
    s.listeners.get('touchstart')({ type: 'touchstart' });
    if (s.scripts.length !== sdks || (pixel && s.window.fbq.queue.length !== 3)) throw new Error('Perdeu evento ou nao carregou');
    s.listeners.get('load')?.();
    s.disparar(7000);
    s.disparar(15000);
    if (s.scripts.length !== sdks) throw new Error('SDK duplicado');
  });

  Deno.test(`${pagina}: pointermove sem deslocamento (sintetico) nao conta como interacao`, () => {
    const s = setup(block);
    s.listeners.get('pointermove')({ type: 'pointermove', movementX: 0, movementY: 0 });
    if (s.scripts.length) throw new Error('SDK baixado por pointermove sintetico');
    s.listeners.get('pointermove')({ type: 'pointermove', movementX: 3, movementY: 1 });
    if (s.scripts.length !== sdks) throw new Error('Movimento real do mouse nao carregou os SDKs');
  });

  Deno.test(`${pagina}: teto carrega SDKs mesmo sem load`, () => {
    const s = setup(block);
    s.disparar(15000);
    if (s.scripts.length !== sdks) throw new Error('SDK permaneceu bloqueado');
  });

  Deno.test(`${pagina}: carregador pedido depois de pronto roda na hora`, () => {
    const s = setup(block, 'complete');
    s.disparar(7000);
    let rodou = false;
    s.window.sfAfterFirstPaint(() => { rodou = true; });
    if (!rodou) throw new Error('atribuicao.js ficaria sem o pixel');
  });
}
