# testes/test_gastos.py
# Gastos só existem na página com o perfil Acesso total escolhido. Com cada um dos outros perfis e na jornada completa, nenhum texto
# visível traz gasto, pagamento ou financeiro: nem no Caminho, nas janelas, no Mapa e na Parte técnica, nem na tela dentro da moldura.
# Com o Acesso total, a mesma busca acha o assunto em cada um desses lugares (prova de que ela funciona). Chromium do Playwright, 1 só.
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / 'ferramentas')]
import montar  # noqa: E402
from olhar import ORIGEM, esperar_tela, servir  # noqa: E402

ASSUNTO = re.compile(r'gast[oa]|pagament|financeir|dinheiro|presta\w+ de contas|spce|\bpag[oa]s?\b|\bpagar\b|combinado', re.I)
CHAVE = 'multiplica-homologacao-v1'
MODELO = montar.vista(montar.carregar(), False)
PASSOS = {p['id']: p for p in MODELO['fluxo']['passos']}
PERFIS = ['todos'] + [p['id'] for p in MODELO['produto']['perfis'] if p['id'] != montar.PERFIL_COM_GASTOS]
# Todo texto que a pessoa lê ou ouve: o texto à vista, as opções e os rótulos de leitor de tela.
TEXTO = r"""(d) => { const at = ['aria-label', 'title', 'placeholder', 'alt'];
  const rotulos = [...d.querySelectorAll(at.map((a) => `[${a}]`).join(','))].flatMap((e) => at.map((a) => e.getAttribute(a) || ''));
  const mapa = [...d.querySelectorAll('svg text, svg title, option')].map((e) => e.textContent);
  return [d.title, d.body.innerText, ...rotulos, ...mapa].join('\n'); }"""
LER = f'() => ({TEXTO})(document)'
LER_QUADRO = f"() => {{ const f = document.querySelector('.moldura-caixa:not([hidden]) iframe'); return f ? ({TEXTO})(f.contentDocument) : ''; }}"
# Cada janela da página: o nome dela e o texto que mostra. As da Parte técnica passam por todas as abas e todas as tabelas.
JANELAS = f"""() => {{ const ler = {TEXTO}, r = [];
  const ver = (nome, abrir) => {{ abrir(); r.push([nome, ler(document)]); }};
  ver('Mais', () => ACOES['topo-mais']()); ver('Lista de telas', () => ACOES['lista-telas']()); fecharTudoMesmo();
  for (const aba of ['tabelas', 'ecossistema', 'integracao', 'perfis', 'telas', 'usos', 'falta', 'identidade']) ver('Parte técnica, ' + aba, () => ACOES.tecnica(aba));
  for (const t of M.banco.tabelas) ver('Tabela ' + t.nome, () => ACOES['tabela-abrir'](t.nome));
  fecharTudoMesmo(); ver('Mapa completo', () => ACOES.mapa()); fecharTudoMesmo();
  ver('Caminho', () => ACOES['caminho-janela']()); fecharTudoMesmo();
  S._guia = 0; ver('Guia 1', () => ACOES.guia()); ver('Guia 2', () => ACOES['guia-passo'](1)); ver('Guia 3', () => ACOES['guia-passo'](1)); fecharTudoMesmo();
  return r; }}"""
DO_PASSO = f"""() => {{ const ler = {TEXTO}, r = [ler(document)];
  ACOES['passo-sobre'](); r.push(ler(document)); fecharTudoMesmo();
  for (const c of Object.keys(passoPorId.get(S.passoAtual).por_tras)) {{ ACOES.portras(c); r.push(ler(document)); fecharTudoMesmo(); }}
  return r.join('\\n'); }}"""


def achados(texto):
    return [texto[max(0, m.start() - 40):m.end() + 40].replace('\n', ' ') for m in ASSUNTO.finditer(texto or '')][:3]


