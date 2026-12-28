# ferramentas/conferir_banco.py
# Confere o modelo contra as migrações da MultipliqueAi (só leitura): as tabelas e os campos de modelo/banco.json e as tabelas
# que cada passo lê e grava em modelo/fluxo.json, pelas funções do banco citadas em "funcoes".
# Uso: py -3.12 ferramentas/conferir_banco.py <pasta do repositório da MultipliqueAi> [--mostrar]
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import montar  # noqa: E402

FUNCAO = re.compile(r'create\s+(?:or\s+replace\s+)?function\s+(?:multiplica\.)?(\w+)\s*\((.*?)(\$\w*\$)(.*?)\3', re.I | re.S)


def ler_migracoes(repo):
    funcoes, tabelas, gatilhos = {}, {}, {}
    for arq in sorted((repo / 'banco' / 'migracoes').glob('*.sql')):
        sql = re.sub(r'--[^\n]*', '', arq.read_text(encoding='utf-8'))
        for nome, _, _, corpo in FUNCAO.findall(sql):
            funcoes[nome] = corpo.lower()  # vale a última definição
        for nome, corpo in re.findall(r'create\s+table\s+(?:if\s+not\s+exists\s+)?(?:multiplica\.)?(\w+)\s*\((.*?)\n\s*\)\s*;', sql, re.I | re.S):
            campos = [m for m in re.findall(r'^\s*(\w+)\s', corpo, re.M) if m.lower() not in ('primary', 'unique', 'check', 'constraint', 'foreign', 'exclude')]
            tabelas[nome] = set(campos)
        for nome, corpo in re.findall(r'alter\s+table\s+(?:only\s+)?(?:multiplica\.)?(\w+)(.*?);', sql, re.I | re.S):
            if nome in tabelas:
                tabelas[nome] |= set(re.findall(r'add\s+column\s+(?:if\s+not\s+exists\s+)?(\w+)', corpo, re.I))
                tabelas[nome] -= set(re.findall(r'drop\s+column\s+(?:if\s+exists\s+)?(\w+)', corpo, re.I))
        for tab, f in re.findall(r'create\s+(?:or\s+replace\s+)?trigger\s+\w+[^;]*?\bon\s+(?:multiplica\.)?(\w+)[^;]*?execute\s+(?:function|procedure)\s+(?:multiplica\.)?(\w+)', sql, re.I):
            gatilhos.setdefault(tab, set()).add(f)
    return funcoes, tabelas, gatilhos


def alcance(nome, funcoes, tabelas, gatilhos, vistas):
    """Tabelas lidas e gravadas pela função, pelas funções que ela chama e pelos gatilhos das tabelas que ela grava."""
    if nome in vistas or nome not in funcoes:
        return set(), set()
    vistas.add(nome)
    corpo = funcoes[nome]
    pref = r'(?:multiplica\.)?'
    grava = {t for t in tabelas if re.search(rf'\b(?:insert\s+into|update|delete\s+from)\s+{pref}{t}\b', corpo)}
    le = {t for t in tabelas if re.search(rf'\b(?:from|join|using)\s+{pref}{t}\b|,\s*multiplica\.{t}\s+\w', corpo)}
    chamadas = set(re.findall(r'\b(\w+)\s*\(', corpo)) & set(funcoes)
    for outra in chamadas | {f for tab in grava for f in gatilhos.get(tab, ())}:
        a, b = alcance(outra, funcoes, tabelas, gatilhos, vistas)
        le |= a
        grava |= b
    return le, grava


def contar_linhas(repo, tabela):
    """Linhas de uma tabela de referência, nas cargas ou, se a carga não a traz, nas migrações."""
    for pasta in ('cargas', 'migracoes'):
        sql = '\n'.join(a.read_text(encoding='utf-8') for a in sorted((repo / 'banco' / pasta).glob('*.sql')))
        blocos = re.findall(rf'insert\s+into\s+multiplica\.{tabela}\s*\([^)]*\)\s*values\s*(.*?);[^\S\n]*(?:--[^\n]*)?\n', sql + '\n', re.I | re.S)
        n = sum(len(re.findall(r'^\s*\(', b, re.M)) if '\n' in b.strip() else b.count('(') for b in blocos)
        if n:
            return n
    return 0


