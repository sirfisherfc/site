(function () {
  'use strict';

  var ENDPOINT = 'https://lucpxoynpvogkvzepagi.supabase.co/functions/v1/event-quote';
  var form = document.getElementById('event-form');
  var contactForm = document.getElementById('contact-form');
  var steps = Array.from(document.querySelectorAll('.event-step'));
  var step = 1;
  var quote = null;
  var selectedOptionId = null;
  var formStarted = false;

  // Somente eventos e categorias fixas: nunca contato, data do encontro,
  // código do pedido, URL de WhatsApp ou mensagem recebida da API.
  function measure(name, parameters) {
    try {
      if (typeof window.gtag === 'function') window.gtag('event', name,
        Object.assign({ send_to: 'G-F40Z5Y9QT6', transport_type: 'beacon' }, parameters || {}));
    } catch (e) { /* A medição não pode impedir a simulação ou o envio. */ }
  }

  function startForm() {
    if (formStarted) return;
    formStarted = true;
    measure('event_form_start');
  }

  var money = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
  var STEPS = 4;
  var stepNames = ['Data e horário', 'Convidados', 'Comida', 'Bebidas'];

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>'"]/g, function (char) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[char];
    });
  }

  function alertIn(id, message) {
    var node = document.getElementById(id);
    node.textContent = message || '';
    node.classList.remove('form-alert--info');
    node.hidden = !message;
  }

  // Leva o foco ao conteudo que acabou de aparecer: quem usa teclado ou
  // leitor de tela nao fica preso num botao que sumiu ou ficou para tras.
  function focar(node) {
    if (!node) return;
    if (!node.hasAttribute('tabindex')) node.setAttribute('tabindex', '-1');
    node.focus({ preventScroll: true });
  }

  function showStep(next, moverFoco) {
    step = Math.max(1, Math.min(STEPS, next));
    steps.forEach(function (node) { node.classList.toggle('is-active', Number(node.dataset.step) === step); });
    document.getElementById('step-label').textContent = 'Etapa ' + step + ' de ' + STEPS;
    document.getElementById('step-name').textContent = stepNames[step - 1];
    document.getElementById('progress-bar').style.width = (step * 100 / STEPS) + '%';
    document.getElementById('back-button').hidden = step === 1;
    document.getElementById('next-button').hidden = step === STEPS;
    document.getElementById('calculate-button').hidden = step !== STEPS;
    alertIn('form-alert', '');
    document.getElementById('configurator').scrollIntoView({ behavior: 'smooth', block: 'start' });
    if (moverFoco) focar(steps[step - 1].querySelector('legend'));
    measure('event_step_view', { step_number: step });
  }

  var MIN_GUESTS = 30;
  var MAX_GUESTS = 100;

  function whatsapp(text) {
    return 'https://api.whatsapp.com/send?phone=5585988544274&text=' + encodeURIComponent(text);
  }

  function guestLimitMessage(guests) {
    if (guests && guests <= 10) {
      return '<strong>Para até 10 pessoas, é só reservar uma mesa.</strong> Sem orçamento nem pagamento antecipado: cada um pede o que quiser do cardápio. ' +
        '<br><a href="https://reservas.sirfisher.com.br/">Reservar mesa</a><a href="../cardapio/">Ver o cardápio</a>';
    }
    if (guests && guests < MIN_GUESTS) {
      return '<strong>Para ' + guests + ' pessoas, juntamos as mesas para o grupo.</strong> Cada um escolhe do cardápio e não há pagamento antecipado. ' +
        '<br><a href="' + whatsapp('Olá! Quero reservar mesas para um grupo de ' + guests + ' pessoas.') + '" target="_blank" rel="noopener">Reservar mesas pelo WhatsApp</a><a href="../cardapio/">Ver o cardápio</a>';
    }
    if (guests > MAX_GUESTS) {
      return '<strong>Montamos eventos de até ' + MAX_GUESTS + ' convidados sentados.</strong> Para grupos maiores ou eventos em pé, a equipe avalia o formato com você. ' +
        '<br><a href="' + whatsapp('Olá! Quero conversar sobre um evento com ' + guests + ' convidados.') + '" target="_blank" rel="noopener">Falar com a equipe pelo WhatsApp</a>';
    }
    return '';
  }

  function dateMessage(date) {
    var md = String(date || '').slice(5, 10);
    if (md === '12-24' || md === '12-25') {
      return '<strong>Fechamos em 24 e 25 de dezembro.</strong> Escolha outra data para o seu evento.';
    }
    if (date === '2026-12-31') {
      return '<strong>Em 31/12/2026, a casa recebe a festa de Réveillon.</strong> Escolha outra data para o seu evento.<br><span data-rv="resumo"></span> <a href="../reveillon/" data-evt="click_reveillon" data-position="simulador">Ver mesas e programação do Réveillon</a>';
    }
    if (md === '12-31') {
      return '<strong>Em 31/12 a casa recebe o Réveillon do Sir Fisher.</strong> Escolha outra data para o seu evento.';
    }
    return '';
  }

  function validateStep() {
    if (step === 1) {
      var closed = dateMessage(new FormData(form).get('date'));
      if (closed) {
        measure('event_validation_blocked', { step_number: step, reason: 'closed_date' });
        var box = document.getElementById('form-alert');
        box.innerHTML = closed;
        if (box.querySelector('[data-rv]')) document.dispatchEvent(new Event('sf-mesas-exibir'));
        box.classList.add('form-alert--info');
        box.hidden = false;
        return false;
      }
    }
    if (step === 2) {
      var limit = guestLimitMessage(Number(new FormData(form).get('guests') || 0));
      if (limit) {
        var guests = Number(new FormData(form).get('guests'));
        measure('event_validation_blocked', { step_number: step,
          reason: guests < MIN_GUESTS ? 'below_guest_limit' : 'above_guest_limit' });
        var node = document.getElementById('form-alert');
        node.innerHTML = limit;
        node.classList.add('form-alert--info');
        node.hidden = false;
        return false;
      }
    }
    var fields = Array.from(steps[step - 1].querySelectorAll('input,select'));
    for (var i = 0; i < fields.length; i++) {
      if (!fields[i].checkValidity()) {
        measure('event_validation_blocked', { step_number: step, reason: 'invalid_field' });
        fields[i].reportValidity();
        return false;
      }
    }
    var data = new FormData(form);
    if (step === 2 && Number(data.get('children') || 0) > Number(data.get('guests') || 0)) {
      measure('event_validation_blocked', { step_number: step, reason: 'children_exceed_guests' });
      alertIn('form-alert', 'A quantidade de crianças não pode ser maior que o total de convidados.');
      return false;
    }
    return true;
  }

  function configuration() {
    var data = new FormData(form);
    return {
      date: data.get('date'), startTime: data.get('startTime'), durationHours: Number(data.get('durationHours')),
      guests: Number(data.get('guests')), children: Number(data.get('children') || 0),
      foodStyle: data.get('foodStyle'), beverageMode: data.get('beverageMode'), profile: 'comparar',
      exclusive: false
    };
  }

  async function callApi(payload) {
    var response = await fetch(ENDPOINT, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
    });
    var body = await response.json().catch(function () { return {}; });
    if (!response.ok) throw new Error(body.error || 'Não foi possível calcular agora.');
    return body;
  }

  function saving(option) {
    var menu = Number(option.menuValueTotal) || 0;
    if (!menu || option.total >= menu) return null;
    return { menu: menu, total: menu - option.total, perPerson: (menu - option.total) / Math.max(1, option.total / option.pricePerPerson), pct: Math.round((1 - option.total / menu) * 100) };
  }

  function savings(option) {
    var s = saving(option);
    if (!s) return '';
    var reference = Number(option.durationHours) > 3 ? 'no cardápio, com as horas extras' : 'pedindo os mesmos itens no cardápio';
    return '<div class="option-savings"><strong>Você economiza ' + money.format(s.total) + '</strong>' +
      '<span>' + money.format(s.perPerson) + ' a menos por pessoa · ' + reference + ' seria <s>' + money.format(s.menu) + '</s></span></div>';
  }

  function savingBadge(option) {
    var s = saving(option);
    return s ? '<span class="saving-chip">−' + s.pct + '% sobre o cardápio</span>' : '';
  }

  function optionCard(option, index) {
    var items = (option.menuItems || option.mainFoods.map(function (name) { return { name: name, detail: '' }; }))
      .map(function (item) { return '<li><strong>' + esc(item.name) + '</strong>' + (item.detail ? '<span>' + esc(item.detail) + '</span>' : '') + '</li>'; }).join('');
    var additions = option.additions.map(function (item) { return '<li>' + esc(item) + '</li>'; }).join('');
    var notIncluded = option.notIncluded.map(function (item) { return '<li>' + esc(item) + '</li>'; }).join('');
    var tier = String(option.name).split(' · ').pop();
    return '<article class="option-card' + (index === 1 ? ' is-featured' : '') + '" data-option="' + esc(option.id) + '">' +
      '<div class="option-top"><span class="option-tier">' + esc(tier) + '</span>' + savingBadge(option) + '</div>' +
      '<h3>' + esc(option.name) + '</h3>' +
      (option.summary ? '<p class="option-summary">' + esc(option.summary) + '</p>' : '') +
      '<ul class="option-items">' + items + '</ul>' +
      '<div class="option-drinks"><strong>' + esc(option.beverageLabel) + '</strong>' + (option.beverageDetail ? '<span>' + esc(option.beverageDetail) + '</span>' : '') + '</div>' +
      '<p class="option-duration">' + esc(option.durationHours) + ' horas de evento</p>' +
      '<div class="option-price"><strong>' + money.format(option.pricePerPerson) + '</strong><small>valor estimado por pessoa</small><span>' + money.format(option.total) + ' no total, estimado</span>' + savings(option) + '</div>' +
      '<p class="estimate-note">Atendimento incluído. Estimativa sujeita à confirmação da equipe e à proposta oficial.</p>' +
      '<details><summary>Adicionais e o que não está incluído</summary>' +
      '<p><strong>Sob consulta</strong></p><ul>' + additions + '</ul>' +
      '<p><strong>Não incluído</strong></p><ul>' + notIncluded + '</ul></details>' +
      '<button class="select-option" type="button" data-select="' + esc(option.id) + '" data-tier="' + esc(tier) + '">Escolher ' + esc(tier) + '</button></article>';
  }

  function renderQuote(result) {
    quote = result;
    selectedOptionId = null;
    document.getElementById('option-grid').innerHTML = result.options.map(optionCard).join('');
    document.getElementById('availability-note').textContent = result.availabilityChecked
      ? 'A data parece disponível, mas a equipe ainda precisa confirmar.'
      : 'A disponibilidade da data ainda precisa ser conferida pela equipe.';
    document.getElementById('results').hidden = false;
    contactForm.hidden = true;
    document.getElementById('success-card').hidden = true;
    document.getElementById('results').scrollIntoView({ behavior: 'smooth', block: 'start' });
    focar(document.querySelector('#results .results-head h2'));
    measure('event_quote_success');
  }

  form.addEventListener('input', startForm);
  form.addEventListener('change', startForm);
  document.getElementById('next-button').addEventListener('click', function () { startForm(); if (validateStep()) showStep(step + 1, true); });
  document.getElementById('back-button').addEventListener('click', function () { showStep(step - 1, true); });

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    startForm();
    if (!validateStep()) return;
    var button = document.getElementById('calculate-button');
    if (button.disabled) return;
    button.disabled = true; button.textContent = 'Calculando…'; alertIn('form-alert', '');
    measure('event_quote_attempt');
    try { renderQuote(await callApi({ action: 'quote', configuration: configuration() })); }
    catch (error) { measure('event_quote_error'); alertIn('form-alert', error.message + ' Seus dados não foram enviados.'); }
    finally { button.disabled = false; button.textContent = 'Ver opções'; }
  });

  document.getElementById('option-grid').addEventListener('click', function (event) {
    var button = event.target.closest('[data-select]');
    if (!button) return;
    if (selectedOptionId === button.dataset.select) return;
    selectedOptionId = button.dataset.select;
    measure('event_option_selected');
    document.querySelectorAll('.option-card').forEach(function (card) { card.classList.toggle('is-selected', card.dataset.option === selectedOptionId); });
    document.querySelectorAll('[data-select]').forEach(function (item) { item.textContent = item.dataset.select === selectedOptionId ? 'Opção escolhida' : 'Escolher ' + item.dataset.tier; });
    contactForm.hidden = false;
    contactForm.scrollIntoView({ behavior: 'smooth', block: 'center' });
    focar(contactForm.elements.name);
  });

  contactForm.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (!selectedOptionId || !quote) return;
    if (!contactForm.reportValidity()) return;
    var data = new FormData(contactForm);
    var config = configuration();
    var button = contactForm.querySelector('.submit-button');
    if (button.disabled) return;
    button.disabled = true; button.textContent = 'Enviando…'; alertIn('contact-alert', '');
    measure('event_submit_attempt');
    try {
      var response = await callApi({
        action: 'submit', configuration: config, selectedOptionId: selectedOptionId,
        name: data.get('name'), phone: data.get('phone'), acceptedPrivacy: data.get('acceptedPrivacy') === 'on', acceptedEstimate: data.get('acceptedEstimate') === 'on', website: data.get('website')
      });
      measure('event_submit_success');
      contactForm.hidden = true;
      var success = document.getElementById('success-card');
      success.innerHTML = '<h3>Recebemos sua escolha.</h3><p>Código <strong>' + esc(response.publicCode) + '</strong>. Nossa equipe vai conferir data, cardápio e valores e enviar a proposta oficial. Até lá, os valores são uma estimativa e a data não está reservada.</p>' +
        (response.whatsappUrl ? '<a class="success-wa" href="' + esc(response.whatsappUrl) + '" target="_blank" rel="noopener">Falar agora com a equipe pelo WhatsApp</a>' : '');
      success.hidden = false;
      success.scrollIntoView({ behavior: 'smooth', block: 'center' });
      focar(success.querySelector('h3'));
    } catch (error) { measure('event_submit_error'); alertIn('contact-alert', error.message); }
    finally { button.disabled = false; button.textContent = 'Enviar para validação'; }
  });

  // Mesma janela de exibição da página inicial, no fuso do restaurante.
  try {
    var partes = {};
    new Intl.DateTimeFormat('en', {
      timeZone: 'America/Fortaleza', year: 'numeric', month: '2-digit', day: '2-digit'
    }).formatToParts(new Date()).forEach(function (x) { partes[x.type] = x.value; });
    var hoje = partes.year + '-' + partes.month + '-' + partes.day;
    document.querySelectorAll('[data-de][data-ate]').forEach(function (aviso) {
      aviso.hidden = hoje < aviso.dataset.de || hoje > aviso.dataset.ate;
    });
  } catch (e) { /* Sem Intl, fica o aviso com a data completa no HTML. */ }

  var tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  form.elements.date.min = tomorrow.toISOString().slice(0, 10);
  form.elements.startTime.value = '18:00';
  document.addEventListener('click', function (event) {
    var link = event.target.closest ? event.target.closest('a[data-evt]') : null;
    if (!link) return;
    var name = link.getAttribute('data-evt');
    if (['click_reveillon', 'click_reservation', 'click_menu', 'click_whatsapp'].indexOf(name) !== -1) measure(name);
  }, { passive: true });
  measure('event_form_view');
  showStep(1);
})();