@pytest.fixture(scope='module')
def navegador():
    subprocess.run([sys.executable, str(RAIZ / 'montar.py')], check=True, capture_output=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def abrir(b, perfil, rota=None):
    # começa num passo do próprio perfil: noutro, a página volta para a jornada completa
    rota = rota or next('passo-' + x for c in MODELO['fluxo']['capitulos'] for x in c['passos'] if perfil == 'todos' or perfil in PASSOS[x]['perfis'])
    ctx = servir(b.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce'))
    pg = ctx.new_page()
    erros = []
    pg.on('pageerror', lambda e: erros.append(str(e)))
    estado = json.dumps({'guiaVisto': True, 'tema': 'claro', 'perfil': perfil, 'plataforma': 'web'})
    pg.add_init_script(f"if (!localStorage.getItem('{CHAVE}')) localStorage.setItem('{CHAVE}', JSON.stringify({estado}))")
    pg.goto(f'{ORIGEM}/index.html?sem-guia#{rota}', wait_until='domcontentloaded')
    pg.wait_for_selector('html[data-pronto="1"]')
    return ctx, pg, erros


def andar(pg):
    """Todo passo do perfil: a página, o Sobre, cada camada do Por trás e a tela na moldura. Devolve {lugar: trechos com o assunto}."""
    r, visto = {}, set()
    for passo in pg.evaluate('ordemDoCaminho()'):
        pg.evaluate(f"ir({{ tipo: 'passo', id: '{passo}' }})")
        esperar_tela(pg)
        r[f'passo {passo}'] = achados(pg.evaluate(DO_PASSO))
        tela = pg.evaluate('telaDaRota()')
        if tela and tela not in visto:
            visto.add(tela)
            esperar_tela(pg)
            pg.wait_for_timeout(250)
            r[f'tela {tela} na moldura'] = achados(pg.evaluate(LER_QUADRO))
    for nome, texto in pg.evaluate(JANELAS):
        r[nome] = achados(texto)
    return r


@pytest.mark.parametrize('perfil', PERFIS)
def test_sem_a_permissao_nenhum_texto_cita_o_assunto(navegador, perfil, capsys):
    ctx, pg, erros = abrir(navegador, perfil)
    r = andar(pg)
    assert pg.evaluate('S.perfil') == perfil, 'o perfil mudou no meio da prova'
    ctx.close()
    with capsys.disabled():
        print(f'\n{perfil}: {len(r)} lugares lidos')
    assert not {k: v for k, v in r.items() if v}
    assert not erros, erros


def test_com_o_acesso_total_o_assunto_aparece_em_cada_lugar(navegador):
    ctx, pg, erros = abrir(navegador, montar.PERFIL_COM_GASTOS)
    r = andar(pg)
    ctx.close()
    for lugar in ['passo gastos', 'tela 30 na moldura', 'tela 25 na moldura', 'tela 31 na moldura', 'passo perfis', 'Lista de telas', 'Parte técnica, tabelas', 'Parte técnica, perfis',
                  'Parte técnica, telas', 'Parte técnica, usos', 'Tabela gasto', 'Tabela pagamento', 'Tabela perfil', 'Mapa completo', 'Caminho']:
        assert r.get(lugar), lugar
    assert not erros, erros


@pytest.mark.parametrize('rota', ['tela-30', 'passo-gastos'])
@pytest.mark.parametrize('perfil', PERFIS)
def test_endereco_direto_sem_a_permissao_nao_mostra_nada(navegador, perfil, rota):
    ctx, pg, erros = abrir(navegador, perfil, rota)
    esperar_tela(pg)
    # endereço que a página não conhece: abre no começo do perfil, sem dizer que ele existe
    assert pg.evaluate('[S.perfil, S.passoAtual]') == [perfil, pg.evaluate('ordemDoCaminho()[0]')]
    assert not achados(pg.evaluate(LER)) and not achados(pg.evaluate(LER_QUADRO))
    ctx.close()
    assert not erros, erros


def test_trocar_o_perfil_tira_e_devolve_o_assunto(navegador):
    ctx, pg, erros = abrir(navegador, montar.PERFIL_COM_GASTOS, 'passo-gastos')
    esperar_tela(pg)
    assert achados(pg.evaluate(LER)) and achados(pg.evaluate(LER_QUADRO))
    for perfil in ['todos', 'lideranca']:
        pg.select_option('#sel-perfil', perfil)
        pg.wait_for_timeout(300)
        esperar_tela(pg)
        assert not achados(pg.evaluate(LER)) and not achados(pg.evaluate(LER_QUADRO)), perfil
        pg.select_option('#sel-perfil', montar.PERFIL_COM_GASTOS)
        pg.evaluate("ir({ tipo: 'passo', id: 'gastos' })")
        pg.wait_for_timeout(300)
        esperar_tela(pg)
        assert pg.evaluate('telaDaRota()') == 30 and achados(pg.evaluate(LER_QUADRO)), perfil
    ctx.close()
    assert not erros, erros


@pytest.mark.parametrize('perfil', ['todos', 'lideranca'])
def test_desenho_no_meio_da_troca_de_perfil(navegador, perfil):
    # uma mensagem do quadro ou a janela que muda de tamanho pode desenhar a página entre a troca do perfil e a rota nova
    ctx, pg, erros = abrir(navegador, montar.PERFIL_COM_GASTOS, 'passo-gastos')
    esperar_tela(pg)
    pg.evaluate(f"() => {{ ACOES['topo-perfil']('{perfil}'); renderTudo(); fazerLayout(); }}")
    pg.wait_for_timeout(300)
    esperar_tela(pg)
    assert pg.evaluate('location.hash') != '#passo-gastos' and not achados(pg.evaluate(LER))
    ctx.close()
    assert not erros, erros


def test_conta_regional_na_moldura_tira_o_assunto_da_pagina(navegador):
    # com o Acesso total escolhido, a pessoa sai e entra com a conta regional: a página volta para a jornada completa, sem o assunto
    ctx, pg, erros = abrir(navegador, montar.PERFIL_COM_GASTOS, 'tela-1')
    esperar_tela(pg)
    q = pg.frame_locator('.moldura-caixa:not([hidden]) iframe')
    q.locator('.perfil-teste', has_text='Coordenação regional').click()
    q.locator('.form-entrar [type=submit]').click()
    pg.wait_for_timeout(1500)
    esperar_tela(pg)
    assert pg.evaluate('[S.perfil, S.quadro.conta, telaDaRota()]') == ['todos', 'regiao@multipliqueai.example', 20]
    assert not achados(pg.evaluate(LER)) and not achados(pg.evaluate(LER_QUADRO))
    # sem sair da moldura, a conta Acesso total entra: fora do perfil escolhido, ela também abre sem a permissão
    pg.evaluate('irTela(1)')
    esperar_tela(pg)
    q.locator('.perfil-teste', has_text='Acesso total').click()
    q.locator('.form-entrar [type=submit]').click()
    pg.wait_for_timeout(1500)
    if q.locator('.form-entrar').count() or not q.locator('.conteudo').count():
        q.locator('button', has_text='Renata Lobo').first.click()
        pg.wait_for_timeout(900)
    assert pg.evaluate('S.quadro.conta') == 'total@multipliqueai.example'
    pg.evaluate("falarCom(quadros()[0], { tipo: 'hash', hash: '#/gestao' })")
    pg.wait_for_timeout(900)
    assert 'Equipe' in pg.evaluate(LER_QUADRO) and not achados(pg.evaluate(LER_QUADRO))
    pg.evaluate("falarCom(quadros()[0], { tipo: 'hash', hash: '#/gastos' })")
    pg.wait_for_timeout(900)
    assert not achados(pg.evaluate(LER_QUADRO)) and not achados(pg.evaluate(LER))
    ctx.close()
    assert not erros, erros
