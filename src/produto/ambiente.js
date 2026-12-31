// src/produto/ambiente.js
// O endereço, o histórico e a rede que o código da web da MultipliqueAi vê dentro da moldura.
// O esbuild troca location, history e fetch da web por estes objetos: a tela real roda sem servidor e sem sair da página.
const real = window.location;
const parametros = new URLSearchParams(real.search);
export const quadro = {
  pagina: parametros.get('produto') || 'app', busca: parametros.get('q') || '', aparelho: parametros.get('ap') || 'web',
  instalado: parametros.get('inst') === '1', roteiro: parametros.get('roteiro') || '', vazio: parametros.get('vazio') || '',
  semGastos: parametros.get('gastos') === '0'
};
// o endereço do produto: os links de convite saem com ele. Nenhum pedido sai da página
const SITE = 'https://multipliqueai.com.br';
const PAGINAS = ['app', 'entrar', 'convite', 'sem-conexao'];
const caminhoDe = (pagina) => (pagina === 'convite' ? '/convite.html' : `/app/${pagina}.html`);
const enderecoAtual = () => new URL(caminhoDe(quadro.pagina) + quadro.busca + real.hash, SITE);

// vez: o pedido que abriu este documento. A página descarta a rota de um documento que ela já trocou.
export const contar = (tipo, dados = {}) => { if (window.parent !== window) window.parent.postMessage({ de: 'multiplica-tela', tipo, vez: parametros.get('vez'), ...dados }, '*'); };

// Nenhuma troca de tela entra no histórico do navegador: o "Voltar" continua sendo o da página de homologação.
export function navegar(destino) {
  const url = new URL(destino, enderecoAtual());
  if (url.origin !== SITE) { avisarSaida(url); return; }
  const arquivo = url.pathname.split('/').pop().replace(/\.html$/, '') || 'app';
  const pagina = PAGINAS.includes(arquivo) ? arquivo : 'convite';
  const busca = PAGINAS.includes(arquivo) ? url.search : `?c=${encodeURIComponent(arquivo)}`;
  if (pagina === quadro.pagina && busca === quadro.busca) { real.replace(url.hash || '#'); return; }
  const p = new URLSearchParams(real.search);
  p.set('produto', pagina);
  p.delete('roteiro');
  if (busca) p.set('q', busca); else p.delete('q');
  real.replace(`${real.pathname}?${p}${url.hash}`);
}
function avisarSaida(url) {
  contar('aviso', { texto: /(^|\.)wa\.me$/.test(url.hostname) ? 'No produto, este botão abre o WhatsApp com a mensagem pronta.' : `No produto, este link abre ${url.hostname} em outra aba.` });
}

export const __endereco = {
  get href() { return enderecoAtual().href; }, set href(v) { navegar(v); },
  get hash() { return real.hash; }, set hash(v) { real.replace(v.startsWith('#') ? v : `#${v}`); },
  get search() { return quadro.busca; }, get origin() { return SITE; }, get pathname() { return real.pathname + real.search; },
  assign: navegar, replace: navegar, reload: () => real.reload()
};
const trocarEstado = (estado, _, url) => { window.history.replaceState(estado, '', url ?? undefined); contarRota(); };
export const __historico = { get state() { return window.history.state; }, pushState: trocarEstado, replaceState: trocarEstado, back: () => {} };

// Só o que muda a rota interessa à página: a tela aberta e a conta em uso.
export function contarRota() {
  const sessao = sessionStorage.getItem('multiplica.sessao') || localStorage.getItem('multiplica.sessao') || '';
  contar('rota', { pagina: quadro.pagina, busca: quadro.busca, hash: real.hash, conta: sessao.replace(/^exemplo:/, ''), acesso: sessionStorage.getItem('multiplica.acesso') || '' });
}