def conferir_contagens(repo, tabelas):
    """O número escrito em "para_que" é o da carga; a base da população é a da migração que a carregou."""
    falhas, n = [], 0
    for nome in ['uf', 'ddd', 'municipio', 'pais', 'cargo', 'segmento', 'canal', 'rede_social', 'tipo_gasto', 'palavra_reservada', 'palavra_senha', 'metrica']:
        dito = int(re.search(r'\d[\d.]*', tabelas[nome]['para_que']).group(0).replace('.', ''))
        real = contar_linhas(repo, nome)
        n += 1
        if dito != real:
            falhas.append(f'{nome}: o modelo diz {dito}, a carga tem {real}')
    # a base da população: o ano, a soma e a contagem escritos no modelo são os da última migração que a troca
    base = [re.search(r"\((\d{4}), '(\d{4})-(\d\d)-(\d\d)', '([^']+)', '([^']+)', (\d+), (\d+)\)", a.read_text(encoding='utf-8')) for a in sorted((repo / 'banco' / 'migracoes').glob('*_populacao_*.sql'))]
    ano, a, m, d, fonte, endereco, municipios, soma = [b for b in base if b][-1].groups()
    exemplo = json.loads((repo / 'web' / 'exemplo' / 'populacao.json').read_text(encoding='utf-8'))
    somado = sum(exemplo['municipios'].values())
    print(f'população: {fonte}, {ano}, {municipios} municípios, soma {soma}; o exemplo soma {somado} em {len(exemplo["municipios"])}')
    if (exemplo['ano'], somado, len(exemplo['municipios'])) != (int(ano), int(soma), int(municipios)):
        falhas.append('população: a base do exemplo difere da migração')
    ponto = lambda x: f'{int(x):,}'.replace(',', '.')  # noqa: E731
    modelo = {n: json.dumps(montar.vista(montar.carregar(), True)[n], ensure_ascii=False) for n in ('banco', 'fluxo', 'usos', 'ecossistema')}
    for onde, pedacos in {'banco': [f'estimativa para {ano}', ponto(soma), ponto(municipios)], 'fluxo': [f'estimativa do IBGE para {ano}', f'população de {ano}'],
                          'usos': [f'para {ano}', ponto(municipios), f'tabela {endereco.rsplit("/", 1)[1]}'], 'ecossistema': [f'para {ano}', f'{d}/{m}/{a}']}.items():
        falhas += [f'população: modelo/{onde}.json não traz "{x}"' for x in pedacos if x not in modelo[onde]]
    return falhas, n


def main():
    repo = Path(sys.argv[1])
    mostrar = '--mostrar' in sys.argv
    funcoes, tabelas, gatilhos = ler_migracoes(repo)
    falhas = []
    modelo = montar.vista(montar.carregar(), True)  # a vista inteira, com gastos
    fluxo = modelo['fluxo']
    if modelo['banco']:
        banco = {t['nome']: t for t in modelo['banco']['tabelas']}
        falhas += [f'tabela só no modelo: {t}' for t in set(banco) - set(tabelas)] + [f'tabela só no banco: {t}' for t in set(tabelas) - set(banco)]
        for nome in set(banco) & set(tabelas):
            citados = set(banco[nome]['campos'].split(', '))
            falhas += [f'{nome}: campo {c} não existe no banco' for c in citados - tabelas[nome]]
        erradas, contadas = conferir_contagens(repo, banco)
        falhas += erradas
        print(f'{contadas} contagens de listas conferidas')
    conferidos = 0
    for p in fluxo['passos']:
        le, grava = set(), set()
        for f in p.get('funcoes', []):
            if f not in funcoes:
                falhas.append(f"passo {p['id']}: função {f} não existe")
            a, b = alcance(f, funcoes, tabelas, gatilhos, set())
            le |= a
            grava |= b
        if not p.get('funcoes'):
            continue
        conferidos += 1
        fora_le, fora_grava = set(p['le']) - le - grava, set(p['grava']) - grava
        falhas += [f"passo {p['id']}: o modelo diz que lê {t}, o banco não" for t in sorted(fora_le)]
        falhas += [f"passo {p['id']}: o modelo diz que grava {t}, o banco não" for t in sorted(fora_grava)]
        if mostrar:
            print(p['id'], '| falta em le:', sorted(le - set(p['le'])), '| falta em grava:', sorted(grava - set(p['grava'])))
    print(f'{len(tabelas)} tabelas e {len(funcoes)} funções nas migrações; {conferidos} passos conferidos; {len(falhas)} diferenças')
    for f in falhas:
        print(' -', f)
    return 1 if falhas else 0


if __name__ == '__main__':
    sys.exit(main())
