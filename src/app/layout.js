// src/app/layout.js
// Página inteira numa tela só, com 3 áreas: CAMINHO (a jornada), TELA DO PRODUTO (a mesa com a moldura) e POR TRÁS DESTA TELA.
// Modos pela medida da janela: "largo" (Caminho à esquerda), "deitado" (celular deitado: Caminho estreito à esquerda)
// e "estreito" (celular em pé: barra do Caminho em 1 linha). Nada rola na página; só o miolo da tela e as janelas.
'use strict';

const ESCALA_MIN = 1; // o menor texto da tela do produto tem 11 px: a moldura nunca encolhe, ela fica menor por dentro
const ESCALA_MAX = 2;
const FOLGA_FONE = 10; // aro do celular desenhado fora da moldura
const WEB_DESKTOP = 768; // abaixo desta largura interna, a moldura do Computador mostra o desenho de janela estreita
const LEGENDA_MOLDURA = 22;
const L = { modo: '', enc: null, agendado: 0, lado: false, ladoCabe: false };

// ---------- topo da página de homologação: marca, perfil e "Mais"
function renderCasca() {
  document.documentElement.dataset.tema = S.tema;
  document.documentElement.style.colorScheme = S.tema === 'escuro' ? 'dark' : 'light';
  // a cor da barra do navegador vem da identidade (variável --fundo), nunca escrita aqui
  $('meta[name="theme-color"]').setAttribute('content', getComputedStyle(document.documentElement).getPropertyValue('--fundo').trim());
  $('#sel-perfil').value = S.perfil;
  avisarQuadros({ tipo: 'tema', tema: S.tema });
}
// O que não cabe sai em ordem: nome longo, a palavra "Perfil" e a versão, e por fim o perfil (vai para "Mais").
function ajustarTopo() {
  const topo = $('#topo');
  const perfil = $('#topo-perfil');
  perfil.hidden = false;
  topo.classList.remove('estreito', 'minimo');
  const cabe = () => topo.scrollWidth <= topo.clientWidth + 1;
  if (!cabe()) topo.classList.add('estreito');
  if (!cabe()) topo.classList.add('minimo');
  if (!cabe()) perfil.hidden = true;
  S._perfilNoMais = perfil.hidden;
  return topo.offsetHeight;
}
ACOES['topo-mais'] = () => abrirJanela({ titulo: 'Mais', largura: 'estreita', view: topoMaisView, menu: true });
function topoMaisView() {
  const perfil = S._perfilNoMais ? `<div class="campo"><label for="mais-perfil">Perfil</label><select id="mais-perfil" data-mudar="topo-perfil"><option value="${TODOS}">${esc(P.jornada)}</option>${P.perfis.map((p) => `<option value="${p.id}" ${p.id === S.perfil ? 'selected' : ''}>${esc(p.nome)}</option>`).join('')}</select></div>` : '';
  const vistas = M.telas.filter((t) => S.vistas['tela-' + t.numero]).length;
  const itens = [
    ['tecnica', 'Parte técnica', 'Banco, ecossistema, integrações, perfis e o que falta decidir'],
    ['lista-telas', 'Lista de telas', `${vistas} de ${M.telas.length} vistas neste navegador`],
    ['meus-comentarios', `Meus comentários (${meusItens().length})`, 'O que você comentou, aprovou ou pediu'],
    ['guia', 'Guia', 'Como usar esta página, em 3 passos'],
    ['tema', S.tema === 'escuro' ? 'Tema claro' : 'Tema escuro', 'Troca as cores da página e das telas']
  ];
  return `${perfil}<ul class="lista-simples">${itens.map(([a, t, d]) => `<li><button type="button" class="linha-botao" data-acao="${a}"><span><span class="forte">${esc(t)}</span><br><span class="suave">${esc(d)}</span></span></button></li>`).join('')}</ul><p class="suave">${esc(P.aviso_ficticio)}</p><p class="rodape-autoria">${esc(P.assinatura)}</p>`;
}
// Trocar o perfil troca o Caminho. Se o passo à vista não é do perfil novo, abre a tela inicial dele.
ACOES['topo-perfil'] = (v) => {
  const antes = S.passoAtual, { capitulo } = passoPorId.get(antes);
  trocarPerfil(v);
  guardar();
  log('perfil: ' + v);
  if (passoNoCaminho(antes)) { prepararQuadro(); renderTudo(); } else if (v === TODOS) ir({ tipo: 'passo', id: capituloPorId.get(capitulo).passos[0] });
  else irTela(perfilPorId.get(v).tela_inicial);
};
ACOES.tema = () => {
  const trocar = () => { S.tema = S.tema === 'escuro' ? 'claro' : 'escuro'; guardar(); renderTudo(); };
  if (!document.startViewTransition || reduzMovimento()) { trocar(); return; }
  const html = document.documentElement;
  html.classList.add('vt-tema');
  const t = document.startViewTransition(trocar);
  t.ready.catch(() => {});
  t.finished.finally(() => html.classList.remove('vt-tema'));
};

