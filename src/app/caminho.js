// src/app/caminho.js
// CAMINHO: a jornada em capítulos, na ordem em que a pessoa usa o produto. Só o capítulo atual fica aberto.
// A lista cabe sem rolar: se não couber, os outros capítulos viram 2 linhas ("antes" e "depois");
// se o capítulo ainda não couber, ele é dividido em partes. Também a linha do passo, acima da mesa.
'use strict';

// Os capítulos com os passos que o perfil escolhido vê; capítulo sem passo do perfil não aparece.
const capitulosDoCaminho = () => M.fluxo.capitulos.map((c) => ({ ...c, passos: c.passos.filter((id) => passoNoCaminho(id)) })).filter((c) => c.passos.length);
const capituloDoPasso = (id) => { const l = capitulosDoCaminho(); const i = l.findIndex((c) => c.id === passoPorId.get(id).capitulo); return { ...l[i], indice: i }; };
function posicaoNoCapitulo(id) {
  const cap = capituloDoPasso(id);
  return { cap, i: cap.passos.indexOf(id), n: cap.passos.length };
}
const textoPosicao = (id) => { const { cap, i, n } = posicaoNoCapitulo(id); return `${cap.nome}, passo ${i + 1} de ${n}`; };
const alvoDoPasso = (p) => (p.tela ? { tipo: 'tela', id: String(p.tela) } : { tipo: 'passo', id: p.id });

// Marca de homologação de uma tela ou passo: aprovada, ajuste pedido ou comentada
function marcaAlvo(alvo) {
  const dec = decisaoDe(alvo);
  if (dec && dec.tipo === 'aprovo') return { classe: 'marca-aprovo', ico: 'ok', texto: 'aprovada' };
  if (dec && dec.tipo === 'ajuste') return { classe: 'marca-ajuste', ico: 'alerta', texto: 'ajuste pedido' };
  const n = meusItens().filter((c) => c.alvo_tipo === alvo.tipo && c.alvo_id === alvo.id && c.tipo === 'comentario').length;
  if (n) return { classe: 'marca-comentado', ico: 'comentar', texto: plural(n, 'comentário', 'comentários'), n };
  return null;
}
const marcaHtml = (m) => (m ? `<span class="marca ${m.classe}">${icone(m.ico)}${m.n ? `<span aria-hidden="true">${m.n}</span>` : ''}<span class="so-leitor">, ${esc(m.texto)}</span></span>` : '');