// Fora do perfil Acesso total escolhido na página, a moldura abre a candidatura sem a permissão de gastos: a tela real,
// com a conta Acesso total do exemplo sem essa permissão. Os outros perfis do exemplo não mudam.
const semDestino = (l) => l.filter((d) => d !== 'gastos');
function tirarGastos(nome, d) {
  if (!quadro.semGastos) return d;
  if (nome === 'base') return { ...d, membros: d.membros.map((m) => (m.perfil ? { ...m, perfil: { ...m.perfil, destinos: semDestino(m.perfil.destinos) } } : m)) };
  if (nome !== 'gestao') return d;
  const tirar = (l) => l.map((p) => (p.tipo === 'acesso_total' ? { ...p, financeiro: false, destinos: semDestino(p.destinos) } : p));
  return { ...d, perfis: tirar(d.perfis), perfis_solo: tirar(d.perfis_solo) };
}
const dados = () => (window.__dadosProduto ||= JSON.parse(document.getElementById('produto-dados').textContent));
const json = (corpo) => new Response(typeof corpo === 'string' ? corpo : JSON.stringify(corpo), { status: 200, headers: { 'Content-Type': 'application/json' } });
// Estado "vazio": o mesmo exemplo, sem as linhas. rede: sem pessoas; organizacao: sem candidaturas; plataforma: sem organizações;
// candidatura: a conta já é a de uma candidatura nova, e sai só a meta gravada.
function esvaziar(nome, d) {
  if (!quadro.vazio || !['base', 'gestao'].includes(nome)) return d;
  if (quadro.vazio === 'candidatura') { const onde = nome === 'base' ? 'campanhas' : 'candidaturas_extra'; return { ...d, [onde]: d[onde].map((c) => ({ ...c, meta_pessoas: null })) }; }
  if (nome === 'gestao') {
    const g = { ...d, auditoria: [], pedidos_acesso: [] };
    if (quadro.vazio === 'rede') g.nomes_exibicao = { ...d.nomes_exibicao, pessoas: {} };
    if (quadro.vazio === 'plataforma') Object.assign(g, { candidaturas_extra: [], membros: [], membros_solo: [], textos_convite: {}, metas_campanha: {}, metas: [], nomes_exibicao: { ...d.nomes_exibicao, pessoas: {} } });
    return g;
  }
  if (quadro.vazio === 'organizacao') return { ...d, vinculos: [], links: d.links.filter((l) => !l.organizacao_id) };
  const b = { ...d, pessoas: [], link_dia: [], pedidos: [], regioes: [] };
  if (quadro.vazio === 'rede') return { ...b, pessoas: d.pessoas.filter((p) => d.membros.some((m) => m.pessoa_id === p.id)).map((p) => ({ ...p, indicado_por: null })) };
  return { ...b, organizacoes: [], campanhas: [], vinculos: [], links: [], membros: [] };
}
// CEP fictício: qualquer CEP devolve o mesmo endereço de exemplo; 00000-000 não existe.
const CEP = { logradouro: 'Rua das Amostras', bairro: 'Centro', localidade: 'Campinas', uf: 'SP', ibge: '3509502' };
export async function __buscar(pedido) {
  const url = String(pedido.url || pedido);
  const arq = url.match(/\/exemplo\/([\w-]+)\.json$/);
  if (arq) return json(esvaziar(arq[1], tirarGastos(arq[1], dados().exemplo[arq[1]])));
  const uf = url.match(/\/geo\/([A-Z]{2})\.json$/);
  if (uf) return dados().geo[uf[1]] ? json(dados().geo[uf[1]]) : new Response('', { status: 404 });
  const cep = url.match(/\/ws\/(\d{8})\/json/);
  if (cep) return json(cep[1] === '00000000' ? { erro: true } : { cep: cep[1], ...CEP });
  if (url.endsWith('/versao.json')) { if (!navigator.onLine || quadro.pagina === 'sem-conexao') throw new TypeError('sem conexão'); return json({ versao: 'exemplo' }); }
  throw new TypeError(`endereço fora da página: ${url}`);
}
