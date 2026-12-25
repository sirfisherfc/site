/*
 * Nascer do sol, por do sol e hora em que escurece em Fortaleza.
 *
 * Equacoes: NOAA/GML Solar Calculator (Jean Meeus), nas coordenadas da casa.
 * Fontes: https://gml.noaa.gov/grad/solcalc/main.js
 *         https://gml.noaa.gov/grad/solcalc/calcdetails.html
 * Zenite 90,833 graus: borda superior do sol no horizonte, com a refracao padrao.
 * Zenite 96 graus: fim do crepusculo civil, quando ja se precisa de luz acesa.
 * E o horario astronomico para um horizonte livre; nuvens e predios podem
 * esconder o sol antes.
 */
export const LATITUDE = -3.724722;
export const LONGITUDE = -38.490556;
// Media do ciclo de quatro anos: o horario de um dia do calendario muda no
// maximo um minuto de um ano para outro.
export const ANOS_DA_TABELA = [2027, 2028, 2029, 2030];
export const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho',
  'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];

const DIA_MS = 86400000;
const RAD = Math.PI / 180;
const FUSO_MIN = -180; // Fortaleza, UTC-3 o ano inteiro.
export const HORIZONTE = 90.833;
export const CREPUSCULO_CIVIL = 96;

function meiaNoiteUTC(dataISO) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dataISO)) throw new RangeError('Use AAAA-MM-DD');
  const instante = Date.parse(`${dataISO}T00:00:00Z`);
  if (!Number.isFinite(instante) || new Date(instante).toISOString().slice(0, 10) !== dataISO) {
    throw new RangeError(`Data invalida: ${dataISO}`);
  }
  return instante;
}

// Declinacao do sol (radianos) e equacao do tempo (minutos).
function coordenadasSolares(diaJuliano) {
  const t = (diaJuliano - 2451545) / 36525;
  const longitudeMedia = ((280.46646 + t * (36000.76983 + t * 0.0003032)) % 360 + 360) % 360 * RAD;
  const anomalia = (357.52911 + t * (35999.05029 - 0.0001537 * t)) * RAD;
  const excentricidade = 0.016708634 - t * (0.000042037 + 0.0000001267 * t);
  const centro = (Math.sin(anomalia) * (1.914602 - t * (0.004817 + 0.000014 * t))
    + Math.sin(2 * anomalia) * (0.019993 - 0.000101 * t)
    + Math.sin(3 * anomalia) * 0.000289) * RAD;
  const omega = (125.04 - 1934.136 * t) * RAD;
  const longitudeAparente = longitudeMedia + centro - (0.00569 + 0.00478 * Math.sin(omega)) * RAD;
  const segundos = 21.448 - t * (46.815 + t * (0.00059 - t * 0.001813));
  const obliquidade = (23 + (26 + segundos / 60) / 60 + 0.00256 * Math.cos(omega)) * RAD;
  const y = Math.tan(obliquidade / 2) ** 2;
  const equacaoDoTempo = 4 / RAD * (y * Math.sin(2 * longitudeMedia) - 2 * excentricidade * Math.sin(anomalia)
    + 4 * excentricidade * y * Math.sin(anomalia) * Math.cos(2 * longitudeMedia)
    - 0.5 * y * y * Math.sin(4 * longitudeMedia)
    - 1.25 * excentricidade * excentricidade * Math.sin(2 * anomalia));
  return { declinacao: Math.asin(Math.sin(obliquidade) * Math.sin(longitudeAparente)), equacaoDoTempo };
}

/** Minutos depois da meia-noite de Fortaleza. `tarde` false devolve o evento da manha. */
export function evento(dataISO, { zenite = HORIZONTE, tarde = true, latitude = LATITUDE, longitude = LONGITUDE } = {}) {
  const diaJuliano = meiaNoiteUTC(dataISO) / DIA_MS + 2440587.5;
  const lat = latitude * RAD;
  const minutosUTC = (jd) => {
    const { declinacao, equacaoDoTempo } = coordenadasSolares(jd);
    const angulo = Math.acos(Math.cos(zenite * RAD) / (Math.cos(lat) * Math.cos(declinacao))
      - Math.tan(lat) * Math.tan(declinacao)) / RAD;
    return 720 - 4 * longitude + (tarde ? 4 : -4) * angulo - equacaoDoTempo;
  };
  // Como a NOAA, repete a conta no horario da primeira estimativa.
  const minuto = minutosUTC(diaJuliano + minutosUTC(diaJuliano) / 1440);
  if (!Number.isFinite(minuto)) throw new RangeError('O calculo do sol falhou');
  return minuto + FUSO_MIN;
}

export const nascer = (dataISO) => evento(dataISO, { tarde: false });
export const por = (dataISO) => evento(dataISO);
export const escurece = (dataISO) => evento(dataISO, { zenite: CREPUSCULO_CIVIL });
export const clareia = (dataISO) => evento(dataISO, { zenite: CREPUSCULO_CIVIL, tarde: false });

/** Direcao em que o sol se poe, em graus a partir do norte (270 = oeste). */
export function direcaoDoPor(dataISO) {
  const diaJuliano = meiaNoiteUTC(dataISO) / DIA_MS + 2440587.5 + (por(dataISO) - FUSO_MIN) / 1440;
  return 360 - Math.acos(Math.sin(coordenadasSolares(diaJuliano).declinacao) / Math.cos(LATITUDE * RAD)) / RAD;
}

export function hora(minutos) {
  const m = Math.round(minutos);
  return `${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}`;
}

/** Os 365 dias, na ordem, com a media dos quatro anos em minutos inteiros. */
export function tabela() {
  const dias = [];
  for (let t = Date.UTC(2027, 0, 1); t < Date.UTC(2028, 0, 1); t += DIA_MS) {
    const [, mes, dia] = new Date(t).toISOString().slice(0, 10).split('-');
    const media = (conta) => Math.round(
      ANOS_DA_TABELA.reduce((soma, ano) => soma + conta(`${ano}-${mes}-${dia}`), 0) / ANOS_DA_TABELA.length);
    dias.push({ mes: Number(mes), dia: Number(dia), nasce: media(nascer), poe: media(por), escurece: media(escurece) });
  }
  return dias;
}
