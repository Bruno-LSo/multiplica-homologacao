// src/app/componentes.js
// Peças usadas pela página: ícones, etiquetas de estado, abas, linha de lista e lista vazia.
'use strict';

// ---------- ícones (traço, currentColor)
const ICONE = {
  caminho: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 9h8M8 13h8M8 17h5"/>',
  avisos: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
  painel: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  leitor: '<path d="M4 6h16M4 12h16M4 18h10"/>',
  ajuda: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5V14M12 17.5v.01"/>',
  voltar: '<path d="M15 5l-7 7 7 7"/>',
  avancar: '<path d="M9 5l7 7-7 7"/>',
  ok: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  comentar: '<path d="M4 5h16v11H9l-5 4z"/>',
  expandir: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  fora: '<path d="M7 18a4 4 0 0 1-.6-8A6 6 0 0 1 18 9.5 4 4 0 0 1 17 18z"/>',
  seta: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  tela: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  sozinho: '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/>',
  alerta: '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.01"/>',
  acima: '<path d="M6 15l6-6 6 6"/>',
  abaixo: '<path d="M6 9l6 6 6-6"/>',
  lado: '<rect x="3" y="5" width="8" height="14" rx="1.5"/><rect x="13" y="5" width="8" height="14" rx="1.5"/>',
  recarregar: '<path d="M19 8a8 8 0 1 0 1 6"/><path d="M20 4v5h-5"/>'
};
const icone = (nome, rotulo) => `<svg class="ico" viewBox="0 0 24 24" ${rotulo ? `role="img" aria-label="${esc(rotulo)}"` : 'aria-hidden="true"'}>${ICONE[nome] || ''}</svg>`;

// ---------- etiquetas
const chipEstado = (id, texto) => `<span class="chip estado-${id}"><span class="ponto" aria-hidden="true"></span>${esc(texto)}</span>`;
const chip = (texto, classe = 'chip-neutro') => `<span class="chip ${classe}">${esc(texto)}</span>`;

// ---------- abas
function abas(nome, lista, atual, acao) {
  return `<div class="abas" role="tablist" aria-label="${esc(nome)}">${lista.map(([k, n]) => `<button type="button" role="tab" class="aba" id="aba-${k}" aria-selected="${atual === k}" data-acao="${acao}" data-arg="${k}">${esc(n)}</button>`).join('')}</div>`;
}

// ---------- listas
const linhaLista = ({ titulo, sub = '', lado = '', classe = '' }) => `<li class="linha-lista ${classe}"><div class="linha-texto"><p class="forte">${titulo}</p>${sub ? `<p class="suave">${sub}</p>` : ''}</div>${lado ? `<div class="linha-lado">${lado}</div>` : ''}</li>`;
const semItens = (txt, acao = '') => `<div class="estado estado-peq" role="status"><p>${esc(txt)}</p>${acao}</div>`;
