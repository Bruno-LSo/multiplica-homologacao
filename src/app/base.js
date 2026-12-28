// src/app/base.js
// Estado da página, utilidades, janelas no centro, rotas e ações. Lê só o modelo embutido.
'use strict';

// O modelo chega em 2 vistas: a de todos e a com gastos, que traz só as partes que mudam. A com gastos vale só com o perfil
// que tem a permissão escolhido. Fora dele, nenhuma parte da página sabe que a outra vista existe.
const lerModelo = (id) => JSON.parse(document.getElementById(id).textContent);
const VISTAS = { sem: { ...lerModelo('modelo'), mapa: document.getElementById('fluxo-svg').outerHTML } };
VISTAS.com = { ...VISTAS.sem };
for (const [k, v] of Object.entries(lerModelo('modelo-gastos'))) VISTAS.com[k] = Array.isArray(v) || typeof v === 'string' ? v : { ...VISTAS.sem[k], ...v };
let M, P, B, telaPorNumero, passoPorId, capituloPorId, perfilPorId;
// Ordem da jornada: os capítulos em sequência. Anterior, Próximo e as setas do teclado andam nesta ordem.
let ORDEM_PASSOS;
function usarVista(vista) {
  if (M === vista) return;
  M = vista;
  P = M.produto;
  B = M.banco;
  telaPorNumero = new Map(M.telas.map((t) => [t.numero, t]));
  passoPorId = new Map(M.fluxo.passos.map((p) => [p.id, p]));
  ORDEM_PASSOS = M.fluxo.capitulos.flatMap((c) => c.passos);
  capituloPorId = new Map(M.fluxo.capitulos.map((c, i) => [c.id, { ...c, indice: i }]));
  perfilPorId = new Map(P.perfis.map((p) => [p.id, p]));
  document.getElementById('fluxo-svg').outerHTML = M.mapa;
}
usarVista(VISTAS.sem);
const CHAVE = 'multiplica-homologacao-v1';
const reduzMovimento = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---------- utilidades
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const $ = (sel, raiz = document) => raiz.querySelector(sel);
const $$ = (sel, raiz = document) => [...raiz.querySelectorAll(sel)];
// Com um perfil escolhido, o Caminho mostra só os passos dele. Na jornada completa, cada passo abre com o perfil de quem o faz.
const TODOS = 'todos';
const passoNoCaminho = (id, perfil = S.perfil) => passoPorId.has(id) && (perfil === TODOS || passoPorId.get(id).perfis.includes(perfil));
const ordemDoCaminho = (perfil = S.perfil) => ORDEM_PASSOS.filter((id) => passoNoCaminho(id, perfil));
const num = (n) => Number(n).toLocaleString('pt-BR');
const plural = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
function log(msg, extra) { console.info('[homologacao] ' + msg, extra || ''); }

// ---------- estado
const salvo = (() => { try { return JSON.parse(localStorage.getItem(CHAVE)) || {}; } catch (e) { return {}; } })();
const S = {
  perfil: perfilPorId.has(salvo.perfil) ? salvo.perfil : TODOS,
  plataforma: ['web', 'ios', 'android'].includes(salvo.plataforma) ? salvo.plataforma : 'web',
  lado: !!salvo.lado,
  homologarAberto: !!salvo.homologarAberto,
  tema: salvo.tema || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'escuro' : 'claro'),
  rota: { tipo: 'passo', id: ORDEM_PASSOS[0] },
  passoAtual: ORDEM_PASSOS[0],
  estadoTela: 'normal',
  vistas: salvo.vistas || {},
  guiaVisto: !!salvo.guiaVisto,
  expandido: null
};
const comGastos = () => S.perfil === P.perfil_com_gastos;
function trocarPerfil(id) {
  S.perfil = id;
  const capitulo = passoPorId.get(S.passoAtual)?.capitulo;
  usarVista(comGastos() ? VISTAS.com : VISTAS.sem);
  // o passo à vista pode não ser do perfil novo: até a rota nova chegar, vale o 1º passo que ele vê, do mesmo capítulo se houver
  if (!passoNoCaminho(S.passoAtual)) {
    S.passoAtual = [...(capituloPorId.get(capitulo)?.passos || []), ...ORDEM_PASSOS].find((x) => passoNoCaminho(x));
    Object.assign(S, { rota: { tipo: 'passo', id: S.passoAtual }, estadoTela: 'normal' });
  }
}
trocarPerfil(S.perfil);
function guardar() {
  try {
    localStorage.setItem(CHAVE, JSON.stringify({ perfil: S.perfil, plataforma: S.plataforma, lado: S.lado, homologarAberto: S.homologarAberto, tema: S.tema, vistas: S.vistas, guiaVisto: S.guiaVisto }));
  } catch (e) { log('não foi possível guardar no navegador', e); }
}

