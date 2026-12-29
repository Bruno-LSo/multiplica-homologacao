// src/app/tecnica.js
// Parte técnica em janela: tabelas, ecossistema, integração, perfis e telas, lista de telas, campos e cálculos, o que falta decidir e a identidade visual.
// Também a lista de telas e o guia de 3 passos.
'use strict';

const E = M.ecossistema;
const passosDaTabela = (nome) => M.fluxo.passos.filter((p) => (p.le || []).includes(nome) || (p.grava || []).includes(nome));

ACOES.tecnica = (aba) => {
  S._tec = { aba: aba || S._tec?.aba || 'tabelas', busca: S._tec?.busca || '' };
  abrirJanela({ titulo: 'Parte técnica', largura: 'grande', view: tecnicaView });
};
function tecnicaView() {
  const T = S._tec;
  const lista = [['tabelas', 'Tabelas'], ['ecossistema', 'Ecossistema'], ['integracao', 'Integrações'], ['perfis', 'Perfis e telas'], ['telas', 'Lista de telas'], ['usos', 'Campos e cálculos'], ['falta', 'O que falta decidir'], ['identidade', 'Identidade visual']];
  const corpo = { tabelas: tecTabelas, ecossistema: tecEcossistema, integracao: tecIntegracao, perfis: tecPerfis, telas: listaTelasView, usos: tecUsos, falta: tecFalta, identidade: tecIdentidade }[T.aba]();
  return `<div class="tec">${abas('Parte técnica', lista, T.aba, 'tecnica-aba')}<div class="tec-corpo" data-rola="tec">${corpo}</div></div>`;
}
ACOES['tecnica-aba'] = (k) => { S._tec.aba = k; atualizarJanela(); const c = $('[data-rola="tec"]'); if (c) c.scrollTop = 0; };

function tecTabelas() {
  const q = S._tec.busca.trim().toLowerCase();
  const tabs = B.tabelas.filter((t) => !q || `${t.nome} ${t.para_que} ${t.campos}`.replaceAll('\u2011', '-').toLowerCase().includes(q));
  const grupos = B.grupos.map((g) => {
    const l = tabs.filter((t) => t.grupo === g.id);
    if (!l.length) return '';
    return `<section class="tec-grupo"><h3>${esc(g.nome)} <span class="suave tabular">${l.length}</span></h3><ul class="tec-tabelas">${l.map((t) => `<li><button type="button" class="tec-tabela" data-acao="tabela-abrir" data-arg="${esc(t.nome)}"><code>${esc(t.nome)}</code><span>${esc(t.para_que)}</span></button></li>`).join('')}</ul></section>`;
  }).join('');
  return `<div class="tec-topo"><label class="filtro-busca"><span class="so-leitor">Buscar tabela</span><input type="search" id="tec-busca" value="${esc(S._tec.busca)}" placeholder="Buscar tabela ou campo" data-campo="tec.busca" autocomplete="off"></label>
    <span class="filtros-contagem tabular">${q ? `<b>${tabs.length} de ${B.tabelas.length}</b>` : plural(B.tabelas.length, 'tabela', 'tabelas')}</span></div>
    <ul class="lista-marcada suave">${B.regras_gerais.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>${grupos || semItens('Nenhuma tabela com essa busca.')}`;
}
CAMPOS['tec.busca'] = (el) => { S._tec.busca = el.value; atualizarJanela(); };
ACOES['tabela-abrir'] = (nome) => {
  const t = B.tabelas.find((x) => x.nome === nome);
  if (!t) { avisar(`Tabela ${nome} sem descrição no modelo.`); return; }
  const passos = passosDaTabela(nome);
  const telas = [...new Set(passos.map((p) => p.tela).filter(Boolean))];
  abrirJanela({ titulo: `Tabela ${nome}`, largura: 'media', html: `<dl class="resumo"><div><dt>Para que serve</dt><dd>${esc(t.para_que)}</dd></div><div><dt>Campos</dt><dd>${esc(t.campos)}</dd></div><div><dt>Quem lê</dt><dd>${esc(t.le)}</dd></div><div><dt>Quem grava</dt><dd>${esc(t.grava)}</dd></div></dl>
    <h3>Passos do fluxo</h3><p>${passos.length ? passos.map((p) => `<button type="button" class="chip chip-link" data-acao="ir-passo" data-arg="${p.id}">${esc(p.nome)}</button>`).join(' ') : '<span class="suave">Nenhum passo usa esta tabela.</span>'}</p>
    <h3>Telas</h3><p>${telas.length ? telas.map((n) => `<button type="button" class="chip chip-link" data-acao="ir-tela" data-arg="${n}">Tela ${n}, ${esc(telaPorNumero.get(n).nome)}</button>`).join(' ') : '<span class="suave">Nenhuma tela.</span>'}</p>` });
};

