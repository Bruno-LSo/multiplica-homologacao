// Antes de desenhar: com ?produto= no endereço, esta cópia da página é a tela do produto dentro da moldura.
if (new URLSearchParams(location.search).has('produto')) {
  document.documentElement.dataset.quadro = '1';
  document.documentElement.dataset.abrindo = '1';
  document.getElementById('pagina-css').media = 'not all';
  document.getElementById('produto-css').media = 'all';
}
