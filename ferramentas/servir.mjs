// ferramentas/servir.mjs
// Serve a pasta atual em 127.0.0.1, no caminho /multiplica-homologacao/, só para as provas. Comprime como o
// GitHub Pages. Escreve a porta na saída.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { gzipSync } from 'node:zlib';

const TIPOS = { '.js': 'text/javascript; charset=utf-8', '.webmanifest': 'application/manifest+json', '.html': 'text/html; charset=utf-8', '.png': 'image/png' };
const servidor = http.createServer((pedido, resposta) => {
  const arquivo = path.normalize(new URL(pedido.url, 'http://x').pathname.replace('/multiplica-homologacao/', '')) || 'index.html';
  fs.readFile(arquivo === '.' ? 'index.html' : arquivo, (erro, corpo) => {
    const comprime = !erro && !arquivo.endsWith('.png') && /gzip/.test(pedido.headers['accept-encoding'] || '');
    resposta.writeHead(erro ? 404 : 200, { ...(comprime && { 'Content-Encoding': 'gzip', Vary: 'Accept-Encoding' }), 'Content-Type': TIPOS[path.extname(arquivo)] || (arquivo === '.' ? TIPOS['.html'] : 'text/plain'), 'Cache-Control': 'no-cache' });
    resposta.end(erro ? 'nada' : comprime ? gzipSync(corpo) : corpo);
  });
});
servidor.listen(0, '127.0.0.1', () => console.log(servidor.address().port));