// ---------- molduras: escala entre 1 e 2; se a escala mínima não cabe, a moldura fica menor por dentro (como um aparelho menor)
function plataformasVisiveis() {
  if (S._palcoCartao) return [];
  return L.lado ? P.plataformas : P.plataformas.filter((p) => p.id === S.plataforma);
}
// em janela com menos de 340 px o aro do celular sai: a tela usa a largura toda
const folga = (pl) => (pl.id === 'web' || window.innerWidth < 340 ? 0 : FOLGA_FONE * 2);
// Encaixe das molduras na caixa. Com "desktop", o Computador não fica abaixo de 768 px por dentro (lado a lado com leitura boa)
// e cede largura antes de a escala cair: as 3 ficam maiores e a mesa não sobra. Devolve null quando não cabem lado a lado.
// O nome sobre a moldura só aparece lado a lado.
function encaixar(plats, boxW, boxH, gap = 12, desktop = false) {
  const legenda = plats.length > 1 ? LEGENDA_MOLDURA : 0;
  if (!plats.length) return { itens: [], w: boxW, h: boxH, cartao: true };
  // o Computador sozinho é a janela do navegador do tamanho da mesa, na escala 1: em tela grande, a letra e o conteúdo crescem pelo próprio produto
  if (plats.length === 1 && plats[0].id === 'web') return { itens: [{ id: 'web', s: 1, w: Math.floor(boxW), h: Math.floor(boxH), ow: Math.floor(boxW), oh: Math.floor(boxH), estreita: boxW < WEB_DESKTOP }], w: boxW, h: boxH, cartao: false };
  const altUtil = boxH - legenda;
  const gaps = gap * (plats.length - 1) + plats.reduce((s, p) => s + folga(p), 0);
  const minima = (p) => (desktop && p.id === 'web' ? WEB_DESKTOP : p.minima);
  const maxH = Math.max(...plats.map((p) => (p.id === 'web' && plats.length > 1 ? 0 : p.altura)));
  let s = Math.min(ESCALA_MAX, (altUtil - Math.max(...plats.map(folga))) / maxH);
  const somaW = plats.reduce((t, p) => t + (desktop && p.id === 'web' ? WEB_DESKTOP : p.largura), 0);
  s = Math.min(s, (boxW - gaps) / somaW);
  s = Math.max(ESCALA_MIN, s);
  const ws = plats.map((p) => p.largura);
  let falta = ws.reduce((a, b) => a + b, 0) - (boxW - gaps) / s;
  if (falta > 0) {
    // reduz por dentro, a maior primeiro, até a largura mínima de cada plataforma
    [...plats.keys()].sort((a, b) => ws[b] - ws[a]).forEach((i) => {
      const corte = Math.min(falta, ws[i] - minima(plats[i]));
      if (corte > 0) { ws[i] -= corte; falta -= corte; }
    });
  }
  if (falta > 0.5 && plats.length > 1) return null;
  // 1 moldura só nunca passa da caixa: abaixo da largura mínima, ela fica ainda mais estreita por dentro
  if (falta > 0.5) ws[0] -= falta;
  const itens = plats.map((p, i) => {
    // a janela do navegador pode ser mais alta que o desenho; o celular não
    // nunca passa da caixa: no palco muito baixo a moldura fica baixa, não maior que ele
    const cabe = (altUtil - folga(p)) / s;
    const h = Math.max(Math.min(120, cabe), p.id === 'web' ? cabe : Math.min(p.altura, cabe));
    return { id: p.id, s, w: Math.floor(ws[i]), h: Math.floor(h), ow: Math.round(ws[i] * s) + folga(p), oh: Math.round(h * s) + folga(p), estreita: p.id === 'web' && ws[i] < WEB_DESKTOP };
  });
  const w = itens.reduce((t, it) => t + it.ow, 0) + gap * (plats.length - 1);
  const h = Math.max(...itens.map((it) => it.oh)) + legenda;
  return { itens, w, h, cartao: false };
}
const nomeMoldura = (it) => (it.estreita ? 'Computador, janela estreita' : P.plataformas.find((p) => p.id === it.id).nome);

