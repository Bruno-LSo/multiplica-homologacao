# testes/test_pagina.py
# A página montada: idêntica em 2 montagens, sem segredo, sem dado real, sem fornecedor de modelo de linguagem,
# com política de segurança, manifesto e service worker coerentes, e com peso dentro do limite.
import base64
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDAS = ['index.html', 'manifest.webmanifest', 'sw.js']
CHAVE_PUBLICA = 'sb_publishable_dMmZhOFIXPisrk3ZR1Oe8Q_8keefwSW'
SERVICO = 'https://jhfqcuabjbcxxftuqnpi.supabase.co'


def montar_1_vez():
    subprocess.run([sys.executable, str(RAIZ / 'montar.py')], check=True, capture_output=True)
    return {n: hashlib.sha256((RAIZ / n).read_bytes()).hexdigest() for n in SAIDAS}


def setup_module():
    montar_1_vez()


def texto():
    return (RAIZ / 'index.html').read_text(encoding='utf-8')


def sem_dados_embutidos(t):
    # fonte e símbolo vão em base64; um trecho de base64 pode parecer token por acaso. O SVG é decodificado e conferido; a fonte é binária.
    svgs = [base64.b64decode(x).decode('utf-8') for x in re.findall(r'data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)', t)]
    return re.sub(r'data:(?:font/woff2|image/svg\+xml);base64,[A-Za-z0-9+/=]+', 'data:embutido', t) + '\n'.join(svgs)


def test_montar_2_vezes_da_arquivos_identicos():
    assert montar_1_vez() == montar_1_vez()


def test_sem_segredo_e_so_a_chave_publica():
    t = sem_dados_embutidos(texto())
    assert 'data:embutido' in t
    for padrao in [r'eyJ[A-Za-z0-9_-]{10,}', r'sk-ant-', r'sk-[A-Za-z0-9]{20}', r'ghp_', r'AIza', r'AKIA', r'PWD=', r'service_role']:
        assert not re.search(padrao, t), padrao
    assert re.findall(r'sb_(?:publishable|secret)_[A-Za-z0-9_-]+', t) == [CHAVE_PUBLICA]


