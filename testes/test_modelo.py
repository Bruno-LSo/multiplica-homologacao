# testes/test_modelo.py
# Coerência do modelo único: telas, passos, ligações, tabelas, perfis e textos. Erro no modelo para a montagem.
import copy
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import montar  # noqa: E402

M = montar.carregar()
TELAS = {t['numero']: t for t in M['telas']}
TABELAS = {t['nome'] for t in M['banco']['tabelas']}
PASSOS = {p['id']: p for p in M['fluxo']['passos']}
PERFIS = {p['id']: p for p in M['produto']['perfis']}
FORNECEDORES = {'supabase', 'cloudflare', 'viacep', 'github', 'google', 'apple', 'microsoft', 'postgres', 'claude', 'openai', 'anthropic', 'gemini'}


def palavras(texto):
    return set(re.findall(r'[a-zà-ú]+', texto.lower()))


def test_modelo_sem_erro():
    assert montar.validar(M) == []


def test_contagens(capsys):
    fl = M['fluxo']
    com_tela = [p for p in PASSOS.values() if p['tela'] is not None]
    medido = (len(TELAS), len(PASSOS), len(com_tela), len(fl['ligacoes']), len(TABELAS), len(fl['capitulos']), len(PERFIS))
    with capsys.disabled():
        print('\ntelas %d, passos %d (com tela %d), ligações %d, tabelas %d, capítulos %d, perfis %d' % medido)
    assert medido == (34, 56, 35, 62, 42, 10, 7)


def test_toda_tela_citada_por_passo_existe_e_toda_tela_tem_passo():
    assert {p['tela'] for p in PASSOS.values() if p['tela'] is not None} == set(TELAS)


def test_todo_passo_tem_tela_ou_explicacao_completa():
    for p in PASSOS.values():
        if p['tela'] is None:
            faltam = [k for k in montar.CAMPOS_EXPLICACAO if not str((p.get('explicacao') or {}).get(k, '')).strip()]
            assert not faltam, f"{p['id']} sem {faltam}"


def test_toda_tabela_citada_por_passo_existe():
    assert {t for p in PASSOS.values() for t in p['le'] + p['grava']} <= TABELAS


def test_nenhuma_ligacao_aponta_para_passo_inexistente():
    assert {x for par in M['fluxo']['ligacoes'] for x in par} <= set(PASSOS)


def test_cada_perfil_ve_so_as_proprias_telas():
    for t in TELAS.values():
        assert t['perfis'] and set(t['perfis']) <= set(PERFIS), t['numero']
    for i, p in PERFIS.items():
        assert i in TELAS[p['tela_inicial']]['perfis'], i
    # passo com tela só aparece para perfil que abre a tela
    for p in PASSOS.values():
        if p['tela'] is not None:
            assert set(p['perfis']) <= set(TELAS[p['tela']]['perfis']), p['id']


def test_telas_e_passos_de_cada_perfil(capsys):
    medido = {i: (sum(i in p['perfis'] for p in PASSOS.values()), sum(i in p['perfis'] and p['tela'] is not None for p in PASSOS.values())) for i in PERFIS}
    with capsys.disabled():
        print('\npassos e passos com tela por perfil:', medido)
    assert medido == {'plataforma': (15, 8), 'organizacao': (19, 11), 'coordenacao': (41, 23), 'lideranca': (18, 9), 'semnomes': (22, 14), 'convidado': (10, 3), 'apoiador': (7, 2)}


def test_capitulos_na_ordem_do_uso():
    assert [c['id'] for c in M['fluxo']['capitulos']] == ['organizacao', 'candidatura', 'preparar', 'convite', 'rede', 'acesso', 'exclusao', 'votos', 'planilhas', 'instalar']
    assert sorted(x for c in M['fluxo']['capitulos'] for x in c['passos']) == sorted(PASSOS)


def test_nome_de_passo_e_de_capitulo_em_linguagem_do_cliente():
    for n in [p['nome'] for p in PASSOS.values()] + [c['nome'] for c in M['fluxo']['capitulos']] + [t['nome'] for t in TELAS.values()]:
        assert not re.match(r'^[A-Za-z]\d', n), f'código no nome: {n}'
        assert not palavras(n) & (FORNECEDORES | {'api', 'holdup', 'rpc', 'token', 'backend'}), n


