// src/app/palco.js
// TELA DO PRODUTO: a mesa com a moldura do Computador, do iPhone ou do Android. Dentro da moldura roda o código real da web
// da MultipliqueAi, em modo exemplo, num quadro separado (este mesmo arquivo aberto com ?produto=). A página e o quadro só trocam mensagens.
// Os controles da página (aparelho, "Ampliar a tela", "Homologar") ficam na borda da mesa, fora da moldura.
'use strict';

const alvoPalco = () => (S.expandido === 'palco' && $('#expansao-palco')) || $('#palco');

// ---------- o que o quadro abre: a tela, o perfil e o estado pedidos pela página
// "vez" só muda quando a página pede outra tela. Navegar dentro da moldura não recarrega nada.
const novaVez = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
function prepararQuadro(forcar) {
  const n = telaDaRota();
  if (!n) return;
  const t = telaPorNumero.get(n);
  const passo = passoPorId.get(S.passoAtual);
  const perfil = S.perfil !== TODOS && t.perfis.includes(S.perfil) ? S.perfil : (passo.tela === n && passo.perfil) || t.perfis[0];
  const q = S.quadro;
  if (!forcar && q && q.tela === n && q.perfil === perfil && q.estado === S.estadoTela && q.gastos === comGastos() && q.passo_roteiro === (passo.roteiro || '')) return;
  const d = t.quadro;
  const vazio = S.estadoTela === 'vazio';
  const conta = vazio && perfil === 'coordenacao' ? P.conta_vazia : { conta: d.conta || (d.pagina === 'app' ? perfilPorId.get(perfil).conta : ''), acesso: d.pagina === 'app' ? perfilPorId.get(perfil).acesso : '' };
  S.quadro = {
    vez: novaVez(), gastos: comGastos(), passo_roteiro: passo.roteiro || '', tela: n, perfil, estado: S.estadoTela, ...conta,
    pagina: d.pagina, busca: vazio && d.pagina === 'convite' ? '?c=link-que-nao-existe' : d.busca || '', hash: d.hash || '', roteiro: S.estadoTela === 'normal' ? passo.roteiro || d.roteiro || '' : d.roteiro_estado || (d.pagina === 'entrar' ? 'enviar' : ''), instalado: d.instalado,
    vazio: vazio ? { organizacao: 'organizacao', plataforma: 'plataforma', lideranca: 'rede', semnomes: 'rede', coordenacao: 'candidatura' }[perfil] || '' : ''
  };
}
function enderecoQuadro(q, aparelho) {
  const p = new URLSearchParams({ produto: q.pagina, vez: q.vez, ap: aparelho, tema: S.tema });
  const opcionais = { q: q.busca, conta: q.conta, acesso: q.acesso, roteiro: q.roteiro, vazio: q.vazio, inst: q.instalado ? '1' : '', gastos: q.gastos ? '' : '0', estado: ['carregando', 'erro', 'sem_permissao'].includes(q.estado) ? q.estado : '' };
  Object.entries(opcionais).forEach(([k, v]) => { if (v) p.set(k, v); });
  return `${location.href.split(/[?#]/)[0]}?${p}${q.hash}`;
}