function itemPasso(id) {
  const p = passoPorId.get(id);
  const atual = id === S.passoAtual;
  const tipo = p.tela ? 'Tela' : 'Acontece sozinho';
  return `<li><button type="button" class="caminho-passo${atual ? ' atual' : ''}" data-acao="ir-passo" data-arg="${id}" ${atual ? 'aria-current="step"' : ''}>
    <span class="tipo-passo tipo-${p.tela ? 'tela' : 'sozinho'}" title="${tipo}">${icone(p.tela ? 'tela' : 'sozinho')}<span class="so-leitor">${tipo}: </span></span>
    <span class="caminho-nome">${esc(p.nome)}</span>${marcaHtml(marcaAlvo(alvoDoPasso(p)))}</button></li>`;
}
function linhaCapitulo(c) {
  return `<li class="caminho-cap"><button type="button" class="caminho-cap-botao" data-acao="ir-capitulo" data-arg="${c.id}"><span class="caminho-nome">${esc(c.nome)}</span><span class="contagem tabular">${c.passos.length}</span></button></li>`;
}
// forma: "inteira" (todos os capítulos), "recolhida" (antes e depois em 2 linhas) ou "partida" (capítulo em partes de "tam" passos)
function caminhoHtml(forma = 'inteira', tam = 0) {
  const atual = capituloDoPasso(S.passoAtual);
  const caps = capitulosDoCaminho();
  const ia = atual.indice;
  let passos = atual.passos;
  let titulo = atual.nome;
  let antesParte = '', depoisParte = '';
  if (forma === 'partida') {
    const partes = Math.ceil(passos.length / tam);
    const p = Math.floor(passos.indexOf(S.passoAtual) / tam);
    passos = atual.passos.slice(p * tam, p * tam + tam);
    titulo = `${atual.nome}, parte ${p + 1} de ${partes}`;
    if (p > 0) antesParte = `<li><button type="button" class="caminho-mais" data-acao="ir-passo" data-arg="${atual.passos[p * tam - 1]}">${icone('acima')}Parte ${p} de ${partes}</button></li>`;
    if (p < partes - 1) depoisParte = `<li><button type="button" class="caminho-mais" data-acao="ir-passo" data-arg="${atual.passos[(p + 1) * tam]}">${icone('abaixo')}Parte ${p + 2} de ${partes}</button></li>`;
  }
  const aberto = `<li class="caminho-cap aberto"><div class="caminho-cap-titulo"><span class="caminho-nome">${esc(titulo)}</span><span class="contagem tabular">${atual.passos.length}</span></div>
    <ol class="caminho-passos">${antesParte}${passos.map(itemPasso).join('')}${depoisParte}</ol></li>`;
  if (forma === 'inteira') return `<ol class="caminho-caps">${caps.slice(0, ia).map(linhaCapitulo).join('')}${aberto}${caps.slice(ia + 1).map(linhaCapitulo).join('')}</ol>`;
  const antes = ia ? `<li class="caminho-cap"><button type="button" class="caminho-cap-botao" data-acao="caminho-janela"><span class="caminho-nome">${plural(ia, 'capítulo antes', 'capítulos antes')}</span>${icone('acima')}</button></li>` : '';
  const resto = caps.length - ia - 1;
  const depois = resto ? `<li class="caminho-cap"><button type="button" class="caminho-cap-botao" data-acao="caminho-janela"><span class="caminho-nome">${plural(resto, 'capítulo depois', 'capítulos depois')}</span>${icone('abaixo')}</button></li>` : '';
  return `<ol class="caminho-caps">${antes}${aberto}${depois}</ol>`;
}
function renderCaminho() {
  const ant = vizinhoNaOrdem(-1), prox = vizinhoNaOrdem(1);
  const setas = (rotulo) => `<button type="button" class="btn-pagina" data-acao="passo-anterior" ${ant ? '' : 'disabled'} aria-label="Passo anterior">${icone('voltar')}${rotulo ? '<span class="rotulo-botao">Anterior</span>' : ''}</button>
    <button type="button" class="btn-pagina" data-acao="passo-proximo" ${prox ? '' : 'disabled'} aria-label="Próximo passo">${rotulo ? '<span class="rotulo-botao">Próximo</span>' : ''}${icone('avancar')}</button>`;
  $('#caminho-pe').innerHTML = setas(true);
  // o rótulo "Caminho" é o próprio botão que abre o Caminho inteiro
  $('#caminho-barra').innerHTML = `<p class="cb-pos"><button type="button" class="btn-pagina cb-abrir" data-acao="caminho-janela" aria-haspopup="dialog" title="Abrir o Caminho inteiro">${icone('caminho')}<span class="area-rotulo">Caminho</span></button> <span class="cb-texto">${esc(textoPosicao(S.passoAtual))}</span></p>
    <div class="cb-acoes">${setas(false)}</div>`;
  $('#caminho-lista').innerHTML = caminhoHtml('inteira');
}
// Cabe sem rolar: tenta a lista inteira, depois a recolhida, depois o capítulo em partes cada vez menores.
function ajustarCaminho() {
  if (L.modo === 'estreito') { ajustarBarra(); moverMarcador(); return; }
  const foco = guardarFoco();
  encaixarCaminho();
  restaurarFoco(foco);
  moverMarcador();
}
function encaixarCaminho() {
  const lista = $('#caminho-lista');
  const cabe = () => lista.scrollHeight <= lista.clientHeight + 1;
  lista.innerHTML = caminhoHtml('inteira');
  if (cabe()) return;
  lista.innerHTML = caminhoHtml('recolhida');
  if (cabe()) return;
  const n = capituloDoPasso(S.passoAtual).passos.length;
  for (let tam = n - 1; tam >= 1; tam--) {
    lista.innerHTML = caminhoHtml('partida', tam);
    if (cabe()) break;
  }
}
// O marcador do passo atual fica fora da lista e desliza até a linha do passo novo.
function moverMarcador() {
  const cam = $('#caminho');
  let m = $('.caminho-marcador', cam);
  if (!m) { m = document.createElement('span'); m.className = 'caminho-marcador sem-transicao'; m.setAttribute('aria-hidden', 'true'); cam.appendChild(m); }
  const b = $('#caminho-lista .caminho-passo.atual');
  if (L.modo === 'estreito' || !b) { m.classList.remove('visivel'); return; }
  const rc = cam.getBoundingClientRect(), rb = b.getBoundingClientRect();
  m.style.transform = `translate(${Math.round(rb.left - rc.left - 10)}px, ${Math.round(rb.top - rc.top)}px)`;
  m.style.height = Math.round(rb.height) + 'px';
  m.classList.add('visivel');
  // a 1ª posição não desliza
  requestAnimationFrame(() => m.classList.remove('sem-transicao'));
}
// Barra do celular em 1 linha: "Capítulo, passo 3 de 9"; se quebra, "Capítulo, 3 de 9"; se ainda quebra, "Passo 3 de 9".
// O leitor de tela ouve sempre a frase inteira; o nome do capítulo está no Caminho inteiro e no "?" do passo.
function ajustarBarra() {
  const t = $('#caminho-barra .cb-texto');
  if (!t) return;
  const { cap, i, n } = posicaoNoCapitulo(S.passoAtual);
  const umaLinha = () => t.offsetHeight <= parseFloat(getComputedStyle(t).lineHeight) * 1.5;
  t.setAttribute('aria-label', textoPosicao(S.passoAtual));
  for (const x of [textoPosicao(S.passoAtual), `${cap.nome}, ${i + 1} de ${n}`, `Passo ${i + 1} de ${n}`]) {
    t.textContent = x;
    if (umaLinha()) return;
  }
}
ACOES['caminho-janela'] = () => abrirJanela({
  titulo: 'Caminho', largura: 'estreita',
  view: () => `<button type="button" class="btn-pagina" data-acao="mapa" aria-haspopup="dialog">Mapa completo</button><nav class="caminho-na-janela" aria-label="Caminho">${caminhoHtml('inteira')}</nav>`
});
ACOES['ir-capitulo'] = (id) => { fecharTudo(); ir({ tipo: 'passo', id: capitulosDoCaminho().find((c) => c.id === id).passos[0] }); };

