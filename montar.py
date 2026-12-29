# montar.py
# Gera a página de homologação (index.html) a partir do modelo único (modelo/*.json), de src/ e do código real das telas
# da MultipliqueAi (produto/, feito por ferramentas/embutir_web.mjs). Gera também o manifesto e o service worker do aplicativo.
# Uso: py -3.12 montar.py
import base64
import hashlib
import html
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
MODELO = RAIZ / 'modelo'
SRC = RAIZ / 'src'
PRODUTO = RAIZ / 'produto'
SAIDA = RAIZ / 'index.html'
NOME_APP = 'Homologação MultipliqueAi'
ORDEM_JS = ['app/base.js', 'app/componentes.js', 'app/layout.js', 'app/palco.js', 'app/fluxo.js', 'app/comentarios.js',
            'app/caminho.js', 'app/portras.js', 'app/tecnica.js', 'app/inicio.js']
PAGINAS_PRODUTO = ['app', 'entrar', 'convite', 'sem-conexao']
CAMPOS_EXPLICACAO = ['o_que_faz', 'quando_roda', 'o_que_le', 'o_que_grava', 'se_falhar']

# medidas do fluxograma (unidades do SVG); o texto do passo cabe em 3 linhas de 16 caracteres
COL_W, NODE_W, NODE_H, FAIXA_H, ESQ = 196, 168, 80, 116, 14
CARAC_LINHA = 16
CAMADAS = ['fora', 'regras', 'banco', 'avisos', 'tela']
MAX_POR_TRAS = 60
MAX_PASSOS_CAPITULO = 7
# capturas que o navegador mostra na instalação; os arquivos saem de ferramentas/capturas_manifesto.py
CAPTURAS = [{'arquivo': 'captura-computador.jpg', 'tela': (1366, 768), 'escala': 1, 'forma': 'wide', 'aparelho': 'web', 'rotulo': 'A página no computador'},
            {'arquivo': 'captura-celular.jpg', 'tela': (390, 844), 'escala': 2, 'forma': 'narrow', 'aparelho': 'ios', 'rotulo': 'A página no celular'}]
PERFIL_COM_GASTOS = 'coordenacao'  # o perfil Acesso total: só com ele escolhido a página mostra gastos


def carregar():
    m = {nome: json.loads((MODELO / f'{nome}.json').read_text(encoding='utf-8')) for nome in ['produto', 'telas', 'fluxo', 'banco', 'ecossistema', 'identidade', 'usos']}
    comuns = m['telas']['ajudas_comuns']
    m['telas'] = m['telas']['telas']
    ajudas = json.loads((PRODUTO / 'ajudas.json').read_text(encoding='utf-8'))
    # a ajuda "?" que o produto já tem vem do próprio produto; o modelo só escreve a que falta, e 1 vez a que serve a várias telas
    for t in m['telas']:
        for s in t['secoes']:
            s.update(comuns.get(s['id'], {}))
            if 'ajuda' not in s and s['id'] in ajudas:
                a = ajudas[s['id']]
                s['ajuda'] = {'o_que_e': a['oque'], 'como_preencher': a['como'], 'exemplo': a['exemplo']}
    return m


def vista(m, com_gastos):
    """O modelo como a página o mostra, com ou sem a permissão de gastos. No modelo, cada coisa fica escrita 1 vez, com a marca:
    "so_com_gastos" tira o item da vista sem gastos; "com_gastos" traz os valores que só a vista com gastos usa."""
    def andar(v):
        if isinstance(v, list):
            return [andar(x) for x in v if com_gastos or not (isinstance(x, dict) and x.get('so_com_gastos'))]
        if not isinstance(v, dict):
            return v
        d = {k: andar(x) for k, x in v.items() if k not in ('so_com_gastos', 'com_gastos')}
        if com_gastos:
            d.update(v.get('com_gastos', {}))
        return d['texto'] if v.get('so_com_gastos') and set(d) == {'texto'} else d
    r = andar(m)
    # quem apontava para um item que saiu deixa de apontar; a jornada pula o passo que saiu
    fora = {t['nome'] for t in m['banco']['tabelas'] if t.get('so_com_gastos')} if not com_gastos else set()
    pulados = [p['id'] for p in m['fluxo']['passos'] if p.get('so_com_gastos')] if not com_gastos else []
    fl = r['fluxo']
    for p in fl['passos']:
        for k in ('le', 'grava'):
            p[k] = [t for t in p[k] if t not in fora]
    for c in fl['capitulos']:
        c['passos'] = [x for x in c['passos'] if x not in pulados]
    for x in pulados:
        antes = [a for a, b in fl['ligacoes'] if b == x]
        depois = [b for a, b in fl['ligacoes'] if a == x]
        fl['ligacoes'] = [par for par in fl['ligacoes'] if x not in par] + [[a, b] for a in antes for b in depois]
    return r


