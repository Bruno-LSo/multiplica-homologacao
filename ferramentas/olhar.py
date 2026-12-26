# ferramentas/olhar.py
# Abre a página no Chromium do Playwright e tira a captura pedida na linha de comando. Uso rápido durante o trabalho.
# Uso: py -3.12 ferramentas/olhar.py saida.png largura altura hash [tema] [js-antes] [--inteira]
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Error, sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
# Origem fictícia: o Playwright entrega os arquivos do disco, sem servidor e sem rede.
# Com servidor local, 2 a 5 de cada 16 carregamentos travavam antes de o pedido sair do Chromium.
ORIGEM = 'https://homologacao.teste'
CHAVE = 'multiplica-homologacao-v1'
# A página já desenhou o passo atual (a troca é animada) e a tela do produto chegou, com texto, em toda moldura à vista.
CHEGOU = """() => { const atual = document.querySelector('#caminho-lista .caminho-passo.atual');
  if (!atual || atual.dataset.arg !== S.passoAtual) return false;
  if (S._palcoCartao) return true;
  const f = [...document.querySelectorAll('.moldura iframe')];
  return f.length > 0 && f.every((x) => { const d = x.contentDocument;
    return d && d.body && d.documentElement.dataset.produtoPronto === '1' && d.location.search.includes('vez=' + S.quadro.vez) && d.body.innerText.trim().length > 20; }); }"""


def aguardar(pg, expressao, limite=15):
    """Espera a expressão valer. O wait_for_function do Playwright usa eval, que a política de segurança da página recusa."""
    fim = time.time() + limite
    while True:
        try:
            if pg.evaluate(expressao):
                return
        except Error as e:
            if 'context was destroyed' not in str(e):  # a página está recarregando
                raise
        if time.time() > fim:
            raise TimeoutError(f'não chegou em {limite} s: {expressao[:120]}')
        pg.wait_for_timeout(30)


def esperar_tela(pg):
    aguardar(pg, CHEGOU)


def servir(contexto):
    def entregar(route):
        arq = RAIZ / urlparse(route.request.url).path.lstrip('/')
        if arq.name == 'vazia.html':
            route.fulfill(content_type='text/html', body='')
        elif arq.is_file() and RAIZ in arq.resolve().parents:
            route.fulfill(path=str(arq))
        else:
            route.fulfill(status=404, body='')
    contexto.route(ORIGEM + '/**', entregar)
    return contexto


def main():
    saida, largura, altura, hash_ = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    tema = sys.argv[5] if len(sys.argv) > 5 else 'claro'
    js = sys.argv[6] if len(sys.argv) > 6 else ''
    erros = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            ctx = servir(b.new_context(viewport={'width': largura, 'height': altura}))
            pg = ctx.new_page()
            pg.on('console', lambda m: erros.append(f'{m.type}: {m.text}') if m.type in ('error', 'warning') else None)
            pg.on('pageerror', lambda e: erros.append(f'pageerror: {e}'))
            pg.add_init_script(f"localStorage.setItem('{CHAVE}', JSON.stringify({{tema:'{tema}',guiaVisto:true}}))")
            pg.goto(f'{ORIGEM}/index.html#{hash_}', wait_until='domcontentloaded')
            pg.wait_for_selector('html[data-pronto="1"]')
            pg.evaluate('document.fonts.ready.then(() => true)')
            if js:
                print('js:', pg.evaluate(js))
            esperar_tela(pg)
            pg.wait_for_timeout(700)
            pg.screenshot(path=saida, full_page='--inteira' in sys.argv)
            print('largura do documento:', pg.evaluate('document.documentElement.scrollWidth'), 'de', largura)
        finally:
            b.close()
    print('\n'.join(erros) or 'console sem erro')


if __name__ == '__main__':
    main()