// ---------- aviso curto (toast)
let avisoTimer = null;
function avisar(texto, desfazer) {
  const caixa = $('#aviso');
  caixa.innerHTML = `<span>${esc(texto)}</span>` + (desfazer ? '<button type="button" class="btn btn-texto" data-acao="desfazer">Desfazer</button>' : '');
  // camada de cima: o aviso aparece também sobre a tela ampliada
  if (caixa.showPopover) { if (caixa.matches(':popover-open')) caixa.hidePopover(); caixa.showPopover(); }
  caixa.classList.add('visivel');
  avisoTimer && clearTimeout(avisoTimer);
  S._desfazer = desfazer || null;
  avisoTimer = setTimeout(() => { caixa.classList.remove('visivel'); S._desfazer = null; setTimeout(() => { if (!caixa.classList.contains('visivel') && caixa.hidePopover) caixa.hidePopover(); }, 220); }, desfazer ? 6000 : 3500);
}

// ---------- janela única no centro: nunca abre uma janela sobre outra
// Pedir outro conteúdo de dentro da janela troca o conteúdo e mostra "Voltar" com o nome de onde a pessoa veio (até 2 níveis).
// "Fechar e voltar", a tecla Esc, o clique que desce e sobe fora e o "Voltar" do navegador fecham a janela inteira.
// Clicar dentro e arrastar para fora não fecha. O foco fica preso na janela e volta ao botão de origem.
const J = { pilha: [], origem: null, origemSel: '', apertouFora: false, voltando: false, depois: null };
const janelaAberta = () => $('#janela').open;
const nivelJanela = () => J.pilha[J.pilha.length - 1] || null;
function abrirJanela({ titulo, view, html, largura, aoFechar, expansao, aoMostrar, menu, fixa }) {
  const dlg = $('#janela');
  const nivel = { titulo, view: view || (() => html), largura: largura || 'media', aoFechar: aoFechar || null, expansao: !!expansao, aoMostrar: aoMostrar || null, menu: !!menu, fixa: !!fixa };
  if (!dlg.open) {
    clearTimeout(J.limpar);
    J.pilha = [nivel];
    const o = document.activeElement;
    J.origem = o;
    // se a origem for redesenhada com a janela aberta, o foco volta ao botão equivalente
    J.origemSel = o && o.dataset && o.dataset.acao ? `[data-acao="${o.dataset.acao}"]${o.dataset.arg != null ? `[data-arg="${CSS.escape(o.dataset.arg)}"]` : ''}` : (o && o.id ? '#' + CSS.escape(o.id) : '');
  } else {
    const topo = nivelJanela();
    // o menu "Mais" é trocado pelo item escolhido; no 2º nível, o conteúdo novo troca o 2º nível
    if (topo.menu || J.pilha.length >= 2) { J.pilha.pop(); topo.aoFechar && topo.aoFechar(); }
    J.pilha.push(nivel);
  }
  // abre antes de desenhar: o conteúdo (a tela ampliada, o mapa) mede a janela já aberta
  if (!dlg.open) {
    dlg.showModal();
    try { history.pushState({ janela: true }, ''); } catch (e) { log('histórico indisponível', e); }
  }
  mostrarNivel();
  focarJanela();
  return nivel;
}
function mostrarNivel() {
  const dlg = $('#janela');
  const n = nivelJanela();
  if (!n) return;
  dlg.dataset.largura = n.largura;
  $('#janela-titulo').textContent = n.titulo;
  const ant = J.pilha.length > 1 ? J.pilha[J.pilha.length - 2] : null;
  const voltar = $('#janela-voltar');
  voltar.hidden = !ant;
  voltar.innerHTML = ant ? `${icone('voltar')}<span>Voltar: ${esc(ant.titulo)}</span>` : '';
  $('#janela-corpo').innerHTML = n.view();
  $('#janela-corpo').scrollTop = 0;
  n.aoMostrar && n.aoMostrar();
}
function focarJanela() {
  const corpo = $('#janela-corpo');
  const foco = $('[autofocus]', corpo) || $('input:not([type=hidden]), select, textarea', corpo);
  (foco || $('#janela-fechar')).focus({ preventScroll: true });
}
// Volta 1 nível; no 1º nível, fecha.
function voltarJanela() {
  if (J.pilha.length < 2) { fecharTudoMesmo(); return; }
  const n = J.pilha.pop();
  n.aoFechar && n.aoFechar();
  mostrarNivel();
  focarJanela();
}
// Fecha o nível de cima (o de baixo volta a aparecer) ou a janela, se só houver 1 nível.
function fecharJanela() { if (janelaAberta()) voltarJanela(); }
function fecharTudoMesmo(peloHistorico) {
  const dlg = $('#janela');
  if (!dlg.open) return;
  const pilha = J.pilha;
  J.pilha = [];
  dlg.close();
  // o conteúdo sai depois do fim da saída da janela, para ela não sumir vazia
  clearTimeout(J.limpar);
  J.limpar = setTimeout(() => { if (!dlg.open) $('#janela-corpo').innerHTML = ''; }, 160);
  pilha.reverse().forEach((n) => n.aoFechar && n.aoFechar());
  if (!peloHistorico && history.state && history.state.janela) { J.voltando = true; history.back(); }
  devolverFoco(J.origem, J.origemSel);
  // o arranjo redesenha a página no quadro seguinte; confere de novo depois dele
  requestAnimationFrame(() => requestAnimationFrame(() => { if (!janelaAberta()) devolverFoco(J.origem, J.origemSel); }));
}
// Fecha o que está sobre a tela ampliada (ela continua aberta para o uso seguir dentro dela); sem tela ampliada, fecha tudo.
function fecharTudo() {
  if (!janelaAberta()) return;
  if (J.pilha[0].expansao) {
    while (J.pilha.length > 1) { const n = J.pilha.pop(); n.aoFechar && n.aoFechar(); }
    mostrarNivel();
  } else fecharTudoMesmo();
}
function devolverFoco(origem, sel) {
  const ativo = document.activeElement;
  if (ativo && ativo !== document.body && document.contains(ativo) && !ativo.closest('dialog')) return;
  let volta = origem && document.contains(origem) && origem.checkVisibility() ? origem : null;
  if (!volta && sel) volta = $$(sel).find((el) => el.checkVisibility() && !el.closest('dialog')) || null;
  if (volta) volta.focus({ preventScroll: true });
}
function atualizarJanela() {
  if (!janelaAberta()) return;
  const n = nivelJanela();
  if (!n || n.fixa) return;
  const corpo = $('#janela-corpo');
  const ativo = document.activeElement;
  const chave = ativo && ativo.closest('#janela-corpo') ? (ativo.dataset.campo ? `[data-campo="${ativo.dataset.campo}"]` : ativo.id ? `#${CSS.escape(ativo.id)}` : null) : null;
  let ini = null, fim = null;
  try { ini = ativo.selectionStart; fim = ativo.selectionEnd; } catch (e) { /* campo sem cursor */ }
  const rolagens = $$('[data-rola]', corpo).map((el) => [el.dataset.rola, el.scrollTop]);
  const topo = corpo.scrollTop;
  corpo.innerHTML = n.view();
  corpo.scrollTop = topo;
  rolagens.forEach(([k, v]) => { const el = $(`[data-rola="${k}"]`, corpo); if (el) el.scrollTop = v; });
  const novo = chave && $(chave, corpo);
  if (novo) { novo.focus({ preventScroll: true }); if (ini != null && novo.setSelectionRange) { try { novo.setSelectionRange(ini, fim); } catch (e) { /* sem cursor */ } } }
}
function ligarJanela() {
  const dlg = $('#janela');
  $('#janela-fechar').addEventListener('click', () => fecharTudoMesmo());
  $('#janela-voltar').addEventListener('click', () => voltarJanela());
  dlg.addEventListener('cancel', (e) => { e.preventDefault(); fecharTudoMesmo(); });
  dlg.addEventListener('pointerdown', (e) => { J.apertouFora = e.target === dlg; });
  dlg.addEventListener('pointerup', (e) => {
    if (J.apertouFora && e.target === dlg) fecharTudoMesmo();
    J.apertouFora = false;
  });
  // "Voltar" do navegador e do celular fecha a janela em vez de sair da página
  window.addEventListener('popstate', () => {
    // com a janela aberta a pessoa pode ter andado na tela ampliada: o endereço acompanha a tela que ficou
    const alinhar = () => history.replaceState(history.state, '', hashDaRota(S.rota));
    if (J.voltando) { J.voltando = false; alinhar(); const f = J.depois; J.depois = null; f && f(); return; }
    if (janelaAberta()) { fecharTudoMesmo(true); alinhar(); }
  });
  // Tab e Shift+Tab giram dentro da janela; o foco não sai para a página nem para o navegador
  dlg.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab') return;
    const focaveis = $$('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])', dlg).filter((el) => !el.disabled && el.checkVisibility());
    if (!focaveis.length) return;
    const i = focaveis.indexOf(document.activeElement);
    const prox = e.shiftKey ? (i <= 0 ? focaveis.length - 1 : i - 1) : (i === -1 || i === focaveis.length - 1 ? 0 : i + 1);
    e.preventDefault();
    focaveis[prox].focus();
  });
}