def test_fornecedor_nosso_so_no_ecossistema():
    achados = []

    def andar(v, onde):
        if isinstance(v, dict):
            for k, x in v.items():
                andar(x, f'{onde}.{k}')
        elif isinstance(v, list):
            for i, x in enumerate(v):
                andar(x, f'{onde}[{i}]')
        elif isinstance(v, str) and '://' not in v and palavras(v) & FORNECEDORES:
            achados.append(f'{onde}: {v[:80]}')
    for chave, valor in M.items():
        if chave != 'ecossistema':
            andar(valor, chave)
    assert not achados, achados


def test_toda_secao_tem_ajuda_completa():
    for n, t in TELAS.items():
        assert t['secoes'], n
        for s in t['secoes']:
            assert all(str(s.get('ajuda', {}).get(k, '')).strip() for k in ('o_que_e', 'como_preencher', 'exemplo')), (n, s['id'])


def test_por_tras_com_camada_alem_da_tela_e_texto_curto():
    for p in PASSOS.values():
        assert [k for k in p['por_tras'] if k != 'tela'], p['id']
        assert set(p['por_tras']) <= set(montar.CAMADAS), p['id']
        assert all(0 < len(t) <= 60 for t in p['por_tras'].values()), p['id']


def test_texto_sem_travessao_sem_emoji():
    t = json.dumps(M, ensure_ascii=False)
    assert not re.search('[\u2013\u2014\u2600-\u27bf\U0001f300-\U0001faff]', t)
    assert ' -- ' not in t


def test_campos_e_calculos(capsys):
    u = M['usos']
    campos = [x for c in u['cadastros'] for x in c['campos']]
    medido = {k: sum(x['situacao'] == k for x in campos) for k in u['situacoes_campo']}
    contas = {k: sum(x['situacao'] == k for x in u['calculos']) for k in u['situacoes_calculo']}
    with capsys.disabled():
        print('\ncampos:', len(campos), medido, 'cálculos:', contas)
    assert medido == {'em_uso': 36, 'so_ficha': 4, 'em_parte': 6, 'sem_uso': 1}
    assert contas == {'com_fonte': 1, 'gravado': 1, 'sem_fonte': 4, 'fixo': 2}
    assert len({(c['titulo'], x['campo']) for c in u['cadastros'] for x in c['campos']}) == len(campos)


# ---------- erro no modelo para a montagem
def estragar_tela(m): m['fluxo']['passos'][0]['tela'] = 99
def estragar_tabela(m): m['fluxo']['passos'][0]['le'] = ['tabela_que_nao_existe']
def estragar_ligacao(m): m['fluxo']['ligacoes'][0] = ['entrar', 'nao-existe']
def estragar_ajuda(m): m['telas'][0]['secoes'][0]['ajuda'] = {'o_que_e': 'x'}
def estragar_perfil(m): m['telas'][0]['perfis'] = ['fantasma']
def estragar_capitulo(m): m['fluxo']['capitulos'][0]['passos'].pop()
def estragar_uso(m): m['usos']['cadastros'][0]['campos'][0]['uso'] = ''
def estragar_cor(m): m['identidade']['cores'][0]['claro'] = '#123456'


@pytest.mark.parametrize('estrago', [estragar_tela, estragar_tabela, estragar_ligacao, estragar_ajuda, estragar_perfil, estragar_capitulo, estragar_uso, estragar_cor], ids=lambda f: f.__name__)
def test_erro_no_modelo_para_a_montagem(estrago, monkeypatch, capsys):
    ruim = copy.deepcopy(M)
    estrago(ruim)
    gravados = []
    monkeypatch.setattr(montar, 'carregar', lambda: ruim)
    monkeypatch.setattr(montar, 'gravar', lambda *a: gravados.append(a))
    assert montar.montar() == 1
    assert 'ERRO no modelo' in capsys.readouterr().err
    assert gravados == []


def test_codigo_das_telas_mudado_a_mao_para_a_montagem(tmp_path):
    assert montar.validar_origem() == []
    pasta = tmp_path / 'produto'
    shutil.copytree(montar.PRODUTO, pasta)
    with (pasta / 'tela.js').open('ab') as f:
        f.write(b' ')
    assert montar.validar_origem(pasta) == ['produto/tela.js difere de origem.json; rode ferramentas/embutir_web.mjs']
