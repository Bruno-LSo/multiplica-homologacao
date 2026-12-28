# testes/test_nome.py
# O nome do produto é MultipliqueAi. O nome antigo não aparece em nada que a pessoa lê, na página, no manifesto e no README.
# O nome interno (minúsculo) só fica no código, em cada forma da lista abaixo.
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import montar  # noqa: E402

ANTIGO = re.compile(r'\bMultiplica\b|\bMULTIPLICA\b')
# nome interno que a pessoa não lê: trocar apagaria sessão, preferência e registros já feitos, ou mudaria o contrato com o banco
INTERNOS = [r'--(?:na-)?multiplica[\w-]*', r'multiplica\.(?:sessao|acesso|origem|ligar|tema|modo|exemplo\.\w+)', r'multiplica:janela', r'multiplica-(?:tela|malha)',
            r'multiplica-homologacao-(?:comentarios-)?v1', r'x-multiplica-\w+', r'suporte-multiplica', r'(?<=")multiplica(?=")']


def pagina():
    return re.sub(r'base64,[A-Za-z0-9+/=]+', '', (RAIZ / 'index.html').read_text(encoding='utf-8'))


def nome_antigo(texto):
    return [texto[max(0, m.start() - 40):m.end() + 40] for m in ANTIGO.finditer(texto)]


def test_nome_antigo_fora_da_pagina_inteira():
    assert nome_antigo(pagina()) == []


@pytest.mark.parametrize('arquivo', ['README.md', 'manifest.webmanifest', 'sw.js', 'src/pagina.html', 'produto/ajudas.json'])
def test_nome_antigo_fora_dos_outros_textos(arquivo):
    assert nome_antigo((RAIZ / arquivo).read_text(encoding='utf-8')) == []


def test_nome_interno_so_nas_formas_conhecidas():
    sobra = re.sub('|'.join(INTERNOS), '', pagina())
    assert re.findall(r'.{0,40}multiplica(?!r\b).{0,40}', sobra) == []


def test_nome_novo_em_cada_lugar():
    t = pagina()
    assert '<title>MultipliqueAi: homologação</title>' in t and 'Homologação da MultipliqueAi' in t
    assert json.loads((RAIZ / 'manifest.webmanifest').read_text(encoding='utf-8'))['name'] == 'Homologação MultipliqueAi'
    m = montar.carregar()
    assert m['produto']['nome'] == m['identidade']['nome'] == 'MultipliqueAi' and m['produto']['dominio'] == 'multipliqueai.com.br'


@pytest.mark.parametrize('volta', ['Entre na Multiplica.', 'Multiplica: homologação', '<b>Multiplica</b>'])
def test_a_busca_acha_o_nome_antigo_se_ele_voltar(volta):
    assert nome_antigo(pagina() + volta)


def test_a_logo_e_a_do_produto():
    for n in ['logo-claro', 'logo-escuro', 'logo-empilhada-claro', 'logo-empilhada-escuro']:
        assert '<title>MultipliqueAi</title>' in (RAIZ / 'marca' / f'{n}.svg').read_text(encoding='utf-8')
