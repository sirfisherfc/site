/* ===========================================================================
   Sir Fisher | Portal do cardapio
   ---------------------------------------------------------------------------
   O que este arquivo faz, e o que ele deliberadamente NAO faz.

   FAZ
   - Desenha o catalogo inteiro em rolagem vertical comum. Nome, preco, porcao
     confirmada e descricao curta ficam na propria lista: abrir um produto
     nunca e necessario para descobrir quanto custa ou quanto vem.
   - Atalhos com nomes escritos e busca opcional. Nenhum produto depende de
     carrossel, gesto lateral, icone sem texto ou filtro para ser alcancado.
   - Detalhe com endereco proprio, para o botao Voltar do navegador funcionar
     e a lista voltar na mesma posicao.
   - Le primeiro a copia estatica (pintura imediata) e depois confere a
     publicacao ao vivo. Conteudo novo nao empurra a leitura de quem esta no
     meio da pagina: aparece um aviso discreto para trocar quando quiser.

   NAO FAZ
   - Carrinho, selecao pessoal, contador, subtotal, favoritos, botao de
     finalizar ou tela para mostrar ao garcom. O cliente le, decide e pede
     falando. A consulta pode terminar em qualquer produto, sem clique nenhum.
   - Nao afirma compatibilidade alimentar. As marcacoes vem do cardapio
     impresso, ainda sem conferencia da cozinha, e vao sempre com essa ressalva.
   - Nao manda texto de busca nem preferencia alimentar para analytics.
   =========================================================================== */