// Ecossistema: serviços por grupo, em colunas na ordem do caminho do dado; as ligações ficam escritas em cada serviço.
function tecEcossistema() {
  const grupos = [...new Set(E.servicos.map((s) => s.grupo))];
  const nome = (id) => (E.servicos.find((s) => s.id === id) || { nome: id }).nome;
  const NOME_GRUPO = { pessoa: 'Com a pessoa', plataforma: 'Plataforma', fora: 'De fora', futuro: 'Ainda não existe' };
  return `<p>${esc(E.regra_custo)}</p><div class="eco">${grupos.map((g) => `<section class="eco-coluna"><h3>${esc(NOME_GRUPO[g] || g)}</h3>${E.servicos.filter((s) => s.grupo === g).map((s) => {
    const vai = E.ligacoes.filter(([a]) => a === s.id).map(([, b]) => nome(b));
    return `<article class="eco-servico"><h4>${esc(s.nome)}</h4><p class="suave">${esc(s.peca)}</p><p>${esc(s.o_que_faz)}</p><p class="suave">${esc(s.situacao)}. ${esc(s.custo)}.</p>${vai.length ? `<p class="eco-liga">${icone('seta')} ${esc(vai.join(', '))}</p>` : ''}</article>`;
  }).join('')}</section>`).join('')}</div>`;
}
function tecIntegracao() {
  return `<p>${esc(E.decisao_integracao)}</p><p>${esc(E.decisao_autenticador)}</p>
    <table class="tabela tabela-lista"><thead><tr><th scope="col">Opção</th><th scope="col">O que entrega</th><th scope="col">Limite</th><th scope="col">Situação</th></tr></thead><tbody>${E.integracoes.map((i) => `<tr><th scope="row">${esc(i.opcao)}</th><td data-rotulo="Entrega">${esc(i.entrega)}</td><td data-rotulo="Limite">${esc(i.limite)}</td><td data-rotulo="Situação">${esc(i.situacao)}</td></tr>`).join('')}</tbody></table>
    <h3>Limites de uso</h3><ul class="lista-marcada">${E.limites.map((c) => `<li>${esc(c)}</li>`).join('')}</ul>
    <h3>Avisos</h3><table class="tabela tabela-lista"><thead><tr><th scope="col">Evento</th><th scope="col">Quando</th><th scope="col">Para</th><th scope="col">Canal</th></tr></thead><tbody>${E.avisos.map((a) => `<tr><th scope="row">${esc(a.evento)}</th><td data-rotulo="Quando">${esc(a.quando)}</td><td data-rotulo="Para">${esc(a.para)}</td><td data-rotulo="Canal">${esc(a.canal)}</td></tr>`).join('')}</tbody></table>`;
}
function tecPerfis() {
  return `<p class="suave">Cada perfil vê só as próprias telas. Toque numa tela para abrir.</p><table class="tabela matriz"><thead><tr><th scope="col">Tela</th>${P.perfis.map((p) => `<th scope="col" class="centro">${esc(p.nome)}</th>`).join('')}</tr></thead><tbody>
    ${M.telas.map((t) => `<tr><th scope="row"><button type="button" class="btn-link" data-acao="ir-tela" data-arg="${t.numero}">${t.numero}. ${esc(t.nome)}</button></th>${P.perfis.map((p) => `<td class="centro${t.perfis.includes(p.id) ? '' : ' nao-ve'}" data-rotulo="${esc(p.nome)}">${t.perfis.includes(p.id) ? icone('ok', 'Vê') : '<span class="so-leitor">Não vê</span><span aria-hidden="true">-</span>'}</td>`).join('')}</tr>`).join('')}</tbody></table>
    <ul class="lista-linhas">${P.perfis.map((p) => linhaLista({ titulo: esc(p.nome), sub: `${esc(p.quem)}. Vê: ${esc(p.ve)}. Não vê: ${esc(p.nao_ve)}.` })).join('')}</ul>`;
}
// Campos e cálculos: o que cada campo dos cadastros alimenta e de onde sai cada conta. Lido de modelo/usos.json.
const chipUso = (id, nomes) => (['em_uso', 'com_fonte', 'gravado'].includes(id) ? chipEstado('bom', nomes[id]) : chip(nomes[id]));
const verTela = (n) => `<button type="button" class="btn-link" data-acao="ir-tela" data-arg="${n}">Tela ${n}, ${esc(telaPorNumero.get(n).nome)}</button>`;
function tecUsos() {
  const u = M.usos;
  const todos = u.cadastros.flatMap((c) => c.campos);
  const conta = Object.entries(u.situacoes_campo).map(([k, n]) => `${n}: ${todos.filter((x) => x.situacao === k).length}`).join('. ');
  return `<section class="tec-grupo"><h3>Campos dos cadastros</h3><p>${esc(u.resumo_campos)}</p><p class="tabular"><b>${todos.length} campos ou grupos de campos.</b> ${esc(conta)}.</p></section>
    ${u.cadastros.map((c) => `<section class="tec-grupo"><h3>${esc(c.titulo)}</h3><p><button type="button" class="btn-link" data-acao="ir-tela" data-arg="${c.tela}">Abrir a tela ${c.tela}</button></p><table class="tabela tabela-lista tab-usos"><thead><tr><th scope="col">Campo</th><th scope="col">Onde é usado</th><th scope="col">Situação</th></tr></thead><tbody>${c.campos.map((x) => `<tr><th scope="row">${esc(x.campo)}</th><td data-rotulo="Uso">${esc(x.uso)}</td><td>${chipUso(x.situacao, u.situacoes_campo)}</td></tr>`).join('')}</tbody></table></section>`).join('')}
    <section class="tec-grupo"><h3>Dados que ninguém pede e o banco não guarda mais</h3><ul class="lista-marcada">${u.sem_campo.map((x) => `<li><b>${esc(x.dado)}.</b> ${esc(x.situacao)}</li>`).join('')}</ul></section>
    <section class="tec-grupo"><h3>Cálculos</h3><p>${esc(u.resumo_calculos)}</p><table class="tabela tabela-lista tab-usos tab-contas"><thead><tr><th scope="col">Cálculo</th><th scope="col">Conta</th><th scope="col">De onde vêm os números</th><th scope="col">Situação</th></tr></thead><tbody>${u.calculos.map((x) => `<tr><th scope="row">${esc(x.nome)}<br>${verTela(x.tela)}</th><td data-rotulo="Conta">${esc(x.conta)}</td><td data-rotulo="Origem">${esc(x.origem)}</td><td>${chipUso(x.situacao, u.situacoes_calculo)}</td></tr>`).join('')}</tbody></table></section>`;
}
function tecFalta() {
  return `<ul class="lista-linhas">${E.falta_decidir.map((f) => linhaLista({ titulo: esc(f.item), sub: esc(f.por_que), lado: chip(`Decide: ${f.quem}`) })).join('')}</ul>`;
}