def test_todo_email_e_ficticio():
    t = sem_dados_embutidos(texto())
    emails = set(re.findall(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', t))
    assert emails, 'nenhum e-mail de exemplo achado: a busca não funcionou'
    reais = {e for e in emails if not re.search(r'(^|[.@])example(\.(com|org|net|br))*$', e.lower())}
    assert not reais, reais


def test_nome_trocado_nao_volta_em_nenhuma_grafia():
    # com espaço, hífen, ponto ou sublinhado: no texto, no link, no e-mail e na rede social
    t = sem_dados_embutidos(texto())
    assert re.search(r'caio.prata', t, re.I)
    assert not re.findall(r'paula[ ._-]souza|caio[ ._-]prado|jo[aã]o[ ._-]mendes', t, re.I)


def test_sem_sobrenome_de_revisor_sem_partido_e_sem_caminho_local():
    t = sem_dados_embutidos(texto())
    for nome in ['Marchese', 'Bruno Lima', 'Bruno Souza', 'Bruno de', 'Vinicius de', 'Priscilla de']:
        assert nome.lower() not in t.lower(), nome
    # sigla de partido registrado: só em maiúsculas e como palavra inteira. O código de país do telefone (PL, Polônia; PT, Portugal) não conta
    t = re.sub(r'"iso2":"[A-Z]{2}"', '', t)
    siglas = 'MDB PDT PT PCdoB PSB PSDB AGIR MOBILIZA CIDADANIA PV AVANTE PP PSTU PCB PRTB DC PCO PODE REPUBLICANOS PSOL PL PSD SOLIDARIEDADE NOVO REDE PMB UP PRD'.split()
    achadas = {s for s in siglas if re.search(rf'(?<![\w.$]){s}(?![\w(.$])', t)}
    assert not achadas, {s: re.search(rf'.{{30}}(?<![\w.$]){s}(?![\w(.$]).{{30}}', t).group(0) for s in achadas if re.search(rf'.{{30}}(?<![\w.$]){s}(?![\w(.$]).{{30}}', t)}
    assert not re.search(r'[A-Z]:[\\/](?:Repositorios|Claude|Users|CREASP)|/Users/|/home/|file:///', t)


def test_sem_fornecedor_de_modelo_de_linguagem():
    assert not re.search(r'\b(?:claude|anthropic|openai|chatgpt|gemini|copilot)\b', texto(), re.I)


def test_enderecos_de_fora():
    # a página só chama o serviço de comentários; os outros endereços são de exemplo, de link ou de padrão (w3.org)
    enderecos = set(re.findall(r'https?://([\w.-]+)', sem_dados_embutidos(texto())))
    print(sorted(enderecos))
    assert 'multiplica.app.br' not in enderecos and not any('workers.dev' in e for e in enderecos)
    assert {e for e in enderecos if 'supabase' in e} == {SERVICO.split('//')[1]}


def test_noindex_versao_e_data():
    t = texto()
    prod = json.loads((RAIZ / 'modelo' / 'produto.json').read_text(encoding='utf-8'))
    assert re.search(r'<meta name="robots" content="noindex', t)
    assert prod['versao'] == '1.8' and re.fullmatch(r'\d{2}/\d{2}/\d{4}', prod['data'])
    assert prod['data'] in t


def test_e_mail_nunca_quebra_no_hifen():
    modelo = re.search(r'<script type="application/json" id="modelo">(.*?)</script>', texto(), re.S).group(1)
    assert len(re.findall('[Ee]\u2011mail', modelo)) > 10 and not re.search(r'\b[Ee]-mail', modelo)


def test_peso_sem_fontes_ate_2_mb():
    sem_fontes = re.sub(r'data:font/woff2;base64,[A-Za-z0-9+/=]+', '', texto())
    assert len(sem_fontes.encode('utf-8')) <= 2 * 1024 * 1024


# ---------- política de segurança
def politica():
    m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', texto())
    regras = [r.strip().split(' ') for r in m.group(1).replace('&#x27;', "'").split(';')]
    return {r[0]: r[1:] for r in regras}


def test_politica_so_deixa_rodar_o_codigo_da_pagina():
    p = politica()
    assert p['default-src'] == ["'none'"] and p['base-uri'] == ["'none'"] and p['form-action'] == ["'none'"]
    assert p['connect-src'] == ["'self'", SERVICO]
    assert not {"'unsafe-inline'", "'unsafe-eval'", '*', 'https:'} & set(p['script-src'])
    t = texto()
    blocos = [c for a, c in re.findall(r'<script\b([^>]*)>(.*?)</script>', t, re.S) if 'application/json' not in a]
    somas = {"'sha256-" + base64.b64encode(hashlib.sha256(c.encode('utf-8')).digest()).decode() + "'" for c in blocos}
    assert len(blocos) == 4 and somas == set(p['script-src'])
    assert not re.search(r'<script[^>]+src=|<link[^>]+href="https?:|\son(?:click|load|error)="', t)


# ---------- aplicativo instalável
def test_manifesto():
    m = json.loads((RAIZ / 'manifest.webmanifest').read_text(encoding='utf-8'))
    assert m['name'] == 'Homologação MultipliqueAi' and m['display'] == 'standalone'
    assert (m['id'], m['start_url'], m['scope']) == ('./', './', './')
    assert {(i['sizes'], i['purpose']) for i in m['icons']} == {('192x192', 'any'), ('512x512', 'any'), ('512x512', 'maskable')}
    for i in m['icons']:
        cabeca = (RAIZ / i['src']).read_bytes()[:24]
        assert cabeca[:8] == b'\x89PNG\r\n\x1a\n' and '%dx%d' % struct.unpack('>II', cabeca[16:24]) == i['sizes'], i


def test_capturas_do_manifesto():
    from PIL import Image
    capturas = json.loads((RAIZ / 'manifest.webmanifest').read_text(encoding='utf-8'))['screenshots']
    assert {c['form_factor'] for c in capturas} == {'wide', 'narrow'} and all(c['label'] for c in capturas)
    for c in capturas:
        with Image.open(RAIZ / c['src']) as im:
            assert im.format == 'JPEG' and '%dx%d' % im.size == c['sizes'], c
        assert (RAIZ / c['src']).stat().st_size < 300 * 1024, c


def test_service_worker_guarda_so_a_casca():
    sw = (RAIZ / 'sw.js').read_text(encoding='utf-8')
    resumo = hashlib.sha256((RAIZ / 'index.html').read_bytes()).hexdigest()[:12]
    assert resumo in sw and '{{' not in sw
    assert 'http' not in re.sub(r'//.*', '', sw), 'o service worker não cita endereço de fora'
    pagina = re.search(r"const PAGINA = '([^']+)'", sw).group(1)
    lista = re.search(r'const CASCA = \[PAGINA, ([^\]]+)\]', sw).group(1)
    arquivos = [pagina] + re.findall(r"'([^']+)'", lista)
    assert len(arquivos) == 6, arquivos
    for a in arquivos:
        assert a == './' or (RAIZ / a).is_file(), a