// ---------- Anterior, Próximo e as setas do teclado, na ordem da jornada
function vizinhoNaOrdem(k) {
  const ordem = ordemDoCaminho();
  return ordem[ordem.indexOf(S.passoAtual) + k] || null;
}
ACOES['passo-anterior'] = () => { const id = vizinhoNaOrdem(-1); if (id) ir({ tipo: 'passo', id }); };
ACOES['passo-proximo'] = () => { const id = vizinhoNaOrdem(1); if (id) ir({ tipo: 'passo', id }); };
function ligarTeclado() {
  document.addEventListener('keydown', (e) => {
    if (janelaAberta() || e.altKey || e.ctrlKey || e.metaKey) return;
    const t = e.target;
    if (t.closest && (t.closest('input, select, textarea, [contenteditable], .fluxo-desenho'))) return;
    const k = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!k) return;
    const id = vizinhoNaOrdem(k);
    if (!id) return;
    e.preventDefault();
    ir({ tipo: 'passo', id });
    requestAnimationFrame(() => { const b = $(`#caminho [data-acao="ir-passo"][data-arg="${id}"]`); if (b && t.closest && t.closest('#caminho')) b.focus({ preventScroll: true }); });
  });
}

// ---------- linha do passo: nome, descrição de 1 frase e posição no capítulo. O "?" traz o resto.
const primeiraFrase = (s) => { const m = String(s).match(/^.*?[.!?](\s|$)/); return (m ? m[0] : String(s)).trim(); };
function infoPasso() {
  const p = passoPorId.get(S.passoAtual);
  const alvo = alvoAtual();
  if (alvo.tipo === 'passo') return { p, nome: p.nome, desc: primeiraFrase(p.explicacao.o_que_faz), tela: null };
  const t = telaPorNumero.get(Number(alvo.id));
  return { p, nome: p.tela === t.numero ? p.nome : t.nome, desc: primeiraFrase(t.descricao), tela: t };
}
function renderLinhaPasso() {
  const i = infoPasso();
  const perfil = i.tela && S.perfil === TODOS ? `, com o perfil ${perfilPorId.get(S.quadro.perfil).nome}` : '';
  $('#linha-passo').innerHTML = `<div class="lp-textos"><p class="lp-pos">${esc(textoPosicao(S.passoAtual))}${esc(perfil)}</p>
    <h1 class="lp-nome">${esc(i.nome)}${i.tela ? ` <span class="lp-tela">Tela ${i.tela.numero}${i.nome === i.tela.nome ? '' : `, ${esc(i.tela.nome)}`}</span>` : ''}</h1>
    <p class="lp-desc">${esc(i.desc)}</p></div>
    <button type="button" class="btn-ajuda" data-acao="passo-sobre" aria-haspopup="dialog" aria-label="Sobre este passo: descrição, ajuda, estado da tela e perfis">${icone('ajuda')}</button>`;
}
ACOES['passo-sobre'] = () => abrirJanela({ titulo: `Sobre: ${infoPasso().nome}`, largura: 'estreita', view: sobrePassoView });
const ESTADOS = [['normal', 'Normal'], ['carregando', 'Carregando'], ['vazio', 'Vazio'], ['erro', 'Erro'], ['sem_permissao', 'Sem permissão']];
// Estado que a tela não tem, com o motivo: vem do modelo.
const semEstado = (t, estado) => (estado === 'vazio' ? t.vazio : estado === 'sem_permissao' ? t.sem_permissao : (t.quadro.pagina === 'sem-conexao' || t.quadro.roteiro === 'instalar') && estado !== 'normal' ? 'Esta tela não busca dado.' : '') || '';
function sobrePassoView() {
  const i = infoPasso();
  const linhas = [['Onde está', textoPosicao(S.passoAtual)], ['Tipo', i.tela ? `Tela ${i.tela.numero}, ${i.tela.nome}` : `Acontece sozinho (${M.fluxo.tipos[i.p.tipo]})`],
    ['Perfis', (i.tela || i.p).perfis.map((x) => perfilPorId.get(x).nome).join(', ')]];
  const t = i.tela;
  const motivos = t ? [...ESTADOS.map(([v]) => semEstado(t, v)), ...ESTADOS.filter(([v]) => t.estado_proprio?.[v]).map(([v, n]) => `${n}: ${t.estado_proprio[v][0].toLowerCase()}${t.estado_proprio[v].slice(1)}`)].filter(Boolean) : [];
  return `<p>${esc(t ? t.descricao : i.p.explicacao.o_que_faz)}</p>
    <dl class="resumo">${linhas.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
    ${t ? `<h3>O que dá para fazer</h3><ul class="lista-marcada">${t.funcionalidades.map((f) => `<li>${esc(f)}</li>`).join('')}</ul>
    <div class="campo"><label for="sobre-estado">Estado da tela</label><select id="sobre-estado" data-mudar="estado-tela" aria-describedby="sobre-estado-dica">${ESTADOS.map(([v, n]) => `<option value="${v}" ${S.estadoTela === v ? 'selected' : ''} ${semEstado(t, v) ? 'disabled' : ''}>${n}</option>`).join('')}</select>
      <p class="campo-dica" id="sobre-estado-dica">${t.quadro.pagina === 'entrar' ? 'Em Carregando e em Erro, a página preenche a tela e toca no botão por você. ' : 'Mostra a tela carregando, vazia, com erro ou sem permissão. '}${esc([...new Set(motivos)].join(' '))}</p></div>
    <button type="button" class="btn-pagina" data-acao="recomecar-tela">${icone('recarregar')}<span>Recomeçar esta tela</span></button>
    ${t.secoes.map((x) => `<h3>${esc(x.titulo)}</h3><dl class="ajuda"><dt>O que é</dt><dd>${esc(x.ajuda.o_que_e)}</dd><dt>Como usar</dt><dd>${esc(x.ajuda.como_preencher)}</dd><dt>Exemplo</dt><dd>${esc(x.ajuda.exemplo)}</dd></dl>`).join('')}` : ''}`;
}
// Trocar o estado ou recomeçar abre a tela de novo, do começo; a janela fecha para a pessoa ver.
ACOES['estado-tela'] = (v) => { S.estadoTela = v; prepararQuadro(true); fecharTudo(); renderTudo(); };
ACOES['recomecar-tela'] = () => { S.estadoTela = 'normal'; prepararQuadro(true); fecharTudo(); renderTudo(); };
