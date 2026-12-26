// Roda só o código do papel desta cópia: a tela do produto ou a página de homologação.
{
  const quadro = document.documentElement.dataset.quadro === '1';
  const s = document.createElement('script');
  s.textContent = document.getElementById(quadro ? 'produto-js' : 'pagina-js').textContent;
  document.body.append(s);
  if (!quadro && !document.documentElement.dataset.pronto) document.documentElement.dataset.pronto = 'erro';
  if (quadro) window.__abrirProduto().catch((e) => { delete document.documentElement.dataset.abrindo; document.body.textContent = 'A tela não abriu. Recarregue a página.'; console.error('[homologacao] a tela do produto não abriu', e); });
}