// ---------- mensagens do quadro
const quadros = () => $$('.moldura iframe');
const falarCom = (iframe, dados) => iframe.contentWindow && iframe.contentWindow.postMessage({ de: 'homologacao', ...dados }, '*');
const avisarQuadros = (dados, menos) => quadros().forEach((f) => { if (f !== menos) falarCom(f, dados); });
function ligarQuadros() {
  window.addEventListener('message', (e) => {
    const d = e.data;
    if (!d || d.de !== 'multiplica-tela') return;
    const f = quadros().find((x) => x.contentWindow === e.source);
    if (!f) return;
    if (d.tipo === 'aviso') avisar(String(d.texto));
    if (d.tipo === 'esc' && janelaAberta()) fecharTudoMesmo();
    // a tela anterior ainda fala depois da troca, e a moldura só recarrega no fim da animação: vale só o documento do pedido atual
    if (!S.quadro || d.vez !== S.quadro.vez) return;
    if (d.tipo === 'pronto' || d.tipo === 'rota') f.closest('.moldura-caixa').classList.remove('carregando');
    if (d.tipo === 'rota') seguirQuadro(d, f);
  });
}
const partesHash = (h) => { const [caminho, busca] = String(h || '').split('?'); return { caminho, busca: new URLSearchParams(busca || '') }; };
// Quantos parâmetros da tela batem com o endereço do quadro; -1 quando não é a tela.
function casaTela(t, d) {
  const q = t.quadro;
  if (q.pagina !== d.pagina) return -1;
  if (q.pagina === 'app') {
    const aqui = partesHash(d.hash), tela = partesHash(q.hash);
    if (aqui.caminho !== tela.caminho) return -1;
    if (aqui.caminho === '#/rede' && !aqui.busca.has('visao')) aqui.busca.set('visao', 'lista');
    const pede = [...tela.busca];
    return pede.every(([k, v]) => aqui.busca.get(k) === v) ? pede.length : -1;
  }
  const aqui = new URLSearchParams(d.busca), tela = new URLSearchParams(q.busca || '');
  if (q.pagina === 'entrar') return aqui.has('trocar') === tela.has('trocar') ? 0 : -1;
  if (q.pagina === 'convite') return aqui.get('c') === tela.get('c') && aqui.has('meus-dados') === tela.has('meus-dados') ? 0 : -1;
  return 0;
}
function telaDoQuadro(d, perfil) {
  const atual = telaPorNumero.get(S.quadro.tela);
  // a tela que muda o próprio endereço ao abrir (Regiões) continua sendo ela
  if (atual && casaTela(atual, d) >= 0 && atual.perfis.includes(perfil) && !atual.quadro.hash_aberto) {
    const melhor = M.telas.filter((t) => t.perfis.includes(perfil)).map((t) => [casaTela(t, d), t]).sort((a, b) => b[0] - a[0])[0];
    return melhor[0] > casaTela(atual, d) ? melhor[1] : atual;
  }
  if (atual?.quadro.hash_aberto && atual.perfis.includes(perfil) && [atual.quadro.hash, atual.quadro.hash_aberto].includes(d.hash)) return atual;
  const lista = M.telas.filter((t) => t.perfis.includes(perfil)).map((t) => [casaTela(t, d), t]).filter((x) => x[0] >= 0).sort((a, b) => b[0] - a[0]);
  return lista.length ? lista[0][1] : null;
}
// A pessoa andou dentro da moldura: o Caminho, a linha do passo e o Por trás acompanham, sem recarregar o quadro.
function seguirQuadro(d, f) {
  const q = S.quadro;
  // lado a lado, só o quadro em uso manda; os outros vão atrás dele
  const outros = quadros().filter((x) => x !== f && !x.closest('.moldura-caixa').hidden);
  if (!q || telaDaRota() !== q.tela || (outros.length && document.activeElement !== f)) return;
  const mudouPagina = d.pagina !== q.pagina || d.busca !== q.busca;
  const mudou = mudouPagina || d.hash !== q.hash;
  const daConta = d.pagina === 'app' ? P.perfis.find((p) => p.conta === d.conta && p.acesso === d.acesso) || P.perfis.find((p) => p.conta && p.conta === d.conta) : null;
  // conta do exemplo fora dos 7 perfis (a regional, a de consulta): anda pelas telas do perfil mais próximo
  const perfil = daConta ? daConta.id : (d.pagina === 'app' && P.outras_contas[d.conta]) || q.perfil;
  // outra conta, ou conta do mesmo perfil sem a permissão de gastos: a página volta para a jornada completa
  const trocouPerfil = S.perfil !== TODOS && (perfil !== S.perfil || (comGastos() && d.pagina === 'app' && P.contas_sem_gastos.includes(d.conta)));
  if (trocouPerfil) { trocarPerfil(TODOS); guardar(); avisar(`Outra conta entrou. O Caminho mostra a ${P.jornada.toLowerCase()}.`); }
  const tela = telaDoQuadro(d, perfil);
  Object.assign(q, { pagina: d.pagina, busca: d.busca, hash: d.hash, perfil });
  if (d.pagina === 'app') Object.assign(q, { conta: d.conta, acesso: d.acesso });
  if (mudou) {
    if (!tela || tela.numero !== q.tela) q.roteiro = '';
    outros.forEach((x) => (mudouPagina ? abrirNoQuadro(x) : falarCom(x, { tipo: 'hash', hash: d.hash })));
  }
  enderecosNaBarra();
  // a moldura aberta com a permissão de gastos abre de novo sem ela, na mesma conta e no mesmo endereço
  if (q.gastos && !comGastos()) Object.assign(q, { gastos: false, vez: novaVez() });
  if (!tela || tela.numero === q.tela) { if (trocouPerfil) renderTudo(); else renderLinhaPasso(); return; }
  Object.assign(q, { tela: tela.numero, passo_roteiro: '' });
  // um estado forçado (erro, carregando) vale só para a tela em que foi pedido
  const forcado = q.estado !== 'normal';
  const rota = { tipo: 'tela', id: tela.numero };
  history.replaceState(history.state, '', hashDaRota(rota));
  aplicarRota(rota, { doQuadro: true });
  if (forcado) { prepararQuadro(true); renderTudo(); } else q.estado = 'normal';
}

