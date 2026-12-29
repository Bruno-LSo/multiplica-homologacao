# testes/test_identidade.py
# Identidade própria num lugar só (modelo/identidade.json e o bloco "Identidade" de src/estilo.css), contraste dos pares,
# fonte única (Geist) e a HoldUp só na linha de autoria.
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import montar  # noqa: E402

IDENT = json.loads((RAIZ / 'modelo' / 'identidade.json').read_text(encoding='utf-8'))
CSS = (RAIZ / 'src' / 'estilo.css').read_text(encoding='utf-8')
CORES = {c['var']: c for c in IDENT['cores']}


def setup_module():
    subprocess.run([sys.executable, str(RAIZ / 'montar.py')], check=True, capture_output=True)


# ---------- contraste (WCAG 2): luminância relativa; cor com transparência é composta sobre o fundo dado
def rgb(valor, base=None):
    v = valor.strip()
    if v.startswith('#'):
        return [int(v[i:i + 2], 16) for i in (1, 3, 5)]
    m = re.fullmatch(r'rgb\((\d+) (\d+) (\d+) / ([\d.]+)\)', v)
    r, g, b, a = int(m[1]), int(m[2]), int(m[3]), float(m[4])
    fundo = rgb(base)
    return [round(a * x + (1 - a) * y) for x, y in zip((r, g, b), fundo)]


def lum(c):
    f = [x / 255 for x in c]
    f = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in f]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


def razao(frente, fundo, tema):
    # a mesa e o vidro ficam sobre o fundo da página; o resto, sobre a superfície
    base = CORES['--fundo' if fundo in ('--mesa', '--vidro') else '--superficie'][tema]
    fu = rgb(CORES[fundo][tema], base)
    fr = rgb(CORES[frente][tema])
    a, b = sorted((lum(fr), lum(fu)), reverse=True)
    return (a + 0.05) / (b + 0.05)


ESTADOS = ['info', 'alerta', 'erro', 'bom']
CAMADAS = ['fora', 'regras', 'banco', 'avisos', 'tela']
# (frente, fundo, mínimo, uso)
PARES = ([('--texto', f, 4.5, 'texto') for f in ['--fundo', '--superficie', '--superficie-2', '--mesa', '--vidro']]
         + [('--texto-suave', f, 4.5, 'texto suave') for f in ['--fundo', '--superficie', '--superficie-2', '--mesa', '--vidro']]
         + [('--primario-texto', '--primario', 4.5, 'botão principal'), ('--acento', '--superficie', 4.5, 'link e passo atual'),
            ('--acento', '--fundo', 4.5, 'link'), ('--acento', '--acento-suave', 4.5, 'item ativo')]
         + [(f'--{e}', f'--{e}-fundo', 4.5, 'estado no próprio fundo') for e in ESTADOS]
         + [(f'--{e}', '--superficie', 4.5, 'estado sobre a superfície') for e in ESTADOS]
         + [(f'--cam-{c}', f'--cam-{c}-f', 4.5, 'camada no próprio fundo') for c in CAMADAS]
         + [('--borda-controle', f, 3, 'borda de controle') for f in ['--superficie', '--fundo', '--superficie-2']]
         + [('--texto-suave', '--superficie', 3, 'ícone')])


def test_bloco_do_css_igual_ao_json_e_nenhuma_cor_fora():
    assert montar.validar_identidade(IDENT, CSS) == []
    fora = montar.bloco_identidade(CSS)[1]
    assert re.findall(r'#[0-9A-Fa-f]{3,8}\b|rgba?\(', fora) == []


def test_nenhuma_cor_escrita_no_codigo():
    for arq in sorted((RAIZ / 'src').rglob('*.js')):
        t = arq.read_text(encoding='utf-8')
        assert re.findall(r"['\"`]#[0-9A-Fa-f]{3,8}['\"`]|rgba?\(\d", t) == [], arq.name


def test_contraste_dos_pares(capsys):
    linhas, falhas = [], []
    for frente, fundo, minimo, uso in PARES:
        for tema in ('claro', 'escuro'):
            r = razao(frente, fundo, tema)
            linhas.append(f'| {uso} | `{frente}` sobre `{fundo}` | {tema} | {r:.2f} | {minimo:g} |'.replace('.', ','))
            if r < minimo:
                falhas.append((frente, fundo, tema, round(r, 2)))
    with capsys.disabled():
        print('\n| Uso | Par | Tema | Contraste | Mínimo |\n|---|---|---|---|---|\n' + '\n'.join(linhas))
    assert falhas == []


def test_fonte_unica():
    assert sorted(p.name for p in (RAIZ / 'fonts').glob('*.woff2')) == ['Geist-Variable.woff2']
    assert (RAIZ / 'fonts' / 'LICENCA-Geist-OFL.txt').is_file()
    fonte = (RAIZ / 'src' / 'fonte.css').read_text(encoding='utf-8')
    assert set(re.findall(r'font-family:\s*"([^"]+)"', fonte)) == {'Geist'}
    # fora do bloco da identidade, a fonte vem sempre da variável
    assert set(re.findall(r'font-family:\s*([^;]+);', montar.bloco_identidade(CSS)[1])) == {'var(--fonte)'}


def test_nada_da_identidade_do_molde():
    t = (RAIZ / 'index.html').read_text(encoding='utf-8')
    assert not re.search(r'ibm plex|per[ií]cia|\bsora\b', t, re.I)


def test_nenhum_arquivo_da_holdup():
    achados = [p for p in RAIZ.rglob('*') if 'holdup' in p.name.lower() and '.git' not in p.parts and 'capturas' not in p.parts]
    assert achados == []


def test_holdup_so_na_linha_de_autoria():
    t = (RAIZ / 'index.html').read_text(encoding='utf-8')
    # no arquivo, o nome aparece 1 vez: no modelo, como assinatura; a tela mostra essa linha só no fim de "Mais"
    assert t.count('HoldUp') == 1 and '"assinatura":"Desenvolvido pela HoldUp"' in t
    js = '\n'.join((RAIZ / 'src' / f).read_text(encoding='utf-8') for f in montar.ORDEM_JS)
    usos = re.findall(r'P\.assinatura', js)
    assert len(usos) == 1
    assert 'holdup' not in js.lower()


def test_visual_do_produto_descrito_uma_vez():
    R = IDENT['produto']
    assert [m['altura'] for m in R['material']] == ['Superfície', 'Elevada', 'Janela']
    assert R['miolo'] and R['efeitos_regras'] and R['efeitos']
    # a aba lê do modelo: nenhuma frase do bloco está escrita no código
    codigo = (RAIZ / 'src' / 'app' / 'tecnica.js').read_text(encoding='utf-8')
    frases = R['material_regras'] + R['miolo'] + R['efeitos_regras'] + [e for e, _ in R['efeitos']]
    assert [f for f in frases if f in codigo] == []


def test_vidro_so_dentro_da_moldura():
    # a página mantém a identidade dela: nada do material do produto no estilo da página
    assert not re.search(r'fundo-vivo|--letra\b', CSS)


def test_molduras_neutras():
    # a moldura do aparelho usa a cor neutra, nunca o acento
    regras = re.findall(r'\.moldura-(?:ios|android|web)[^{]*\{([^}]*)\}', CSS)
    assert regras and not any('--acento' in r for r in regras)
