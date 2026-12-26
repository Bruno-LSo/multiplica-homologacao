# testes/test_revisores.py
# 3 revisores no mesmo navegador: nome de exibição, registros separados por revisor, fila com o revisor do item,
# "Não sou eu" e migração do item antigo. Chromium do Playwright, 1 navegador só; o envio é simulado (nada sai para a rede).
import json
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'ferramentas'))
from olhar import ORIGEM, aguardar, servir  # noqa: E402

CHAVE = 'multiplica-homologacao-v1'
CHAVE_COM = 'multiplica-homologacao-comentarios-v1'
URL_COM = 'https://jhfqcuabjbcxxftuqnpi.supabase.co/rest/v1/rpc/homologacao_registrar_comentario'
ESTADO = {'guiaVisto': True, 'tema': 'claro', 'perfil': 'todos', 'plataforma': 'web', 'homologarAberto': True}


@pytest.fixture(scope='module')
def navegador():
    subprocess.run([sys.executable, str(RAIZ / 'montar.py')], check=True, capture_output=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def pagina(navegador):
    ctx = servir(navegador.new_context(viewport={'width': 1366, 'height': 768}))
    modo = {'offline': False, 'corpos': []}

    def responder(route):
        if modo['offline']:
            route.abort('internetdisconnected')
            return
        modo['corpos'].append(json.loads(route.request.post_data or '{}'))
        route.fulfill(status=200, content_type='application/json', body=str(4200 + len(modo['corpos'])))
    ctx.route(URL_COM, responder)
    pg = ctx.new_page()
    erros = []
    pg.on('pageerror', lambda e: erros.append(str(e)))
    pg.goto(f'{ORIGEM}/index.html?sem-guia', wait_until='domcontentloaded')
    pg.evaluate(f"localStorage.clear(); localStorage.setItem('{CHAVE}', JSON.stringify({json.dumps(ESTADO)}))")
    pg.modo = modo
    yield pg
    ctx.close()
    assert not erros, erros


def abrir(pg, r=None, hash_='tela-3'):
    consulta = '?sem-guia' + (f'&r={r}' if r else '')
    pg.goto('about:blank')
    pg.goto(f'{ORIGEM}/index.html{consulta}#{hash_}', wait_until='domcontentloaded')
    pg.wait_for_selector('html[data-pronto="1"]')
    pg.wait_for_timeout(150)


def registrar(pg, tipo, texto=''):
    pg.click(f'#homologar [data-acao="comentar"][data-arg="{tipo}"]')
    aguardar(pg, "document.getElementById('janela').open")
    if texto:
        pg.fill('#com-texto', texto)
    pg.click('#janela [type="submit"]')
    pg.wait_for_selector('#janela .alerta-ok, #janela .alerta-info', timeout=10000)
    pg.click('#janela-fechar')
    aguardar(pg, "!document.getElementById('janela').open")


def situacao(pg):
    return pg.locator('#homologar .hom-situacao:not(.hom-quem) b').inner_text()


def test_nome_de_exibicao_dos_revisores(pagina):
    modelo = json.loads((RAIZ / 'modelo' / 'produto.json').read_text(encoding='utf-8'))
    assert modelo['comentarios']['revisores'] == {'bruno': 'Bruno', 'vinicius': 'Vinicius', 'priscilla': 'Priscilla'}
    abrir(pagina, 'vinicius')
    assert pagina.evaluate("[nomeRevisor('bruno'), nomeRevisor('vinicius'), nomeRevisor('priscilla'), nomeRevisor('outra'), nomeRevisor('Maria Souza')]") == ['Bruno', 'Vinicius', 'Priscilla', 'outra', 'Maria Souza']
    assert pagina.locator('#homologar .hom-quem').inner_text().startswith('Registrando como Vinicius.')
    abrir(pagina, 'bruno')
    assert 'Registrando como Bruno.' in pagina.locator('#homologar .hom-quem').inner_text()
    pagina.click('#homologar [data-acao="comentar"][data-arg="comentario"]')
    assert 'Registrando como Bruno.' in pagina.locator('#janela .com-quem').inner_text()
    assert pagina.locator('#janela [data-acao="nao-sou-eu"]').count() == 1
    assert pagina.locator('#com-nome').count() == 0


def test_lista_separada_por_revisor_no_mesmo_navegador(pagina):
    abrir(pagina, 'bruno')
    registrar(pagina, 'aprovo')
    registrar(pagina, 'comentario', 'Comentário de Bruno.')
    assert situacao(pagina) == 'aprovada'
    assert pagina.evaluate('meusItens().length') == 2
    abrir(pagina, 'vinicius')
    assert pagina.evaluate('C.revisor') == 'vinicius'
    assert pagina.evaluate('meusItens().length') == 0
    assert situacao(pagina) == 'sem resposta'
    assert 'Nenhum registro seu' in pagina.inner_text('#homologar .hom-lista')
    assert pagina.locator('#caminho .caminho-passo.atual .marca').count() == 0
    pagina.evaluate("ACOES['meus-comentarios']()")
    assert 'Nenhum comentário ainda' in pagina.inner_text('#janela-corpo')
    pagina.click('#janela-fechar')
    assert 'Revisor: Vinicius.' in pagina.evaluate('textoComentarios()')
    assert 'Comentário de Bruno' not in pagina.evaluate('textoComentarios()')
    registrar(pagina, 'ajuste', 'Ajuste de Vinicius.')
    assert situacao(pagina) == 'ajuste pedido'
    abrir(pagina, 'bruno')
    assert pagina.evaluate('meusItens().length') == 2
    assert situacao(pagina) == 'aprovada'
    assert '2 registros seus' in pagina.inner_text('#homologar .hom-lista')
    pagina.evaluate("ACOES['meus-comentarios']()")
    assert pagina.locator('#janela .janela-corpo > p').first.inner_text().startswith('2 comentários, como Bruno.')
    pagina.click('#janela-fechar')
    t = pagina.evaluate('textoComentarios()')
    assert 'Revisor: Bruno.' in t and 'Comentário de Bruno' in t and 'Ajuste de Vinicius' not in t
    revisores = [c['p_revisor'] for c in pagina.modo['corpos']]
    assert revisores == ['bruno', 'bruno', 'vinicius']
    guardado = json.loads(pagina.evaluate(f"localStorage.getItem('{CHAVE_COM}')"))
    assert [c['revisor'] for c in guardado['lista']] == ['bruno', 'bruno', 'vinicius']


def test_fila_reenviada_com_o_revisor_do_item(pagina):
    abrir(pagina, 'bruno')
    pagina.modo['offline'] = True
    registrar(pagina, 'comentario', 'Guardado sem conexão.')
    assert pagina.evaluate("C.lista.filter(c => c.situacao === 'fila').map(c => c.revisor)") == ['bruno']
    pagina.modo['offline'] = False
    abrir(pagina, 'vinicius')
    pagina.evaluate('clearTimeout(C.timer); reenviarFila()')
    aguardar(pagina, "C.lista.filter(c => c.situacao === 'fila').length === 0")
    assert [c['p_revisor'] for c in pagina.modo['corpos']] == ['bruno']
    assert pagina.evaluate('C.revisor') == 'vinicius'


def test_nao_sou_eu(pagina):
    abrir(pagina, 'bruno')
    # no painel Homologar: pede o nome na janela única
    pagina.click('#homologar [data-acao="nao-sou-eu"]')
    aguardar(pagina, "document.getElementById('janela').open")
    assert pagina.inner_text('#janela-titulo') == 'Quem está registrando'
    pagina.click('#janela [type="submit"]')
    assert 'Digite o seu nome.' in pagina.inner_text('#janela-corpo')
    pagina.fill('#com-nome', '  Pessoa   Teste ')
    pagina.click('#janela [type="submit"]')
    aguardar(pagina, "!document.getElementById('janela').open")
    assert pagina.evaluate('C.revisor') == 'Pessoa Teste'
    assert 'Registrando como Pessoa Teste.' in pagina.inner_text('#homologar .hom-quem')
    # na janela de comentário: troca a linha pelo campo "Seu nome", e o registro sai com o nome digitado
    pagina.click('#homologar [data-acao="comentar"][data-arg="ajuste"]')
    pagina.click('#janela [data-acao="nao-sou-eu"]')
    assert pagina.locator('#janela .com-quem').count() == 0
    assert pagina.evaluate("document.activeElement.id") == 'com-nome'
    pagina.fill('#com-nome', 'Outra Pessoa')
    pagina.fill('#com-texto', 'Ajuste de outra pessoa.')
    pagina.click('#janela [type="submit"]')
    pagina.wait_for_selector('#janela .alerta-ok')
    assert pagina.evaluate("document.querySelectorAll('dialog[open]').length") == 1
    pagina.click('#janela-fechar')
    assert pagina.modo['corpos'][-1]['p_revisor'] == 'Outra Pessoa'
    assert pagina.evaluate('C.revisor') == 'Outra Pessoa'
    assert pagina.evaluate('meusItens().length') == 1


def test_migracao_de_item_antigo_sem_o_campo(pagina):
    antigo = {'id': 'c1', 'alvo_tipo': 'tela', 'alvo_id': '3', 'alvo_nome': 'Tela 3, Hoje', 'plataforma': 'web', 'tipo': 'aprovo',
              'texto': 'Aprovo.', 'versao': '0.4', 'quando': '2026-12-07T10:00:00Z', 'situacao': 'recebido', 'numero': '7'}
    pagina.evaluate(f"localStorage.setItem('{CHAVE_COM}', JSON.stringify({json.dumps({'lista': [antigo], 'revisor': 'bruno'})}))")
    abrir(pagina, 'vinicius')
    guardado = json.loads(pagina.evaluate(f"localStorage.getItem('{CHAVE_COM}')"))
    assert guardado['lista'][0]['revisor'] == 'bruno'
    assert guardado['lista'][0]['numero'] == '7'
    assert guardado['revisor'] == 'vinicius'
    assert situacao(pagina) == 'sem resposta'
    abrir(pagina, 'bruno')
    assert situacao(pagina) == 'aprovada'


def test_sem_revisor_pede_o_nome_1_vez(pagina):
    abrir(pagina)
    assert pagina.evaluate('C.revisor') == ''
    assert pagina.locator('#homologar .hom-quem').count() == 0
    pagina.click('#homologar [data-acao="comentar"][data-arg="comentario"]')
    assert pagina.locator('#com-nome').count() == 1
    assert pagina.locator('#janela .com-quem').count() == 0
    pagina.fill('#com-nome', 'Maria Souza')
    pagina.fill('#com-texto', 'Primeiro comentário.')
    pagina.click('#janela [type="submit"]')
    pagina.wait_for_selector('#janela .alerta-ok')
    pagina.click('#janela-fechar')
    assert pagina.modo['corpos'][-1]['p_revisor'] == 'Maria Souza'
    pagina.click('#homologar [data-acao="comentar"][data-arg="comentario"]')
    assert pagina.locator('#com-nome').count() == 0
    assert 'Registrando como Maria Souza.' in pagina.inner_text('#janela .com-quem')
