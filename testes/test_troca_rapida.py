# testes/test_troca_rapida.py
# Troca de tela logo depois de outra: a rota que a tela anterior ainda manda não traz a página de volta. Regiões muda o próprio
# endereço ao abrir, por isso é o caso usado. A ordem é forçada: a rota sai e, na mesma tarefa, a página troca de tela. Chromium, 1 só.
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'ferramentas'))
from olhar import ORIGEM, aguardar, esperar_tela, servir  # noqa: E402

QUADRO = "document.querySelector('#palco .moldura-caixa:not([hidden]) iframe').contentWindow"


@pytest.fixture(scope='module')
def pagina():
    subprocess.run([sys.executable, str(RAIZ / 'montar.py')], check=True, capture_output=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = servir(b.new_context(viewport={'width': 1366, 'height': 768})).new_page()
        pg.goto(f'{ORIGEM}/index.html?sem-guia#tela-13', wait_until='domcontentloaded')
        pg.wait_for_selector('html[data-pronto="1"]')
        esperar_tela(pg)
        yield pg
        b.close()


def ir(pg, n):
    pg.evaluate(f"location.hash = 'tela-{n}'")
    aguardar(pg, f'S.rota.id === {n}')
    esperar_tela(pg)


@pytest.mark.parametrize('destino', [14, 20, 29])
def test_rota_atrasada_nao_volta_a_tela(pagina, destino):
    ir(pagina, 13)
    # a mensagem chega depois da troca: as 2 ordens saem na mesma tarefa. A conferência vem 2 mensagens depois
    pagina.evaluate(f"{QUADRO}.dispatchEvent(new Event('hashchange')); history.replaceState(null, '', '#tela-{destino}'); aplicarRota({{ tipo: 'tela', id: {destino} }})")
    pagina.wait_for_timeout(50)
    assert pagina.evaluate('telaDaRota()') == destino
    esperar_tela(pagina)
    assert pagina.evaluate('[telaDaRota(), S.quadro.tela]') == [destino, destino]
    certo = pagina.evaluate(f'telaPorNumero.get({destino}).quadro.hash')
    assert pagina.evaluate(f'{QUADRO}.location.hash').split('?')[0] == certo.split('?')[0]


def test_andar_dentro_da_moldura_continua_a_mudar_a_tela(pagina):
    ir(pagina, 20)
    pagina.evaluate(f"{QUADRO}.location.hash = '#/simular'")
    aguardar(pagina, 'telaDaRota() === 29')
    assert pagina.evaluate('location.hash') == '#tela-29'