// ---------- molduras
function molduraHtml(pl) {
  const base = { android: '<div class="sistema-base android-base" aria-hidden="true"><span class="nav-tri"></span><span class="nav-circ"></span><span class="nav-quad"></span></div>', ios: '<div class="sistema-base ios-base" aria-hidden="true"><span class="indicador"></span></div>' }[pl.id] || '';
  return `<figcaption>${esc(pl.nome)}</figcaption>
      <div class="moldura-escala"><div class="moldura moldura-${pl.id}" style="width:${pl.largura}px;height:${pl.altura}px">
        <div class="barras"></div><iframe title="Tela da ${esc(P.nome)} no ${esc(pl.nome)}"></iframe>${base}
      </div></div>`;
}
const ICONES_SISTEMA = '<svg viewBox="0 0 54 12" class="sis-icones"><rect x="0" y="6" width="3" height="6" rx="1"/><rect x="5" y="4" width="3" height="8" rx="1"/><rect x="10" y="2" width="3" height="10" rx="1"/><rect x="15" y="0" width="3" height="12" rx="1"/><path d="M24 4a9 9 0 0 1 12 0l-1.6 1.7a6.6 6.6 0 0 0-8.8 0zM27 7.3a4.6 4.6 0 0 1 6 0L30 10.5z"/><rect x="40" y="1" width="12" height="10" rx="2.5" fill="none" stroke="currentColor"/><rect x="41.5" y="2.5" width="8" height="7" rx="1.5"/></svg>';
// O aplicativo instalado abre em janela própria, sem endereço. O convite e a instalação abrem no navegador, com endereço.
function barrasDoAparelho(plat, instalado) {
  const endereco = instalado ? '' : `<div class="navegador-topo" aria-hidden="true">${plat === 'web' ? '<span class="bolinhas"><i></i><i></i><i></i></span>' : ''}<span class="endereco"></span></div>`;
  if (plat === 'web') return instalado ? `<div class="janela-app" aria-hidden="true"><span class="marca-simbolo"></span><span class="ja-nome">${esc(P.nome)}</span><span class="ja-botoes"><i class="ja-min"></i><i class="ja-max"></i><i class="ja-fechar"></i></span></div>` : endereco;
  return `<div class="sistema-topo ${plat}-topo" aria-hidden="true"><span>9:41</span>${plat === 'ios' ? '<span class="ilha"></span>' : ''}${ICONES_SISTEMA}</div>${endereco}`;
}
function enderecosNaBarra() {
  const q = S.quadro;
  const caminho = q.pagina === 'convite' ? (new URLSearchParams(q.busca).get('c') || '') + (/meus-dados/.test(q.busca) ? '?meus-dados' : '') : `app/${q.pagina === 'app' ? '' : q.pagina + '.html'}`;
  $$('.moldura .endereco').forEach((el) => { el.textContent = `${P.dominio}/${caminho}`; });
}
function abrirNoQuadro(iframe) {
  const fig = iframe.closest('.moldura-caixa');
  const url = enderecoQuadro(S.quadro, fig.dataset.plat);
  fig.dataset.vez = S.quadro.vez;
  fig.classList.add('carregando');
  $('.barras', fig).innerHTML = barrasDoAparelho(fig.dataset.plat, S.quadro.instalado);
  // trocar o endereço no lugar: o quadro não cria entrada no "Voltar" do navegador
  if (iframe.src) iframe.contentWindow.location.replace(url); else iframe.src = url;
}
function desenharMolduras(alvo, plats) {
  const caixa = $('.molduras', alvo);
  $$('.moldura-caixa', caixa).forEach((f) => { if (!plats.some((p) => p.id === f.dataset.plat)) f.remove(); });
  plats.forEach((pl, i) => {
    let fig = $(`.moldura-caixa[data-plat="${pl.id}"]`, caixa);
    if (!fig) {
      fig = document.createElement('figure');
      fig.className = 'moldura-caixa';
      fig.dataset.plat = pl.id;
      fig.innerHTML = molduraHtml(pl);
      caixa.insertBefore(fig, caixa.children[i] || null);
    }
    if (fig.dataset.vez !== S.quadro.vez) abrirNoQuadro($('iframe', fig));
  });
  enderecosNaBarra();
}
function renderPalco() {
  const passo = passoPorId.get(S.passoAtual);
  S._palcoCartao = S.rota.tipo === 'passo' && !passo.tela;
  const ampliada = S.expandido === 'palco';
  const palco = $('#palco');
  const cartao = $('.palco-cartao', palco);
  cartao.hidden = !S._palcoCartao;
  if (S._palcoCartao) cartao.innerHTML = cartaoPasso(passo);
  palco.dataset.modo = S._palcoCartao ? 'cartao' : 'telas';
  // com a tela ampliada, a mesa mostra só o aviso: a tela existe 1 vez na página
  $('.palco-aviso', palco).hidden = !ampliada;
  $('.molduras', palco).hidden = S._palcoCartao || ampliada;
  S._entrando = false;
  if (ampliada) desenharMolduras(palco, []);
  if (S._palcoCartao) return;
  const alvo = alvoPalco();
  if (ampliada && alvo === palco) return;
  desenharMolduras(alvo, ampliada ? platsExpansao() : plataformasVisiveis());
  aplicarEncaixe(alvo, ampliada ? S._encExpansao : L.enc);
}

