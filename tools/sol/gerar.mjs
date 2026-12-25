/*
 * Escreve em por-do-sol/index.html o que vem do calculo do sol (sol.mjs):
 *   - data-nasce, data-poe e data-escurece do cartao "hoje": o minuto-base,
 *     dois-pontos e um caractere por dia do ano (minutos depois da base, em
 *     base 36). O script do cartao le dali, sem conta astronomica no celular;
 *   - a curva do ano, entre <!-- sol:curva:inicio --> e <!-- sol:curva:fim -->;
 *   - os 365 dias por mes, entre <!-- sol:tabela:inicio --> e <!-- sol:tabela:fim -->.
 *
 * Uso:
 *   node tools/sol/gerar.mjs              # reescreve a pagina
 *   node tools/sol/gerar.mjs --verificar  # so confere (CI)
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { ANOS_DA_TABELA, MESES, hora, por, tabela } from './sol.mjs';

const PAGINA = fileURLToPath(new URL('../../por-do-sol/index.html', import.meta.url));

// Janela do grafico: de 17h15 a 18h05, para sobrar espaco acima e abaixo.
export const TOPO = 18 * 60 + 5;
export const ALTURA = 50;

export function codificar(valores) {
  const base = Math.min(...valores);
  return `${base}:${valores.map((v) => (v - base).toString(36)).join('')}`;
}

export function decodificar(texto) {
  const [base, letras] = texto.split(':');
  return [...letras].map((c) => Number(base) + parseInt(c, 36));
}

function maiuscula(palavra) {
  return palavra.charAt(0).toUpperCase() + palavra.slice(1);
}

function faixa(valores) {
  return `${hora(Math.min(...valores))} a ${hora(Math.max(...valores))}`;
}

export function curva(dias) {
  // Media sem arredondar, um ponto a cada quatro dias: linha lisa e curta.
  const minuto = (d) => ANOS_DA_TABELA.reduce((soma, ano) => soma
    + por(`${ano}-${String(d.mes).padStart(2, '0')}-${String(d.dia).padStart(2, '0')}`), 0) / ANOS_DA_TABELA.length;
  const pontos = dias.map((d, i) => [i, TOPO - minuto(d)]).filter(([i]) => i % 4 === 0);
  const linha = pontos.map(([x, y], i) => `${i ? 'L' : 'M'}${x} ${y.toFixed(1)}`).join('');
  const marcas = [18 * 60, 17 * 60 + 45, 17 * 60 + 30];
  const posicao = (minutos) => `${((TOPO - minutos) / ALTURA * 100).toFixed(0)}%`;
  return [
    `<svg viewBox="0 0 ${dias.length - 1} ${ALTURA}" preserveAspectRatio="none" aria-hidden="true" focusable="false">`,
    `  <path class="sol-ano__grade" d="${marcas.map((m) => `M0 ${TOPO - m}H${dias.length - 1}`).join('')}"/>`,
    `  <path class="sol-ano__linha" d="${linha}"/>`,
    '</svg>',
    ...marcas.map((m) => `<span class="sol-ano__hora" style="top:${posicao(m)}">${hora(m)}</span>`),
  ];
}

export function meses(dias) {
  const linhas = ['<div class="sol-meses">'];
  MESES.forEach((nome, i) => {
    const doMes = dias.filter((d) => d.mes === i + 1);
    linhas.push(
      `  <details data-mes="${i + 1}">`,
      `    <summary><h3>${maiuscula(nome)}</h3><span>${faixa(doMes.map((d) => d.poe))}</span></summary>`,
      '    <table>',
      '      <thead><tr><th scope="col">Dia</th><th scope="col">Nascer do sol</th><th scope="col">Pôr do sol</th></tr></thead>',
      '      <tbody>',
      ...doMes.map((d) => `        <tr><th scope="row">${d.dia}/${d.mes}</th><td>${hora(d.nasce)}</td><td>${hora(d.poe)}</td></tr>`),
      '      </tbody>',
      '    </table>',
      '  </details>');
  });
  linhas.push('</div>');
  return linhas;
}

function trecho(html, nome, linhas, nl) {
  const padrao = new RegExp(`([ \\t]*)(<!-- sol:${nome}:inicio -->)[\\s\\S]*?(<!-- sol:${nome}:fim -->)`);
  if (!padrao.test(html)) throw new Error(`Faltam os marcadores sol:${nome} em por-do-sol/index.html`);
  return html.replace(padrao, (_, recuo, inicio, fim) =>
    `${recuo}${inicio}${nl}${linhas.map((l) => recuo + l).join(nl)}${nl}${recuo}${fim}`);
}

export function gerar(html) {
  const dias = tabela();
  const nl = html.includes('\r\n') ? '\r\n' : '\n';
  for (const campo of ['nasce', 'poe', 'escurece']) {
    const padrao = new RegExp(` data-${campo}="[^"]*"`);
    if (!padrao.test(html)) throw new Error(`Falta o atributo data-${campo} em por-do-sol/index.html`);
    html = html.replace(padrao, ` data-${campo}="${codificar(dias.map((d) => d[campo]))}"`);
  }
  html = trecho(html, 'curva', curva(dias), nl);
  return trecho(html, 'tabela', meses(dias), nl);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const atual = readFileSync(PAGINA, 'utf8');
  const novo = gerar(atual);
  if (process.argv.includes('--verificar')) {
    if (novo !== atual) {
      console.error('Tabela do sol desatualizada. Rode: node tools/sol/gerar.mjs');
      process.exit(1);
    }
    console.log('Tabela do sol em dia com o calculo.');
  } else if (novo !== atual) {
    writeFileSync(PAGINA, novo);
    console.log('por-do-sol/index.html atualizado.');
  } else {
    console.log('Nada a atualizar.');
  }
}
