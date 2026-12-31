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

INTEIRO = montar.carregar()
M = montar.vista(INTEIRO, True)  # a vista do perfil Acesso total, com gastos
SEM = montar.vista(INTEIRO, False)  # a vista de todos os outros
TELAS = {t['numero']: t for t in M['telas']}
TABELAS = {t['nome'] for t in M['banco']['tabelas']}
PASSOS = {p['id']: p for p in M['fluxo']['passos']}
PERFIS = {p['id']: p for p in M['produto']['perfis']}
ASSUNTO = re.compile(r'gast[oa]|pagament|financeir|dinheiro|presta\w+ de contas|spce|\bpag[oa]s?\b|\bpagar\b', re.I)
FORNECEDORES = {'supabase', 'cloudflare', 'viacep', 'github', 'google', 'apple', 'microsoft', 'postgres', 'claude', 'openai', 'anthropic', 'gemini', 'resend'}


def palavras(texto):
    return set(re.findall(r'[a-zà-ú]+', texto.lower()))


def test_modelo_sem_erro():
    assert montar.validar(M) == [] and montar.validar(SEM) == []


def test_contagens(capsys):
    fl = M['fluxo']
    com_tela = [p for p in PASSOS.values() if p['tela'] is not None]
    medido = (len(TELAS), len(PASSOS), len(com_tela), len(fl['ligacoes']), len(TABELAS), len(fl['capitulos']), len(PERFIS))
    with capsys.disabled():
        print('\ntelas %d, passos %d (com tela %d), ligações %d, tabelas %d, capítulos %d, perfis %d' % medido)
    assert medido == (35, 64, 37, 73, 49, 11, 7)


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
    assert medido == {'plataforma': (20, 10), 'organizacao': (25, 13), 'coordenacao': (49, 25), 'lideranca': (25, 11), 'semnomes': (27, 16), 'convidado': (10, 3), 'apoiador': (8, 2)}


def test_capitulos_na_ordem_do_uso():
    assert [c['id'] for c in M['fluxo']['capitulos']] == ['entrada', 'organizacao', 'candidatura', 'preparar', 'convite', 'rede', 'acesso', 'exclusao', 'votos', 'planilhas', 'instalar']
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
        # a aba Ecossistema mostra só os serviços; o resto do arquivo aparece em outras abas
        andar({k: v for k, v in valor.items() if k != 'servicos'} if chave == 'ecossistema' else valor, chave)
    assert not achados, achados


def test_toda_secao_tem_ajuda_completa():
    for n, t in TELAS.items():
        assert t['secoes'], n
        for s in t['secoes']:
            assert all(str(s.get('ajuda', {}).get(k, '')).strip() for k in ('o_que_e', 'como_preencher', 'exemplo')), (n, s['id'])


def test_ajuda_comum_escrita_uma_vez():
    bruto = (RAIZ / 'modelo' / 'telas.json').read_text(encoding='utf-8')
    comuns = json.loads(bruto)['ajudas_comuns']
    for chave, titulo, onde in [('filtrosCelular', 'Filtros no celular', {3, 5, 6, 9, 10, 14, 15, 16, 20, 21, 22, 23, 24, 25, 27, 28, 29, 30, 32}), ('conviteEmPassos', 'Convite em tela baixa', {17, 26}),
                                ('tituloComSeta', 'Título com seta', {3, 20, 29}), ('buscarTudo', 'Buscar', {3, 7, 20})]:
        ajuda = comuns[chave]['ajuda']
        assert bruto.count(ajuda['como_preencher']) == 1
        com = {n: s for n, t in TELAS.items() for s in t['secoes'] if s['id'] == chave}
        assert set(com) == onde
        assert all(s['ajuda'] == ajuda and s['titulo'] == titulo for s in com.values())


def test_o_que_mudou_na_1_7():
    novo = PASSOS['aviso-acesso']
    assert novo['tela'] is None and novo['faixa'] == 'avisos' and 'avisos' in novo['por_tras'] and novo['grava'] == ['email_envio']
    assert 'eleicao_proxima' in PASSOS['cand-criar']['funcoes'] and 'ano da eleição' in PASSOS['cand-criar']['por_tras']['regras']
    assert all('link_final_mudar' in PASSOS[p]['funcoes'] for p in ('ajustes', 'org-convite', 'endereco-livre'))
    assert 'Mudar cargo, ano da eleição, estado e cidade' in TELAS[7]['funcionalidades']
    ano = next(x for c in M['usos']['cadastros'] for x in c['campos'] if x['campo'] == 'Ano da eleição')
    assert 'trocar o cargo sugere o ano novo' in ano['uso']
    assert any('2 por hora e 3 por dia, por origem' in x for x in M['ecossistema']['limites'])
    assert any('2 pedidos ao mesmo tempo não passam do limite' in x for x in M['banco']['regras_gerais'] if isinstance(x, str))


