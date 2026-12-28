// src/produto/entrada.js
// Abre, dentro da moldura, a página da web da Multiplica pedida no endereço (?produto=), com o código real em modo exemplo.
import { LEITURAS } from '@web/gravacao.js';
import { quadro, navegar, contar, contarRota, __endereco } from './ambiente.js';

const PAGINAS = { app: () => import('@web/app.js'), entrar: () => import('@web/entrar.js'), convite: () => import('@web/convite.js'), 'sem-conexao': () => import('@web/sem-conexao.js') };
const raiz = document.documentElement;
// A transição de vista dentro de um quadro derruba a página no Chromium (visto em 4 de 8 aberturas). A web da Multiplica já troca a tela direto quando ela não existe.
delete Document.prototype.startViewTransition;
const parametros = new URLSearchParams(window.location.search);

// Estado pedido pela página de homologação: o gancho de teste do modo exemplo faz falhar o que as telas leem.
// gasto_listar só entra na lista da web depois da permissão conferida: aqui ela vai escrita.
// A conta, os acessos e as listas de apoio seguem normais, para a casca do aplicativo aparecer.
const FALHAS = { carregando: 'segurar', erro: 'rede', sem_permissao: 'sem_permissao' };
const LEEM = [...LEITURAS].filter((f) => !['conta_minha', 'meus_acessos', 'metricas', 'listas_cadastro'].includes(f)).concat('gasto_listar', 'convite_abrir', 'titular_listar', 'titular_pedir', 'entrar', 'senha_trocar');

// A conta e o estado pedidos valem 1 vez por pedido: depois, quem manda é o uso da tela.
function prepararSessao() {
  const vez = parametros.get('vez');
  if (vez && sessionStorage.getItem('homologacao.vez') !== vez) {
    sessionStorage.setItem('homologacao.vez', vez);
    localStorage.removeItem('multiplica.sessao');
    for (const k of ['multiplica.sessao', 'multiplica.acesso', 'multiplica.origem', 'multiplica.ligar', 'multiplica.exemplo.senhas', 'multiplica.exemplo.falhar']) sessionStorage.removeItem(k);
    const [conta, acesso, estado] = ['conta', 'acesso', 'estado'].map((k) => parametros.get(k));
    if (conta) sessionStorage.setItem('multiplica.sessao', `exemplo:${conta}`);
    if (acesso) sessionStorage.setItem('multiplica.acesso', acesso);
    if (FALHAS[estado]) sessionStorage.setItem('multiplica.exemplo.falhar', JSON.stringify(Object.fromEntries(LEEM.map((f) => [f, FALHAS[estado]]))));
  }
}
function vestir(tema) {
  raiz.dataset.tema = tema;
  localStorage.setItem('multiplica.tema', tema);
}

// Link da tela: o de dentro troca de tela no lugar; o de fora só avisa; baixar arquivo segue normal.
function ligarLinks() {
  document.addEventListener('click', (e) => {
    const a = e.target.closest?.('a[href]');
    if (!a || a.hasAttribute('download') || a.protocol === 'blob:') return;
    e.preventDefault();
    const href = a.getAttribute('href');
    if (href.startsWith('#') && !href.startsWith('#/')) { document.getElementById(href.slice(1))?.focus(); return; }
    navegar(href);
  });
}

// O navegador só oferece a instalação no endereço real. Aqui a oferta é simulada para o botão da tela aparecer.
function simularInstalacao() {
  if (quadro.instalado || quadro.aparelho === 'ios') return;
  const e = new Event('beforeinstallprompt', { cancelable: true });
  e.prompt = async () => { contar('aviso', { texto: 'No produto, o aparelho pergunta e instala o aplicativo.' }); window.dispatchEvent(new Event('appinstalled')); };
  e.userChoice = Promise.resolve({ outcome: 'accepted' });
  window.dispatchEvent(e);
}

const esperar = (achar, limite = 8000) => new Promise((ok, falha) => {
  const fim = Date.now() + limite;
  (function ver() { const v = achar(); if (v) ok(v); else if (Date.now() > fim) falha(new Error('a tela não chegou')); else setTimeout(ver, 60); })();
});
const digitar = (campo, valor) => { campo.value = valor; campo.dispatchEvent(new Event('input', { bubbles: true })); campo.dispatchEvent(new Event('change', { bubbles: true })); };
// Passos que só existem depois de um preenchimento: o roteiro usa os próprios campos e botões da tela.
const ROTEIROS = {
  async pronto() {
    const form = await esperar(() => document.querySelector('.form-convite [type="submit"]')?.form);
    const [nome, celular] = [...form.querySelectorAll('input:not([type="checkbox"])')].filter((c) => c.type !== 'search');
    digitar(nome, 'Lívia Moraes');
    digitar(celular, '19 99999 0101');
    const cidade = form.querySelector('input[role="combobox"]');
    cidade.focus();
    digitar(cidade, 'Campinas');
    (await esperar(() => [...document.querySelectorAll('[role="option"]')].find((o) => /^Campinas/.test(o.textContent.trim())))).dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }));
    for (const nome of ['cons-cadastro', 'cons-idade']) form.querySelector(`[name="${nome}"]`)?.click();
    form.querySelector('[type="submit"]').click();
  },
  // Entrar e Trocar a senha só mostram carregando e erro depois do envio
  async enviar() {
    const form = await esperar(() => document.querySelector('.form-entrar'));
    const atual = form.querySelector('#senha-atual');
    if (atual) {
      digitar(atual, 'exemplo-2026');
      for (const id of ['#senha-nova', '#senha-repetir']) digitar(form.querySelector(id), 'multiplica-2027');
    } else document.querySelector('.perfil-teste').click();
    const botao = form.querySelector('[type="submit"]');
    botao.click();
    await esperar(() => form.querySelector('[role="alert"]:not(:empty)'), 700).catch(() => {});
    botao.scrollIntoView({ block: 'end' });
  },
  async instalar() {
    const botao = await esperar(() => document.querySelector('[data-instalar]:not([hidden])'));
    if (quadro.aparelho === 'ios') botao.click(); else botao.scrollIntoView({ block: 'center' });
  }
};

window.__abrirProduto = async () => {
  const pagina = window.__dadosProduto?.paginas[quadro.pagina] || JSON.parse(document.getElementById('produto-dados').textContent).paginas[quadro.pagina];
  const guardados = [...document.querySelectorAll('script[type="application/json"]')];
  prepararSessao();
  vestir(parametros.get('tema') === 'escuro' ? 'escuro' : 'claro');
  raiz.dataset.aparelho = quadro.aparelho;
  document.title = pagina.titulo;
  document.body.className = pagina.classe;
  document.body.innerHTML = pagina.corpo;
  document.body.append(...guardados);
  delete raiz.dataset.abrindo;
  ligarLinks();
  window.addEventListener('hashchange', contarRota);
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) contar('esc'); });
  window.addEventListener('message', (e) => {
    if (e.source !== window.parent || e.data?.de !== 'homologacao') return;
    if (e.data.tipo === 'tema') vestir(e.data.tema);
    if (e.data.tipo === 'hash') __endereco.hash = e.data.hash;
  });
  await PAGINAS[quadro.pagina]();
  simularInstalacao();
  contarRota();
  if (ROTEIROS[quadro.roteiro]) await ROTEIROS[quadro.roteiro]().catch((e) => console.warn('[homologacao] roteiro da tela', e.message));
  raiz.dataset.produtoPronto = '1';
  contar('pronto');
};
