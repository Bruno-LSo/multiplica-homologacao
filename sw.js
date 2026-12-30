// sw.js, gerado por montar.py a partir de src/sw.js. Aplicativo "Homologação MultipliqueAi".
// Guarda só a casca pública: a página, o manifesto e os ícones. Nunca guarda resposta do banco nem o que a pessoa escreve.
const PREFIXO = 'homologacao-multiplica-';
const CACHE = PREFIXO + 'c548d806ad9f';
const PAGINA = 'index.html';
const CASCA = [PAGINA, 'manifest.webmanifest', 'icones/icone-180.png', 'icones/icone-192.png', 'icones/icone-512.png', 'icones/icone-adaptavel-512.png'];
const ESCOPO = new URL('./', self.location).href;

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CASCA.map((a) => new Request(a, { cache: 'reload' })))));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith(PREFIXO) && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
// A versão nova só entra quando a pessoa toca em "Atualizar".
self.addEventListener('message', (e) => { if (e.data === 'atualizar') self.skipWaiting(); });

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || !url.href.startsWith(ESCOPO)) return;
  const caminho = url.href.slice(ESCOPO.length).split(/[?#]/)[0] || PAGINA;
  if (!CASCA.includes(caminho)) return;
  e.respondWith(caches.open(CACHE).then((c) => c.match(caminho)).then((r) => r || fetch(e.request)));
});
