// node --test tools/sol/sol_test.mjs
import { readFileSync } from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { direcaoDoPor, escurece, evento, hora, nascer, por, tabela } from './sol.mjs';
import { codificar, decodificar, gerar } from './gerar.mjs';

const PAGINA = readFileSync(new URL('../../por-do-sol/index.html', import.meta.url), 'utf8');
const dias = tabela();
const DATAS = dias.map((d) => `${String(d.mes).padStart(2, '0')}-${String(d.dia).padStart(2, '0')}`);

test('por do sol nas datas de referencia da calculadora da NOAA', () => {
  for (const [data, esperado] of [
    ['2026-01-01', '17h48'], ['2026-02-01', '17h56'], ['2026-10-20', '17h25'],
    ['2026-10-31', '17h25'], ['2026-12-31', '17h47'],
  ]) assert.equal(hora(por(data)), esperado, data);
});

test('nascer, por do sol e fim do crepusculo civil iguais aos do PyEphem', () => {
  // Minutos depois da meia-noite de Fortaleza, calculados com o PyEphem 4.
  for (const [data, ...esperados] of [
    ['2026-12-24', 323.33, 1063.80, 1086.42],
    ['2027-02-04', 339.97, 1075.64, 1097.22],
    ['2027-07-21', 342.43, 1058.41, 1080.50],
    ['2027-10-26', 311.26, 1044.65, 1065.89],
  ]) {
    [nascer, por, escurece].forEach((conta, i) =>
      assert.ok(Math.abs(conta(data) - esperados[i]) < 0.1, `${conta.name} ${data}: ${conta(data).toFixed(2)}`));
  }
});

test('datas invalidas sao recusadas', () => {
  assert.throws(() => por('2026-02-29'), RangeError);
  assert.throws(() => por('2026-13-01'), RangeError);
  assert.doesNotThrow(() => por('2028-02-29'));
});

test('a tabela serve para qualquer ano com um minuto de folga', () => {
  assert.equal(dias.length, 365);
  for (let ano = 2026; ano <= 2040; ano++) {
    dias.forEach((d, i) => {
      const data = `${ano}-${DATAS[i]}`;
      assert.ok(Math.abs(Math.round(nascer(data)) - d.nasce) <= 1, `nascer ${data}`);
      assert.ok(Math.abs(Math.round(por(data)) - d.poe) <= 1, `por ${data}`);
      assert.ok(Math.abs(Math.round(escurece(data)) - d.escurece) <= 1, `escurece ${data}`);
    });
  }
});

test('o codigo de um caractere por dia volta aos mesmos minutos', () => {
  const minutos = dias.map((d) => d.poe);
  assert.deepEqual(decodificar(codificar(minutos)), minutos);
});

test('a pagina publicada traz a tabela e a curva atuais', () => {
  assert.equal(gerar(PAGINA), PAGINA, 'rode node tools/sol/gerar.mjs');
});

test('os horarios citados no texto sao os da tabela', () => {
  const faixa = (campo) => [Math.min(...dias.map((d) => d[campo])), Math.max(...dias.map((d) => d[campo]))].map(hora);
  assert.deepEqual(faixa('poe'), ['17h25', '17h56']);
  assert.deepEqual(faixa('nasce'), ['5h10', '5h42']);
  assert.deepEqual(faixa('escurece'), ['17h46', '18h17']);
  for (const texto of ['17h25 e 17h56', '17h46 e 18h17', '5h10', '5h42', '31 minutos']) assert.ok(PAGINA.includes(texto), texto);
  const duracao = DATAS.map((d) => por(`2027-${d}`) - nascer(`2027-${d}`));
  assert.deepEqual([hora(Math.min(...duracao)), hora(Math.max(...duracao))], ['11h54', '12h20']);
});

test('diferenca entre bairros e cidades vizinhas', () => {
  const maior = (latitude, longitude) => Math.max(...DATAS.flatMap((d) => [true, false].map((tarde) =>
    Math.abs(evento(`2027-${d}`, { tarde, latitude, longitude }) - evento(`2027-${d}`, { tarde })) * 60)));
  for (const [nome, latitude, longitude] of [
    ['Praia do Futuro', -3.745, -38.448], ['Praia de Iracema', -3.7195, -38.5155], ['Centro', -3.7275, -38.5275],
    ['Montese', -3.7665, -38.543], ['Parangaba', -3.7765, -38.5555], ['Messejana', -3.8315, -38.4925],
    ['Barra do Ceará', -3.696, -38.59],
  ]) assert.ok(maior(latitude, longitude) < 30, nome);
  for (const [nome, latitude, longitude] of [
    ['Caucaia', -3.7361, -38.6531], ['Maracanaú', -3.8767, -38.6256], ['Eusébio', -3.89, -38.4508], ['Aquiraz', -3.9014, -38.3911],
  ]) assert.ok(maior(latitude, longitude) < 60, nome);
});

test('de maio ao comeco de agosto o sol se poe sobre o mar', () => {
  // Da casa, a Ponte dos Ingleses fica a uns 284 graus e a Barra do Ceara, a
  // uns 286. Acima disso ha so mar no horizonte.
  for (const d of ['05-05', '06-21', '08-05']) assert.ok(direcaoDoPor(`2027-${d}`) > 286, d);
  for (const d of ['01-15', '03-20', '04-20', '08-25', '10-15', '12-21']) assert.ok(direcaoDoPor(`2027-${d}`) < 284, d);
});