// Controles da página na borda da mesa: 1 seletor de aparelho (com "Lado a lado" quando as 3 cabem na mesa),
// "Ampliar a tela" (ali as 3 aparecem lado a lado também em janela pequena) e, separado à direita, "Homologar".
function seletorAparelho(acao, emUso, lado, comLado, acaoLado) {
  return `<div class="seg-aparelho" role="group" aria-label="Aparelho">${P.plataformas.map((pl) => `<button type="button" class="seg-opcao" data-acao="${acao}" data-arg="${pl.id}" aria-pressed="${!lado && pl.id === emUso}">${esc(pl.nome)}</button>`).join('')}${comLado ? `<button type="button" class="seg-opcao" data-acao="${acaoLado}" aria-pressed="${lado}">${icone('lado')}<span>Lado a lado</span></button>` : ''}</div>`;
}
function renderMesaControles() {
  const cartao = S._palcoCartao;
  $('#mesa-rotulo').textContent = cartao ? 'Passo sem tela' : 'Tela do produto';
  const tela = cartao ? '' : `<div class="mesa-tela-ctl">${seletorAparelho('moldura', S.plataforma, L.lado, L.ladoCabe, 'lado-a-lado')}
    <button type="button" class="btn-pagina" data-acao="palco-expandir" aria-haspopup="dialog" aria-label="Ampliar a tela${L.ladoCabe ? '' : '; na tela ampliada há a opção Lado a lado'}">${icone('expandir')}<span class="rotulo-botao">Ampliar a tela</span></button></div>`;
  const m = marcaAlvo(alvoAtual());
  const estado = m ? m.texto : 'sem resposta';
  const naPagina = L.modo === 'largo';
  const html = `${tela}<button type="button" class="btn-pagina btn-homologar ${m ? m.classe : ''}" data-acao="homologar" ${naPagina ? `aria-expanded="${!!S.homologarAberto}" aria-controls="homologar"` : 'aria-haspopup="dialog"'}>${icone(m ? m.ico : 'comentar')}<span>Homologar</span><span class="hom-estado">${esc(estado)}</span></button>`;
  // só redesenha o que mudou: o foco do teclado fica no botão
  const el = $('#mesa-controles');
  if (el._html !== html) { const f = guardarFoco(); el.innerHTML = html; el._html = html; restaurarFoco(f); }
}
ACOES.moldura = (id) => { S.plataforma = id; S.lado = false; guardar(); renderTudo(); };
ACOES['lado-a-lado'] = () => { S.lado = !S.lado; guardar(); renderTudo(); };