// ---------- arranjo
function agendarLayout() {
  cancelAnimationFrame(L.agendado);
  L.agendado = requestAnimationFrame(fazerLayout);
}
function modoDaJanela(W, H) {
  if (W >= 900 && H >= 500) return 'largo';
  return W > H && H < 500 ? 'deitado' : 'estreito';
}
function fazerLayout() {
  const W = document.documentElement.clientWidth;
  const H = window.innerHeight;
  const modoAntes = L.modo;
  L.modo = modoDaJanela(W, H);
  document.body.dataset.modo = L.modo;
  if (L.modo !== modoAntes) renderHomologar();
  const topoH = ajustarTopo();
  const area = $('#area');
  area.style.top = topoH + 'px';
  area.style.height = (H - topoH) + 'px';
  // a faixa "Homologar" abre na página só no modo largo; no celular ela abre em janela
  const hom = $('#homologar');
  const comFaixa = L.modo === 'largo' && S.homologarAberto && !S.expandido;
  hom.hidden = !comFaixa;
  $('#mesa').classList.toggle('homologar-lado', comFaixa && $('#mesa').clientWidth >= 1000);
  ajustarCaminho();
  // lado a lado só quando as 3 cabem com leitura boa (Computador a partir de 768 px por dentro)
  const r0 = $('#palco').getBoundingClientRect();
  L.ladoCabe = !S._palcoCartao && !!encaixar(P.plataformas, r0.width, r0.height, 12, true);
  const ladoAntes = L.lado;
  L.lado = S.lado && L.ladoCabe;
  renderMesaControles();
  if (L.lado !== ladoAntes && !S.expandido) renderPalco();
  const r = $('#palco').getBoundingClientRect();
  L.enc = encaixar(plataformasVisiveis(), r.width, r.height, 12, L.lado) || encaixar([P.plataformas.find((p) => p.id === S.plataforma)], r.width, r.height, 12, false);
  if (!S.expandido) {
    aplicarEncaixe($('#palco'), L.enc);
    // os controles da mesa podem mudar a altura dela: refaz o encaixe 1 vez com a medida nova
    const r2 = $('#palco').getBoundingClientRect();
    if (Math.abs(r2.height - r.height) > 1 || Math.abs(r2.width - r.width) > 1) {
      L.enc = encaixar(plataformasVisiveis(), r2.width, r2.height, 12, L.lado) || encaixar([P.plataformas.find((p) => p.id === S.plataforma)], r2.width, r2.height, 12, false);
      aplicarEncaixe($('#palco'), L.enc);
    }
  }
}

// Aplica a escala e o tamanho interno de cada moldura.
function aplicarEncaixe(raiz, enc) {
  if (!enc || enc.cartao) return;
  const caixa = $('.molduras', raiz);
  if (!caixa) return;
  $$('.moldura-caixa', caixa).forEach((f) => { f.hidden = !enc.itens.some((it) => it.id === f.dataset.plat); });
  enc.itens.forEach((it) => {
    const fig = $(`.moldura-caixa[data-plat="${it.id}"]`, caixa);
    if (!fig) return;
    $('figcaption', fig).textContent = nomeMoldura(it);
    const mold = $('.moldura', fig);
    mold.style.width = it.w + 'px';
    mold.style.height = it.h + 'px';
    mold.style.transform = `scale(${it.s})`;
    mold.style.setProperty('--s', it.s);
    mold.classList.toggle('fina', it.w < 360);
    // celular em janela muito baixa: as barras do aparelho saem, para o menu do produto caber inteiro
    mold.classList.toggle('baixa', it.id !== 'web' && it.h < 320);
    const casca = $('.moldura-escala', fig);
    casca.style.width = Math.round(it.w * it.s) + 'px';
    casca.style.height = Math.round(it.h * it.s) + 'px';
  });
}
function ligarLayout() {
  let t = null;
  // o Por trás pode ganhar 1 linha depois do encaixe e baixar o palco: a moldura é medida de novo, para não passar dele
  let antes = '';
  new ResizeObserver(([x]) => {
    const agora = Math.round(x.contentRect.width) + 'x' + Math.round(x.contentRect.height);
    if (agora !== antes) { antes = agora; agendarLayout(); }
  }).observe($('#palco'));
  window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { fazerLayout(); expansaoRedimensionar(); if (S.expandido === 'mapa') ajustarFluxo(false); }, 60); });
}