// ---------- rotas: #tela-3 ou #passo-convite
function lerRota() {
  const h = decodeURIComponent(location.hash.replace(/^#/, ''));
  let m = h.match(/^tela-(\d+)$/);
  if (m && telaPorNumero.has(Number(m[1]))) return { tipo: 'tela', id: Number(m[1]) };
  m = h.match(/^passo-([a-z0-9-]+)$/);
  if (m && passoPorId.has(m[1])) return { tipo: 'passo', id: m[1] };
  return null;
}
const hashDaRota = (r) => `#${r.tipo}-${r.id}`;
function ir(destino, opcoes = {}) {
  // a janela acabou de fechar e o navegador ainda está voltando 1 entrada: anda depois dele
  if (J.voltando) { J.depois = () => ir(destino, opcoes); return; }
  const hash = hashDaRota(destino);
  if (location.hash === hash) aplicarRota(destino, opcoes);
  else { S._opcoesRota = opcoes; location.hash = hash; }
}
const irTela = (n, opcoes) => ir({ tipo: 'tela', id: n }, opcoes);

function aplicarRota(rota, opcoes = {}) {
  const anterior = S.rota;
  S.rota = rota;
  S.passoAtual = rota.tipo === 'passo' ? rota.id : passoDaTela(rota.id);
  // endereço de um passo que o perfil escolhido não vê: volta para a jornada completa, nunca para uma tela sem saída
  if (!passoNoCaminho(S.passoAtual)) { trocarPerfil(TODOS); avisar(`Este passo é de outro perfil. O Caminho mostra a ${P.jornada.toLowerCase()}.`); }
  if (mudouRota(anterior, rota)) S.estadoTela = 'normal';
  if (!opcoes.doQuadro) prepararQuadro();
  const n = telaDaRota();
  if (n) S.vistas['tela-' + n] = true;
  if (rota.tipo === 'passo') S.vistas['passo-' + rota.id] = true;
  guardar();
  const mudou = mudouRota(anterior, rota);
  const passoAntes = S._passoDesenhado;
  S._passoDesenhado = S.passoAtual;
  S._animarPorTras = mudou && !!passoAntes && passoAntes !== S.passoAtual;
  const desenhar = () => {
    S._entrando = mudou;
    renderTudo();
    fazerLayout();
    marcarPassoAtual(mudou);
  };
  // a tela sai e a nova entra na direção do avanço; sem a API, ou com movimento reduzido, a troca é imediata
  if (mudou && passoAntes && passoAntes !== S.passoAtual && !opcoes.doQuadro && usarTransicao()) {
    document.documentElement.dataset.direcao = ORDEM_PASSOS.indexOf(S.passoAtual) < ORDEM_PASSOS.indexOf(passoAntes) ? 'volta' : 'avanca';
    // outra troca antes do fim interrompe esta: não é erro
    document.startViewTransition(desenhar).ready.catch(() => {});
  } else desenhar();
  document.title = `${tituloRota()} | ${P.nome}`;
}
const mudouRota = (a, b) => !a || a.tipo !== b.tipo || a.id !== b.id;
// O passo de uma tela: o atual, se já é dela; senão o primeiro que o perfil vê.
function passoDaTela(n) {
  if (passoPorId.get(S.passoAtual)?.tela === n && passoNoCaminho(S.passoAtual)) return S.passoAtual;
  const l = ORDEM_PASSOS.filter((id) => passoPorId.get(id).tela === n);
  return l.find((id) => passoNoCaminho(id)) || l[0];
}
// Transição de vista só com a página livre: sem janela aberta, sem tela ampliada e sem movimento reduzido.
const usarTransicao = () => !!document.startViewTransition && !reduzMovimento() && !janelaAberta();
function telaDaRota() {
  if (S.rota.tipo === 'tela') return S.rota.id;
  return passoPorId.get(S.rota.id).tela || null;
}
function tituloRota() {
  if (S.rota.tipo === 'tela') return `Tela ${S.rota.id} ${telaPorNumero.get(S.rota.id).nome}`;
  return `Passo ${passoPorId.get(S.rota.id).nome}`;
}

// O redesenho troca o botão que tem o foco: o foco volta ao botão equivalente.
function guardarFoco() {
  const a = document.activeElement;
  if (!a || !a.dataset || a.closest('#janela-corpo:not(:has(#expansao-barra))')) return null;
  return a.dataset.acao ? `[data-acao="${a.dataset.acao}"]${a.dataset.arg != null ? `[data-arg="${CSS.escape(a.dataset.arg)}"]` : ''}` : null;
}
function restaurarFoco(sel) {
  if (!sel || (document.activeElement && document.activeElement !== document.body)) return;
  const el = $$(sel).find((x) => x.checkVisibility() && !x.disabled);
  if (el) el.focus({ preventScroll: true });
}

function renderTudo() {
  const foco = guardarFoco();
  renderCasca();
  renderCaminho();
  renderLinhaPasso();
  renderPalco();
  renderHomologar();
  renderPorTras();
  atualizarJanela();
  restaurarFoco(foco);
  agendarLayout();
}

// ---------- ações por delegação: data-acao no clique, data-campo na digitação, data-mudar na troca
const ACOES = {};
const CAMPOS = {};
function ligarDelegacao() {
  document.addEventListener('click', (e) => {
    const alvo = e.target.closest('[data-acao]');
    if (!alvo || alvo.disabled) return;
    const fn = ACOES[alvo.dataset.acao];
    if (!fn) { log('ação sem tratador: ' + alvo.dataset.acao); return; }
    e.preventDefault();
    try { fn(alvo.dataset.arg, alvo, e); } catch (err) { console.error('[homologacao] falha na ação ' + alvo.dataset.acao, err); avisar('Algo falhou nesta ação. Recarregue a página.'); }
  });
  document.addEventListener('input', (e) => {
    const alvo = e.target.closest('[data-campo]');
    if (!alvo) return;
    const fn = CAMPOS[alvo.dataset.campo] || CAMPOS[alvo.dataset.campo.split('.')[0] + '.*'];
    fn && fn(alvo, e);
  });
  document.addEventListener('change', (e) => {
    const alvo = e.target.closest('[data-mudar]');
    if (!alvo) return;
    const fn = ACOES[alvo.dataset.mudar];
    try { fn && fn(alvo.type === 'checkbox' ? alvo.checked : alvo.value, alvo, e); } catch (err) { console.error('[homologacao] falha na troca ' + alvo.dataset.mudar, err); avisar('Algo falhou nesta ação. Recarregue a página.'); }
  });
  document.addEventListener('submit', (e) => {
    const f = e.target.closest('form[data-enviar]');
    if (!f) return;
    e.preventDefault();
    const fn = ACOES[f.dataset.enviar];
    try { fn && fn(f.dataset.arg, f, e); } catch (err) { console.error('[homologacao] falha no envio ' + f.dataset.enviar, err); avisar('Algo falhou nesta ação. Recarregue a página.'); }
  });
}

ACOES.desfazer = () => { const fn = S._desfazer; S._desfazer = null; $('#aviso').classList.remove('visivel'); fn && fn(); };
ACOES['ir-tela'] = (n) => { fecharTudo(); irTela(Number(n)); };
// escolher um passo fecha a janela inteira (também a tela ampliada) e mostra o passo na página
ACOES['ir-passo'] = (id) => { fecharTudoMesmo(); ir({ tipo: 'passo', id }); };
ACOES.fechar = () => fecharJanela();