def test_o_que_mudou_na_1_8():
    assert {'eleicao_proxima', 'eleicao_faixa', 'eleicao_ano_ler'} <= set(PASSOS['cand-criar']['funcoes']) and '1 faixa só' in PASSOS['cand-criar']['por_tras']['regras']
    texto = json.dumps(M, ensure_ascii=False)
    # cada mudança está escrita 1 vez
    for frase in ('8 anos à frente', 'gastos à vista', 'Mais abaixo', 'ano gravado'):
        assert texto.count(frase) == 1, frase
    assert any('gastos à vista' in f for f in TELAS[30]['funcionalidades']) and any('Mais abaixo' in f for f in TELAS[20]['funcionalidades'])


def test_o_que_mudou_na_2_0():
    conta = next(x for x in M['usos']['calculos'] if x['nome'] == 'Cadeiras e sobras')
    assert all(x in conta['conta'] for x in ('10%', '80%', '20%', 'Fase final')) and all(x in conta['origem'] for x in ('23.677/2021', 'regra_eleitoral', 'cadeiras_distribuir'))
    assert 'regra_eleitoral' in PASSOS['conta-votos']['le'] and 'cadeiras_distribuir' in PASSOS['conta-votos']['funcoes'] and 'fase final' in PASSOS['conta-votos']['por_tras']['regras']
    assert 'conta_origem' in PASSOS['entrar']['grava'] and 'conta_origem' in PASSOS['senha-pedir']['le']
    assert {'votosCandidatos', 'sobras'} <= {s['id'] for s in TELAS[29]['secoes']} and 'emailsEnviados' in {s['id'] for s in TELAS[25]['secoes']}
    assert 'plataforma_emails' in PASSOS['gestao']['funcoes'] and {'acesso_abrir', 'acesso_conferir'} <= set(PASSOS['gastos']['funcoes'])
    # cada número e cada regra nova estão escritos 1 vez
    texto = json.dumps(M, ensure_ascii=False)
    for frase in ('todas as outras juntas têm 5', '6 por dia para cada conta', 'conferida no servidor', 'candidato de 20%. A média'):
        assert texto.count(frase) == 1, frase
    assert 'acesso_bilhete' not in json.dumps({k: v for k, v in SEM.items() if k != 'fluxo'}, ensure_ascii=False)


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
    assert medido == {'em_uso': 51, 'so_ficha': 0, 'em_parte': 3, 'sem_uso': 0}
    assert contas == {'com_fonte': 3, 'gravado': 2, 'sem_fonte': 3, 'fixo': 2}
    assert len({(c['titulo'], x['campo']) for c in u['cadastros'] for x in c['campos']}) == len(campos)


# ---------- as 2 vistas do modelo
def test_vista_sem_gastos_tira_so_o_que_depende_da_permissao():
    fl, sem = M['fluxo'], SEM['fluxo']
    assert {t['numero'] for t in M['telas']} - {t['numero'] for t in SEM['telas']} == {30}
    assert {p['id'] for p in fl['passos']} - {p['id'] for p in sem['passos']} == {'gastos'}
    assert TABELAS - {t['nome'] for t in SEM['banco']['tabelas']} == {'gasto', 'pagamento', 'tipo_gasto', 'acesso_bilhete'}
    assert {c['titulo'] for c in M['usos']['cadastros']} - {c['titulo'] for c in SEM['usos']['cadastros']} == {'Gasto e pagamento'}
    # a jornada pula o passo que saiu, sem ficar partida
    assert {tuple(x) for x in sem['ligacoes']} - {tuple(x) for x in fl['ligacoes']} == {('conta-votos', 'planilhas')}
    assert len(sem['ligacoes']) == 72
    # marca nenhuma sobra nas vistas, e o texto que muda não perde o resto do passo
    for v in (M, SEM):
        assert 'com_gastos' not in json.dumps(v)
        assert all(isinstance(f, str) for t in v['telas'] for f in t['funcionalidades'])
        assert all({'regras', 'banco', 'tela'} <= set(p['por_tras']) for p in v['fluxo']['passos'] if p['id'] in ('perfis', 'historico'))


def test_vista_sem_gastos_nao_cita_o_assunto():
    textos = []

    def andar(v):
        if isinstance(v, str):
            textos.append(v)
        for x in v.values() if isinstance(v, dict) else v if isinstance(v, list) else []:
            andar(x)
    andar({k: v for k, v in SEM.items() if k != 'fluxo'})
    andar([{k: v for k, v in x.items() if k != 'funcoes'} for x in SEM['fluxo']['passos']] + SEM['fluxo']['capitulos'])  # funções não vão para a página
    textos.append(montar.gerar_svg(SEM)[0])
    achados = [t[:90] for t in textos if ASSUNTO.search(t)]
    assert len(textos) > 1000 and not achados, achados
    assert ASSUNTO.search(montar.gerar_svg(M)[0])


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
    ruim = copy.deepcopy(INTEIRO)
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