// ---------- lista de telas com a situação de cada uma
// Identidade visual: lida de modelo/identidade.json, a mesma fonte do bloco "Identidade" do estilo. Cores, fonte e símbolo da própria MultipliqueAi.
function tecIdentidade() {
  const I = M.identidade;
  const amostra = (v) => `<span class="amostra-cor" style="background:${esc(v)}" aria-hidden="true"></span><code>${esc(v)}</code>`;
  const cores = I.cores.map((c) => `<tr><td data-rotulo="Papel">${esc(c.papel)}</td><td data-rotulo="Variável"><code>${esc(c.var)}</code></td><td data-rotulo="Claro" class="tabular">${amostra(c.claro)}</td><td data-rotulo="Escuro" class="tabular">${amostra(c.escuro)}</td></tr>`).join('');
  const simbolo = [16, 32, 64].map((s) => `<span class="marca-simbolo" style="width:${s}px;height:${s}px" aria-hidden="true"></span>`).join('');
  const R = I.produto, itens = (l) => `<ul class="lista-marcada">${l.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>`;
  const doProduto = `<section class="tec-grupo"><h3>Nas telas do produto: vidro em 3 alturas</h3><p>${esc(R.apresentacao)} ${esc(R.material_texto)}</p>
      <table class="tabela tabela-lista"><thead><tr><th scope="col">Altura</th><th scope="col">Onde</th><th scope="col">O que tem</th></tr></thead><tbody>${R.material.map((x) => `<tr><th scope="row">${esc(x.altura)}</th><td data-rotulo="Onde">${esc(x.onde)}</td><td data-rotulo="Tem">${esc(x.tem)}</td></tr>`).join('')}</tbody></table>${itens(R.material_regras)}</section>
    <section class="tec-grupo"><h3>Nas telas do produto: só o miolo rola</h3>${itens(R.miolo)}</section>
    <section class="tec-grupo"><h3>Nas telas do produto: efeitos</h3>${itens(R.efeitos_regras)}
      <table class="tabela tabela-lista"><thead><tr><th scope="col">Efeito</th><th scope="col">Quando</th></tr></thead><tbody>${R.efeitos.map(([e, q]) => `<tr><th scope="row">${esc(e)}</th><td data-rotulo="Quando">${esc(q)}</td></tr>`).join('')}</tbody></table></section>`;
  return `<section class="tec-grupo"><h3>Caráter</h3><p>${esc(I.carater)} ${esc(I.origem)}</p></section>
    <section class="tec-grupo"><h3>Símbolo e logo</h3><div class="ident-simbolo"><div class="ident-simbolo-amostra">${simbolo}<span class="marca-logo" role="img" aria-label="Logo ${esc(I.nome)}, ao lado"></span><span class="marca-logo empilhada" role="img" aria-label="Logo ${esc(I.nome)}, empilhada"></span></div><p>${esc(I.simbolo)} ${esc(I.logo)}</p></div></section>
    <section class="tec-grupo"><h3>Cores da página, nos 2 temas</h3><table class="tabela tabela-lista ident-cores"><thead><tr><th scope="col">Papel</th><th scope="col">Variável</th><th scope="col">Tema claro</th><th scope="col">Tema escuro</th></tr></thead><tbody>${cores}</tbody></table></section>
    <section class="tec-grupo"><h3>Fonte</h3><p><b>${esc(I.fonte.familia)}</b>, licença ${esc(I.fonte.licenca)}. Pesos ${I.fonte.pesos.join(', ')}. ${esc(I.fonte.numeros)}</p>
      <p class="ident-pesos">${I.fonte.pesos.map((w) => `<span style="font-weight:${w}">160 pessoas na rede, 80,0% da meta (${w})</span>`).join('')}</p>
      <ul class="lista-marcada">${I.tamanhos.map((x) => `<li>${esc(x.uso)}: ${esc(x.px)} px</li>`).join('')}</ul></section>
    <section class="tec-grupo"><h3>Forma da página</h3><p>${esc(I.forma)}</p><ul class="lista-marcada">${I.comuns.map((c) => `<li><code>${esc(c.var)}</code>: ${esc(c.valor)}. ${esc(c.papel)}.</li>`).join('')}</ul></section>
    <section class="tec-grupo"><h3>Efeitos da página</h3><ul class="lista-marcada">${I.efeitos.map((e) => `<li>${esc(e)}</li>`).join('')}</ul></section>
    ${doProduto}`;
}
ACOES['lista-telas'] = () => abrirJanela({ titulo: 'Lista de telas', largura: 'larga', view: listaTelasView });
function listaTelasView() {
  const vistas = M.telas.filter((t) => S.vistas['tela-' + t.numero]).length;
  return `<p class="tabular"><b>${vistas} de ${M.telas.length}</b> telas vistas neste navegador.</p><ul class="lista-linhas">${M.telas.map((t) => {
    const dec = decisaoDe({ tipo: 'tela', id: String(t.numero) });
    const visto = !!S.vistas['tela-' + t.numero];
    return linhaLista({ titulo: `<button type="button" class="btn-link" data-acao="ir-tela" data-arg="${t.numero}">Tela ${t.numero}, ${esc(t.nome)}</button>`, sub: `${esc(t.descricao)} Dá para: ${esc(t.funcionalidades.map((f) => f[0].toLowerCase() + f.slice(1)).join('; '))}. Perfis: ${esc(t.perfis.map((p) => perfilPorId.get(p).nome).join(', '))}.`,
      lado: `${visto ? chipEstado('bom', 'Vista') : chip('Não vista')}${dec ? `<span class="chip ${dec.tipo === 'aprovo' ? 'decisao-aprovo' : 'decisao-ajuste'}">${esc(NOME_TIPO[dec.tipo])}</span>` : ''}` });
  }).join('')}</ul>`;
}

