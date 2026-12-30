// ferramentas/embutir_web.mjs
// Lê a web da MultipliqueAi (só leitura) e gera produto/: o código real das telas em 1 arquivo, os estilos, os dados do
// modo exemplo, a fonte e a origem (commit e hash). montar.py embute esses arquivos no index.html e não precisa de Node.
// Uso: node ferramentas/embutir_web.mjs <pasta do repositório da MultipliqueAi>
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const REPO = process.argv[2] && path.resolve(process.argv[2]);
if (!REPO) { console.error('Diga a pasta do repositório da MultipliqueAi.'); process.exit(1); }
const WEB = path.join(REPO, 'web');
const SAIDA = path.join(RAIZ, 'produto');
const { build } = createRequire(path.join(REPO, 'publicacao', 'package.json'))('esbuild');
const ler = (...p) => readFileSync(path.join(WEB, ...p), 'utf8').replace(/\r\n/g, '\n');

// Troca de nome, 1 motivo por grupo. Se a web deixar de trazer um deles, o embutimento para: a troca saiu da validade.
const NOMES = [
  // domínio registrável por qualquer pessoa: o de exemplo é reservado
  ['exemplo.com.br', 'multipliqueai.example'],
  // nomes que lembram entidade, pessoa pública ou revisor real
  ['Frente Cidade Viva', 'Frente Exemplo'], ['frente-cidade-viva', 'frente-exemplo'],
  ['Paula Souza', 'Paula Serrano'], ['paula-souza', 'paula-serrano'], ['Caio Prado', 'Caio Prata'], ['caio-prado', 'caio-prata'],
  ['João Mendes', 'João Meireles'], ['joao-mendes', 'joao-meireles'],
  // os mesmos nomes no e-mail e na rede social
  ['paula.souza', 'paula.serrano'], ['paula_souza', 'paula_serrano'], ['caio.prado', 'caio.prata'], ['joao.mendes', 'joao.meireles'], ['joao_mendes', 'joao_meireles'], ['Bruno', 'Breno'], ['bruno', 'breno'],
  ['Vinícius', 'Valter'], ['vinicius', 'valter'], ['Priscila', 'Patrícia'], ['priscila', 'patricia']
];
const nomesFeitos = new Set();
const trocarNomes = (t) => NOMES.reduce((s, [a, b]) => { if (s.includes(a)) nomesFeitos.add(a); return s.replaceAll(a, b); }, t);
// Troca exata: se a web mudar e o trecho não existir mais, o embutimento para.
function trocar(arquivo, texto, de, para) {
  const vezes = texto.split(de).length - 1;
  if (vezes !== 1) throw new Error(`${arquivo}: o trecho "${String(de).slice(0, 60)}" aparece ${vezes} vezes; era para ser 1`);
  return texto.replace(de, () => para);
}
const AJUSTES = {
  // a página nunca chama o banco do produto: endereço de exemplo, sem chave e sempre em modo exemplo
  'config.js': (t, a) => {
    t = trocar(a, t, /https:\/\/[a-z]+\.supabase\.co/.exec(t)[0], 'https://banco.multipliqueai.example');
    t = trocar(a, t, /sb_publishable_\w+/.exec(t)[0], '');
    return trocar(a, t, "export const MODO = lerModo();", "export const MODO = 'exemplo';");
  },
  // sigla de partido real não aparece na página
  'referencias.js': (t, a) => trocar(a, t, /export const PARTIDOS = \[\n[\s\S]*?\n\];/.exec(t)[0], "export const PARTIDOS = [['PEX', 'PARTIDO EXEMPLO', '98'], ['PNX', 'PARTIDO DE TESTE', '97']];"),
  // o service worker é o desta página, não o do produto
  'servico.js': (t, a) => trocar(a, t, "if (!('serviceWorker' in navigator)) return;", 'return;'),
  // o aparelho é o da moldura, não o de quem abre a página
  'componentes/instalar.js': (t, a) => trocar(a, trocar(a, t, "navigator.standalone === true || matchMedia('(display-mode: standalone), (display-mode: minimal-ui)').matches", 'quadro.instalado'),
    "/iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)", "quadro.aparelho === 'ios'")
};
const JS = path.join(WEB, 'js');
const adaptar = {
  name: 'adaptar-web',
  setup(b) {
    b.onResolve({ filter: /^@web\// }, (a) => ({ path: path.join(JS, a.path.slice(5)) }));
    b.onLoad({ filter: /\.m?js$/ }, (a) => {
      if (!a.path.startsWith(WEB)) return null;
      const nome = path.relative(JS, a.path).replaceAll('\\', '/');
      let t = readFileSync(a.path, 'utf8').replace(/\r\n/g, '\n');
      if (AJUSTES[nome]) { t = AJUSTES[nome](t, nome); feitos.add(nome); }
      return { contents: trocarNomes(t), loader: 'js' };
    });
  }
};
const feitos = new Set();
const AMBIENTE = path.join(RAIZ, 'src', 'produto', 'ambiente.js');
const r = await build({
  entryPoints: [path.join(RAIZ, 'src', 'produto', 'entrada.js')], bundle: true, format: 'iife', write: false, minify: true, charset: 'utf8',
  target: 'es2022', legalComments: 'none', logLevel: 'warning', plugins: [adaptar], inject: [AMBIENTE],
  define: { location: '__endereco', history: '__historico', fetch: '__buscar', 'import.meta.url': '"https://multipliqueai.com.br/js/telas/tela.js"' }
});
for (const nome of Object.keys(AJUSTES)) if (!feitos.has(nome)) throw new Error(`${nome}: não entrou no pacote`);
const LICENCA = '/* QR: qrcode-generator, Copyright (c) 2009 Kazuhiko Arase, licença MIT. Fonte: Geist, SIL Open Font License 1.1. */\n';

const lerJson = (...p) => JSON.parse(trocarNomes(ler(...p)));
const base = lerJson('exemplo', 'base.json');
const gestao = lerJson('exemplo', 'gestao.json');
// a página não mostra partido nem número de candidato: o dado de exemplo fica sem eles
for (const c of [...base.campanhas, ...gestao.candidaturas_extra]) Object.assign(c, { numero: null, partido_sigla: null });
for (const o of base.organizacoes) o.partido_sigla = null;
base.partidos = {};
const semUso = NOMES.map(([a]) => a).filter((a) => !nomesFeitos.has(a));
if (semUso.length) throw new Error(`nome a trocar que a web não traz mais: ${semUso.join(', ')}`);
const slugs = base.links.map((l) => l.slug);
if (new Set(slugs).size !== slugs.length) throw new Error('convite repetido depois da troca de nomes');

const pagina = (...p) => {
  const t = ler(...p);
  const [, atributos, corpo] = /<body([^>]*)>([\s\S]*)<\/body>/.exec(t);
  return { titulo: /<title>([^<]*)/.exec(t)[1], classe: (/class="([^"]*)"/.exec(atributos) || ['', ''])[1], corpo: corpo.trim() };
};
const dados = {
  paginas: { app: pagina('app', 'app.html'), entrar: pagina('app', 'entrar.html'), convite: pagina('convite.html'), 'sem-conexao': pagina('app', 'sem-conexao.html') },
  exemplo: { base, gestao, listas: lerJson('exemplo', 'listas.json'), municipios: lerJson('exemplo', 'municipios.json'), populacao: lerJson('exemplo', 'populacao.json') },
  geo: { SP: JSON.parse(ler('dados', 'geo', 'SP.json')) }
};
const { AJUDAS } = await import(pathToFileURL(path.join(JS, 'telas', 'ajudas.js')));
// a ajuda de Gastos fica à parte na web: só chega a quem tem a permissão. montar.py a põe só na vista com gastos
const { AJUDAS_GASTOS } = await import(pathToFileURL(path.join(JS, 'total', 'partes.js')));
const tokens = ler('css', 'tokens.css');
const semFonte = trocar('tokens.css', tokens, /@font-face \{[\s\S]*?\n\}\n/.exec(tokens)[0], '');
const css = [semFonte, ...['base', 'telas', 'aplicativo', 'app'].map((n) => ler('css', `${n}.css`))].join('\n').replace(/\/\*[\s\S]*?\*\//g, '').replace(/\n\s*\n+/g, '\n');

mkdirSync(SAIDA, { recursive: true });
const arquivos = {
  'tela.js': LICENCA + r.outputFiles[0].text, 'tela.css': css.trim() + '\n', 'dados.json': JSON.stringify(dados) + '\n',
  'ajudas.json': trocarNomes(JSON.stringify({ ...AJUDAS, ...AJUDAS_GASTOS }, null, 1)) + '\n'
};
const origem = { repositorio: 'multiplica', commit: execFileSync('git', ['-C', REPO, 'rev-parse', '--short=7', 'HEAD'], { encoding: 'utf8' }).trim(), arquivos: {} };
for (const [nome, texto] of Object.entries(arquivos)) {
  writeFileSync(path.join(SAIDA, nome), texto);
  origem.arquivos[nome] = createHash('sha256').update(texto).digest('hex');
  console.log(`${nome}: ${Buffer.byteLength(texto).toLocaleString('pt-BR')} bytes`);
}
writeFileSync(path.join(SAIDA, 'origem.json'), JSON.stringify(origem, null, 1) + '\n');
copyFileSync(path.join(WEB, 'fontes', 'Geist-Variable.woff2'), path.join(RAIZ, 'fonts', 'Geist-Variable.woff2'));
copyFileSync(path.join(WEB, 'fontes', 'LICENCA-Geist-OFL.txt'), path.join(RAIZ, 'fonts', 'LICENCA-Geist-OFL.txt'));
// a marca e os ícones são os arquivos do produto, sem mudança
const IMAGENS = { marca: { 'logo-claro.svg': 0, 'logo-escuro.svg': 0, 'logo-empilhada-claro.svg': 0, 'logo-empilhada-escuro.svg': 0 },
  icones: { 'icone-180.png': 'apple-touch-icon.png', 'icone-192.png': 0, 'icone-512.png': 0, 'icone-adaptavel-512.png': 'icone-maskable-512.png' } };
for (const [pasta, lista] of Object.entries(IMAGENS)) for (const [nome, daWeb] of Object.entries(lista)) copyFileSync(path.join(WEB, 'imagens', daWeb || nome), path.join(RAIZ, pasta, nome));
copyFileSync(path.join(WEB, 'favicon.svg'), path.join(RAIZ, 'marca', 'favicon.svg'));
console.log(`origem: ${origem.commit}`);
