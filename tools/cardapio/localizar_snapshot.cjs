const fs = require('node:fs');
const path = require('node:path');

// Lê o mesmo dicionário da versão interativa. O catálogo e os preços vêm do
// snapshot publicado, não do dicionário de traduções.
global.window = {};
require(path.resolve(__dirname, '../../assets/js/cardapio-en.js'));
const trad = global.window.SF_CARDAPIO_EN;
const dados = JSON.parse(fs.readFileSync(0, 'utf8'));

for (const categoria of dados.categorias) {
  Object.assign(categoria, trad.categorias[categoria.id]);
  for (const subgrupo of categoria.subgrupos || []) {
    subgrupo.nome = trad.subgrupos[subgrupo.id] || subgrupo.nome;
  }
}

for (const produto of dados.produtos) {
  if (produto.porcao?.texto) {
    for (const [padrao, substituto] of trad.porcao) {
      produto.porcao.texto = produto.porcao.texto.replace(padrao, substituto);
    }
  }
  const traducao = trad.produtos[produto.id];
  if (!traducao) continue;
  if (traducao.nome && traducao.nome !== produto.nome) {
    produto.nome_original = produto.nome;
    produto.nome = traducao.nome;
  }
  for (const campo of ['descritor', 'descricao']) {
    if (Object.hasOwn(traducao, campo)) produto[campo] = traducao[campo];
  }
  for (const variante of produto.variantes) {
    variante.nome = traducao.variantes?.[variante.nome] || variante.nome;
  }
  for (const adicional of produto.adicionais) {
    adicional.nome = traducao.adicionais?.[adicional.nome] || adicional.nome;
  }
  if (produto.foto) produto.foto.alt = produto.nome;
}

process.stdout.write(JSON.stringify({
  dados,
  ui: trad.ui,
  alergenos: trad.alergenos,
  alergenosDescricao: trad.alergenosDescricao,
}));