// ---------- guia de 3 passos: abre na primeira visita e pelo "Guia" em "Mais"
ACOES.guia = () => { S._guia = 0; abrirJanela({ titulo: 'Guia', largura: 'media', view: guiaView, aoFechar: () => { S.guiaVisto = true; guardar(); } }); };
function guiaView() {
  const i = S._guia;
  const g = P.guia[i];
  const esquema = g.esquema ? `<div class="guia-esquema" aria-hidden="true"><span class="ge-topo">Homologação</span><span class="ge-caminho">Caminho</span><span class="ge-mesa">Tela do produto<em>Homologar</em></span><span class="ge-portras">Por trás desta tela</span></div>` : '';
  return `<div class="guia"><p class="rotulo-pequeno">Passo ${i + 1} de ${P.guia.length}</p><h3>${esc(g.titulo)}</h3>${esquema}<p>${esc(g.texto)}</p>
    <div class="passos-pontos" aria-hidden="true">${P.guia.map((x, k) => `<span class="passo-ponto ${k < i ? 'feito' : ''}" ${k === i ? 'aria-current="step"' : ''}></span>`).join('')}</div>
    <div class="janela-acoes">${i > 0 ? '<button type="button" class="btn btn-texto" data-acao="guia-passo" data-arg="-1">Voltar</button>' : '<button type="button" class="btn btn-texto" data-acao="fechar">Pular o guia</button>'}
    ${i < P.guia.length - 1 ? '<button type="button" class="btn btn-primario" data-acao="guia-passo" data-arg="1">Seguir</button>' : '<button type="button" class="btn btn-primario" data-acao="fechar">Começar</button>'}</div></div>`;
}
ACOES['guia-passo'] = (k) => { S._guia = Math.min(P.guia.length - 1, Math.max(0, S._guia + Number(k))); atualizarJanela(); };