// ---------- Ampliar: a tela (ou as 3 lado a lado) numa janela grande, funcionando. Dentro dela só existe o seletor.
ACOES['palco-expandir'] = () => abrirExpandir(L.lado);
function abrirExpandir(lado) {
  S.expandido = 'palco';
  S._exp = { lado, plat: S.plataforma };
  const t = telaPorNumero.get(telaDaRota());
  abrirJanela({
    titulo: `Tela ${t.nome}, ampliada`, largura: 'grande', expansao: true, fixa: true,
    html: '<div class="expansao-barra" id="expansao-barra"></div><div class="expansao-palco" id="expansao-palco"><div class="molduras"></div></div>',
    aoMostrar: () => expansaoRedimensionar(),
    aoFechar: () => { S.expandido = null; S._encExpansao = null; S._exp = null; renderTudo(); }
  });
}
function platsExpansao() {
  const E = S._exp || { lado: false, plat: S.plataforma };
  return E.lado && !E.naoCabe ? P.plataformas : P.plataformas.filter((p) => p.id === E.plat);
}
function expansaoRedimensionar() {
  if (S.expandido !== 'palco' || !$('#expansao-palco')) return;
  const E = S._exp;
  const barra = () => { const plats = platsExpansao(); const f = guardarFoco(); $('#expansao-barra').innerHTML = `${seletorAparelho('exp-moldura', E.plat, plats.length > 1, true, 'exp-lado')}
    ${E.naoCabe ? '<span class="seg-nota">As 3 não cabem com leitura boa nesta janela. Escolha o aparelho no seletor.</span>' : ''}`; restaurarFoco(f); };
  // a barra entra antes da medida: a altura dela tira espaço do palco; se a nota aparece ou some, mede de novo
  barra();
  // medida sem a escala do movimento de abrir a janela
  const caixa = () => ({ width: $('#expansao-palco').clientWidth, height: $('#expansao-palco').clientHeight });
  let r = caixa();
  const antes = E.naoCabe;
  E.naoCabe = E.lado && !encaixar(P.plataformas, r.width - 8, r.height - 8, 12, true);
  if (E.naoCabe !== antes) { barra(); r = caixa(); }
  const plats = platsExpansao();
  const borda = window.innerWidth < 340 ? 0 : 8;
  S._encExpansao = encaixar(plats, r.width - borda, r.height - borda, 12, plats.length > 1);
  renderPalco();
}
ACOES['exp-moldura'] = (id) => { S._exp.plat = id; S._exp.lado = false; expansaoRedimensionar(); };
ACOES['exp-lado'] = () => { S._exp.lado = !S._exp.lado; expansaoRedimensionar(); };