def validar(m):
    """Devolve a lista de problemas do modelo. Lista vazia: modelo coerente."""
    erros = []
    perfis = {p['id'] for p in m['produto']['perfis']}
    telas = {t['numero']: t for t in m['telas']}
    if len(telas) != len(m['telas']):
        erros.append('número de tela repetido')
    tabelas = {t['nome'] for t in m['banco']['tabelas']}
    if len(tabelas) != len(m['banco']['tabelas']):
        erros.append('tabela repetida no banco')
    grupos = {g['id'] for g in m['banco']['grupos']}
    for t in m['banco']['tabelas']:
        if t['grupo'] not in grupos:
            erros.append(f"tabela {t['nome']}: grupo {t['grupo']} não existe")
        for k in ['para_que', 'campos', 'le', 'grava']:
            if not t.get(k):
                erros.append(f"tabela {t['nome']}: falta {k}")
    for t in m['telas']:
        if not t['perfis']:
            erros.append(f"tela {t['numero']}: nenhum perfil")
        for p in t['perfis']:
            if p not in perfis:
                erros.append(f"tela {t['numero']}: perfil {p} não existe")
        for k in ['nome', 'nome_curto', 'descricao', 'funcionalidades', 'endereco', 'quadro']:
            if not t.get(k):
                erros.append(f"tela {t['numero']}: falta {k}")
        if not t['secoes']:
            erros.append(f"tela {t['numero']}: sem seção com ajuda")
        for s in t['secoes']:
            for k in ['o_que_e', 'como_preencher', 'exemplo']:
                if not s.get('ajuda', {}).get(k):
                    erros.append(f"tela {t['numero']} seção {s['id']}: ajuda sem {k}")
        for e, x in t.get('estado_proprio', {}).items():
            if e not in ('carregando', 'vazio', 'erro', 'sem_permissao') or not x.get('motivo') or not x.get('mostra') or t.get(e):
                erros.append(f"tela {t['numero']}: estado próprio {e} sem motivo, sem prova ou marcado como fora da tela")
        q = t.get('quadro', {})
        if q.get('pagina') not in PAGINAS_PRODUTO or (q.get('pagina') == 'app' and not q.get('hash', '').startswith('#/')):
            erros.append(f"tela {t['numero']}: endereço da tela do produto inválido")
    for p in m['produto']['perfis']:
        if p['tela_inicial'] not in telas or p['id'] not in telas[p['tela_inicial']]['perfis']:
            erros.append(f"perfil {p['id']}: tela inicial fora do perfil")
    contas = {c['email'] for parte in ('base', 'gestao') for c in json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo'][parte]['contas']}
    for conta, p in m['produto']['outras_contas'].items():
        if conta not in contas or p not in perfis:
            erros.append(f'outras contas: {conta} fora do exemplo ou perfil {p} não existe')
    fl = m['fluxo']
    faixas = {f['id'] for f in fl['faixas']}
    for f in fl['faixas']:
        if not f.get('nome') or not f.get('curto'):
            erros.append(f"faixa {f['id']}: falta o nome ou o nome curto")
    ids = [p['id'] for p in fl['passos']]
    if len(set(ids)) != len(ids):
        erros.append('passo repetido')
    posicoes = set()
    for p in fl['passos']:
        if p['faixa'] not in faixas:
            erros.append(f"passo {p['id']}: faixa {p['faixa']} não existe")
        if p['tipo'] not in fl['tipos']:
            erros.append(f"passo {p['id']}: tipo {p['tipo']} não existe")
        pos = (p['faixa'], p['col'])
        if pos in posicoes:
            erros.append(f"passo {p['id']}: posição repetida {pos}")
        posicoes.add(pos)
        if p['tela'] is not None:
            if p['tela'] not in telas:
                erros.append(f"passo {p['id']}: tela {p['tela']} não existe")
        else:
            exp = p.get('explicacao') or {}
            for k in CAMPOS_EXPLICACAO:
                if not str(exp.get(k, '')).strip():
                    erros.append(f"passo {p['id']}: explicação sem {k}")
        for t in p['le'] + p['grava']:
            if t not in tabelas:
                erros.append(f"passo {p['id']}: tabela {t} não existe")
        if len(quebrar(p['nome'])) > 3:
            erros.append(f"passo {p['id']}: nome não cabe em 3 linhas")
        if re.match(r'^[A-Za-z]\d', p['nome']):
            erros.append(f"passo {p['id']}: código no nome")
        if not p.get('perfis') or set(p['perfis']) - perfis or p.get('perfil', p['perfis'][0]) not in p['perfis']:
            erros.append(f"passo {p['id']}: perfil ausente ou inválido")
    for n in telas:
        if not any(p['tela'] == n for p in fl['passos']):
            erros.append(f'tela {n}: nenhum passo do fluxo')
    # capítulos da jornada e o "por trás" de cada passo (5 camadas, texto curto para o cliente)
    camadas = [c['id'] for c in fl.get('camadas', [])]
    if camadas != CAMADAS:
        erros.append(f'camadas fora da ordem {CAMADAS}: {camadas}')
    pintadas = [fx for c in fl.get('camadas', []) for fx in c['faixas']]
    if sorted(pintadas) != sorted(faixas):
        erros.append('camadas: toda faixa do mapa pertence a 1 camada, uma vez só')
    caps = {c['id'] for c in fl.get('capitulos', [])}
    nos_caps = [x for c in fl.get('capitulos', []) for x in c['passos']]
    if sorted(nos_caps) != sorted(ids):
        erros.append('capítulos: todo passo entra em 1 capítulo, uma vez só')
    for c in fl.get('capitulos', []):
        if len(c['passos']) > MAX_PASSOS_CAPITULO:
            erros.append(f"capítulo {c['id']}: mais de {MAX_PASSOS_CAPITULO} passos; divida")
    for p in fl['passos']:
        if p.get('capitulo') not in caps:
            erros.append(f"passo {p['id']}: sem capítulo")
        pt = p.get('por_tras') or {}
        if set(pt) - set(CAMADAS):
            erros.append(f"passo {p['id']}: camada desconhecida em por_tras")
        if not [k for k in pt if k != 'tela']:
            erros.append(f"passo {p['id']}: por_tras sem camada além de Tela")
        for k, t in pt.items():
            if not t.strip() or len(t) > MAX_POR_TRAS:
                erros.append(f"passo {p['id']}: por_tras.{k} vazio ou com mais de {MAX_POR_TRAS} caracteres")
        if p['tela'] is None and p.get('percebe_em') not in telas:
            erros.append(f"passo {p['id']}: sem tela onde a pessoa percebe o resultado")
    vistas = set()
    for a, b in fl['ligacoes']:
        if a not in ids or b not in ids:
            erros.append(f'ligação {a} -> {b}: passo inexistente')
        if (a, b) in vistas:
            erros.append(f'ligação {a} -> {b} repetida')
        vistas.add((a, b))
    eco = m['ecossistema']
    servicos = {s['id'] for s in eco['servicos']}
    for a, b in eco['ligacoes']:
        if a not in servicos or b not in servicos:
            erros.append(f'ecossistema: ligação {a} -> {b} sem serviço')
    usos = m['usos']
    for c in usos['cadastros']:
        if c['tela'] not in telas:
            erros.append(f"usos: {c['titulo']}: tela {c['tela']} não existe")
        for x in c['campos']:
            if not x.get('campo') or not x.get('uso') or x.get('situacao') not in usos['situacoes_campo']:
                erros.append(f"usos: {c['titulo']}: campo sem uso escrito ou com situação desconhecida: {x.get('campo')}")
    for c in usos['calculos']:
        if c['tela'] not in telas or not c.get('conta') or not c.get('origem') or c.get('situacao') not in usos['situacoes_calculo']:
            erros.append(f"usos: cálculo incompleto: {c.get('nome')}")
    return erros


def validar_origem(pasta=PRODUTO):
    """O código das telas é o que ferramentas/embutir_web.mjs gravou: ninguém o mudou à mão."""
    origem = json.loads((pasta / 'origem.json').read_text(encoding='utf-8'))
    return [f'produto/{nome} difere de origem.json; rode ferramentas/embutir_web.mjs' for nome, soma in origem['arquivos'].items()
            if hashlib.sha256((pasta / nome).read_bytes()).hexdigest() != soma]


def bloco_identidade(css):
    """Lê o bloco "Identidade" de src/estilo.css: {tema: {variável: valor}}."""
    ini, fim = css.index('/* ===== Identidade: início'), css.index('/* ===== Identidade: fim')
    bloco = css[ini:fim]
    temas = {}
    for nome, corpo in re.findall(r'(:root|\[data-tema="escuro"\])\s*\{([^}]*)\}', bloco):
        temas['claro' if nome == ':root' else 'escuro'] = dict(re.findall(r'(--[\w-]+):\s*([^;]+);', corpo))
    return temas, css[:ini] + css[fim:]


def validar_identidade(ident, css):
    """O bloco do CSS e modelo/identidade.json têm os mesmos valores; nenhuma cor fica fora do bloco."""
    erros = []
    temas, fora = bloco_identidade(css)
    for c in ident['cores']:
        for tema in ('claro', 'escuro'):
            if temas.get(tema, {}).get(c['var']) != c[tema]:
                erros.append(f"identidade: {c['var']} ({tema}) difere entre estilo.css e identidade.json")
    for c in ident['comuns']:
        if temas.get('claro', {}).get(c['var']) != c['valor']:
            erros.append(f"identidade: {c['var']} difere entre estilo.css e identidade.json")
    soltas = re.findall(r'#[0-9A-Fa-f]{3,8}\b|rgba?\(', fora)
    if soltas:
        erros.append(f'identidade: cor escrita fora do bloco no estilo.css: {soltas[:5]}')
    return erros


def esc(s):
    return html.escape(str(s), quote=True)


def quebrar(texto, n=CARAC_LINHA):
    linhas, atual = [], ''
    for palavra in texto.split():
        if atual and len(atual) + 1 + len(palavra) > n:
            linhas.append(atual)
            atual = palavra
        else:
            atual = f'{atual} {palavra}'.strip()
    if atual:
        linhas.append(atual)
    return linhas


def gerar_svg(m):
    fl = m['fluxo']
    faixa_i = {f['id']: i for i, f in enumerate(fl['faixas'])}
    ncols = max(p['col'] for p in fl['passos']) + 1
    largura = ESQ * 2 + ncols * COL_W
    altura = len(fl['faixas']) * FAIXA_H
    geo = {}
    for p in fl['passos']:
        x = ESQ + p['col'] * COL_W + (COL_W - NODE_W) / 2
        y = faixa_i[p['faixa']] * FAIXA_H + (FAIXA_H - NODE_H) / 2
        geo[p['id']] = (x, y, p['col'], faixa_i[p['faixa']])
    partes = [f'<svg id="fluxo-svg" class="fluxo-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}" '
              f'data-largura="{largura}" data-altura="{altura}" data-faixa="{FAIXA_H}" data-col="{COL_W}" data-esq="{ESQ}" role="group" aria-label="Fluxograma do sistema">']
    camada_da_faixa = {fx: c['id'] for c in fl['camadas'] for fx in c['faixas']}
    for i, f in enumerate(fl['faixas']):
        partes.append(f'<rect class="faixa faixa-{i % 2} camada-{camada_da_faixa[f["id"]]}" x="0" y="{i * FAIXA_H}" width="{largura}" height="{FAIXA_H}"/>')
    partes.append('<g class="ligacoes">')
    for a, b in fl['ligacoes']:
        ax, ay, ac, af = geo[a]
        bx, by, bc, bf = geo[b]
        if bc > ac:
            sx, sy, ex, ey = ax + NODE_W, ay + NODE_H / 2, bx, by + NODE_H / 2
            dx = max(36, (ex - sx) * 0.5)
            d = f'M{sx:.0f},{sy:.0f} C{sx + dx:.0f},{sy:.0f} {ex - dx:.0f},{ey:.0f} {ex:.0f},{ey:.0f}'
        elif bc == ac:
            cx = ax + NODE_W / 2
            if bf > af:
                d = f'M{cx:.0f},{ay + NODE_H:.0f} L{cx:.0f},{by:.0f}'
            else:
                d = f'M{cx:.0f},{ay:.0f} L{cx:.0f},{by + NODE_H:.0f}'
        else:
            sx, sy, ex, ey = ax + NODE_W / 2, ay, bx + NODE_W / 2, by
            topo = max(4, min(sy, ey) - 30)
            d = f'M{sx:.0f},{sy:.0f} C{sx:.0f},{topo:.0f} {ex:.0f},{topo:.0f} {ex:.0f},{ey:.0f}'
        partes.append(f'<path class="ligacao" data-de="{a}" data-para="{b}" d="{d}"/>')
    partes.append('</g><g class="passos">')
    telas = {t['numero']: t for t in m['telas']}
    for p in fl['passos']:
        x, y, _, _ = geo[p['id']]
        tipo = fl['tipos'][p['tipo']]
        tela = telas.get(p['tela'])
        rotulo = f"Passo {p['nome']}, {tipo}" + (f", tela {tela['numero']} {tela['nome']}" if tela else '')
        linhas = quebrar(p['nome'])
        cx, cy = x + NODE_W / 2, y + NODE_H / 2
        partes.append(f'<g class="passo tipo-{p["tipo"]}" data-id="{p["id"]}" data-cx="{cx:.0f}" data-cy="{cy:.0f}" data-topo="{y:.0f}" '
                      f'transform="translate({x:.0f} {y:.0f})" tabindex="0" role="button" aria-label="{esc(rotulo)}"><title>{esc(p["nome"])}</title>')
        partes.append(f'<rect class="caixa" width="{NODE_W}" height="{NODE_H}" rx="9"/>')
        partes.append(f'<text class="tipo" x="10" y="19">{esc(tipo.upper())}</text>')
        if tela:
            partes.append(f'<text class="tag-tela" x="{NODE_W - 10}" y="19" text-anchor="end">Tela {tela["numero"]}</text>')
        for k, linha in enumerate(linhas):
            partes.append(f'<text class="nome" x="10" y="{40 + k * 16}">{esc(linha)}</text>')
        partes.append('</g>')
    partes.append('</g>')
    partes.append('<g id="voce-esta-aqui" class="voce-esta-aqui" aria-hidden="true"><rect x="-62" y="-30" width="124" height="22" rx="11"/>'
                  '<text x="0" y="-14.5" text-anchor="middle">Você está aqui</text><path d="M-6,-8 L6,-8 L0,-1 z"/></g>')
    partes.append('</svg>')
    faixas_html = ''.join(f'<div class="faixa-rotulo camada-{camada_da_faixa[f["id"]]}" title="{esc(f["nome"])}"><span class="faixa-longo">{esc(f["nome"])}</span>'
                          f'<span class="faixa-curto">{esc(f["curto"])}</span></div>' for f in fl['faixas'])
    return ''.join(partes), faixas_html


def json_seguro(obj):
    # "<" vira \\u003c: nenhum texto do modelo fecha o <script> nem abre comentário
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def sem_quebra(texto):
    # hífen que não quebra (U+2011): "e-mail" nunca fica partido em 2 linhas
    return re.sub(r'\b([Ee])-mail', '\\1\u2011mail', texto)


def contas_sem_gastos(prod):
    """Contas do exemplo que andam pelas telas do Acesso total sem a permissão de gastos, lidas do próprio exemplo."""
    ex = json.loads((PRODUTO / 'dados.json').read_text(encoding='utf-8'))['exemplo']
    perfis = {p['id']: p for p in ex['gestao']['perfis'] + ex['gestao']['perfis_solo']}
    com = {x['conta'] for x in ex['base']['membros'] if x['perfil']['tipo'] == 'acesso_total'}
    com |= {x['conta'] for x in ex['gestao']['membros'] + ex['gestao']['membros_solo'] if perfis.get(x['perfil_id'], {}).get('financeiro')}
    return [c for c, p in prod['outras_contas'].items() if p == PERFIL_COM_GASTOS and c not in com]


def resumo(texto):
    return "'sha256-" + base64.b64encode(hashlib.sha256(texto.encode('utf-8')).digest()).decode('ascii') + "'"


def politica(estilos, codigos, url_comentarios):
    """CSP: só roda o código e o estilo desta página (por hash). A única saída para a rede é o envio de comentário."""
    host = re.match(r'https://[^/]+', url_comentarios).group(0)
    return '; '.join(["default-src 'none'", 'script-src ' + ' '.join(map(resumo, codigos)), 'style-src ' + ' '.join(map(resumo, estilos)),
                      'style-src-elem ' + ' '.join(map(resumo, estilos)), "style-src-attr 'unsafe-inline'", "img-src 'self' data: blob:", 'font-src data:',
                      f"connect-src 'self' {host}", "frame-src 'self'", "manifest-src 'self'", "worker-src 'self'", "base-uri 'none'", "form-action 'none'"])


def montar():
    inteiro = carregar()
    sem, m = vista(inteiro, False), vista(inteiro, True)
    css = (SRC / 'estilo.css').read_text(encoding='utf-8')
    erros = list(dict.fromkeys(validar(m) + validar(sem))) + validar_identidade(m['identidade'], css) + validar_origem()
    if erros:
        for e in erros:
            print('ERRO no modelo:', e, file=sys.stderr)
        return 1
    prod = m['produto']
    svg, faixas = gerar_svg(sem)
    # os nomes das funções do banco ficam no modelo, para ferramentas/conferir_banco.py; a página não os mostra
    # estado com forma própria: a página recebe só o motivo; o seletor da prova fica em ferramentas/conferir.py
    def para_pagina(v):
        fluxo = {**v['fluxo'], 'passos': [{k: x for k, x in p.items() if k != 'funcoes'} for p in v['fluxo']['passos']]}
        telas = [{**t, 'estado_proprio': {e: x['motivo'] for e, x in t['estado_proprio'].items()}} if 'estado_proprio' in t else t for t in v['telas']]
        produto = {**v['produto'], 'perfil_com_gastos': PERFIL_COM_GASTOS, 'contas_sem_gastos': contas_sem_gastos(v['produto'])}
        return {'produto': produto, 'telas': telas, 'fluxo': fluxo, 'banco': v['banco'], 'ecossistema': v['ecossistema'], 'identidade': v['identidade'], 'usos': v['usos']}
    modelo_js, com = para_pagina(sem), para_pagina(m)
    # a 2ª vista leva só o que muda em cada parte, e o mapa dela
    modelo_gastos = {k: {c: x for c, x in v.items() if x != modelo_js[k][c]} if isinstance(v, dict) else v for k, v in com.items() if v != modelo_js[k]}
    modelo_gastos['mapa'] = gerar_svg(m)[0]

    def uri(caminho, tipo):
        return f'data:{tipo};base64,' + base64.b64encode(caminho.read_bytes()).decode('ascii')
    # símbolo e fonte embutidos: a página abre igual por arquivo local e pela internet
    for nome in sorted(set(re.findall(r'url\("marca/([\w-]+\.svg)"\)', css))):
        css = css.replace(f'url("marca/{nome}")', f'url("{uri(RAIZ / "marca" / nome, "image/svg+xml")}")')
    textos = {
        '{{CSS_FONTE}}': (SRC / 'fonte.css').read_text(encoding='utf-8').strip().replace('url("fonts/Geist-Variable.woff2")', f'url("{uri(RAIZ / "fonts" / "Geist-Variable.woff2", "font/woff2")}")'),
        '{{CSS}}': css.strip(), '{{PRODUTO_CSS}}': (PRODUTO / 'tela.css').read_text(encoding='utf-8').strip(),
        '{{JS_CABECA}}': (SRC / 'cabeca.js').read_text(encoding='utf-8').strip(), '{{JS_PE}}': (SRC / 'pe.js').read_text(encoding='utf-8').strip(),
        '{{JS}}': '\n'.join((SRC / f).read_text(encoding='utf-8') for f in ORDEM_JS).strip(), '{{PRODUTO_JS}}': (PRODUTO / 'tela.js').read_text(encoding='utf-8').strip(),
        '{{MODELO}}': sem_quebra(json_seguro(modelo_js)), '{{MODELO_GASTOS}}': sem_quebra(json_seguro(modelo_gastos)), '{{PRODUTO_DADOS}}': json_seguro(json.loads((PRODUTO / 'dados.json').read_text(encoding='utf-8'))),
    }
    for k in ['{{JS_CABECA}}', '{{JS_PE}}', '{{JS}}', '{{PRODUTO_JS}}']:
        if re.search(r'</script|<!--', textos[k], re.I):
            print(f'ERRO: {k} tem "</script" ou "<!--"', file=sys.stderr)
            return 1
    trocas = {
        '{{CSP}}': politica([textos[k] for k in ('{{CSS_FONTE}}', '{{CSS}}', '{{PRODUTO_CSS}}')],
                            [textos[k] for k in ('{{JS_CABECA}}', '{{JS_PE}}', '{{JS}}', '{{PRODUTO_JS}}')], prod['comentarios']['url']),
        '{{NOME}}': esc(prod['nome']), '{{NOME_APP}}': esc(NOME_APP), '{{VERSAO}}': esc(prod['versao']), '{{DATA}}': esc(prod['data']),
        '{{AVISO}}': esc(prod['aviso_ficticio']), '{{JORNADA}}': esc(prod['jornada']),
        '{{OPCOES_PERFIL}}': ''.join(f'<option value="{p["id"]}">{esc(p["nome"])}</option>' for p in prod['perfis']),
        '{{SVG}}': svg, '{{FAIXAS}}': faixas, '{{FAVICON}}': uri(RAIZ / 'marca' / 'favicon.svg', 'image/svg+xml'),
        '{{COR_FUNDO}}': cor(m, '--fundo'),
    }
    pagina = (SRC / 'pagina.html').read_text(encoding='utf-8')
    faltam = set(re.findall(r'\{\{[A-Z_]+\}\}', pagina)) ^ (set(trocas) | set(textos))
    if faltam:
        print('ERRO: marcador sem troca:', sorted(faltam), file=sys.stderr)
        return 1
    pagina = re.sub(r'\{\{[A-Z_]+\}\}', lambda x: {**trocas, **textos}[x.group(0)], pagina)
    gravar(SAIDA, pagina)
    gravar(RAIZ / 'manifest.webmanifest', json.dumps(manifesto(m), ensure_ascii=False, indent=1) + '\n')
    gravar(RAIZ / 'sw.js', (SRC / 'sw.js').read_text(encoding='utf-8').replace('{{RESUMO}}', hashlib.sha256(pagina.encode('utf-8')).hexdigest()[:12]))
    fl = m['fluxo']
    print(f'index.html gerado: {SAIDA.stat().st_size:,} bytes'.replace(',', '.'))
    print(f'telas {len(m["telas"])}, passos {len(fl["passos"])}, ligações {len(fl["ligacoes"])}, tabelas {len(m["banco"]["tabelas"])}, capítulos {len(fl["capitulos"])}')
    return 0


def gravar(caminho, texto):
    caminho.write_text(texto, encoding='utf-8', newline='\n')


def cor(m, var):
    return next(c['claro'] for c in m['identidade']['cores'] if c['var'] == var)


def manifesto(m):
    icone = [{'src': f'icones/icone-{n}.png', 'sizes': f'{n}x{n}', 'type': 'image/png', 'purpose': 'any'} for n in (192, 512)]
    return {'id': './', 'name': NOME_APP, 'short_name': 'Homologação', 'description': 'Página de homologação, com dados fictícios.', 'lang': 'pt-BR', 'dir': 'ltr',
            'start_url': './', 'scope': './', 'display': 'standalone', 'orientation': 'any', 'background_color': cor(m, '--fundo'), 'theme_color': cor(m, '--fundo'),
            'icons': icone + [{'src': 'icones/icone-adaptavel-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}],
            'screenshots': [{'src': f"icones/{c['arquivo']}", 'sizes': '%dx%d' % tuple(x * c['escala'] for x in c['tela']), 'type': 'image/jpeg',
                             'form_factor': c['forma'], 'label': c['rotulo']} for c in CAPTURAS]}


if __name__ == '__main__':
    sys.exit(montar())