(function () {
  'use strict';

  var PAGINA_INGLESA = document.documentElement.dataset.menuLanguage === 'en';
  var RAIZ_SITE = PAGINA_INGLESA ? '../../' : '../';
  var CAMINHO_ESTATICO = PAGINA_INGLESA ? '../../cardapio/dados/cardapio.json' : './dados/cardapio.json';
  var SUPABASE_URL = 'https://lucpxoynpvogkvzepagi.supabase.co';
  // Chave anonima para a publicacao ativa e os IDs dos itens esgotados.
  var SUPABASE_ANON = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imx1Y3B4b3lucHZvZ2t2emVwYWdpIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODM2MDYxNzQsImV4cCI6MjA5OTE4MjE3NH0.r0XGYX1KqAXQA4g9uoUAFLFTEaWUEXobWqyKVe0_SnE';

  // Origem autorizada a mandar uma previa para esta pagina. E o painel de
  // gestao, que embute o portal num iframe para o operador ver o rascunho
  // exatamente como o cliente vera. So renderiza: a previa nunca escreve nada.
  var ORIGEM_PREVIA = 'https://admin.sirfisher.com.br';

  var estado = {
    dados: null,
    pendente: null,        // publicacao mais nova, esperando o cliente aceitar
    esgotados: null,
    consultandoEstoque: false,
    referenciaEstatica: null,
    falhaAtualizacao: false,
    rolagemGuardada: 0,
    origemCopia: 'estatica',
    carregadoEm: null
  };

  // -------------------------------------------------------------------------
  // Utilidades
  // -------------------------------------------------------------------------

  function $(sel, raiz) { return (raiz || document).querySelector(sel); }
  function $$(sel, raiz) {
    return Array.prototype.slice.call((raiz || document).querySelectorAll(sel));
  }

  function esc(texto) {
    if (texto === null || texto === undefined) return '';
    return String(texto)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function semAcento(texto) {
    return String(texto || '').toLowerCase()
      .normalize('NFD').replace(/[̀-ͯ]/g, '');
  }

  function dinheiro(centavos) {
    if (centavos === null || centavos === undefined) return '';
    var valor = (centavos / 100).toFixed(2);
    return 'R$ ' + (LANG === 'en' ? valor : valor.replace('.', ','));
  }

  // -------------------------------------------------------------------------
  // Idioma
  // -------------------------------------------------------------------------
  // Portugues e o padrao. Ingles so com ?lang=en ou com a escolha salva (o
  // script do <head> decide e marca data-lang), nunca pelo idioma do
  // navegador: o Google le esta pagina com navegador em ingles e precisa
  // continuar vendo o cardapio em portugues. Os textos em ingles ficam em
  // cardapio-en.js; preco, porcao, foto e ordem sao sempre os da publicacao.
  var EN = window.SF_CARDAPIO_EN || null;
  var LANG = (EN && document.documentElement.getAttribute('data-lang') === 'en') ? 'en' : 'pt';

  var UI_PT = {
    secaoPadrao: 'Cardápio',
    cabecalho: 'Cardápio do Sir Fisher',
    indicacoes: 'O que pedir no Sir Fisher',
    trocarIdioma: 'Menu in English →',
    semEstoque: 'Hoje não temos',
    semEstoqueItem: 'Hoje não temos este item',
    contem: 'Contém',
    verDetalhes: 'Ver detalhes',
    item: 'item',
    itens: 'itens',
    legendaTitulo: 'Legenda de alérgenos',
    legendaAtalho: 'Alérgenos',
    legendaIntro: 'Alérgenos indicados no cardápio.',
    legendaAviso: '<p><strong>ALERGIA? AVISE ANTES DO PEDIDO:</strong> pode ter contaminação cruzada.</p>',
    voltarTopo: 'Voltar ao começo do cardápio',
    rodapeCasa: '<p><strong>Informações da casa:</strong> Não aceitamos cheques. &bull; Taxa de serviço (10%) é opcional (Lei Federal nº 13.419/2017).</p>' +
      '<p><strong>Formas de pagamento:</strong> Dinheiro, PIX, Cartões de Débito e Crédito (Visa, Mastercard, Elo, Hipercard, American Express).</p>' +
      '<p><strong>Atendimento ao Consumidor:</strong> DECON-CE 0800 275 8001 / (85) 3459-6320 &bull; PROCON Fortaleza 151.</p>',
    linkRestaurante: 'Página do restaurante',
    linkReservar: 'Reservar mesa',
    linkChegar: 'Como chegar',
    linkLigar: 'Ligar',
    porcao: 'Porção',
    contemLista: 'Contém: ',
    confirmadoCozinha: 'Confirmado pela cozinha:',
    alimentarPadrao: 'Se você tem alergia ou restrição alimentar, avise a equipe antes de pedir.',
    alimentarTitulo: 'Informação alimentar',
    precoConsulta: 'Preço sob consulta',
    jaVemCom: 'Já vem com',
    voceEscolhe: 'Você escolhe',
    opcoesPrecos: 'Opções e preços',
    opcoesNota: 'Diga ao garçom qual você prefere.',
    adicionais: 'Adicionais',
    adicionaisNota: 'Valor somado ao preço do prato, se você pedir.',
    nomeOriginal: '',
    buscaCurta: 'Digite pelo menos duas letras.',
    buscaRestricao: '<p><b>Sobre alergias e restrições, fale com a equipe.</b></p><p>Nossos pratos são preparados na mesma cozinha e todos os fritos usam o mesmo óleo. Para sua segurança em casos de alergias ou intolerâncias alimentares, avise a equipe antes de fazer o pedido: a pedido, fritamos em panela separada.</p>',
    buscaVazia: '<p><b>Nenhum item encontrado.</b></p><p>Tente o nome do prato ou de um ingrediente.</p>',
    encontrado: 'item encontrado',
    encontrados: 'itens encontrados',
    hojeNaoTemos: 'hoje não temos',
    atualizado: 'O cardápio foi atualizado pelo restaurante.',
    verAtualizado: 'Ver o cardápio atualizado',
    falhaTitulo: 'Não conseguimos carregar o cardápio',
    falhaTexto: 'Verifique a conexão e tente novamente. Se precisar, peça ajuda à equipe.',
    tentarDeNovo: 'Tentar de novo'
  };

  function T(chave) {
    if (LANG === 'en' && EN.ui[chave] !== undefined) return EN.ui[chave];
    return UI_PT[chave] !== undefined ? UI_PT[chave] : '';
  }

  function rotuloAlergeno(rotulo) {
    return LANG === 'en' ? (EN.alergenos[rotulo] || rotulo) : rotulo;
  }

  function traduzirFrase(texto) {
    return texto && EN.frases[texto] ? EN.frases[texto] : texto;
  }

  function traduzirPorcao(texto) {
    if (!texto) return texto;
    var s = String(texto);
    EN.porcao.forEach(function (par) { s = s.replace(par[0], par[1]); });
    return s;
  }

  // Devolve uma copia dos dados com os textos em ingles. Lista traduzida so
  // vale se tiver o mesmo tamanho da original; senao fica o portugues, que
  // e melhor do que um item trocado.
  function localizar(dados) {
    if (LANG !== 'en' || !dados || !dados.produtos) return dados;
    var d = JSON.parse(JSON.stringify(dados));
    if (d.aviso_estado) d.aviso_estado = EN.frases[d.aviso_estado] || EN.avisoEstadoPadrao;
    (d.categorias || []).forEach(function (c) {
      var tc = EN.categorias[c.id];
      if (tc) {
        c.nome = tc.nome || c.nome;
        if (tc.resumo !== undefined) c.resumo = tc.resumo;
      }
      (c.subgrupos || []).forEach(function (sub) {
        if (EN.subgrupos[sub.id]) sub.nome = EN.subgrupos[sub.id];
      });
    });
    d.produtos.forEach(function (p) {
      if (p.porcao) {
        p.porcao.texto = traduzirPorcao(p.porcao.texto);
        p.porcao.detalhes = (p.porcao.detalhes || []).map(traduzirPorcao);
        p.porcao.nota = traduzirFrase(p.porcao.nota);
      }
      if (p.alimentar) p.alimentar.texto = traduzirFrase(p.alimentar.texto);
      var tp = EN.produtos[p.id];
      if (!tp) return;
      var base = estado.referenciaEstatica && estado.referenciaEstatica.get(p.id);
      function traducaoEmDia(campo) {
        return base && JSON.stringify(base[campo] ?? null) === JSON.stringify(p[campo] ?? null);
      }
      var descricaoEmDia = traducaoEmDia('descricao');
      if (tp.nome && tp.nome !== p.nome && traducaoEmDia('nome')) {
        p.nome_original = p.nome;
        p.nome = tp.nome;
      }
      if (tp.descritor !== undefined && traducaoEmDia('descritor')) p.descritor = tp.descritor;
      if (descricaoEmDia && traducaoEmDia('detalhe')) p.detalhe = tp.detalhe || tp.descricao || '';
      if (tp.descricao !== undefined && descricaoEmDia) p.descricao = tp.descricao;
      if (tp.inclui && p.inclui && traducaoEmDia('inclui') && tp.inclui.length === p.inclui.length) p.inclui = tp.inclui.slice();
      if (tp.opcoes && p.opcoes && traducaoEmDia('opcoes') && tp.opcoes.length === p.opcoes.length) {
        p.opcoes = p.opcoes.map(function (o, i) { return Object.assign({}, o, { texto: tp.opcoes[i] }); });
      }
      (p.variantes || []).forEach(function (v) {
        if (tp.variantes && tp.variantes[v.nome]) v.nome = tp.variantes[v.nome];
      });
      (p.adicionais || []).forEach(function (a) {
        if (tp.adicionais && tp.adicionais[a.nome]) a.nome = tp.adicionais[a.nome];
      });
      if (p.foto) p.foto.alt = p.nome;
      // Busca em ingles: acrescenta as palavras traduzidas ao indice.
      p.busca = (p.busca || '') + ' ' + semAcento([p.nome, p.descritor, p.descricao]
        .concat(p.inclui || [], (p.opcoes || []).map(function (o) { return o.texto; })).join(' '));
    });
    return d;
  }

  function aplicarIdiomaEstatico() {
    var troca = $('#trocar-idioma');
    if (troca) {
      troca.textContent = T('trocarIdioma');
      if (PAGINA_INGLESA) {
        var portugues = new URL('../../cardapio/', location.href);
        portugues.search = location.search;
        portugues.searchParams.set('lang', 'pt');
        portugues.hash = location.hash;
        troca.href = portugues.href;
      } else {
        troca.setAttribute('href', '?lang=' + (LANG === 'en' ? 'pt' : 'en'));
      }
      troca.setAttribute('hreflang', LANG === 'en' ? 'pt-BR' : 'en');
      troca.setAttribute('lang', LANG === 'en' ? 'pt-BR' : 'en');
    }
    if (LANG !== 'en') return;
    document.title = T('titulo');
    var meta = $('meta[name="description"]');
    if (meta) meta.setAttribute('content', T('descricao'));
    $$('[data-i18n]').forEach(function (el) { el.textContent = T(el.getAttribute('data-i18n')); });
    if (LANG === 'en') {
      $$('[data-i18n-en]').forEach(function (el) { el.textContent = T(el.getAttribute('data-i18n-en')); });
    }
    $$('[data-i18n-aria]').forEach(function (el) { el.setAttribute('aria-label', T(el.getAttribute('data-i18n-aria'))); });
    $$('[data-i18n-placeholder]').forEach(function (el) { el.setAttribute('placeholder', T(el.getAttribute('data-i18n-placeholder'))); });
  }

  function dataCurta(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d)) return '';
    return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' });
  }

  // Eventos de consulta. Sao sinais de leitura, nunca confirmacao de escolha
  // ou de venda: o cliente pode ler o item na lista e pedir ao garcom sem
  // tocar em nada. Nenhum texto digitado e nenhuma preferencia alimentar sai
  // daqui — so contagens.
  function sinal(nome, carga) {
    try {
      window.dataLayer = window.dataLayer || [];
      window.dataLayer.push(Object.assign({ event: nome }, carga || {}));
      if (typeof window.gtag === 'function') window.gtag('event', nome, carga || {});
    } catch (e) { /* medicao nunca pode quebrar a leitura */ }
  }

  // -------------------------------------------------------------------------
  // Informacao alimentar
  // -------------------------------------------------------------------------

  // Os dez rotulos do cardapio impresso, preservados como estao na fonte.
  // LACTOSE e LEITE sao rotulos distintos no documento e continuam distintos
  // aqui: nao foram fundidos numa taxonomia regulatoria.
  // PNGs originais de 400x200, copiados sem alteracao. O nome traz os dez
  // primeiros caracteres do SHA-256 dos bytes. Ao trocar a fonte, usar outro
  // nome/hash. O SVG recorta apenas o desenho, com 2px de margem na fonte:
  // janela 107x107 em (24,35), ou (35,35) para OVO, escalada para 24x24.
  // O prerender le estes mesmos fragmentos; as URLs ficam iguais com/sem JS.
  var GLIFOS = {
    'GLÚTEN': '<image href="../assets/img/alergenos/gluten.829f0274bc.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'LACTOSE': '<image href="../assets/img/alergenos/lactose.e905946b9f.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'LEITE': '<image href="../assets/img/alergenos/leite.4818bdcb40.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'OVO': '<image href="../assets/img/alergenos/ovo.c4647ea636.png" x="-7.850467" y="-7.850467" width="89.719626" height="44.859813"/>',
    'PEIXE': '<image href="../assets/img/alergenos/peixe.934feee8dd.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'CRUSTÁCEOS': '<image href="../assets/img/alergenos/crustaceos.a47eb1852d.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'SOJA': '<image href="../assets/img/alergenos/soja.68025c9c0f.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'CASTANHAS': '<image href="../assets/img/alergenos/castanhas.9b8f24d44e.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'AMÊNDOAS': '<image href="../assets/img/alergenos/amendoas.455034c890.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>',
    'CORANTES': '<image href="../assets/img/alergenos/corantes.2edec260a3.png" x="-5.383178" y="-7.850467" width="89.719626" height="44.859813"/>'
  };
  if (PAGINA_INGLESA) {
    Object.keys(GLIFOS).forEach(function (rotulo) {
      GLIFOS[rotulo] = GLIFOS[rotulo].replace('../assets/', RAIZ_SITE + 'assets/');
    });
  }

  // Termos que descrevem restricao alimentar, nao ingrediente. Buscar por
  // "gluten" nao pode devolver uma lista que pareca uma classificacao segura:
  // devolve a orientacao correta, que e falar com a equipe.
  var TERMOS_RESTRICAO = [
    'gluten', 'lactose', 'alergia', 'alergias', 'alergico', 'alergica',
    'alergenos', 'alergeno', 'celiaco', 'celiaca', 'intolerancia',
    'intolerante', 'vegano', 'vegana', 'vegetariano', 'vegetariana',
    'sem gluten', 'sem lactose', 'sem leite', 'zero gluten', 'diabetico',
    'allergy', 'allergies', 'allergic', 'allergen', 'celiac', 'coeliac',
    'intolerance', 'intolerant', 'vegan', 'vegetarian', 'gluten free',
    'gluten-free', 'dairy free', 'dairy-free', 'lactose free', 'nut', 'nuts',
    'diabetic'
  ];

  function ehTermoDeRestricao(consulta) {
    var q = semAcento(consulta).trim();
    return TERMOS_RESTRICAO.some(function (t) {
      return q === t || q === 'sem ' + t || q.indexOf(t) === 0;
    });
  }

  function alergenoHTML(rotulo) {
    var glifo = GLIFOS[rotulo] || '<circle cx="12" cy="12" r="8"/>';
    return '<span class="alergeno">' +
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + glifo + '</svg>' +
      esc(rotuloAlergeno(rotulo)) + '</span>';
  }

  // -------------------------------------------------------------------------
  // Leitura dos dados
  // -------------------------------------------------------------------------

  // O catalogo publicado vem embutido na propria pagina: a primeira pintura
  // nao espera uma segunda requisicao, o que conta muito num celular com
  // 4G ruim na calcada da Beira-Mar. O arquivo em dados/cardapio.json e a
  // mesma saida e serve de reserva.
  function lerEstatico() {
    var embutido = document.getElementById('cardapio-dados');
    if (embutido && embutido.textContent.trim()) {
      try {
        return Promise.resolve(JSON.parse(embutido.textContent));
      } catch (e) { /* cai para o arquivo */ }
    }
    return fetch(CAMINHO_ESTATICO, { cache: 'no-cache' })
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      });
  }

  function lerDadosPublicos(caminho) {
    if (!SUPABASE_ANON) return Promise.reject(new Error('sem chave publica'));
    var controle = new AbortController();
    var prazo = setTimeout(function () { controle.abort(); }, 6000);
    return fetch(SUPABASE_URL + '/rest/v1/' + caminho, {
      headers: { apikey: SUPABASE_ANON, Authorization: 'Bearer ' + SUPABASE_ANON },
      signal: controle.signal,
      cache: 'no-store'
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).finally(function () { clearTimeout(prazo); });
  }

  function lerAoVivo() {
    return lerDadosPublicos('cardapio_publico?select=versao,publicado_em,conteudo').then(function (linhas) {
      if (!linhas || !linhas.length) throw new Error('sem publicacao ativa');
      var linha = linhas[0];
      var conteudo = linha.conteudo;
      conteudo.versao = linha.versao;
      conteudo.publicado_em = linha.publicado_em;
      return conteudo;
    });
  }

  function produtosVisiveis() {
    var produtos = estado.dados.produtos;
    if (estado.origemCopia === 'previa') return produtos;
    if (estado.esgotados === null) return produtos.filter(function (p) { return p.disponivel !== false; });
    return produtos.filter(function (p) { return !estado.esgotados.has(p.id); })
      .map(function (p) { return p.disponivel ? p : Object.assign({}, p, { disponivel: true }); });
  }

  function conferirEstoque() {
    if (document.hidden || estado.origemCopia === 'previa' || estado.consultandoEstoque) return;
    estado.consultandoEstoque = true;
    lerDadosPublicos('cardapio_esgotados?select=produto_id').then(function (linhas) {
      if (estado.origemCopia === 'previa') return;
      var anterior = estado.esgotados;
      var ids = linhas.map(function (linha) { return linha.produto_id; });
      var esgotados = new Set(ids);
      if (anterior && anterior.size === esgotados.size && ids.every(function (id) { return anterior.has(id); })) return;
      estado.esgotados = esgotados;
      if (!estado.dados) return;
      desenharCatalogo();
      if (location.hash.indexOf('#p-') === 0 && esgotados.has(location.hash.slice(3))) fecharDetalhe(true);
      if (!$('#painel-busca').hidden) buscar($('#busca').value, false);
    }).catch(function () {
      // Mantem o ultimo estoque conhecido se a rede da mesa cair.
    }).finally(function () { estado.consultandoEstoque = false; });
  }

  // -------------------------------------------------------------------------
  // Desenho do catalogo
  // -------------------------------------------------------------------------

  function brasaoSVG() {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5l-8-3z"/>' +
      '<path d="M8.5 12c1.5-2 3.5-3 5-3s2.5.6 2.5 1.5-1 1.5-2.5 1.5-3.5 1-5 3"/></svg>';
  }

  function fotoHTML(produto, grande) {
    var classe = grande ? 'detalhe__foto' : 'item__foto';
    if (!produto.foto) {
      // Sem foto real o produto recebe o brasao, igual para todos. Nunca a
      // foto de outro prato para tapar o buraco.
      return '<div class="' + classe + ' ' + classe + '--vazia" role="img" ' +
        'aria-label="Ainda sem foto deste prato">' + brasaoSVG() + '</div>';
    }
    var f = produto.foto;
    // Foto enviada pelo painel vive no Storage e chega como URL pronta. Foto
    // antiga do site continua vindo por base + larguras, com avif/webp/jpg.
    if (f.url) {
      return '<div class="' + classe + '">' +
        '<img src="' + esc(f.url) + '" alt="' + esc(f.alt || '') + '" ' +
        'loading="lazy" decoding="async"></div>';
    }
    var base = RAIZ_SITE + 'assets/img/' + f.base + '-';
    var larguras = f.larguras;
    // A miniatura tem 112 px: toda foto antiga de 440 tem tambem uma versao de
    // 240 (assets/img/*-240.*), que o navegador escolhe pelo sizes abaixo.
    var candidatas = !grande && larguras[0] === 440 ? [240].concat(larguras) : larguras;
    function conj(ext) {
      return candidatas.map(function (w) { return base + w + '.' + ext + ' ' + w + 'w'; }).join(', ');
    }
    var tamanhos = grande ? '(max-width: 880px) 100vw, 880px' : '112px';
    return '<div class="' + classe + '"><picture>' +
      '<source type="image/avif" srcset="' + esc(conj('avif')) + '" sizes="' + tamanhos + '">' +
      '<source type="image/webp" srcset="' + esc(conj('webp')) + '" sizes="' + tamanhos + '">' +
      '<img src="' + esc(base + larguras[0] + '.jpg') + '" alt="' + esc(f.alt) + '" ' +
      'loading="lazy" decoding="async" width="' + larguras[0] + '" height="' + larguras[0] + '">' +
      '</picture></div>';
  }

  function precoHTML(produto) {
    var p = produto.preco;
    if (p.tipo === 'ausente' || p.tipo === 'faixa') {
      return '';
    }
    return '<span class="item__preco">' + dinheiro(p.centavos) + '</span>';
  }

  function porcaoHTML(produto) {
    var p = produto.porcao;
    if (p && p.texto) {
      return '<span class="item__porcao">' + esc(p.texto) + '</span>';
    }
    return '';
  }

  function selosHTML(produto) {
    var selos = [];
    if (!produto.disponivel) {
      selos.push('<span class="selo selo--esgotado">' + esc(T('semEstoque')) + '</span>');
    }
    produto.adicionais.forEach(function (a) {
      selos.push('<span class="selo selo--adicional">' + esc(a.nome) + ' + ' +
        dinheiro(a.preco_centavos) + '</span>');
    });
    return selos.join('');
  }

  function alergenosCardHTML(produto) {
    var a = produto.alimentar;
    if (!a || !a.declarados || !a.declarados.length) return '';
    return '<div class="item__alergenos">' + a.declarados.map(function (rotulo) {
      var glifo = GLIFOS[rotulo] || '<circle cx="12" cy="12" r="8"/>';
      return '<span class="item__alergeno" title="' + esc(T('contem') + ' ' + rotuloAlergeno(rotulo)) + '">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" ' +
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + glifo + '</svg>' +
        '<span class="visivel-so-leitor">' + esc(T('contem') + ' ' + rotuloAlergeno(rotulo)) + '</span></span>';
    }).join('') + '</div>';
  }

  function variantesHTML(produto) {
    if (!produto.variantes.length) return '';
    return '<ul class="variantes">' + produto.variantes.map(function (v) {
      return '<li><b>' + esc(v.nome) + '</b><span>' + dinheiro(v.preco_centavos) + '</span></li>';
    }).join('') + '</ul>';
  }

  // No ingles, o nome do cardapio impresso vai junto, para pedir ao garcom.
  function nomeOriginalHTML(produto) {
    if (!produto.nome_original) return '';
    return '<p class="item__original" lang="pt-BR">' + esc(produto.nome_original) + '</p>';
  }

  function itemPrato(produto) {
    return '<li class="item item--prato' + (produto.disponivel ? '' : ' item--indisponivel') +
      '" id="item-' + esc(produto.id) + '">' +
      '<a class="item__link" href="#p-' + esc(produto.id) + '">' +
      fotoHTML(produto, false) +
      '<div class="item__texto">' +
      '<h3 class="item__nome">' + esc(produto.nome) + '</h3>' +
      nomeOriginalHTML(produto) +
      (produto.descritor ? '<p class="item__descritor">' + esc(produto.descritor) + '</p>' : '') +
      (produto.descricao ? '<p class="item__descricao">' + esc(produto.descricao) + '</p>' : '') +
      '<div class="item__dados">' + precoHTML(produto) + porcaoHTML(produto) + '</div>' +
      alergenosCardHTML(produto) +
      variantesHTML(produto) +
      '<div class="item__rodape">' + selosHTML(produto) +
      '<span class="item__abrir">' + esc(T('verDetalhes')) +
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>' +
      '</span></div>' +
      '</div></a></li>';
  }

  function itemBebida(produto) {
    var medida = [];
    if (produto.porcao && produto.porcao.texto) {
      medida.push(esc(produto.porcao.texto));
    }
    if (produto.descritor && produto.descritor !== (produto.porcao.texto || '')) {
      medida.push(esc(produto.descritor));
    }
    if (produto.descricao) medida.push(esc(produto.descricao));
    if (!produto.disponivel) medida.unshift('<b>' + esc(T('semEstoque')) + '</b>');
    return '<li class="item item--bebida' + (produto.disponivel ? '' : ' item--indisponivel') +
      '" id="item-' + esc(produto.id) + '">' +
      '<a class="item__link" href="#p-' + esc(produto.id) + '">' +
      '<h3 class="item__nome">' + esc(produto.nome) + '</h3>' +
      nomeOriginalHTML(produto) +
      precoHTML(produto) +
      (medida.length ? '<p class="item__medida">' + medida.join(' · ') + '</p>' : '') +
      alergenosCardHTML(produto) +
      variantesHTML(produto) +
      '</a></li>';
  }

  function itemExtra(produto) {
    return '<li class="item item--extra' + (produto.disponivel ? '' : ' item--indisponivel') +
      '" id="item-' + esc(produto.id) + '">' +
      '<a class="item__link" href="#p-' + esc(produto.id) + '">' +
      '<h3 class="item__nome">' + esc(produto.nome) + '</h3>' +
      precoHTML(produto) +
      (produto.descritor ? '<p class="item__descricao">' + esc(produto.descritor) + '</p>' : '') +
      alergenosCardHTML(produto) +
      '</a></li>';
  }

  function moldeDaCategoria(cat) {
    if (cat.grupo === 'beber') return { item: itemBebida, lista: 'lista--bebidas' };
    if (cat.grupo === 'extras') return { item: itemExtra, lista: 'lista--extras' };
    return { item: itemPrato, lista: 'lista--pratos' };
  }

  function faixaHTML(cat) {
    return '';
  }

  function secaoHTML(cat, produtos) {
    var molde = moldeDaCategoria(cat);
    var daCat = produtos.filter(function (p) { return p.categoria === cat.id; });
    if (!daCat.length) return '';

    var corpo = '';
    if (cat.subgrupos && cat.subgrupos.length) {
      cat.subgrupos.forEach(function (sub) {
        var doSub = daCat.filter(function (p) { return p.subgrupo === sub.id; });
        if (!doSub.length) return;
        corpo += '<h3 class="subgrupo">' + esc(sub.nome) + '</h3>' +
          '<ul class="lista ' + molde.lista + '">' +
          doSub.map(molde.item).join('') + '</ul>';
      });
      var soltos = daCat.filter(function (p) { return !p.subgrupo; });
      if (soltos.length) {
        corpo += '<ul class="lista ' + molde.lista + '">' +
          soltos.map(molde.item).join('') + '</ul>';
      }
    } else {
      corpo = '<ul class="lista ' + molde.lista + '">' +
        daCat.map(molde.item).join('') + '</ul>';
    }

    return '<section class="secao" id="c-' + esc(cat.id) + '" ' +
      'aria-labelledby="t-' + esc(cat.id) + '" data-categoria="' + esc(cat.nome) + '">' +
      '<div class="secao__cabeca">' +
      '<h2 id="t-' + esc(cat.id) + '">' + esc(cat.nome) + '</h2>' +
      (cat.resumo ? '<p class="secao__resumo">' + esc(cat.resumo) + '</p>' : '') +
      '</div>' + corpo + '</section>';
  }

  var DESCRICOES_ALERGENOS = {
    'GLÚTEN': 'Presente em massas, empanados (panko), cervejas e pães.',
    'LACTOSE': 'Presente em derivados de leite (queijos, manteigas, molhos).',
    'LEITE': 'Presente em queijos, molhos e sobremesas.',
    'OVO': 'Presente em massas, empanados, maioneses e sobremesas.',
    'PEIXE': 'Pescada amarela e caldos de peixe.',
    'CRUSTÁCEOS': 'Camarão e caranguejo.',
    'SOJA': 'Soja e derivados. Consulte a marcação de cada produto.',
    'CASTANHAS': 'Oleaginosas e derivados.',
    'AMÊNDOAS': 'Frutos secos e preparações.',
    'CORANTES': 'Corantes artificiais. Consulte a marcação de cada produto.'
  };

  function legendaAlergenosHTML() {
    var itens = Object.keys(GLIFOS).map(function (rotulo) {
      var glifo = GLIFOS[rotulo];
      var desc = (LANG === 'en' ? EN.alergenosDescricao[rotulo] : DESCRICOES_ALERGENOS[rotulo]) || '';
      return '<div class="legenda-alergenos__item">' +
        '<span class="legenda-alergenos__icone" aria-hidden="true">' +
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" ' +
        'stroke-linecap="round" stroke-linejoin="round">' + glifo + '</svg>' +
        '</span>' +
        '<div class="legenda-alergenos__info">' +
        '<strong>' + esc(rotuloAlergeno(rotulo)) + '</strong>' +
        (desc ? '<small>' + esc(desc) + '</small>' : '') +
        '</div>' +
        '</div>';
    }).join('');

    return '<section class="legenda-alergenos" id="legenda-alergenos" aria-labelledby="t-legenda-alergenos">' +
      '<div class="legenda-alergenos__cabeca">' +
      '<h2 id="t-legenda-alergenos">' + esc(T('legendaTitulo')) + '</h2>' +
      '<p>' + esc(T('legendaIntro')) + '</p>' +
      '</div>' +
      '<div class="legenda-alergenos__grid">' + itens + '</div>' +
      '<div class="legenda-alergenos__aviso">' +
      T('legendaAviso') +
      '</div>' +
      '</section>';
  }

  var bloqueioRolagemClique = false;
  var timeoutClique = null;

  function desenharAbasCategorias(categorias) {
    var trilha = $('#abas-trilha');
    if (!trilha) return;
    trilha.innerHTML = categorias.map(function (cat, i) {
      var ativa = i === 0;
      return '<a href="#c-' + esc(cat.id) + '" class="aba-cat' + (ativa ? ' aba-cat--ativa' : '') +
        '" data-cat="' + esc(cat.id) + '" role="tab" aria-selected="' + (ativa ? 'true' : 'false') + '">' +
        esc(cat.nome) + '</a>';
    }).join('');
  }

  function marcarAbaAtiva(catId, rolarAba) {
    var abas = $$('.aba-cat');
    var abaAlvo = null;
    abas.forEach(function (aba) {
      var ativa = aba.getAttribute('data-cat') === catId;
      aba.classList.toggle('aba-cat--ativa', ativa);
      aba.setAttribute('aria-selected', ativa ? 'true' : 'false');
      if (ativa) abaAlvo = aba;
    });
    if (abaAlvo && rolarAba) {
      var trilha = abaAlvo.parentElement;
      if (trilha) {
        var rectAba = abaAlvo.getBoundingClientRect();
        var rectTrilha = trilha.getBoundingClientRect();
        var deslocamento = trilha.scrollLeft + (rectAba.left - rectTrilha.left) - (trilha.clientWidth / 2) + (rectAba.width / 2);
        trilha.scrollTo({ left: Math.max(0, deslocamento), behavior: 'smooth' });
      }
    }
  }

  function rolarParaCategoria(catId) {
    var secao = $('#c-' + catId);
    if (!secao) return;
    bloqueioRolagemClique = true;
    clearTimeout(timeoutClique);
    marcarAbaAtiva(catId, true);
    secao.scrollIntoView({ behavior: 'smooth' });
    timeoutClique = setTimeout(function () {
      bloqueioRolagemClique = false;
    }, 850);
  }

  function desenharCatalogo() {
    var produtos = produtosVisiveis();
    var presentes = new Set(produtos.map(function (p) { return p.categoria; }));
    var categorias = estado.dados.categorias.filter(function (cat) { return presentes.has(cat.id); });
    var indicacoes = $('#indicacoes');
    if (indicacoes) {
      var disponiveis = new Set(produtos.filter(function (p) { return p.disponivel !== false; })
        .map(function (p) { return p.id; }));
      var itens = $$('[data-indicacao]', indicacoes);
      itens.forEach(function (item) {
        item.hidden = !disponiveis.has(item.dataset.indicacao);
      });
      indicacoes.hidden = itens.every(function (item) { return item.hidden; });
    }
    var main = $('#catalogo');
    main.innerHTML = categorias.map(function (cat) {
      return secaoHTML(cat, produtos);
    }).join('') +
      legendaAlergenosHTML() +
      '<a class="voltar-topo" href="#topo" id="btn-voltar-topo">' +
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m18 15-6-6-6 6"/></svg>' +
      esc(T('voltarTopo')) + '</a>';

    desenharAbasCategorias(categorias);
    desenharAtalhos(categorias, produtos);
    desenharAviso();
    desenharRodape();
    observarSecoes();
  }

  // O aviso de estado da publicacao ("Cardapio em conferencia...") deixou de
  // aparecer para o cliente por decisao do restaurante (07/10/2026). A faixa
  // continua existindo para a pre-visualizacao do painel, desenhada em
  // ligarPrevia().
  function desenharAviso() {
    var alvo = $('#aviso-estado');
    if (estado.falhaAtualizacao && estado.origemCopia === 'estatica') {
      alvo.hidden = false;
      var mensagem = LANG === 'en'
        ? 'We could not load the latest menu. Please confirm prices and availability with the team.'
        : 'Não foi possível carregar a versão atualizada. Confirme preços e disponibilidade com a equipe.';
      alvo.innerHTML = '<div><span>' + esc(mensagem) + '</span></div>';
      return;
    }
    if (estado.origemCopia !== 'previa' || !estado.dados.aviso_estado) { alvo.hidden = true; return; }
    alvo.hidden = false;
    alvo.innerHTML = '<div>' +
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>' +
      '<span>' + esc(estado.dados.aviso_estado) + '</span></div>';
  }

  function desenharAtalhos(categorias, produtos) {
    var lista = $('#atalhos');
    lista.innerHTML = categorias.map(function (cat) {
      var n = produtos.filter(function (p) { return p.categoria === cat.id; }).length;
      return '<li><a href="#c-' + esc(cat.id) + '">' + esc(cat.nome) +
        '<span class="conta">' + n + ' ' + (n === 1 ? T('item') : T('itens')) + '</span></a></li>';
    }).join('');
  }

  function desenharRodape() {
    var partes = [];
    partes.push('<div class="rodape__institucional">' + T('rodapeCasa') + '</div>');

    var en = LANG === 'en';
    partes.push('<div class="rodape__links">' +
      '<a href="' + RAIZ_SITE + (en ? 'en/' : '') + '">' + esc(T('linkRestaurante')) + '</a>' +
      '<a href="https://reservas.sirfisher.com.br/?sf_cta=cardapio_rodape' + (en ? '&amp;lang=en' : '') + '" data-evt="click_reservation" data-position="cardapio_rodape">' + esc(T('linkReservar')) + '</a>' +
      '<a href="' + (en ? 'https://www.google.com/maps/dir/?api=1&amp;destination=Av.+Beira+Mar%2C+3421%2C+Meireles%2C+Fortaleza+-+CE' : '../como-chegar/') + '"' +
      (en ? ' target="_blank" rel="noopener" data-evt="click_maps" data-position="cardapio_rodape"' : '') + '>' + esc(T('linkChegar')) + '</a>' +
      '<a href="https://api.whatsapp.com/send?phone=5585988544274" target="_blank" rel="noopener" data-evt="click_whatsapp" data-position="cardapio_rodape">WhatsApp</a>' +
      '<a href="tel:+5585988544274" data-evt="click_phone" data-position="cardapio_rodape">' + esc(T('linkLigar')) + '</a></div>');
    $('#rodape').innerHTML = partes.join('');
  }

  var rolagemAgendada = false;
  function atualizarSecaoAtiva() {
    rolagemAgendada = false;
    var secoes = $$('.secao');
    if (!secoes.length) return;
    var cabecaOffset = 110;
    var ativa = null;

    if (window.scrollY < 80) {
      ativa = secoes[0];
    } else {
      for (var i = 0; i < secoes.length; i++) {
        var rect = secoes[i].getBoundingClientRect();
        if (rect.top <= cabecaOffset && rect.bottom > cabecaOffset) {
          ativa = secoes[i];
          break;
        }
      }
      if (!ativa && (window.innerHeight + window.scrollY) >= (document.documentElement.scrollHeight - 60)) {
        ativa = secoes[secoes.length - 1];
      }
    }

    if (ativa) {
      var nome = ativa.getAttribute('data-categoria');
      var catId = ativa.id.replace(/^c-/, '');
      var rotulo = $('#secao-atual');
      if (rotulo && rotulo.textContent !== nome) {
        rotulo.textContent = nome;
        sinal('cardapio_categoria_vista', { categoria_nome: nome });
      }
      if (!bloqueioRolagemClique) {
        marcarAbaAtiva(catId, true);
      }
    }
  }

  function observarSecoes() {
    window.addEventListener('scroll', function () {
      if (!rolagemAgendada) {
        rolagemAgendada = true;
        requestAnimationFrame(atualizarSecaoAtiva);
      }
    }, { passive: true });
    atualizarSecaoAtiva();
  }

  // -------------------------------------------------------------------------
  // Detalhe do produto
  // -------------------------------------------------------------------------

  function blocoLista(titulo, itens) {
    if (!itens || !itens.length) return '';
    return '<section class="bloco"><h2>' + esc(titulo) + '</h2><ul>' +
      itens.map(function (i) { return '<li>' + esc(i) + '</li>'; }).join('') +
      '</ul></section>';
  }

  function blocoPrecos(titulo, linhas, nota) {
    if (!linhas || !linhas.length) return '';
    return '<section class="bloco"><h2>' + esc(titulo) + '</h2><ul class="linha-preco">' +
      linhas.map(function (l) {
        return '<li><b>' + esc(l.nome) + '</b><span class="valor">' +
          dinheiro(l.preco_centavos) + '</span></li>';
      }).join('') + '</ul>' +
      (nota ? '<p class="nota">' + esc(nota) + '</p>' : '') + '</section>';
  }

  function blocoPorcao(produto) {
    var p = produto.porcao;
    // As notas de conferencia da porcao ("Peso em conferencia...") nao
    // aparecem mais para o cliente, por decisao do restaurante (07/10/2026).
    if (!p || (!p.texto && (!p.detalhes || !p.detalhes.length))) return '';
    var linhas = [];
    if (p.texto) linhas.push('<p><b>' + esc(p.texto) + '</b></p>');
    if (p.detalhes && p.detalhes.length) {
      linhas.push('<ul>' + p.detalhes.map(function (d) {
        return '<li>' + esc(d) + '</li>';
      }).join('') + '</ul>');
    }
    return '<section class="bloco"><h2>' + esc(T('porcao')) + '</h2>' + linhas.join('') + '</section>';
  }

  function blocoAlimentar(produto) {
    var a = produto.alimentar;
    if (!a) return '';
    var corpo = '';
    if (a.declarados && a.declarados.length) {
      corpo += '<div class="alergenos">' + a.declarados.map(alergenoHTML).join('') + '</div>';
      corpo += '<p class="nota">' + esc(T('contemLista')) + esc(a.declarados.map(rotuloAlergeno).join(', ')) + '.</p>';
    }
    if (a.confirmado && a.confirmado.length) {
      corpo += '<p><b>' + esc(T('confirmadoCozinha')) + '</b> ' + esc(a.confirmado.map(rotuloAlergeno).join(', ')) + '</p>';
    }
    // Sempre a orientacao padrao de seguranca: as notas de conferencia dos
    // dados ("ainda nao conferidas com a cozinha") nao vao para o cliente.
    corpo += '<p class="nota">' + esc(T('alimentarPadrao')) + '</p>';
    return '<section class="bloco bloco--alimentar"><h2>' + esc(T('alimentarTitulo')) + '</h2>' +
      corpo + '</section>';
  }

  function abrirDetalhe(id, atualizando) {
    var produto = produtosVisiveis().find(function (p) { return p.id === id; });
    if (!produto) { fecharDetalhe(true); return; }

    var cat = estado.dados.categorias.filter(function (c) {
      return c.id === produto.categoria;
    })[0] || { nome: '' };

    var painel = $('#detalhe');
    var rolagemDetalhe = atualizando ? painel.scrollTop : 0;
    var corpo = $('#detalhe-corpo');

    var preco = produto.preco.tipo === 'faixa'
      ? ''
      : (produto.preco.centavos !== null ? dinheiro(produto.preco.centavos) : T('precoConsulta'));
    var descricao = produto.detalhe || produto.descricao;

    corpo.innerHTML =
      fotoHTML(produto, true) +
      '<div class="detalhe__cabeca">' +
      '<p class="detalhe__categoria">' + esc(cat.nome) + '</p>' +
      '<h1 id="detalhe-titulo">' + esc(produto.nome) + '</h1>' +
      (produto.nome_original
        ? '<p class="detalhe__original">' + esc(T('nomeOriginal')) + ' <i lang="pt-BR">' + esc(produto.nome_original) + '</i></p>'
        : '') +
      (produto.descritor ? '<p class="detalhe__descritor">' + esc(produto.descritor) + '</p>' : '') +
      (preco ? '<p class="detalhe__preco">' + esc(preco) + '</p>' : '') +
      (!produto.disponivel
        ? '<p><span class="selo selo--esgotado">' + esc(T('semEstoqueItem')) + '</span></p>' : '') +
      '</div>' +
      (descricao ? '<div class="detalhe__texto"><p>' + esc(descricao) + '</p></div>' : '') +
      blocoPorcao(produto) +
      blocoLista(T('jaVemCom'), produto.inclui) +
      blocoLista(T('voceEscolhe'), produto.opcoes.map(function (o) { return o.texto; })) +
      blocoPrecos(T('opcoesPrecos'), produto.variantes, T('opcoesNota')) +
      blocoPrecos(T('adicionais'), produto.adicionais, T('adicionaisNota')) +
      blocoAlimentar(produto);

    if (!atualizando) estado.rolagemGuardada = window.scrollY;
    painel.hidden = false;
    document.body.style.overflow = 'hidden';
    painel.scrollTop = rolagemDetalhe;
    if (!atualizando) {
      $('#detalhe-voltar').focus();
      sinal('cardapio_detalhe_aberto', {
        produto_id: produto.id, categoria: produto.categoria
      });
    }
  }

  function fecharDetalhe(semHistorico) {
    var painel = $('#detalhe');
    if (semHistorico) {
      history.replaceState(null, '', location.pathname + location.search);
    }
    if (painel.hidden) return;
    painel.hidden = true;
    document.body.style.overflow = '';
    window.scrollTo(0, estado.rolagemGuardada);
  }

  function voltarAoCatalogo() {
    if (history.state && history.state.sfDetalheDoCatalogo) history.back();
    else fecharDetalhe(true);
  }

  function tratarHash() {
    var h = location.hash;
    if (h.indexOf('#p-') === 0) {
      abrirDetalhe(h.slice(3));
    } else {
      fecharDetalhe(false);
    }
  }

  // -------------------------------------------------------------------------
  // Atalhos e busca
  // -------------------------------------------------------------------------

  function fecharPaineis() {
    $$('.painel').forEach(function (p) { p.hidden = true; });
    $$('.botao-topo').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
    var backdrop = $('#painel-backdrop');
    if (backdrop) backdrop.hidden = true;
  }

  function alternarPainel(botao, painel) {
    var abrindo = painel.hidden;
    fecharPaineis();
    painel.hidden = !abrindo;
    botao.setAttribute('aria-expanded', String(abrindo));
    var backdrop = $('#painel-backdrop');
    if (backdrop) backdrop.hidden = !abrindo;
    if (abrindo && painel.id === 'painel-busca') $('#busca').focus();
  }

  function buscar(consulta, registrar) {
    var alvo = $('#busca-saida');
    var termo = consulta.trim();

    if (termo.length < 2) {
      alvo.innerHTML = '<p class="busca-dica">' + esc(T('buscaCurta')) + '</p>';
      return;
    }

    // Restricao alimentar nao e filtro de produto. O portal nao classifica
    // nada como seguro: manda falar com quem tem a ficha.
    if (ehTermoDeRestricao(termo)) {
      alvo.innerHTML = '<div class="busca-vazia">' + T('buscaRestricao') + '</div>';
      if (registrar !== false) sinal('cardapio_busca', { resultados: 0, tipo: 'restricao_alimentar' });
      return;
    }

    var palavras = semAcento(termo).split(/\s+/).filter(Boolean);
    var achados = produtosVisiveis().filter(function (p) {
      return palavras.every(function (w) { return p.busca.indexOf(w) !== -1; });
    });

    if (registrar !== false) sinal('cardapio_busca', { resultados: achados.length, tipo: 'produto' });

    if (!achados.length) {
      alvo.innerHTML = '<div class="busca-vazia">' + T('buscaVazia') + '</div>';
      return;
    }

    var mapa = {};
    estado.dados.categorias.forEach(function (c) { mapa[c.id] = c.nome; });
    alvo.innerHTML = '<p class="busca-dica">' + achados.length +
      ' ' + (achados.length === 1 ? T('encontrado') : T('encontrados')) + '</p>' +
      '<ul class="busca-resultados">' + achados.map(function (p) {
        var preco = p.preco.tipo === 'faixa'
          ? ''
          : dinheiro(p.preco.centavos);
        return '<li><a href="#item-' + esc(p.id) + '" data-fechar-busca>' +
          '<span class="nome">' + esc(p.nome) + '</span> ' +
          '<span class="onde">' + esc(mapa[p.categoria]) + (preco ? ' · ' + esc(preco) : '') +
          (p.disponivel ? '' : ' · ' + T('hojeNaoTemos')) + '</span></a></li>';
      }).join('') + '</ul>';
  }

  // -------------------------------------------------------------------------
  // Atualizacao sem sobressalto
  // -------------------------------------------------------------------------

  function aplicarVersaoPublicada(dados) {
    var detalheAberto = !$('#detalhe').hidden;
    estado.dados = dados;
    estado.origemCopia = 'aovivo';
    estado.falhaAtualizacao = false;
    desenharCatalogo();
    if (detalheAberto && location.hash.indexOf('#p-') === 0) {
      abrirDetalhe(location.hash.slice(3), true);
    }
    if (!$('#painel-busca').hidden) buscar($('#busca').value, false);
  }

  function ofereceAtualizacao(novo) {
    estado.pendente = novo;
    var barra = $('#atualizacao');
    barra.hidden = false;
    barra.innerHTML = '<div class="painel__corpo">' +
      '<p style="margin:0 0 10px">' + esc(T('atualizado')) + '</p>' +
      '<button class="botao" id="aplicar-atualizacao" type="button">' + esc(T('verAtualizado')) + '</button>' +
      '</div>';
    $('#aplicar-atualizacao').addEventListener('click', function () {
      aplicarVersaoPublicada(estado.pendente);
      estado.pendente = null;
      barra.hidden = true;
      window.scrollTo(0, 0);
      sinal('cardapio_atualizado_aplicado', { versao: estado.dados.versao });
    });
  }

  function conferirAoVivo() {
    lerAoVivo().then(localizar).then(function (novo) {
      if (estado.origemCopia === 'previa') return;
      estado.carregadoEm = Date.now();
      if (estado.origemCopia === 'estatica') {
        aplicarVersaoPublicada(novo);
        return;
      }
      if (novo.versao && estado.dados.versao && novo.versao > estado.dados.versao) {
        // Nada se move sozinho embaixo de quem esta lendo: o cliente decide
        // quando trocar.
        ofereceAtualizacao(novo);
      }
    }).catch(function () {
      if (estado.origemCopia !== 'estatica' || !estado.dados) return;
      estado.falhaAtualizacao = true;
      desenharAviso();
    });
  }

  // -------------------------------------------------------------------------
  // Falha de carregamento
  // -------------------------------------------------------------------------

  function mostrarFalha() {
    $('#catalogo').innerHTML =
      '<div class="estado-falha">' +
      '<h2>' + esc(T('falhaTitulo')) + '</h2>' +
      '<p>' + esc(T('falhaTexto')) + '</p>' +
      '<p><button class="botao" type="button" id="tentar-de-novo">' + esc(T('tentarDeNovo')) + '</button></p>' +
      '</div>';
    $('#tentar-de-novo').addEventListener('click', function () {
      location.reload();
    });
    sinal('cardapio_falha_carga', {});
  }

  // -------------------------------------------------------------------------
  // Ligacao
  // -------------------------------------------------------------------------

  function ligarControles() {
    $('#btn-categorias').addEventListener('click', function () {
      alternarPainel(this, $('#painel-categorias'));
    });
    $('#btn-busca').addEventListener('click', function () {
      alternarPainel(this, $('#painel-busca'));
    });

    var backdrop = $('#painel-backdrop');
    if (backdrop) {
      backdrop.addEventListener('click', fecharPaineis);
    }

    var campo = $('#busca');
    var atraso;
    campo.addEventListener('input', function () {
      clearTimeout(atraso);
      var valor = this.value;
      atraso = setTimeout(function () { buscar(valor); }, 180);
    });
    $('#busca-form').addEventListener('submit', function (e) {
      e.preventDefault();
      buscar(campo.value);
    });
    $('#busca-limpar').addEventListener('click', function () {
      campo.value = '';
      buscar('');
      campo.focus();
    });

    // Navegação horizontal por abas no estilo iFood
    var trilha = $('#abas-trilha');
    var btnEsq = $('#abas-nav-esq');
    var btnDir = $('#abas-nav-dir');

    function atualizarSetasAbas() {
      if (!trilha || !btnEsq || !btnDir) return;
      var sobraEsq = trilha.scrollLeft > 6;
      var sobraDir = trilha.scrollLeft < (trilha.scrollWidth - trilha.clientWidth - 6);
      btnEsq.style.opacity = sobraEsq ? '1' : '0.25';
      btnEsq.style.pointerEvents = sobraEsq ? 'auto' : 'none';
      btnDir.style.opacity = sobraDir ? '1' : '0.25';
      btnDir.style.pointerEvents = sobraDir ? 'auto' : 'none';
    }

    if (trilha) {
      trilha.addEventListener('wheel', function (e) {
        if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
          e.preventDefault();
          trilha.scrollLeft += e.deltaY;
        }
      }, { passive: false });

      trilha.addEventListener('scroll', atualizarSetasAbas, { passive: true });
      window.addEventListener('resize', atualizarSetasAbas, { passive: true });
      setTimeout(atualizarSetasAbas, 100);

      trilha.addEventListener('click', function (e) {
        var aba = e.target.closest ? e.target.closest('.aba-cat') : null;
        if (!aba) return;
        e.preventDefault();
        var catId = aba.getAttribute('data-cat');
        rolarParaCategoria(catId);
        sinal('cardapio_aba_clique', { categoria_id: catId });
      });
    }

    if (btnEsq && trilha) {
      btnEsq.addEventListener('click', function () {
        trilha.scrollBy({ left: -260, behavior: 'smooth' });
      });
    }
    if (btnDir && trilha) {
      btnDir.addEventListener('click', function () {
        trilha.scrollBy({ left: 260, behavior: 'smooth' });
      });
    }

    // Voltar ao topo suave e seguro
    document.addEventListener('click', function (e) {
      var voltar = e.target.closest ? e.target.closest('.voltar-topo') : null;
      if (voltar) {
        e.preventDefault();
        window.scrollTo({ top: 0, behavior: 'smooth' });
        if (history.replaceState) {
          history.replaceState(null, '', location.pathname + location.search);
        }
        if (estado.dados && estado.dados.categorias && estado.dados.categorias.length) {
          marcarAbaAtiva(estado.dados.categorias[0].id, true);
        }
        sinal('cardapio_voltar_topo', {});
      }
    });

    // Fechar atalho ou busca ao escolher um destino.
    document.addEventListener('click', function (e) {
      var alvo = e.target.closest ? e.target.closest('a') : null;
      if (!alvo) return;
      if (alvo.classList.contains('item__link') && alvo.hash.indexOf('#p-') === 0 &&
          e.button === 0 && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) {
        e.preventDefault();
        if (alvo.hash !== location.hash) history.pushState({ sfDetalheDoCatalogo: true }, '', alvo.href);
        tratarHash();
        return;
      }
      var nome = alvo.getAttribute('data-evt');
      if (nome) {
        var rotulo = (alvo.getAttribute('aria-label') || alvo.textContent || '')
          .replace(/\s+/g, ' ').trim().slice(0, 80);
        sinal(nome, { link_url: alvo.href, link_text: rotulo,
          cta_position: alvo.getAttribute('data-position') || 'conteudo' });
      }
      if (alvo.closest('#painel-categorias')) {
        var href = alvo.getAttribute('href') || '';
        var match = href.match(/^#c-(.+)$/);
        fecharPaineis();
        if (match) {
          e.preventDefault();
          rolarParaCategoria(match[1]);
          sinal('cardapio_atalho_clique', { categoria_id: match[1] });
          return;
        }
      }
      if (alvo.hasAttribute('data-fechar-busca')) {
        fecharPaineis();
      }
    });

    $('#detalhe-voltar').addEventListener('click', voltarAoCatalogo);

    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      if (!$('#detalhe').hidden) {
        voltarAoCatalogo();
        return;
      }
      fecharPaineis();
    });

    window.addEventListener('hashchange', tratarHash);

    // Pagina esquecida aberta na mesa: ao voltar para ela, confere se saiu
    // publicacao nova antes que o cliente leia um preco vencido.
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState !== 'visible') return;
      conferirEstoque();
      if (estado.origemCopia === 'estatica' || !estado.carregadoEm || Date.now() - estado.carregadoEm > 600000) {
        conferirAoVivo();
      }
    });
  }

  // Pre-visualizacao vinda do painel. O operador ve o rascunho no portal de
  // verdade, com o mesmo desenho que o cliente tera, em vez de uma imitacao
  // mantida em paralelo. Origem conferida; fora do modo previa, ignorado.
  function ligarPrevia() {
    if (new URLSearchParams(location.search).get('previa') !== '1') return;
    window.addEventListener('message', function (ev) {
      if (ev.origin !== ORIGEM_PREVIA) return;
      var msg = ev.data;
      if (!msg || msg.tipo !== 'cardapio-previa' || !msg.dados) return;
      estado.dados = localizar(msg.dados);
      estado.origemCopia = 'previa';
      desenharCatalogo();
      var aviso = $('#aviso-estado');
      aviso.hidden = false;
      aviso.innerHTML = '<div><span><b>Pré-visualização do rascunho.</b> ' +
        'Só você está vendo isto; o cliente continua vendo a versão publicada.' +
        '</span></div>';
      window.scrollTo(0, 0);
    });
    try {
      (window.opener || window.parent).postMessage(
        { tipo: 'cardapio-previa-pronto' }, ORIGEM_PREVIA);
    } catch (e) { /* sem painel do outro lado */ }
  }

  function iniciar() {
    aplicarIdiomaEstatico();
    ligarControles();
    ligarPrevia();
    conferirEstoque();
    setInterval(conferirEstoque, 30000);
    sinal('cardapio_aberto', {
      origem: new URLSearchParams(location.search).get('utm_source') || 'direto',
      idioma: LANG
    });

    lerEstatico().then(function (dados) {
      if (estado.origemCopia === 'previa') return;
      estado.referenciaEstatica = new Map(dados.produtos.map(function (p) { return [p.id, p]; }));
      estado.dados = localizar(dados);
      estado.origemCopia = 'estatica';
      estado.carregadoEm = Date.now();
      desenharCatalogo();
      if (location.hash) tratarHash();
      conferirAoVivo();
    }).catch(function () {
      if (estado.origemCopia === 'previa') return;
      lerAoVivo().then(function (dados) {
        if (estado.origemCopia === 'previa') return;
        aplicarVersaoPublicada(localizar(dados));
        estado.carregadoEm = Date.now();
        if (location.hash) tratarHash();
      }).catch(mostrarFalha);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', iniciar);
  } else {
    iniciar();
  }
})();
