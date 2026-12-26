// src/app/inicio.js
// Liga as peças, abre a rota do endereço e registra o service worker do aplicativo instalado.
'use strict';

window.addEventListener('hashchange', () => {
  const rota = lerRota();
  if (!rota) return;
  const op = S._opcoesRota || {};
  S._opcoesRota = null;
  aplicarRota(rota, op);
});

// Versão nova da página: o botão "Atualizar" aparece no topo; nada troca sozinho no meio do uso.
let swEsperando = null;
function ligarAplicativo() {
  if (!('serviceWorker' in navigator) || !/^https?:$/.test(location.protocol)) return;
  let recarregar = false;
  const oferecer = (sw) => { swEsperando = sw; $('#topo-atualizar').hidden = false; agendarLayout(); };
  navigator.serviceWorker.register('sw.js', { scope: './', updateViaCache: 'none' }).then((reg) => {
    if (reg.waiting && navigator.serviceWorker.controller) oferecer(reg.waiting);
    reg.addEventListener('updatefound', () => {
      const novo = reg.installing;
      novo.addEventListener('statechange', () => { if (novo.state === 'installed' && navigator.serviceWorker.controller) oferecer(novo); });
    });
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') reg.update().catch(() => {}); });
  }).catch((e) => log('aplicativo sem service worker', e.message));
  navigator.serviceWorker.addEventListener('controllerchange', () => { if (recarregar) location.reload(); });
  ACOES.atualizar = () => { recarregar = true; swEsperando.postMessage('atualizar'); };
}

// Sem rede, a página diz no topo o que mudou: as telas continuam, e o comentário espera a rede voltar.
function mostrarRede(e) {
  const fora = !navigator.onLine;
  if ($('#topo-rede').hidden === !fora) return;
  $('#topo-rede').hidden = !fora;
  agendarLayout();
  if (fora) avisar('Sem rede. As telas continuam aqui. O comentário fica guardado e segue quando a rede voltar.');
  else if (e) avisar('A rede voltou.');
}
window.addEventListener('online', mostrarRede);
window.addEventListener('offline', mostrarRede);

(function iniciar() {
  try {
    ligarJanela();
    ligarDelegacao();
    ligarLayout();
    ligarFluxo();
    ligarTeclado();
    ligarQuadros();
    aplicarRota(lerRota() || { tipo: 'passo', id: ordemDoCaminho()[0] });
    fazerLayout();
    marcarPassoAtual(false);
    window.__usavel = Math.round(performance.now());
    document.documentElement.dataset.pronto = '1';
    mostrarRede();
    log(`pronta em ${window.__usavel} ms`);
    if (!S.guiaVisto && !/[?&]sem-guia/.test(location.search)) ACOES.guia();
    if (C.lista.some((c) => c.situacao === 'fila')) setTimeout(reenviarFila, 1500);
    ligarAplicativo();
  } catch (err) {
    console.error('[homologacao] falha ao iniciar', err);
    const p = document.getElementById('palco');
    document.documentElement.dataset.pronto = 'erro';
    if (p) p.innerHTML = '<p class="alerta alerta-erro" role="alert">A página não abriu. Recarregue. Se repetir, avise quem enviou o link.</p>';
  }
})();
