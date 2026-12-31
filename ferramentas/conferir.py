# ferramentas/conferir.py
# Provas no navegador real (Chromium do Playwright), com 1 navegador só. Rodar pelo ferramentas/na_vez.ps1.
# Uso: py -3.12 ferramentas/conferir.py parte[:filtro] ...   Partes: pagina, telas, perfis, estados, janelas, homologar,
#      comentarios, navegacao, caminho, aplicativo, novidades, mudancas, mudancas14, mudancas15, mudancas16, mudancas17, mudancas18, mudancas20, mudancas21, mudancas22, entrada
#      (o mapa é provado por testes/test_mapa_zoom.py). O filtro escolhe um pedaço (ex.: pagina:390x844, perfis:lideranca, telas:ios, estados:1-10,
#      janelas:390/mapa,guia, janelas:390/fechar). Prova longa roda em pedaços: o "timeout" do Git Bash mata o navegador com o código 143.
# Resultado na tela e em capturas/conferencia.json; capturas em capturas/finais.
# O serviço de comentários é sempre simulado: nenhum pedido sai para a rede. Pedido para fora da página é falha.
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from olhar import CHAVE, ORIGEM, aguardar, esperar_tela, servir  # noqa: E402
from servidor import abrir as abrir_servidor  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CAPTURAS = RAIZ / 'capturas'
FINAIS = CAPTURAS / 'finais'
CHAVE_COM = 'multiplica-homologacao-comentarios-v1'
PRODUTO = json.loads((RAIZ / 'modelo' / 'produto.json').read_text(encoding='utf-8'))
URL_COM, VERSAO = PRODUTO['comentarios']['url'], PRODUTO['versao']
TAMANHOS = [(280, 480), (360, 640), (390, 844), (844, 390), (768, 1024), (1366, 768), (1920, 1080), (2560, 1440), (3840, 2160)]
TEMAS = ['claro', 'escuro']


class Console:
    """Junta erro e aviso do console (da página e do quadro), erro de página, queda e pedido para fora."""

    def __init__(self):
        self.itens = []
        self.onde = ''

    def ligar(self, pg):
        def ao_console(m):
            if m.type in ('error', 'warning') or 'sem tratador' in m.text:
                if 'Service Worker registration blocked by Playwright' in m.text:
                    return  # aviso da ferramenta: só a parte "aplicativo" liga o service worker
                if 'simulado' in self.onde and 'Failed to load resource' in m.text:
                    return
                self.itens.append(f'{self.onde}: {m.type}: {m.text}')
        pg.on('console', ao_console)
        pg.on('pageerror', lambda e: self.itens.append(f'{self.onde}: pageerror: {e}'))
        pg.on('crash', lambda *_: self.itens.append(f'{self.onde}: a página caiu'))


class Prova:
    def __init__(self, nome):
        self.nome, self.falhas, self.dados = nome, [], {}

    def conferir(self, cond, texto):
        if not cond:
            self.falhas.append(texto)
        return cond


def contexto(b, con, w, h, **opcoes):
    ctx = b.new_context(viewport={'width': w, 'height': h}, service_workers='block', **opcoes)

    def fora(route):
        con.itens.append(f'{con.onde}: pedido para fora: {route.request.url[:120]}')
        route.abort()
    ctx.route(re.compile(r'^https?://'), fora)
    ctx.route(URL_COM, lambda r: r.fulfill(status=200, content_type='application/json', body='1'))
    servir(ctx)
    pg = ctx.new_page()
    con.ligar(pg)
    return ctx, pg


PARADO = "() => Promise.race([Promise.all(document.getAnimations().map((a) => a.finished.catch(() => 0))), new Promise((r) => setTimeout(r, 900))]).then(() => true)"


def parado(pg):
    pg.wait_for_timeout(30)
    pg.evaluate(PARADO)


def abrir(pg, hash_='tela-20', estado=None, consulta='?sem-guia', comentarios=None):
    estado = {'guiaVisto': True, 'tema': 'claro', 'plataforma': 'web', **(estado or {})}
    pg.goto(f'{ORIGEM}/vazia.html')
    pg.evaluate(f"localStorage.clear(); sessionStorage.clear(); localStorage.setItem('{CHAVE}', JSON.stringify({json.dumps(estado)}))")
    if comentarios is not None:
        pg.evaluate(f"localStorage.setItem('{CHAVE_COM}', JSON.stringify({json.dumps(comentarios)}))")
    pg.goto(f'{ORIGEM}/index.html{consulta}#{hash_}', wait_until='domcontentloaded')
    pg.wait_for_selector('html[data-pronto="1"]')
    esperar_tela(pg)
    parado(pg)


def ir(pg, hash_):
    pg.evaluate(f"location.hash = '{hash_}'")
    aguardar(pg, f"hashDaRota(S.rota) === '#{hash_}'")
    esperar_tela(pg)
    parado(pg)


def vista_da_tela(pg, n):
    """A tela que só existe com a permissão de gastos abre com o Acesso total escolhido; as outras, na jornada completa."""
    pg.evaluate(f"trocarPerfil(VISTAS.sem.telas.some((t) => t.numero === {n}) ? TODOS : P.perfil_com_gastos)")


def abrir_filtros(q):
    """Na Rede, a janela dos filtros: "Mais filtros" no computador, "Filtros" no celular."""
    celular = q.locator('[data-filtros]')
    (celular if celular.is_visible() else q.locator('[data-mais]')).click()


def limpar_filtros(q, jan):
    """Limpar filtros na linha, quando cabe. No celular, ele também fica na janela, que abre pelo botão Filtros ou por "+N"."""
    na_linha = q.locator('.rede-filtros [data-limpar]')
    if na_linha.count() and na_linha.is_visible():
        na_linha.click()
        return
    botao = q.locator('[data-filtros]')
    (botao if botao.is_visible() else q.locator('.mais-ligados')).click()
    jan.locator('[data-limpar-tudo]').click()


def ate_o_campo(q, campo):
    """Em tela baixa o convite vem em passos: toca em Continuar até o campo aparecer. Na página única, abre "Mais sobre você"."""
    mais = q.locator('details.completar:not([open]) summary')
    if mais.count():
        mais.click()
    for _ in range(8):
        if campo.is_visible():
            return campo
        q.locator('.form-convite [data-continuar]').click()
    raise AssertionError('o campo do convite não apareceu: ' + q.locator('.form-convite').inner_text()[:200])


def janela_aberta(pg):
    return pg.evaluate("document.getElementById('janela').open")


def foto(pg, nome):
    FINAIS.mkdir(parents=True, exist_ok=True)
    parado(pg)
    # a contagem animada dos números termina antes da captura: o texto das telas fica igual em 3 leituras seguidas
    ler = "() => [...document.querySelectorAll('.moldura iframe')].map((f) => f.contentDocument?.body?.innerText || '').join('|')"
    antes, iguais, fim = pg.evaluate(ler), 0, time.time() + 6
    while iguais < 2 and time.time() < fim:
        pg.wait_for_timeout(120)
        agora = pg.evaluate(ler)
        antes, iguais = agora, iguais + 1 if agora == antes else 0
    pg.screenshot(path=str(FINAIS / f'{nome}.png'))


# Medidas da página inteira (sem janela aberta).
# fora: bloco fora da janela; cruzam: blocos que se cruzam; pequenos: texto abaixo de 11 px;
# cortes: texto que sai da caixa visível de um ancestral com overflow diferente de visible
# (para no primeiro ancestral que rola: o que passa dele se alcança rolando);
# topoFora: controle do topo além da borda direita; moldura: altura da moldura sobre a altura do palco;
# sobra: parte do palco sem moldura; caminhoRola: a lista do Caminho precisa rolar; rotulos: os 3 rótulos de área.
MEDIR = r"""() => {
  const W = innerWidth, H = innerHeight;
  const vis = (el) => !!el && el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && el.getBoundingClientRect().width > 0;
  const caixa = (el) => { const b = el.getBoundingClientRect(); return { x: b.left, y: b.top, r: b.right, b: b.bottom, w: b.width, h: b.height }; };
  const ids = ['topo', 'caminho', 'caminho-barra', 'mesa-bloco', 'portras'];
  const blocos = {};
  ids.forEach((id) => { const el = document.getElementById(id); if (vis(el)) blocos[id] = caixa(el); });
  const fora = Object.entries(blocos).filter(([, b]) => b.x < -0.5 || b.y < -0.5 || b.r > W + 0.5 || b.b > H + 0.5).map(([k]) => k);
  const ks = Object.keys(blocos); const cruzam = [];
  const cruza = (a, b) => a.x < b.r - 0.5 && b.x < a.r - 0.5 && a.y < b.b - 0.5 && b.y < a.b - 0.5;
  for (let i = 0; i < ks.length; i++) for (let j = i + 1; j < ks.length; j++) if (cruza(blocos[ks[i]], blocos[ks[j]])) cruzam.push(ks[i] + '+' + ks[j]);
  // a faixa Homologar não cobre a tela
  const hom = document.getElementById('homologar');
  const palco = document.getElementById('palco');
  if (vis(hom) && cruza(caixa(hom), caixa(palco))) cruzam.push('homologar+palco');
  const pequenos = [], cortes = [];
  const andar = document.createTreeWalker(document.getElementById('area').parentElement, NodeFilter.SHOW_TEXT);
  let n;
  const rg = document.createRange();
  while ((n = andar.nextNode())) {
    if (!n.textContent.trim()) continue;
    const el = n.parentElement;
    if (!el || el.closest('dialog, template, .so-leitor, script, style, #mapa-guardado, .defs-svg, .pular')) continue;
    if (!vis(el)) continue;
    rg.selectNodeContents(n);
    const r = rg.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    let s = 1;
    const mol = el.closest('.moldura');
    if (mol) { const t = mol.style.transform.match(/scale\(([\d.]+)\)/); s = t ? Number(t[1]) : 1; }
    const txt = n.textContent.trim().slice(0, 30);
    if (fs * s < 10.95) pequenos.push(`${txt} (${(fs * s).toFixed(1)} px)`);
    // corte por reticências no próprio elemento
    const cs = getComputedStyle(el);
    if (cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1) { cortes.push(`${txt}: reticências`); continue; }
    for (let a = el; a && a !== document.body; a = a.parentElement) {
      const c = getComputedStyle(a);
      const ox = c.overflowX, oy = c.overflowY;
      if (/(auto|scroll)/.test(ox + oy)) break;
      if (ox === 'visible' && oy === 'visible') continue;
      const b = a.getBoundingClientRect();
      const t = 1;
      const foraX = ox !== 'visible' && (r.left < b.left - t || r.right > b.right + t);
      const foraY = oy !== 'visible' && (r.top < b.top - t || r.bottom > b.bottom + t);
      if (foraX || foraY) { cortes.push(`${txt}: cortado por ${a.id ? '#' + a.id : a.className.toString().split(' ')[0] || a.tagName}`); break; }
    }
  }
  // controles do topo dentro da janela
  const topoFora = [...document.querySelectorAll('#topo button, #topo select, #topo label, #topo p')].filter(vis).filter((e) => { const b = e.getBoundingClientRect(); return b.right > W + 0.5 || b.left < -0.5; }).map((e) => e.textContent.trim().slice(0, 20));
  // moldura e sobra no palco
  const P = caixa(palco);
  const cartao = palco.dataset.modo === 'cartao' || !!palco.querySelector('.cartao-passo');
  let alturaMoldura = 0, areaMoldura = 0;
  palco.querySelectorAll('.moldura-caixa:not([hidden]) .moldura-escala').forEach((m) => { const c = caixa(m); alturaMoldura = Math.max(alturaMoldura, c.h); areaMoldura += c.w * c.h; });
  // a moldura com o aro nunca é mais alta nem mais larga que o palco
  const passa = cartao ? [] : [...palco.querySelectorAll('.moldura-caixa:not([hidden])')].map(caixa).filter((c) => c.y < P.y - 1 || c.b > P.b + 1 || c.x < P.x - 1 || c.r > P.r + 1).map((c) => `${c.w.toFixed(1)}x${c.h.toFixed(1)} em ${P.w.toFixed(1)}x${P.h.toFixed(1)}`);
  const lista = document.getElementById('caminho-lista');
  const rot = ['caminho-rotulo', 'mesa-rotulo', 'portras-rotulo'].map((id) => document.getElementById(id));
  const rotBarra = document.querySelector('#caminho-barra .area-rotulo');
  const rotulos = {};
  [['caminho', vis(rot[0]) ? rot[0] : rotBarra], ['tela', rot[1]], ['portras', rot[2]]].forEach(([k, e]) => { rotulos[k] = e && vis(e) ? { texto: e.textContent.trim(), px: parseFloat(getComputedStyle(e).fontSize) } : null; });
  return { W, H, sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight, modo: document.body.dataset.modo,
    blocos: Object.keys(blocos), fora, cruzam, pequenos: pequenos.slice(0, 6), nPequenos: pequenos.length, cortes: cortes.slice(0, 6), nCortes: cortes.length, topoFora,
    cartao, passa, moldura: cartao ? null : +(alturaMoldura / P.h).toFixed(3), sobra: cartao ? null : +(1 - areaMoldura / (P.w * P.h)).toFixed(3),
    caminhoRola: vis(lista) ? lista.scrollHeight > lista.clientHeight + 1 : null, rotulos };
}"""

# A tela do produto dentro da moldura: menor letra já com a escala, rolagem lateral, texto da tela e perfil em uso.
MEDIR_TELA = r"""() => [...document.querySelectorAll('.moldura-caixa')].filter((f) => f.checkVisibility()).map((f) => {
  const d = f.querySelector('iframe').contentDocument, v = d.defaultView, mold = f.querySelector('.moldura');
  const s = Number(mold.style.transform.match(/scale\(([\d.]+)\)/)[1]);
  let menor = 99, qual = '';
  const andar = d.createTreeWalker(d.body, 4); let n;
  while ((n = andar.nextNode())) {
    const e = n.parentElement;
    if (!n.textContent.trim() || !e || e.closest('script, style') || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    let fs = parseFloat(v.getComputedStyle(e).fontSize);
    const svg = e.closest('svg'); if (svg && svg.viewBox && svg.viewBox.baseVal && svg.viewBox.baseVal.width) { const m = e.getScreenCTM && e.getScreenCTM(); if (m) fs *= m.a; }
    if (fs * s < menor) { menor = fs * s; qual = n.textContent.trim().slice(0, 40); }
  }
  const raiz = d.scrollingElement;
  return { plat: f.dataset.plat, escala: +s.toFixed(3), dentro: v.innerWidth + 'x' + v.innerHeight, menor: +menor.toFixed(2), qual, rolaLado: raiz.scrollWidth > raiz.clientWidth + 1,
    texto: d.body.innerText.replace(/\s+/g, ' ').trim(), erro: !!d.querySelector('[role=alert]:not(:empty)'), recusa: !!d.querySelector('[data-estado="sem-permissao"]') };
})"""


def passo_sem_tela(pg):
    return pg.evaluate("M.fluxo.passos.find(p => !p.tela).id")


def ok_medida(m):
    return (m['sw'] == m['W'] and m['sh'] == m['H'] and not m['fora'] and not m['cruzam'] and m['nPequenos'] == 0
            and m['nCortes'] == 0 and not m['topoFora'] and (m['moldura'] is None or m['moldura'] >= 0.70) and not m['passa']
            and not m['caminhoRola'] and all(r and r['px'] >= 11 for r in m['rotulos'].values()))


def conferir_tela(pv, pg, onde, sem_permissao=False):
    """Mede o que está na moldura. Devolve a medida."""
    ts = pg.evaluate(MEDIR_TELA)
    pv.conferir(ts, f'{onde}: nenhuma moldura à vista')
    for t in ts:
        pv.conferir(t['menor'] >= 10.95, f"{onde}: letra de {t['menor']} px na tela ({t['qual']}), {t['plat']} {t['dentro']} escala {t['escala']}")
        pv.conferir(not t['rolaLado'], f"{onde}: a tela rola para o lado, {t['plat']} {t['dentro']}")
        pv.conferir(len(t['texto']) > 30, f"{onde}: tela sem texto: {t['texto']!r}")
        if not sem_permissao:
            pv.conferir(not t['recusa'] and 'Esta tela não está no seu perfil' not in t['texto'], f'{onde}: a tela não abre para o perfil')
    return ts


def tamanhos(filtro):
    return [t for t in TAMANHOS if not filtro or f'{t[0]}x{t[1]}' in filtro.split(',')]


# ---------------------------------------------------------------------- a página nos 9 tamanhos e 2 temas
def pagina(b, con, filtro):
    pv = Prova('pagina')
    linhas = []
    for (w, h) in tamanhos(filtro):
        ctx, pg = contexto(b, con, w, h)
        for tema in TEMAS:
            con.onde = f'pagina {w}x{h} {tema}'
            abrir(pg, 'tela-20', {'tema': tema})
            for alvo in ['tela-20', 'tela-17', f'passo-{passo_sem_tela(pg)}']:
                con.onde = f'pagina {w}x{h} {tema} {alvo}'
                ir(pg, alvo)
                m = pg.evaluate(MEDIR)
                pv.conferir(ok_medida(m), f'{con.onde}: {m}')
                t = conferir_tela(pv, pg, con.onde) if alvo.startswith('tela') else []
                linhas.append({'onde': con.onde, 'documento': f"{m['sw']}x{m['sh']}", 'moldura': m['moldura'], 'modo': m['modo'], 'tela': [(x['dentro'], x['escala'], x['menor']) for x in t]})
                pg.wait_for_timeout(250)
                foto(pg, f"pagina-{tema}-{w}x{h}-{'sem-tela' if alvo.startswith('passo') else alvo}")
        ctx.close()
    pv.dados = {'combinacoes': len(linhas), 'medidas': linhas}
    for x in linhas:
        print('  ', x['onde'], x['documento'], x['modo'], x['moldura'], x['tela'])
    return pv


# ---------------------------------------------------------------------- as 35 telas, no computador e no celular
def telas(b, con, filtro):
    pv = Prova('telas')
    feitas = 0
    for plat, w, h in [('web', 1366, 768), ('ios', 390, 844), ('android', 360, 640)]:
        if filtro and plat != filtro.split('-')[0]:
            continue
        faixa = [int(x) for x in filtro.split('-')[1:]] if filtro and '-' in filtro else [1, 99]
        ctx, pg = contexto(b, con, w, h)
        abrir(pg, f'tela-{faixa[0]}', {'plataforma': plat})
        for n in pg.evaluate('VISTAS.com.telas.map((t) => t.numero)'):
            if not faixa[0] <= n <= faixa[1]:
                continue
            vista_da_tela(pg, n)
            con.onde = f'telas {plat} {n}'
            ir(pg, f'tela-{n}')
            pg.wait_for_timeout(450)
            pv.conferir(pg.evaluate('S.quadro.tela') == n and pg.evaluate('telaDaRota()') == n, f'{con.onde}: a página foi para a tela {pg.evaluate("telaDaRota()")}')
            conferir_tela(pv, pg, con.onde)
            m = pg.evaluate(MEDIR)
            pv.conferir(ok_medida(m), f'{con.onde}: {m}')
            foto(pg, f'tela-{plat}-{n:02d}')
            feitas += 1
        ctx.close()
    pv.dados = {'telas': feitas}
    print('   telas abertas:', feitas)
    return pv


# ---------------------------------------------------------------------- cada perfil anda o próprio caminho inteiro por "Próximo"
def perfis(b, con, filtro):
    pv = Prova('perfis')
    ctx, pg = contexto(b, con, 1366, 768)
    abrir(pg, 'tela-1')
    for perfil in pg.evaluate("[TODOS, ...P.perfis.map((p) => p.id)]"):
        if filtro and perfil not in filtro.split(','):
            continue
        con.onde = f'perfis {perfil}'
        abrir(pg, 'passo-' + pg.evaluate(f"ordemDoCaminho('{perfil}')[0]"), {'perfil': perfil})
        ordem = pg.evaluate('ordemDoCaminho()')
        vistos, vistas = [], set()
        while True:
            passo = pg.evaluate('S.passoAtual')
            con.onde = f'perfis {perfil} {passo}'
            vistos.append(passo)
            n = pg.evaluate('telaDaRota()')
            if n:
                vistas.add(n)
                pv.conferir(perfil == 'todos' or pg.evaluate(f"telaPorNumero.get({n}).perfis.includes('{perfil}')"), f'{con.onde}: tela {n} de outro perfil')
                pv.conferir(pg.evaluate('S.quadro.tela') == n, f'{con.onde}: quadro na tela errada')
                conferir_tela(pv, pg, con.onde)
            else:
                pv.conferir(pg.locator('#palco .cartao-passo').is_visible(), f'{con.onde}: sem cartão')
            pv.conferir(pg.evaluate('S.perfil') == perfil, f'{con.onde}: o perfil mudou')
            prox = pg.locator('#caminho-pe [data-acao="passo-proximo"]')
            if prox.is_disabled() or len(vistos) > len(ordem):
                break
            prox.click()
            aguardar(pg, f"S.passoAtual !== '{passo}'")
            esperar_tela(pg)
        pv.conferir(vistos == ordem, f'{perfil}: andou {len(vistos)} de {len(ordem)} passos')
        pv.dados[perfil] = {'passos': len(vistos), 'telas': len(vistas), 'sem_tela': sum(1 for x in vistos if not pg.evaluate(f"passoPorId.get('{x}').tela"))}
        print('  ', perfil, pv.dados[perfil])
    ctx.close()
    return pv


# ---------------------------------------------------------------------- carregando, vazio, erro e sem permissão
# O quadro padrão de cada estado, à vista e com o texto da regra.
VER_ESTADO = """() => {
  const d = document.querySelector('.moldura iframe').contentDocument, vis = (e) => e.checkVisibility(), todos = (s) => [...d.querySelectorAll(s)].filter(vis);
  const q = (id) => todos(`[data-estado="${id}"]`), dito = (id, texto) => q(id).some((e) => e.querySelector('h2') && e.querySelector('p') && texto.test(e.querySelector('h2').textContent));
  const repetir = todos('[data-estado="sem-permissao"] button').some((b) => /Tentar de novo/.test(b.textContent));
  return { carregando: q('carregando').length > 0, vazio: dito('vazio', /./), erro: dito('erro', /^Não foi possível carregar/), sem_permissao: dito('sem-permissao', /^O seu perfil não mostra/) && !repetir };
}"""
# Estado com forma própria no produto, declarado em modelo/telas.json com o motivo: a prova exige o elemento e o texto escritos lá.
PROPRIO = {t['numero']: t['estado_proprio'] for t in json.loads((RAIZ / 'modelo' / 'telas.json').read_text(encoding='utf-8'))['telas'] if 'estado_proprio' in t}


def estados(b, con, filtro):
    pv = Prova('estados')
    ctx, pg = contexto(b, con, 1366, 768)
    abrir(pg, 'tela-20')
    de, _, ate = filtro.partition('-')
    quais = [n for n in pg.evaluate('VISTAS.com.telas.map((t) => t.numero)') if not filtro or int(de) <= n <= int(ate or de)]
    for n in quais:
        for e in ['carregando', 'vazio', 'erro', 'sem_permissao']:
            con.onde = f'estados simulado {n} {e}'
            vista_da_tela(pg, n)
            ir(pg, f'tela-{n}')
            motivo = pg.evaluate(f"semEstado(telaPorNumero.get({n}), '{e}')")
            if motivo:
                pv.dados[f'{n} {e}'] = 'não se aplica: ' + motivo
                continue
            pg.evaluate(f"ACOES['estado-tela']('{e}')")
            esperar_tela(pg)
            pg.wait_for_timeout(500)
            t = pg.evaluate(MEDIR_TELA)[0]
            tela = pg.evaluate('telaDaRota()')
            pv.conferir(tela == n, f'{con.onde}: foi para a tela {tela}')
            visto = pg.evaluate(VER_ESTADO)
            pv.conferir(not re.search(r'Cannot |undefined|TypeError|is not a|\bNaN\b', t['texto']), f"{con.onde}: texto técnico na tela: {t['texto'][:160]!r}")
            proprio = PROPRIO.get(n, {}).get(e)
            if proprio:
                achou = pg.evaluate("(s) => [...document.querySelector('.moldura iframe').contentDocument.querySelectorAll(s)].some((x) => x.checkVisibility())", proprio['mostra'])
                tem = achou and proprio.get('texto', '') in t['texto'] and not visto[e]
            else:
                tem = visto[e]
            pv.conferir(tem, f"{con.onde}: sem o quadro padrão; a tela mostra {[k for k, v in visto.items() if v]}: {t['texto'][:200]!r}")
            pv.conferir(sum(visto[k] for k in ('carregando', 'vazio', 'erro', 'sem_permissao')) <= 1, f'{con.onde}: 2 estados ao mesmo tempo: {visto}')
            pv.dados[f'{n} {e}'] = 'forma própria: ' + proprio['motivo'] if proprio else 'quadro padrão'
            foto(pg, f'estado-{n:02d}-{e}')
            pg.evaluate("ACOES['estado-tela']('normal')")
    ctx.close()
    from collections import Counter
    print('  ', dict(Counter(str(v).split(':')[0] for v in pv.dados.values())))
    return pv


# ---------------------------------------------------------------------- janela única
ABRIR_JANELAS = {
    'mapa': 'ACOES.mapa()', 'portras-banco': "ACOES.portras('banco')", 'expandir': "ACOES['palco-expandir']()", 'sobre-passo': "ACOES['passo-sobre']()",
    'mais': "ACOES['topo-mais']()", 'tecnica': "ACOES.tecnica('tabelas')", 'tecnica-campos': "ACOES.tecnica('usos')", 'lista-telas': "ACOES['lista-telas']()", 'meus-comentarios': "ACOES['meus-comentarios']()",
    'guia': 'ACOES.guia()', 'homologar': 'ACOES.homologar()', 'comentar': "ACOES.comentar('comentario')", 'caminho': "ACOES['caminho-janela']()",
}
# o que se pode clicar dentro da janela (o fechar e o voltar têm prova própria)
CLICAVEIS = "#janela-corpo button:not([disabled]), #janela-corpo a[href], #janela-corpo [data-acao]:not(button), #janela-corpo .passo[data-id]"
ESTADO_JANELAS = r"""() => ({ abertas: document.querySelectorAll('dialog[open]').length,
  sobrepostas: [...document.querySelectorAll('[role=dialog], .janela, .popover')].filter(e => e.id !== 'janela' && !e.closest('#janela') && e.checkVisibility()).length,
  pilha: J.pilha.length, expandirDentro: [...document.querySelectorAll('#janela [data-acao="palco-expandir"], #janela [data-acao="fluxo-expandir"]')].filter(e => e.checkVisibility()).length })"""


def abrir_janela(pg, chave):
    # no modo largo o Homologar abre a faixa na página e o Caminho já está à vista
    if chave in ('homologar', 'caminho') and pg.evaluate("L.modo !== 'estreito'"):
        return False
    pg.evaluate(ABRIR_JANELAS[chave])
    parado(pg)
    return janela_aberta(pg)


def janelas(b, con, filtro):
    pv = Prova('janelas')
    largura, _, pedaco = filtro.partition('/')
    chaves = pedaco.split(',') if pedaco else [*ABRIR_JANELAS, 'fechar']
    for (w, h) in [(390, 844), (1366, 768)]:
        if largura and str(w) != largura:
            continue
        ctx, pg = contexto(b, con, w, h)
        abrir(pg, 'tela-20')
        cont = {'tipos': 0, 'cliques': 0}

        def limpar():
            for _ in range(3):
                if janela_aberta(pg):
                    pg.keyboard.press('Escape')
                    aguardar(pg, "!document.getElementById('janela').open")
            aguardar(pg, '!J.voltando')  # o clique que fecha a janela e troca de tela termina antes de a prova trocar o endereço
            pg.wait_for_timeout(60)
            if pg.evaluate("location.hash !== '#tela-20' || S.perfil !== TODOS || S.tema !== 'claro'"):
                pg.evaluate("S.perfil = TODOS; if (S.tema !== 'claro') { S.tema = 'claro'; } location.hash = '#tela-20'")
                aguardar(pg, 'telaDaRota() === 20')
        for chave in [k for k in chaves if k != 'fechar']:
            con.onde = f'janelas {w} {chave}'
            limpar()
            if not abrir_janela(pg, chave):
                continue
            cont['tipos'] += 1
            if chave == 'expandir':
                esperar_tela(pg)
            c = pg.evaluate("(() => { const j = document.querySelector('.janela-caixa').getBoundingClientRect(); const k = document.getElementById('janela-corpo'); return { dentro: j.left >= 0 && j.top >= 0 && j.right <= innerWidth && j.bottom <= innerHeight, lado: [k, ...k.querySelectorAll('.tec-corpo')].some((e) => e.scrollWidth > e.clientWidth + 1) }; })()")
            pv.conferir(c['dentro'] and not c['lado'], f'{con.onde}: a janela sai da tela ou rola para o lado {c}')
            foto(pg, f'janela-{w}-{chave}')
            n = pg.locator(CLICAVEIS).count()
            for i in range(min(n, 40)):
                limpar()
                if not abrir_janela(pg, chave):
                    break
                el = pg.locator(CLICAVEIS).nth(i)
                if el.count() == 0 or not el.is_visible():
                    continue
                con.onde = f'janelas {w} {chave} clique {i}'
                try:
                    el.click(timeout=1500)
                except Exception:  # item coberto pela área do mapa: o clique é do vizinho
                    continue
                pg.wait_for_timeout(60)
                e = pg.evaluate(ESTADO_JANELAS)
                cont['cliques'] += 1
                pv.conferir(e['abertas'] <= 1 and e['pilha'] <= 2 and e['expandirDentro'] == 0 and e['sobrepostas'] == 0, f'{con.onde}: {e}')
        pv.dados[str(w)] = cont
        print('  ', w, cont)
        if 'fechar' not in chaves:
            ctx.close()
            continue
        # 4 formas de fechar: voltam ao mesmo passo, com a mesma moldura e o foco no botão de origem
        for forma in ['fechar', 'esc', 'fora', 'voltar-do-navegador']:
            con.onde = f'janelas {w} fechar {forma}'
            abrir(pg, 'tela-28', {'plataforma': 'ios'})
            antes = pg.evaluate("({ hash: location.hash, plat: S.plataforma, vez: S.quadro.vez })")
            pg.locator('#portras [data-acao="portras"]').first.focus()
            pg.keyboard.press('Enter')
            aguardar(pg, "document.getElementById('janela').open")
            if forma == 'fechar':
                pg.click('#janela-fechar')
            elif forma == 'esc':
                pg.keyboard.press('Escape')
            elif forma == 'fora':
                cx = pg.locator('#janela .janela-caixa').bounding_box()
                pg.mouse.click(2, h - 2) if cx['y'] < 6 else pg.mouse.click(max(2, cx['x'] / 2), max(2, cx['y'] / 2))
            else:
                pg.go_back()
            pg.wait_for_timeout(250)
            depois = pg.evaluate("({ hash: location.hash, plat: S.plataforma, vez: S.quadro.vez, foco: document.activeElement && document.activeElement.dataset.acao, janela: document.getElementById('janela').open, estado: history.state })")
            pv.conferir(not depois['janela'] and all(depois[k] == antes[k] for k in antes) and depois['foco'] == 'portras' and not (depois['estado'] or {}).get('janela'), f'{con.onde}: {antes} {depois}')
        # selecionar texto e soltar fora não fecha; o foco fica preso na janela
        con.onde = f'janelas {w} arrasto'
        pg.evaluate('ACOES.guia()')
        parado(pg)
        p = pg.locator('#janela .janela-corpo p').first.bounding_box()
        pg.mouse.move(p['x'] + 4, p['y'] + p['height'] / 2)
        pg.mouse.down()
        pg.mouse.move(p['x'] + 40, p['y'] + p['height'] / 2, steps=3)
        pg.mouse.move(2, h - 2, steps=5)
        pg.mouse.up()
        for _ in range(25):
            pg.keyboard.press('Tab')
        pv.conferir(janela_aberta(pg) and pg.evaluate("!!document.activeElement.closest('#janela')"), f'{w}: arrasto fechou ou o foco saiu da janela')
        # nível 2 com "Voltar" e o nome da origem
        con.onde = f'janelas {w} voltar'
        limpar()
        pg.evaluate("ACOES.portras('banco')")
        parado(pg)
        pg.locator('#janela [data-acao="tabela-abrir"]').first.click()
        parado(pg)
        texto, pilha = pg.inner_text('#janela-voltar'), pg.evaluate('J.pilha.length')
        pg.click('#janela-voltar')
        parado(pg)
        pv.conferir(texto.startswith('Voltar: Por trás de') and pilha == 2 and pg.inner_text('#janela-titulo').startswith('Por trás de'), f'{w} voltar: {texto} {pilha}')
        ctx.close()
    return pv


# ---------------------------------------------------------------------- Homologar recolhida e aberta
def homologar(b, con, filtro):
    pv = Prova('homologar')
    for (w, h) in [(390, 844), (1366, 768), (1920, 1080)]:
        ctx, pg = contexto(b, con, w, h)
        for tema in TEMAS:
            for aberto in [False, True]:
                con.onde = f'homologar {w} {tema} {aberto}'
                abrir(pg, 'tela-20', {'tema': tema, 'homologarAberto': aberto}, consulta='?sem-guia&r=vinicius')
                if aberto and w < 900:
                    pg.click('#mesa-controles [data-acao="homologar"]')
                    parado(pg)
                    pv.conferir(janela_aberta(pg), f'{w}: Homologar não abriu janela')
                else:
                    m = pg.evaluate(MEDIR)
                    pv.conferir(ok_medida(m) and pg.locator('#homologar').is_visible() == aberto, f'{con.onde}: {m}')
                foto(pg, f'homologar-{tema}-{w}-{"aberta" if aberto else "recolhida"}')
        if w == 1366:
            abrir(pg, 'tela-20')
            pg.click('#mesa-controles [data-acao="homologar"]')
            pg.reload()
            pg.wait_for_selector('html[data-pronto="1"]')
            pg.wait_for_timeout(200)
            pv.conferir(pg.locator('#homologar').is_visible(), 'aberta não ficou guardada')
        ctx.close()
    return pv


# ---------------------------------------------------------------------- comentários: envio simulado, fila, projeto sem cadastro
def comentarios(b, con, filtro):
    pv = Prova('comentarios')
    con.onde = 'comentarios simulado'
    ctx, pg = contexto(b, con, 1366, 768, permissions=['clipboard-read', 'clipboard-write'])
    modo = {}

    def reset(v):
        modo.update({'v': v, 'n': 0, 'horas': [], 'corpos': []})

    def responder(route):
        modo['horas'].append(time.time())
        modo['corpos'].append(json.loads(route.request.post_data or '{}'))
        modo['n'] += 1
        if 'apikey' not in route.request.headers:
            route.fulfill(status=401, body='{}')
        elif modo['v'] == 'offline':
            route.abort('internetdisconnected')
        elif modo['v'] == '54000' and modo['n'] == 1:
            route.fulfill(status=400, content_type='application/json', body='{"code":"54000","message":"muitos pedidos"}')
        elif modo['v'] == 'sem-cadastro':
            route.fulfill(status=400, content_type='application/json', body='{"code":"P0001","message":"projeto não cadastrado"}')
        else:
            route.fulfill(status=200, content_type='application/json', body=str(4200 + modo['n']))
    pg.route(URL_COM, responder)

    def enviar(tipo, texto):
        pg.click(f'#homologar [data-acao="comentar"][data-arg="{tipo}"]')
        aguardar(pg, "document.getElementById('janela').open")
        sobre = pg.locator('#com-sobre').input_value()
        pg.fill('#com-texto', texto)
        pg.click('#janela [type="submit"]')
        pg.wait_for_selector('#janela .alerta', timeout=10000)
        return sobre, pg.locator('#janela .alerta').inner_text()

    abrir(pg, 'tela-20', {'homologarAberto': True}, consulta='?sem-guia&r=priscilla')
    d = pv.dados
    reset('200')
    d['sobre'], d['recebido'] = enviar('comentario', 'Teste simulado 1.')
    d['corpo'] = modo['corpos'][0]
    pg.click('#janela-fechar')
    pv.conferir('Número 4201' in d['recebido'], d['recebido'])
    pv.conferir(d['corpo'] == {'p_projeto': 'multiplica', 'p_revisor': 'priscilla', 'p_alvo_tipo': 'tela', 'p_alvo_id': '20', 'p_plataforma': 'web', 'p_tipo': 'comentario', 'p_texto': 'Teste simulado 1.', 'p_versao': VERSAO}, f"corpo {d['corpo']}")
    pv.conferir(pg.locator('#caminho .caminho-passo.atual .marca').count() == 1, 'sem marca no Caminho')
    reset('54000')
    pg.click('#mesa-controles [data-acao="moldura"][data-arg="ios"]')
    d['sobre_iphone'], _ = enviar('ajuste', 'Teste simulado 2.')
    d['espera_54000_s'] = round(modo['horas'][1] - modo['horas'][0], 2)
    pv.conferir(d['sobre'] == 'web' and d['sobre_iphone'] == 'ios' and d['espera_54000_s'] >= 1.9, f'aparelho ou espera: {d}')
    pg.click('#janela-fechar')
    # projeto sem cadastro e sem conexão: guarda, não mostra erro e oferece a cópia
    for v in ['sem-cadastro', 'offline']:
        reset(v)
        _, texto = enviar('comentario', f'Guardado, {v}.')
        d[v] = texto
        pv.conferir(texto.startswith('Guardado neste navegador') and pg.locator('#janela .alerta-erro').count() == 0, f'{v}: {texto}')
        foto(pg, f'comentario-{v}')
        pg.click('#janela [data-acao="copiar-comentarios"]')
        pg.wait_for_timeout(150)
        copia = pg.evaluate('navigator.clipboard.readText()')
        pv.conferir(f'Guardado, {v}.' in copia and 'Revisor: Priscilla.' in copia, f'cópia: {copia[:200]}')
        pg.click('#janela-fechar')
    pv.conferir(pg.evaluate("C.lista.filter(c => c.situacao === 'fila').length") == 2, 'fila')
    reset('200')
    pg.evaluate('reenviarFila()')
    aguardar(pg, "C.lista.filter(c => c.situacao === 'fila').length === 0")
    d['intervalo_s'] = round(modo['horas'][1] - modo['horas'][0], 2)
    pv.conferir(modo['n'] == 2 and d['intervalo_s'] >= 0.95 and {c['p_revisor'] for c in modo['corpos']} == {'priscilla'}, f"reenvio: {modo['n']} {d['intervalo_s']}")
    pg.click('#homologar [data-acao="comentar"][data-arg="comentario"]')
    pg.fill('#com-texto', 'x' * 2100)
    pv.conferir(len(pg.locator('#com-texto').input_value()) == 2000, 'limite de 2.000 caracteres')
    pg.click('#janela-fechar')
    pg.evaluate("ACOES['meus-comentarios']()")
    foto(pg, 'comentarios-meus')
    ctx.close()
    print('  ', d)
    return pv


# ---------------------------------------------------------------------- a página segue a tela, e a tela segue a página
def navegacao(b, con, filtro):
    pv = Prova('navegacao')
    d = pv.dados
    ctx, pg = contexto(b, con, 1366, 768)
    con.onde = 'navegacao'
    abrir(pg, 'tela-20', {'homologarAberto': False})
    quadro = lambda sel='#palco': pg.frame_locator(f'{sel} .moldura-caixa iframe').first
    vez = pg.evaluate('S.quadro.vez')
    hist = pg.evaluate('history.length')
    quadro().get_by_role('link', name='Rede', exact=True).first.click()
    aguardar(pg, 'telaDaRota() === 21')
    pv.conferir(pg.evaluate('S.quadro.vez') == vez and pg.evaluate('location.hash') == '#tela-21', 'andar na tela recarregou o quadro ou não mudou o endereço')
    pv.conferir(pg.evaluate("passoPorId.get(S.passoAtual).tela") == 21, 'o Caminho não acompanhou')
    quadro().get_by_role('link', name='Gestão', exact=True).first.click()
    aguardar(pg, 'telaDaRota() === 25')
    pv.conferir(pg.evaluate('history.length') == hist, 'andar na tela criou entrada no Voltar do navegador')
    # tela ampliada: anda lá dentro, fecha e fica na tela nova
    pg.click('[data-acao="palco-expandir"]')
    esperar_tela(pg)
    pg.wait_for_timeout(300)
    foto(pg, 'ampliada-1366')
    quadro('#expansao-palco').get_by_role('link', name='Convites', exact=True).first.click()
    aguardar(pg, 'telaDaRota() === 24')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(500)
    esperar_tela(pg)
    pv.conferir(not janela_aberta(pg) and pg.evaluate('[telaDaRota(), location.hash]') == [24, '#tela-24'], f"depois de ampliar: {pg.evaluate('[telaDaRota(), location.hash]')}")
    pv.conferir('Convites' in pg.evaluate(MEDIR_TELA)[0]['texto'], 'a tela pequena não voltou em Convites')
    # Esc dentro da tela ampliada também fecha
    pg.click('[data-acao="palco-expandir"]')
    esperar_tela(pg)
    quadro('#expansao-palco').locator('body').press('Escape')
    aguardar(pg, "!document.getElementById('janela').open")
    esperar_tela(pg)
    # tema passa para a tela sem recarregar
    vez = pg.evaluate('S.quadro.vez')
    pg.evaluate('ACOES.tema()')
    aguardar(pg, "document.querySelector('.moldura iframe').contentDocument.documentElement.dataset.tema === 'escuro'")
    esperar_tela(pg)
    pv.conferir(pg.evaluate("document.querySelector('.moldura iframe').contentDocument.documentElement.dataset.tema") == 'escuro' and pg.evaluate('S.quadro.vez') == vez, 'o tema não passou para a tela')
    # sair e entrar com outra conta, pela própria tela
    con.onde = 'navegacao entrar'
    ir(pg, 'tela-1')
    entradas = quadro().locator('form input')
    d['campos_de_entrar'] = entradas.count()
    quadro().get_by_role('button', name=re.compile('^Liderança')).first.click()
    quadro().locator('form [type="submit"]').first.click()
    aguardar(pg, 'telaDaRota() === 20')
    pg.wait_for_timeout(600)
    d['depois_de_entrar'] = pg.evaluate('[telaDaRota(), S.quadro.perfil]')
    d['texto_depois_de_entrar'] = pg.evaluate(MEDIR_TELA)[0]['texto'][:160]
    pv.conferir(d['depois_de_entrar'] == [20, 'lideranca'] and not pg.evaluate(MEDIR_TELA)[0]['recusa'], f'entrar pela tela: {d}')
    # perfil escolhido: só as telas dele; link de tela de outro perfil volta para a jornada completa com aviso
    pg.select_option('#sel-perfil', 'plataforma')
    aguardar(pg, 'telaDaRota() === 3')
    pg.wait_for_timeout(100)
    parado(pg)
    pv.conferir(pg.locator('#caminho .caminho-cap').count() < 10, 'o Caminho não encolheu para o perfil')
    pg.evaluate("location.hash = '#tela-23'")
    aguardar(pg, 'telaDaRota() === 23')
    pv.conferir(pg.evaluate('S.perfil') == 'todos' and 'outro perfil' in pg.inner_text('#aviso'), 'link de outro perfil')
    ctx.close()
    # lado a lado: as 3 molduras andam juntas
    con.onde = 'navegacao lado a lado'
    ctx, pg = contexto(b, con, 2560, 1440)
    abrir(pg, 'tela-20', {'lado': True})
    pv.conferir(pg.locator('#palco .moldura-caixa').count() == 3, 'lado a lado sem as 3 molduras')
    pg.frame_locator('#palco [data-plat="web"] iframe').get_by_role('link', name='Rede', exact=True).first.click()
    aguardar(pg, 'telaDaRota() === 21')
    pg.wait_for_timeout(700)
    d['lado_a_lado'] = pg.evaluate("[...document.querySelectorAll('.moldura iframe')].map((f) => f.contentWindow.location.hash)")
    pv.conferir(len(d['lado_a_lado']) == 3 and all(x.startswith('#/rede') for x in d['lado_a_lado']), f"lado a lado: {d['lado_a_lado']}")
    conferir_tela(pv, pg, con.onde)
    foto(pg, 'lado-a-lado-2560')
    ctx.close()
    print('  ', d)
    return pv


# ---------------------------------------------------------------------- o Caminho cabe sem rolar em cada passo
def caminho(b, con, filtro):
    pv = Prova('caminho')
    n = 0
    for (w, h) in tamanhos(filtro):
        ctx, pg = contexto(b, con, w, h)
        abrir(pg, f'passo-{passo_sem_tela_fixo()}')
        for vista, pid in pg.evaluate("[...VISTAS.sem.fluxo.capitulos.flatMap((c) => c.passos).map((x) => ['todos', x]), ...VISTAS.com.fluxo.capitulos.find((c) => c.passos.includes('gastos')).passos.map((x) => ['coordenacao', x])]"):
            con.onde = f'caminho {w}x{h} {vista} {pid}'
            pg.evaluate(f"trocarPerfil('{vista}')")
            # só o Caminho: o quadro da tela não precisa carregar
            pg.evaluate(f"prepararQuadro = () => {{}}; S.quadro = S.quadro || {{ perfil: 'coordenacao' }}; desenharMolduras = () => {{}}; aplicarRota({{ tipo: 'passo', id: '{pid}' }})")
            parado(pg)
            d = pg.evaluate("""() => { const l = document.getElementById('caminho-lista'); const v = l.checkVisibility(); const atual = document.querySelector('#caminho .caminho-passo.atual');
              const barra = document.querySelector('#caminho-barra .cb-texto');
              return v ? { rola: l.scrollHeight > l.clientHeight + 1, atual: !!atual && atual.getBoundingClientRect().bottom <= l.getBoundingClientRect().bottom + 1 }
                : { barra: barra.textContent, inteira: barra.offsetHeight <= parseFloat(getComputedStyle(barra).lineHeight) * 1.5 }; }""")
            pv.conferir((not d['rola'] and d['atual']) if 'rola' in d else d['inteira'], f'{con.onde}: {d}')
            n += 1
        ctx.close()
    pv.dados = {'combinacoes': n}
    print('   combinações:', n)
    return pv


def passo_sem_tela_fixo():
    return next(p['id'] for p in json.loads((RAIZ / 'modelo' / 'fluxo.json').read_text(encoding='utf-8'))['passos'] if not p['tela'])


# ---------------------------------------------------------------------- aplicativo instalável: cache, sem rede e versão nova
def aplicativo(b, con, filtro):
    pv = Prova('aplicativo')
    d = pv.dados
    import shutil
    import tempfile
    pasta = Path(tempfile.mkdtemp(prefix='homologacao-pwa-'))
    for a in ['index.html', 'manifest.webmanifest', 'sw.js']:
        shutil.copy(RAIZ / a, pasta / a)
    shutil.copytree(RAIZ / 'icones', pasta / 'icones')
    url = abrir_servidor(pasta)
    ctx = b.new_context(viewport={'width': 390, 'height': 844})
    pg = ctx.new_page()
    con.onde = 'aplicativo'
    con.ligar(pg)
    # o serviço de comentários é simulado também aqui
    ctx.route(URL_COM, lambda r: r.fulfill(status=200, content_type='application/json', body='1'))
    t0 = time.time()
    pg.goto(f'{url}?sem-guia&r=bruno#tela-20')
    pg.wait_for_selector('html[data-pronto="1"]')
    d['primeira_abertura_ms'] = round((time.time() - t0) * 1000)
    pg.evaluate('navigator.serviceWorker.ready.then(() => true)')
    esperar_tela(pg)
    # o manifesto, como o navegador lê
    cdp = ctx.new_cdp_session(pg)
    man = cdp.send('Page.getAppManifest')
    d['erros_do_manifesto'] = man.get('errors', [])
    d['impede_instalar'] = [x for x in cdp.send('Page.getInstallabilityErrors')['installabilityErrors']]
    pv.conferir(not d['erros_do_manifesto'] and not d['impede_instalar'], f'manifesto: {d}')
    pg.evaluate("enviarComentario({ alvo_tipo: 'tela', alvo_id: '1', plataforma: 'todas', tipo: 'comentario', texto: 'simulado', revisor: 'bruno', versao: P.versao })")
    pg.reload()
    aguardar(pg, '!!navigator.serviceWorker.controller')
    esperar_tela(pg)
    guardado = pg.evaluate("caches.keys().then((ks) => Promise.all(ks.map((k) => caches.open(k).then((c) => c.keys()).then((rs) => [k, rs.map((r) => r.url)]))))")
    d['cache'] = [[k, [urlparse(u).path.split('/multiplica-homologacao/')[1] + urlparse(u).query for u in us]] for k, us in guardado]
    todos = [u for _, us in guardado for u in us]
    pv.conferir(len(guardado) == 1 and len(todos) == 6 and all(u.startswith(url) and '?' not in u for u in todos), f"cache: {d['cache']}")
    # sem rede: abre, a tela dentro da moldura também, e o comentário fica guardado
    ctx.unroute(URL_COM)
    ctx.set_offline(True)
    con.onde = 'aplicativo sem rede simulado'
    t0 = time.time()
    pg.goto(f'{url}?sem-guia&r=bruno#tela-24')
    pg.wait_for_selector('html[data-pronto="1"]')
    d['abertura_sem_rede_ms'] = round((time.time() - t0) * 1000)
    esperar_tela(pg)
    pv.conferir('Convites' in pg.evaluate(MEDIR_TELA)[0]['texto'], 'a tela não abriu sem rede')
    pv.conferir(pg.evaluate("enviarComentario({ alvo_tipo: 'tela', alvo_id: '1', plataforma: 'todas', tipo: 'comentario', texto: 'x', revisor: 'bruno', versao: P.versao })") == 'fila', 'comentário sem rede não foi para a fila')
    pv.conferir(pg.locator('#topo-rede').is_visible(), 'sem rede: o topo não avisa')
    foto(pg, 'aplicativo-sem-rede')
    ctx.set_offline(False)
    pg.wait_for_selector('#topo-rede', state='hidden')
    # versão nova: a página oferece "Atualizar" e só troca quando a pessoa toca
    con.onde = 'aplicativo versão nova simulado'
    ctx.route(URL_COM, lambda r: r.fulfill(status=200, content_type='application/json', body='1'))
    (pasta / 'index.html').write_text((pasta / 'index.html').read_text(encoding='utf-8').replace(f'versão {VERSAO},', 'versão 9.9,'), encoding='utf-8', newline='\n')
    (pasta / 'sw.js').write_text(re.sub(r"PREFIXO \+ '\w+'", "PREFIXO + 'versaonova'", (pasta / 'sw.js').read_text(encoding='utf-8')), encoding='utf-8', newline='\n')
    pg.reload()
    pg.wait_for_selector('#topo-atualizar:not([hidden])', timeout=15000)
    pg.wait_for_timeout(200)
    foto(pg, 'aplicativo-atualizar')
    m = pg.evaluate(MEDIR)
    pv.conferir(ok_medida(m), f'botão Atualizar: {m}')
    pv.conferir(f'versão {VERSAO}' in pg.evaluate("document.querySelector('.topo-versao').textContent"), 'a versão trocou sozinha')
    pg.click('#topo-atualizar')
    aguardar(pg, "(document.querySelector('.topo-versao') || {}).textContent?.includes('versão 9.9')")
    pg.wait_for_selector('html[data-pronto="1"]')
    d['caches_depois_de_atualizar'] = pg.evaluate('caches.keys()')
    pv.conferir(d['caches_depois_de_atualizar'] == ['homologacao-multiplica-versaonova'], f"caches: {d['caches_depois_de_atualizar']}")
    ctx.close()
    print('  ', json.dumps(d, ensure_ascii=False))
    return pv


# ---------------------------------------------------------------------- o que mudou no produto na versão 1.2, usado dentro da moldura
def novidades(b, con, filtro):
    pv = Prova('novidades')
    base = json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo']['base']
    autorizou = {p['id']: any(k['tipo'] == 'mensagens' and not k['revogado_em'] for k in p.get('consentimentos', [])) for p in base['pessoas']}
    acima = {p['id']: p.get('indicado_por') for p in base['pessoas']}

    def na_rede_de(pid, raiz):
        while pid and pid != raiz:
            pid = acima.get(pid)
        return pid == raiz
    aparelho, _, so_tema = filtro.partition('/')
    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa iframe')
        jan = q.locator('dialog.janela[open]')
        d = pv.dados[plat] = {'casos': 0}

        def caso(nome, cond, detalhe=''):
            d['casos'] += 1
            pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

        def tela(n, tema='claro', perfil=None):
            con.onde = f'novidades {plat} {n} {tema}' + (f' {perfil}' if perfil else '')
            abrir(pg, f'tela-{n}', {'tema': tema, 'plataforma': plat, **({'perfil': perfil} if perfil else {})})
            pg.wait_for_timeout(500)

        def endereco(hash_):
            pg.evaluate(f"falarCom(quadros()[0], {{ tipo: 'hash', hash: '{hash_}' }})")
            pg.wait_for_timeout(700)

        def fechar():
            for _ in range(3):
                if jan.count():
                    q.locator('body').press('Escape')
                    pg.wait_for_timeout(300)
        frases = {}
        for tema in [x for x in TEMAS if so_tema in ('', x)]:
            tela(20, tema)
            t = q.locator('body').inner_text().lower()  # o rótulo sai em maiúsculas pelo estilo
            caso('Sem contato no lugar de Falta chamar', 'sem contato' in t and 'falta chamar' not in t)
            acoes = [x for x in q.locator('.fazer li b').all_inner_texts() if re.match('Chame|Dê boas', x)]
            caso('as ações de mensagem falam da autorização', acoes and all('autoriz' in x for x in acoes), acoes)
            hoje = q.locator('.rede-texto').inner_text()
            q.locator('.rede-texto').scroll_into_view_if_needed()
            foto(pg, f'novo-{plat}-{tema}-hoje')
            tela(14, tema)
            frases[tema] = q.locator('[data-ritmo]').first.inner_text()
            caso('Metas e Hoje com a mesma frase', frases[tema].startswith('Até o prazo') and frases[tema] in hoje, f'{hoje} | {frases[tema]}')
            q.locator('[data-ritmo]').first.scroll_into_view_if_needed()
            foto(pg, f'novo-{plat}-{tema}-metas')
            # Rede: filtro, aviso na linha, ficha sem conversa e contato sem Mensagem
            tela(21, tema)
            abrir_filtros(q)
            jan.locator('#mf-consentimento').select_option('sem_mensagens')
            foto(pg, f'novo-{plat}-{tema}-filtro')
            jan.get_by_role('button', name='Aplicar os filtros').click()
            pg.wait_for_timeout(700)
            linhas = q.locator('.conteudo tbody tr')
            ids = linhas.evaluate_all('(l) => l.map((x) => x.dataset.k)')
            caso('filtro Não autorizou: só quem não autorizou, com o aviso na linha', ids and not any(autorizou[i] for i in ids) and q.locator('.conteudo tbody .sem-mensagem').count() == len(ids), len(ids))
            foto(pg, f'novo-{plat}-{tema}-rede')
            q.locator('.conteudo tbody .linha-abrir').first.click()
            jan.locator('[data-sem-mensagem]').wait_for()
            caso('ficha sem botão de conversa', jan.locator("a[href*='wa.me'], a[href*='t.me']").count() == 0)
            foto(pg, f'novo-{plat}-{tema}-ficha-sem')
            jan.get_by_role('button', name='Registrar contato feito').click()
            tipos = jan.get_by_label('Como foi o contato').locator('option').all_inner_texts()
            caso('contato sem o tipo Mensagem', tipos == ['Escolha', 'Ligação', 'Visita', 'Evento'], tipos)
            fechar()
            # a seleção acompanha o que está à vista
            for i in range(2):
                q.locator('.conteudo tbody input[type=checkbox]').nth(i).check()
            barra = q.locator('.app > .barra-acao')
            caso('a barra aparece com 2 pessoas marcadas', barra.is_visible())
            foto(pg, f'novo-{plat}-{tema}-selecao')
            endereco('#/rede?visao=lista&mensagens=mensagens')
            caso('trocar o filtro limpa a seleção', not barra.is_visible() and q.locator('.conteudo tbody input:checked').count() == 0)
            ids = linhas.evaluate_all('(l) => l.map((x) => x.dataset.k)')
            caso('filtro Autorizou: só quem autorizou', ids and all(autorizou[i] for i in ids), len(ids))
            q.locator('.conteudo tbody .linha-abrir').first.click()
            jan.locator("a[href*='wa.me']").wait_for()
            caso('ficha de quem autorizou com o botão', jan.locator('[data-sem-mensagem]').count() == 0)
            foto(pg, f'novo-{plat}-{tema}-ficha-com')
            # Gastos: a marca muda também depois da aprovação
            tela(30, tema, 'coordenacao')
            linha = q.locator('.conteudo tbody tr', has_text='Coordenação').first
            linha.locator('.linha-abrir').first.click()
            jan.locator('[data-spce]').wait_for()
            caso('gasto aprovado e não lançado', jan.locator('[data-spce]').inner_text() == 'Não' and 'A aprovar' not in jan.inner_text())
            jan.get_by_role('button', name='Marcar como lançado').scroll_into_view_if_needed()
            foto(pg, f'novo-{plat}-{tema}-gasto')
            jan.get_by_role('button', name='Marcar como lançado').click()
            pg.wait_for_timeout(700)
            linha.locator('.linha-abrir').first.click()
            jan.locator('[data-spce]').wait_for()
            caso('a marca ficou gravada', jan.locator('[data-spce]').inner_text() == 'Sim')
            # Cenários: fonte, regra das sobras com a lei e valor de partida
            tela(29, tema)
            caso('o cartão do quociente diz a fonte', q.locator('[data-fonte]').first.inner_text() == 'Fonte das vagas e dos votos: não informada', q.locator('[data-fonte]').all_inner_texts())
            q.locator('.resultado dt .bt-ajuda').first.click()
            links = jan.locator('a[target="_blank"][rel="noopener noreferrer"]').evaluate_all('(l) => l.map((a) => new URL(a.href).hostname)')
            caso('a regra das sobras cita a lei e a decisão', links == ['www.tse.jus.br', 'www.planalto.gov.br', 'portal.stf.jus.br'], links)
            foto(pg, f'novo-{plat}-{tema}-sobras')
            fechar()
            for tipo, campo in [('Quociente eleitoral', '#cn-fonte'), ('Alianças', '#cn-tx-forte')]:
                q.locator('[data-acao=novo-cenario]').click()
                jan.get_by_label('Nome do cenário').fill('Cenário da prova')
                jan.get_by_label('Tipo de conta').select_option(label=tipo)
                jan.get_by_role('button', name='Continuar').click()
                jan.locator(campo).scroll_into_view_if_needed()
                foto(pg, f'novo-{plat}-{tema}-cenario-{campo[4:]}')
                if campo != '#cn-fonte':
                    jan.locator('.rotulo-ajuda .bt-ajuda').first.click()
                    caso('valor de partida dito no ?', 'Valor de partida; troque pelo da sua campanha. Não é dado oficial.' in jan.inner_text())
                    foto(pg, f'novo-{plat}-{tema}-partida')
                fechar()
        # Liderança: a lista, quem trouxe e o caminho da ficha ficam na rede dela
        tela(21, 'claro', 'lideranca')
        raiz = next(m['pessoa_id'] for m in base['membros'] if m['id'] == 'm-lider-c1')
        linhas = q.locator('.conteudo tbody tr')
        ids = linhas.evaluate_all('(l) => l.map((x) => x.dataset.k)')
        caso('Liderança: só a própria rede na lista', ids and all(na_rede_de(i, raiz) for i in ids), len(ids))
        nomes = {p['id']: p.get('nome_exibicao') or p['nome'] for p in base['pessoas']}
        fora = nomes[acima[raiz]]
        for i in range(3):
            q.locator('.conteudo tbody .linha-abrir').nth(i).click()
            jan.locator('.ficha-topo').wait_for()
            caso('Liderança: a ficha não mostra quem está acima dela', fora not in jan.inner_text(), fora)
            if i == 0:
                foto(pg, f'novo-{plat}-claro-ficha-lideranca')
            fechar()
        d['frase'] = frases
        ctx.close()
        print('  ', plat, d)
    return pv


# ---------------------------------------------------------------------- o que mudou no produto na versão 1.3
# As telas com faixa de filtros, além da Rede: tela da página, perfil da página, filtros no endereço e quantos ficam ligados.
FILTROS = [(24, 'coordenacao', 'convites?situacao=ativo&tipo=nomeado', 2), (30, 'coordenacao', 'gastos?situacao=a_aprovar&tipo=coordenacao', 2),
           (28, 'coordenacao', 'aliados?forca=forte&relacao=outro_partido', 2), (15, 'coordenacao', 'equipe?situacao=ativo&perfil=Coordena%C3%A7%C3%A3o%20regional', 2),
           (16, 'coordenacao', 'perfis?origem=criado', 1), (14, 'coordenacao', 'metas?situacao=aberta&alvo_tipo=municipio', 2),
           (29, 'coordenacao', 'simular?tipo=quociente', 1), (32, 'coordenacao', 'historico?acao=pessoa_registrar_contato&alvo_tipo=pessoa&periodo=7', 3),
           (10, 'organizacao', 'convites?situacao=ativo', 1), (9, 'organizacao', 'acessos?situacao=ativo&perfil=Organiza%C3%A7%C3%A3o%20(s%C3%B3%20n%C3%BAmeros)', 2),
           (16, 'organizacao', 'perfis?origem=fixo', 1), (32, 'organizacao', 'historico?alvo_tipo=pessoa&periodo=30', 2),
           (3, 'plataforma', 'organizacoes?tipo=frente&situacao=desativada', 2), (5, 'plataforma', 'plataforma_acessos?que=organizacao', 1),
           (6, 'plataforma', 'plataforma_historico?alvo_tipo=pessoa&periodo=30', 2)]
# As etiquetas ligadas e "Limpar filtros": quantas, inteiras na largura da tela e sem uma cobrir a outra.
VER_FILTROS = r"""() => {
  const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, W = d.documentElement.clientWidth, fora = [], abaixo = [];
  const pecas = [...d.querySelectorAll('.rede-filtros .toque[aria-pressed="true"]:not(.toque-duplo *), .rede-filtros .toque-duplo.ligado, .rede-filtros .chip, .rede-filtros [data-limpar]')].filter((e) => e.checkVisibility());
  const caixas = pecas.map((e) => e.getBoundingClientRect());
  caixas.forEach((r, i) => { if (r.left < 0 || r.right > W) fora.push('fora de lado: ' + pecas[i].textContent.trim());
    if (r.top < 0 || r.bottom > d.defaultView.innerHeight) abaixo.push(pecas[i].textContent.trim());
    caixas.slice(i + 1).forEach((o, k) => { if (r.left < o.right - 0.5 && o.left < r.right - 0.5 && r.top < o.bottom - 0.5 && o.top < r.bottom - 0.5) fora.push('sobreposto: ' + pecas[i].textContent.trim() + ' e ' + pecas[i + 1 + k].textContent.trim()); }); });
  const mais = [...d.querySelectorAll('.rede-filtros .mais-ligados')].find((e) => e.checkVisibility()), etiquetas = pecas.filter((e) => !e.matches('[data-limpar]'));
  const meios = [...etiquetas, ...(mais ? [mais] : [])].map((e) => { const r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2; });
  const total = Number((d.querySelector('[data-filtros]')?.textContent.match(/\d+/) || [0])[0]);
  return { n: etiquetas.length, mais: mais ? Number(mais.textContent.replace(/\D/g, '')) : 0, total, linha: !meios.length || Math.max(...meios) - Math.min(...meios) <= 2, limpar: pecas.some((e) => e.matches('[data-limpar]')), fora, abaixo, altura: d.defaultView.innerHeight };
}"""
# A árvore toda aberta: a soma dos ramos e do grupo, refeita linha a linha, e o que a tela diz.
LER_ARVORE = r"""() => {
  const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, n = (e) => parseInt((e?.textContent || '0').replace(/\D/g, ''), 10) || 0, ruins = [], nos = [];
  const soma = (ul) => [...ul.querySelectorAll(':scope > li:not(.arvore-mais)')].reduce((s, li) => {
    const no = li.querySelector(':scope > .no'), dentro = li.querySelector(':scope > .arvore');
    if (no.matches('.grupo')) { const t = Number(no.querySelector('[data-grupo]').dataset.grupo); if (soma(dentro) !== t) ruins.push(no.textContent.trim()); return s + t; }
    const eu = /^Candidatura/.test(no.querySelector('.no-quem .t-legenda').textContent) ? 0 : 1, rede = n(no.querySelector('[data-na-rede] b'));
    if ((dentro ? soma(dentro) : 0) !== rede) ruins.push(no.querySelector('.descer').textContent);
    if (eu) nos.push(no.querySelector('.descer').textContent);
    return s + eu + rede; }, 0);
  const total = soma(d.querySelector('.arvore'));
  return { total, nos: nos.length, unicos: new Set(nos).size, ruins, grupos: [...d.querySelectorAll('.no.grupo')].map((g) => g.innerText.replace(/\s+/g, ' ').trim()), nota: Number(d.querySelector('.arvore-nota [data-soma]').dataset.soma) };
}"""


def mudancas(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como web/regiao/claro. Pedaços: encaixe, regiao, historico, cenarios, gastos e filtros.
    O aparelho ios-inteiro é o iPhone de 390x844 inteiro, numa página larga; ios é o quadro da página em 390 px."""
    import csv
    pv = Prova('mudancas')
    exemplo = json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo']
    base, gestao = exemplo['base'], exemplo['gestao']
    gente = {p['id']: p for p in base['pessoas'] if p['campanha_id'] == 'c-renata' and p['papel'] != 'candidato' and not p.get('removido_em')}
    cidades = set(next(r for r in base['regioes'] if r['id'] == 'r-campinas')['municipios'])
    da_regiao = {i for i, p in gente.items() if p['municipio_cod'] in cidades}
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    for (w, h, qual) in [(1366, 768, 'web'), (390, 844, 'ios'), (1920, 1080, 'ios-inteiro')]:
        plat = qual.split('-')[0]
        if aparelho and qual != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h, accept_downloads=True)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        linhas = q.locator('.conteudo tbody tr')
        d = pv.dados[qual] = {'casos': 0}

        def caso(nome, cond, detalhe=''):
            d['casos'] += 1
            pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

        def tela(n, tema='claro', perfil=None):
            con.onde = f'mudancas {qual} {n} {tema}' + (f' {perfil}' if perfil else '')
            abrir(pg, f'tela-{n}', {'tema': tema, 'plataforma': plat, **({'perfil': perfil} if perfil else {})})
            pg.wait_for_timeout(400)

        def endereco(hash_):
            pg.evaluate(f"falarCom(quadros()[0], {{ tipo: 'hash', hash: '#/{hash_}' }})")
            pg.wait_for_timeout(700)

        def contagem():
            return int(re.sub(r'\D', '', re.search(r'[\d.]+', q.locator('.rede-topo .contagem').inner_text()).group(0)))

        def entrar_na_regiao(tema):
            # o jeito escrito na tela 1: o botão Coordenação regional preenche o e-mail e a senha
            tela(1, tema)
            q.locator('.perfil-teste', has_text='Coordenação regional').click()
            q.locator('.form-entrar [type=submit]').click()
            q.locator('.cabeca, .topo, nav').first.wait_for()
            pg.wait_for_timeout(900)
            con.onde = f'mudancas {qual} regiao {tema}'

        def baixar(botao):
            with pg.expect_download() as x:
                botao.click()
            return list(csv.reader(Path(x.value.path()).read_text(encoding='utf-8-sig').splitlines(), delimiter=';'))
        for tema in [x for x in TEMAS if so_tema in ('', x)]:
            if pedaco in ('', 'encaixe') and qual == 'ios-inteiro':
                # abrir direto cada tela: o Por trás pode crescer 1 linha depois do encaixe, e a moldura não pode passar do palco
                for t in json.loads((RAIZ / 'modelo' / 'telas.json').read_text(encoding='utf-8'))['telas']:
                    tela(t['numero'], tema, t['perfis'][0])
                    m = pg.evaluate(MEDIR)
                    caso(f"tela {t['numero']}: a moldura cabe inteira no palco", ok_medida(m), m)
            if pedaco in ('', 'regiao'):
                entrar_na_regiao(tema)
                foto(pg, f'v13-{qual}-{tema}-regiao-hoje')
                endereco('rede?visao=lista')
                caso('o Caminho e o Por trás acompanham a conta regional', pg.evaluate('[telaDaRota(), S.quadro.tela, S.quadro.perfil]') == [21, 21, 'coordenacao'], pg.evaluate('[telaDaRota(), S.quadro.tela, S.quadro.perfil]'))
                caso('Lista: 65 pessoas, só da região', contagem() == len(da_regiao) == 65 and len(gente) == 160, f'{contagem()} {len(da_regiao)} {len(gente)}')
                ids = linhas.evaluate_all('(l) => l.map((x) => x.dataset.k)')
                caso('Lista: nenhuma linha de fora', ids and set(ids) <= da_regiao, len(ids))
                quem = q.locator('.conteudo tbody td[data-rotulo="Quem trouxe"]').all_inner_texts()
                esperado = ['Pessoa de fora da sua área' if gente[i]['indicado_por'] not in da_regiao and gente[i]['nivel'] > 0 else None for i in ids]
                caso('Quem trouxe sempre com valor, e o termo só em quem veio de fora', len(quem) == len(ids) and all(t.strip() for t in quem) and [t == 'Pessoa de fora da sua área' for t in quem] == [bool(e) for e in esperado], quem[:6])
                foto(pg, f'v13-{qual}-{tema}-regiao-lista')
                linhas.nth(esperado.index('Pessoa de fora da sua área')).locator('.linha-abrir').click()
                jan.locator('.ficha-topo').wait_for()
                bloco = jan.get_by_text('Pessoa de fora da sua área')
                caso('ficha: Quem trouxe com o termo', bloco.count() == 1)
                bloco.scroll_into_view_if_needed()
                foto(pg, f'v13-{qual}-{tema}-regiao-ficha')
                q.locator('body').press('Escape')
                pg.wait_for_timeout(300)
                endereco('rede?visao=rede')
                q.locator('.arvore').first.wait_for()
                foto(pg, f'v13-{qual}-{tema}-regiao-arvore')
                topo = contagem()
                for _ in range(200):
                    aguardar(pg, "!document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument.querySelector('.arvore .esqueleto')")
                    x = q.locator('.arvore .abrir-ramo[aria-expanded=false], .arvore [data-mais]')
                    if not x.count():
                        break
                    x.first.click()
                r = pg.evaluate(LER_ARVORE)
                caso('árvore: alto, nota, soma e pessoas iguais à Lista', topo == r['nota'] == r['total'] == r['nos'] == 65 and not r['ruins'], r)
                caso('árvore: o grupo do alto diz de onde vieram as 44 pessoas', r['grupos'][0] == 'Trazidas por pessoas de fora da sua área 44 pessoas' and all('de fora da sua área' in x for x in r['grupos']), r['grupos'])
                d['grupo'] = r['grupos']
                foto(pg, f'v13-{qual}-{tema}-regiao-arvore-aberta')
                endereco('rede?visao=mapa')
                caso('Mapa: o mesmo total', contagem() == 65, contagem())
                foto(pg, f'v13-{qual}-{tema}-regiao-mapa')
            if pedaco in ('', 'historico'):
                # o exemplo não tem perfil restrito com Histórico: a prova dá essa tela ao perfil regional e põe 1 ação que cita pessoa de fora
                proprio = next(m['pessoa_id'] for m in gestao['membros'] if m['id'] == 'm-reg')  # o cadastro da própria conta nunca é de fora
                longe = next(p for i, p in gente.items() if i not in da_regiao and i != proprio)
                perto = gente[next(iter(da_regiao))]
                pagina_html = (RAIZ / 'index.html').read_text(encoding='utf-8')
                achado = re.search(r'(<script type="application/json" id="produto-dados">)(.*?)(</script>)', pagina_html, re.S)
                outro = json.loads(achado.group(2))
                g = outro['exemplo']['gestao']
                next(p for p in g['perfis'] if p['id'] == 'pf-renata-reg')['destinos'].append('historico')
                for p, hora in ((longe, '10'), (perto, '11')):
                    g['auditoria'].append({'quando': f'2026-12-05T{hora}:00:00-03:00', 'conta': 'regiao@multipliqueai.example', 'campanha_id': 'c-renata', 'organizacao_id': None,
                                           'acao': 'pessoa_registrar_contato', 'alvo_tipo': 'pessoa', 'alvo_id': p['id'], 'detalhe': {'afetadas': 1}})
                corpo = pagina_html[:achado.start(2)] + json.dumps(outro, ensure_ascii=False).replace('</', '<\\/') + pagina_html[achado.end(2):]
                rota = re.compile(re.escape(ORIGEM) + r'/index\.html')
                troca = lambda route: route.fulfill(content_type='text/html; charset=utf-8', body=corpo)  # noqa: E731
                ctx.route(rota, troca)
                entrar_na_regiao(tema)
                endereco('historico')
                t = q.locator('.conteudo').inner_text()
                caso('Histórico: a ação continua, com o termo no lugar da pessoa', t.lower().count('pessoa de fora da sua área') == 1 and contagem() >= 2, t[:400])
                caso('Histórico: sem o nome nem o identificador de quem está fora', longe['nome'] not in t and longe['id'] not in q.locator('.conteudo').inner_html(), longe['nome'])
                foto(pg, f'v13-{qual}-{tema}-regiao-historico')
                ctx.unroute(rota, troca)
            if pedaco in ('', 'cenarios'):
                tela(31, tema)
                cartao = q.locator('[data-planilha=cenarios]')
                cartao.scroll_into_view_if_needed()
                caso('Planilhas: o cartão conta cenários', cartao.locator('[data-linhas]').inner_text() == '5 cenários', cartao.inner_text())
                foto(pg, f'v13-{qual}-{tema}-planilhas')
                csv1 = baixar(cartao.get_by_role('button', name='Baixar'))
                caso('planilha de cenários: 10 colunas', csv1[0] == ['Cenário', 'Tipo', 'O que foi informado', 'Lista, candidatura ou cidade', 'Código IBGE da cidade', 'Número', 'Medida', 'Fonte', 'Criado em', 'Mudado em'], csv1[0])
                por = {c['nome']: c['parametros'] for c in gestao['cenarios'] if c['campanha_id'] == 'c-renata'}
                quantos = {n: 1 + len(p['listas']) if 'listas' in p else 1 + sum(sum(k in m for k in ('nossos', 'parceiro', 'eleitores')) for m in p['municipios']) if 'municipios' in p else 3 + len(p.get('referencia', [])) for n, p in por.items()}
                feitos = {n: sum(x[0] == n for x in csv1[1:]) for n in quantos}
                caso('planilha de cenários: 1 linha por número, em cada cenário', feitos == quantos and len(csv1) - 1 == sum(quantos.values()) == 34, f'{feitos} {quantos}')
                caso('planilha de cenários: toda linha com número, medida e fonte', all(x[5] and x[6] and x[7] for x in csv1[1:]))
                caso('planilha de cenários: valor de partida marcado onde ninguém informou', sum('(valor de partida)' in x[2] for x in csv1[1:]) == 3)
                d['linhas'] = len(csv1) - 1
                # achado do produto: gravar sem mexer nas taxas tira a marca. Só mede, não é falha da página
                tela(29, tema)
                q.locator('[data-acao=novo-cenario]').click()
                jan.get_by_label('Nome do cenário').fill('Cenário da prova')
                jan.get_by_label('Tipo de conta').select_option(label='Alianças')
                jan.get_by_role('button', name='Continuar').click()
                jan.get_by_role('button', name='Criar cenário').click()
                pg.wait_for_timeout(900)
                csv2 = baixar(q.locator('[data-baixar]'))
                d['marca depois de gravar sem mexer'] = [x[2] for x in csv2[1:] if x[0] == 'Cenário da prova']
            if pedaco in ('', 'gastos'):
                tela(30, tema, 'coordenacao')
                q.locator('.conteudo tbody tr', has_text='Coordenação').first.locator('.linha-abrir').first.click()
                pagos = jan.locator('.parcelas tbody tr')
                pagos.first.wait_for()
                lista = pagos.first.evaluate("(e) => getComputedStyle(e).display === 'grid'")
                caso('pagamentos em lista no celular e em tabela no computador', pagos.count() == 2 and lista == (plat == 'ios'), f'{pagos.count()} {lista}')
                larguras = jan.evaluate("(j) => [j, ...j.querySelectorAll('*')].filter((e) => !e.closest('thead') && !e.matches('.so-leitor') && /auto|scroll/.test(getComputedStyle(e).overflowX) && e.scrollWidth > e.clientWidth + 1).map((e) => e.className)")
                caso('a janela do gasto não rola de lado', not larguras, larguras)
                pagos.last.scroll_into_view_if_needed()
                foto(pg, f'v13-{qual}-{tema}-gasto')
            if pedaco in ('', 'filtros'):
                aberto = None
                for n, perfil, hash_, ligados in [(21, 'coordenacao', 'rede?visao=lista&celular=pendente&cidade=3509502&mensagens=sem_mensagens', 3), *FILTROS]:
                    if perfil != aberto:  # 1 abertura por perfil: as outras telas vêm pelo endereço
                        tela(n, tema, perfil)
                        aberto = perfil
                    con.onde = f'mudancas {qual} {n} {tema} {perfil}'
                    endereco(hash_)
                    caso(f'{hash_}: a página acompanha', pg.evaluate('telaDaRota()') == n, pg.evaluate('telaDaRota()'))
                    r = pg.evaluate(VER_FILTROS)
                    if plat == 'web':
                        caso(f'{hash_}: {ligados} etiquetas e Limpar filtros à vista', r['n'] == ligados and r['limpar'] and not r['fora'], r)
                    else:  # no celular, 1 linha: as etiquetas que cabem e "+N", ou só o botão com o número
                        soma = r['n'] + r['mais']
                        caso(f'{hash_}: {ligados} filtros, em 1 linha, somados', r['total'] == ligados and (soma == ligados or soma == 0 and ligados > 1) and r['linha'] and not r['fora'], r)
                    # no quadro baixo da página estreita, o cabeçalho rola junto: o que ficou abaixo se alcança rolando
                    caso(f'{hash_}: tudo na primeira altura da tela', not r['abaixo'] or r['altura'] <= 560, r)
                    if r['abaixo']:
                        d.setdefault('abaixo da dobra', {})[hash_] = r['abaixo']
                        if r['limpar']:
                            q.locator('.rede-filtros [data-limpar]').scroll_into_view_if_needed()
                            caso(f'{hash_}: Limpar filtros se alcança rolando', 'Limpar filtros' not in pg.evaluate(VER_FILTROS)['abaixo'])
                    if n in (21, 24, 15, 32, 3):
                        foto(pg, f'v13-{qual}-{tema}-filtros-{n}-{perfil}')
                    limpar_filtros(q, jan)
                    pg.wait_for_timeout(250)
                    r = pg.evaluate(VER_FILTROS)
                    caso(f'{hash_}: Limpar filtros tira todos', r['n'] == 0 and not r['limpar'], r)
        ctx.close()
        print('  ', qual, d)
    return pv


# ---------------------------------------------------------------------- o que mudou no produto na versão 1.4
def mudancas14(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como web/convite/claro. Pedaços: convite, rede, sair, convites, mapa, gestao e frente."""
    pv = Prova('mudancas14')
    exemplo = json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo']
    base, populacao, segmentos = exemplo['base'], exemplo['populacao'], exemplo['listas']['segmentos']
    gente = {p['id']: p for p in base['pessoas'] if p['campanha_id'] == 'c-renata' and p['papel'] != 'candidato' and not p.get('removido_em')}
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        linhas = q.locator('.conteudo tbody tr')
        d = pv.dados[plat] = {'casos': 0}

        def caso(nome, cond, detalhe=''):
            d['casos'] += 1
            pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

        def tela(n, tema, perfil='todos'):
            con.onde = f'mudancas14 {plat} {n} {tema} {perfil}'
            abrir(pg, f'tela-{n}', {'tema': tema, 'plataforma': plat, 'perfil': perfil})
            pg.wait_for_timeout(400)

        def endereco(hash_):
            pg.evaluate(f"falarCom(quadros()[0], {{ tipo: 'hash', hash: '#/{hash_}' }})")
            pg.wait_for_timeout(700)

        def texto():
            return q.locator('body').inner_text()
        inteiro = lambda s: int(re.sub(r'\D', '', s))  # noqa: E731
        for tema in [x for x in TEMAS if so_tema in ('', x)]:
            if pedaco in ('', 'convite'):
                tela(17, tema)
                t = texto()
                caso('convite: ano da eleição', 'Vereador · 2028' in t, t[:300])
                foto(pg, f'v14-{plat}-{tema}-convite')
                rotulos = [x.strip() for x in q.locator('.form-convite label').all_text_contents()]
                caso('convite: pede o CEP, e não rua, número, complemento, bairro nem nascimento', any(x.startswith('CEP') for x in rotulos)
                     and not [x for x in rotulos if re.match(r'(Rua|Número|Complemento|Bairro|Data de nascimento)', x)], rotulos)
                ate_o_campo(q, q.locator('.form-convite input[autocomplete=name]')).fill('Lívia Moraes')
                q.locator('.form-convite input[type=tel]').first.fill('19 99999 0101')
                ate_o_campo(q, q.locator('.form-convite input[autocomplete=postal-code]')).fill('13000-000')
                pg.wait_for_timeout(700)
                cidade = q.locator('.form-convite input[role=combobox]').first.input_value()
                caso('convite: o CEP acha a cidade', cidade.startswith('Campinas'), cidade)
                q.locator('.form-convite input[autocomplete=postal-code]').scroll_into_view_if_needed()
                foto(pg, f'v14-{plat}-{tema}-convite-cep')
                ate_o_campo(q, q.locator('[name=cons-cadastro]')).check()
                caso('convite: quem guarda o cadastro, à vista junto das autorizações', 'Quem guarda e vê o seu cadastro: a candidatura de ' in texto(), texto()[:600])
                q.locator('.form-convite [type=submit]').click()
                pg.wait_for_timeout(400)
                erro = q.locator('.form-convite .erro-form').inner_text()
                caso('convite: sem a marca de 16 anos, não envia', '16 anos ou mais' in erro, erro)
                q.locator('[name=cons-idade]').scroll_into_view_if_needed()
                foto(pg, f'v14-{plat}-{tema}-convite-idade')
                q.locator('[name=cons-idade]').check()
                q.locator('.form-convite [type=submit]').click()
                pg.wait_for_timeout(1200)
                caso('convite: com a marca, entra na rede', q.locator('.form-convite').count() == 0 and 'multipliqueai.com.br/' in texto(), texto()[:200])
            if pedaco in ('', 'rede'):
                tela(21, tema)
                abrir_filtros(q)
                nomes = {s['chave']: s['nome'] for s in segmentos}
                por = {}
                for p in gente.values():
                    por[p.get('segmento')] = por.get(p.get('segmento'), 0) + 1
                area = max((k for k in por if k), key=por.get)
                caso('Rede: o filtro tem as 21 áreas', jan.locator('#mf-segmento option').count() == 22, jan.locator('#mf-segmento option').count())
                jan.locator('#mf-segmento').select_option(area)
                foto(pg, f'v14-{plat}-{tema}-rede-filtro')
                jan.get_by_role('button', name='Aplicar os filtros').click()
                pg.wait_for_timeout(700)
                total = inteiro(re.search(r'[\d.]+', q.locator('.rede-topo .contagem').inner_text()).group(0))
                ids = linhas.evaluate_all('(l) => l.map((x) => x.dataset.k)')
                caso('Rede: a contagem da área é a do exemplo', total == por[area] and ids and all(gente[i]['segmento'] == area for i in ids), f'{total} {por[area]}')
                caso('Rede: a etiqueta do filtro fica à vista', nomes[area] in q.locator('.rede-filtros').inner_text())
                foto(pg, f'v14-{plat}-{tema}-rede-area')
            if pedaco in ('', 'sair'):
                tela(21, tema)
                endereco('rede?visao=lista&mensagens=mensagens')
                quem = linhas.first.evaluate('(l) => l.dataset.k')
                linhas.first.locator('.linha-abrir').first.click()
                jan.locator("a[href*='wa.me']").first.wait_for()
                jan.get_by_role('button', name='Registrar contato feito').click()
                jan.get_by_label('Como foi o contato').select_option(label='Ligação')
                jan.get_by_label('Resultado').select_option(label='Pediu para sair')
                foto(pg, f'v14-{plat}-{tema}-sair-registro')
                jan.locator('[type=submit], .bt.cheio').last.click()
                pg.wait_for_timeout(1200)
                if not jan.locator('.ficha-topo').count():
                    endereco('rede?visao=lista')
                    q.locator(f'.conteudo tbody tr[data-k="{quem}"] .linha-abrir').first.click()
                jan.locator('[data-sem-mensagem]').wait_for()
                caso('ficha: sem botão de mensagem depois de Pediu para sair', jan.locator("a[href*='wa.me'], a[href*='t.me']").count() == 0)
                foto(pg, f'v14-{plat}-{tema}-sair-ficha')
                q.locator('body').press('Escape')
            if pedaco in ('', 'convites'):
                tela(24, tema)
                partes = q.locator('.conteudo dl.mini-numeros').evaluate_all("(l) => l.map((x) => [x.querySelector('[data-entraram]')?.textContent || '0', x.querySelector('[data-origem]')?.textContent || ''])")
                lidos = [(inteiro(n), [inteiro(x) for x in re.findall(r'\d[\d.]*', o)]) for n, o in partes]
                caso('Convites: link e QR somam o total em cada cartão', any(n for n, _ in lidos) and all(sum(o) == n for n, o in lidos), lidos)
                d['convites com entrada'] = sum(1 for n, _ in lidos if n)
                q.locator('[data-origem]').first.scroll_into_view_if_needed()
                foto(pg, f'v14-{plat}-{tema}-convites')
            if pedaco in ('', 'mapa'):
                tela(23, tema)
                if plat == 'web':
                    q.locator('.indicadores button', has_text='por 1.000 habitantes').click()
                else:  # no celular, a medida é uma lista
                    q.locator('.mapa-medida select').select_option(label='Por 1.000 habitantes')
                pg.wait_for_timeout(600)
                q.locator('.legenda').scroll_into_view_if_needed()
                legenda = q.locator('.legenda').inner_text()
                caso('Mapa: a legenda diz a fonte e o ano', 'IBGE, Estimativas de População, 2026' in legenda, legenda)
                foto(pg, f'v14-{plat}-{tema}-mapa')
                endereco('rede?visao=mapa&cidade=3509502')
                br = f"{populacao['municipios']['3509502']:,}".replace(',', '.')
                caso('Mapa: a população de Campinas é a da base', f'População: {br}' in texto(), br)
                foto(pg, f'v14-{plat}-{tema}-mapa-cidade')
            if pedaco in ('', 'gestao'):
                for perfil, tem in [('todos', False), ('coordenacao', True), ('semnomes', False)]:
                    for n in (20, 25, 31):
                        tela(n, tema, perfil)
                        t = texto()
                        caso(f'tela {n}: gastos {"só" if tem else "nunca"} com este perfil', bool(re.search('gasto', t, re.I)) == (tem and n != 20), n)
                        foto(pg, f'v14-{plat}-{tema}-{n}-{perfil}')
            if pedaco in ('', 'frente') and plat == 'web' and tema == 'claro':
                # achado do produto, só medido: quem tem o Acesso total de uma organização abre os gastos da candidatura ligada
                con.onde = 'mudancas14 frente'
                abrir(pg, 'tela-7', {'perfil': 'organizacao'})
                src = pg.locator('.moldura iframe').first.evaluate('(f) => f.contentWindow.location.href')
                alvo = src.replace('&gastos=0', '').split('#')[0].replace('vez=', 'vez=x')
                pg.locator('.moldura iframe').first.evaluate('(f, u) => f.contentWindow.location.replace(u)', alvo + '#/candidaturas')
                pg.wait_for_timeout(1500)
                q.locator('.conteudo').get_by_role('button', name=re.compile('^Abrir')).first.click()
                pg.wait_for_timeout(1200)
                pg.locator('.moldura iframe').first.evaluate("(f) => { f.contentWindow.location.hash = '#/gestao'; }")
                pg.wait_for_timeout(1000)
                d['a Frente vê Gastos na candidatura ligada'] = 'Gastos' in texto()
        ctx.close()
        print('  ', plat, d)
    return pv


# ---------------------------------------------------------------------- o que mudou no produto na versão 1.5
def mudancas15(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como web/senha/claro. Pedaços: senha, criar, equipe, links, previa e janelas."""
    import cv2  # lê o QR como a câmera do celular
    pv = Prova('mudancas15')
    slug = next(c['slug'] for c in json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo']['base']['campanhas'] if c['id'] == 'c-renata')
    site = 'multipliqueai.com.br/'
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        d = pv.dados[plat] = {'casos': 0}

        def caso(nome, cond, detalhe=''):
            d['casos'] += 1
            pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

        def alvo(hash_, tema, perfil='todos'):
            con.onde = f'mudancas15 {plat} {hash_} {tema}'
            abrir(pg, hash_, {'tema': tema, 'plataforma': plat, 'perfil': perfil})
            pg.wait_for_timeout(300)

        def aviso_da_senha(nome):
            jan.locator('.senha-caixa').wait_for()
            t = jan.inner_text().replace('\u2011', '-')
            caso(f'{nome}: a janela da senha diz que a pessoa também recebeu um e-mail', 'também mandou um e-mail à pessoa' in t and 'aparece só agora' in t, t)
            jan.locator('[data-aviso]').scroll_into_view_if_needed()
            foto(pg, f'v15-{plat}-{tema}-senha-inicial-{nome}')

        for tema in [x for x in TEMAS if so_tema in ('', x)]:
            if pedaco in ('', 'senha'):
                alvo('passo-senha-pedir', tema)
                form = q.locator('[data-senha-codigo]')
                caso('Esqueci a senha: passo do e-mail', form.get_by_role('button', name='Enviar código').is_visible() and form.locator('input').count() == 1)
                foto(pg, f'v15-{plat}-{tema}-senha-1-email')
                vez = pg.evaluate('S.quadro.vez')
                ir(pg, 'passo-codigo-enviado')
                cartao = pg.locator('#palco .cartao-passo').inner_text()
                caso('código enviado: o cartão diz a validade', all(x in cartao for x in ('15 minutos', '5 tentativas', '1 uso')), cartao)
                foto(pg, f'v15-{plat}-{tema}-senha-2-sozinho')
                ir(pg, 'passo-senha-codigo')
                caso('o passo do código abre a tela de novo, já no código', pg.evaluate('S.quadro.vez') != vez and form.locator('input[autocomplete=one-time-code]').is_visible())
                t = form.inner_text()
                caso('passo do código: diz o código do exemplo e a regra da senha', 'No exemplo, o código é 000000.' in t and form.locator('#senha-nova').is_visible(), t)
                foto(pg, f'v15-{plat}-{tema}-senha-3-codigo')
                form.locator('input[autocomplete=one-time-code]').fill('111111')
                form.locator('#senha-nova').fill('exemplo-2027')
                form.locator('[type=submit]').click()
                q.locator('[data-senha-codigo] > .passo > [role=alert]:not(:empty)').wait_for()
                caso('código errado é recusado', 'não confere ou venceu' in form.inner_text(), form.inner_text())
                foto(pg, f'v15-{plat}-{tema}-senha-4-recusa')
                form.locator('input[autocomplete=one-time-code]').fill('000000')
                form.locator('[type=submit]').click()
                pg.wait_for_timeout(1500)
                caso('código certo: grava a senha e sai do formulário', form.count() == 0 and 'não confere' not in q.locator('body').inner_text(), q.locator('body').inner_text()[:200])
                foto(pg, f'v15-{plat}-{tema}-senha-5-entrou')
                ir(pg, 'passo-sessoes-terminam')
                caso('as sessões abertas terminam', 'todas as sessões abertas da conta terminam' in pg.locator('#palco .cartao-passo').inner_text())
            if pedaco in ('', 'criar'):
                for tipo, de, nome in (('Frente', 'a esta Frente', 'Frente Amostra'), ('Partido', 'a este Partido', 'Partido Amostra')):
                    alvo('tela-3', tema)
                    q.get_by_role('button', name=f'Criar {tipo}').first.click()
                    jan.locator('#og-nome').fill(nome)
                    if tipo == 'Partido':
                        jan.locator('#og-partido').press_sequentially('PEX')
                        jan.get_by_role('option').first.click()
                    for _ in range(2):
                        jan.locator('[data-continuar]').click()
                    esperado = site + nome.lower().replace(' ', '-')
                    caso(f'Criar {tipo}: o link já vem pronto', f'Link para ligar candidaturas {de}' in jan.inner_text() and jan.locator('.link-endereco').inner_text() == esperado, jan.locator('.link-endereco').inner_text())
                    foto(pg, f'v15-{plat}-{tema}-criar-{tipo.lower()}-link')
                    jan.get_by_role('button', name='Mudar o final do link').click()
                    jan.get_by_label('Final do link').fill('amostra-nova')
                    caso(f'Criar {tipo}: o final do link muda', jan.locator('.link-endereco').inner_text() == site + 'amostra-nova')
                    foto(pg, f'v15-{plat}-{tema}-criar-{tipo.lower()}-final')
                    jan.locator('#og-adm-nome').fill('Lia Amostra')
                    jan.locator('#og-adm-email').fill('lia.amostra@multipliqueai.example')
                    jan.get_by_role('button', name=f'Criar {tipo}').click()
                    aviso_da_senha(tipo.lower())
                alvo('tela-7', tema)
                q.get_by_role('button', name='Nova candidatura').first.click()
                jan.locator('#nc-nome').fill('Olga Amostra')
                jan.locator('#nc-urna').fill('Olga Amostra')
                jan.locator('[data-continuar]').click()
                jan.locator('#nc-cargo').select_option('depest')
                jan.locator('#nc-uf').select_option('SP')
                jan.locator('[data-continuar]').click()
                caso('Nova candidatura: o link já vem pronto', 'Link para as pessoas entrarem na rede desta candidatura' in jan.inner_text() and jan.locator('.link-endereco').inner_text() == site + 'olga-amostra', jan.inner_text()[:200])
                jan.get_by_role('button', name='Mudar o final do link').click()
                caso('Nova candidatura: Mudar o final do link abre o campo', jan.get_by_label('Final do link').input_value() == 'olga-amostra')
                foto(pg, f'v15-{plat}-{tema}-criar-candidatura-link')
                jan.locator('#nc-adm-nome').fill('Ivo Amostra')
                jan.locator('#nc-adm-email').fill('ivo.amostra@multipliqueai.example')
                jan.get_by_role('button', name='Criar candidatura').click()
                aviso_da_senha('candidatura')
            if pedaco in ('', 'equipe'):
                alvo('tela-15', tema)
                q.get_by_role('button', name='Incluir pessoa').first.click()
                jan.locator('#eq-nome').fill('Rui Amostra')
                jan.locator('#eq-email').fill('rui.amostra@multipliqueai.example')
                jan.locator('[type=submit], .bt.cheio').last.click()
                aviso_da_senha('equipe')
            if pedaco in ('', 'links'):
                alvo('tela-24', tema)
                links = q.locator('.conteudo .link-endereco').all_inner_texts()
                caso('Convites: todo link sai com o domínio do produto', links and all(x.startswith(site) for x in links), links)
                q.get_by_role('button', name=re.compile('^QR|Mostrar o QR|QR')).first.click()
                jan.locator('svg, canvas, img').first.wait_for()
                parado(pg)
                qr = f'v15-{plat}-{tema}-qr'
                foto(pg, qr)
                lido = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(FINAIS / f'{qr}.png')))[0]
                caso('QR: a câmera lê o link com o domínio do produto', lido.startswith('https://' + site), lido)
                q.locator('body').press('Escape')
                pg.wait_for_timeout(400)
                q.get_by_role('button', name='Criar convite').first.click()
                jan.locator('#lk-rotulo').fill('Festa da amostra')
                pg.wait_for_timeout(900)
                caso('Criar convite: o termo é Final do link', jan.get_by_label('Final do link').input_value() == 'festa-da-amostra' and f'Link: {site}festa-da-amostra' in jan.inner_text().replace('\u200b', ''), jan.inner_text())
                foto(pg, f'v15-{plat}-{tema}-criar-convite')
                alvo('tela-12', tema)
                caso('Ajustes: o link de convite inteiro', q.locator('.ficha-dados .link-endereco').inner_text() == site + slug)
                foto(pg, f'v15-{plat}-{tema}-ajustes')
                alvo('tela-11', tema)
                caso('Ligação: pede o link de convite da organização', q.get_by_label('Link de convite da organização').is_visible())
                foto(pg, f'v15-{plat}-{tema}-ligacao')
                caso('barra de endereço da moldura com o domínio do produto', pg.evaluate("P.dominio") + '/' == site)
            if pedaco in ('', 'previa'):
                alvo('passo-link-reservado', tema)
                t = pg.locator('#palco .cartao-passo').inner_text()
                caso('prévia única e site fora dos buscadores', 'mesma figura e o mesmo texto para todo convite' in t and 'não aparecer na busca' in t, t)
                foto(pg, f'v15-{plat}-{tema}-previa')
                alvo('passo-aviso-conta', tema)
                t = pg.locator('#palco .cartao-passo').inner_text().replace('\u2011', '-')
                caso('e-mail de conta criada: não leva a senha', 'O e-mail não leva a senha' in t, t)
                foto(pg, f'v15-{plat}-{tema}-aviso-conta')
            if pedaco in ('', 'janelas'):
                alvo('passo-codigo-enviado', tema)
                pg.evaluate("ACOES.portras('avisos')")
                parado(pg)
                caso('Por trás, Avisos: os limites do e-mail', '80 por dia no total' in pg.inner_text('#janela-corpo'), pg.inner_text('#janela-corpo')[:300])
                foto(pg, f'v15-{plat}-{tema}-portras-avisos')
                for aba in ['ecossistema', 'integracao', 'identidade', 'falta', 'usos', 'tabelas', 'perfis', 'telas']:
                    pg.evaluate(f"ACOES.tecnica('{aba}')")
                    parado(pg)
                    t = pg.inner_text('#janela-corpo')
                    caso(f'{aba}: o fornecedor do e-mail só no Ecossistema', ('Resend' in t) == (aba == 'ecossistema'))
                    # o corpo da Parte técnica rola por dentro, então a medida é nele e no corpo da janela
                    fora = pg.eval_on_selector_all('#janela-corpo, #janela-corpo .tec-corpo', "(l) => l.filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => [e.className, e.scrollWidth, e.clientWidth])")
                    caso(f'{aba}: nada cortado do lado', not fora, fora)
                    if aba == 'identidade':
                        logos = pg.eval_on_selector_all('#janela .marca-logo', "(l) => l.map((e) => [e.getBoundingClientRect().width, /^url\\(.data:image/.test(getComputedStyle(e).backgroundImage)])")
                        caso('identidade: as 2 logos à vista', len(logos) == 2 and all(x[0] > 100 and x[1] for x in logos), logos)
                    if aba == 'ecossistema':
                        caso('ecossistema: plano do e-mail e domínio', '100 por dia e 3.000 por mês' in t and 'valor não informado' in t)
                        pg.locator('#janela .eco-servico', has_text='Resend').last.scroll_into_view_if_needed()
                    foto(pg, f'v15-{plat}-{tema}-tecnica-{aba}')
                    pg.click('#janela-fechar')
                    pg.wait_for_timeout(250)
        ctx.close()
        print('  ', plat, d)
    return pv


# ---------------------------------------------------------------------- o que mudou no produto na versão 1.6
# A janela do produto: dentro do quadro, sem rolar de lado, e cada botão do pé inteiro à vista.
VER_JANELA = r"""() => {
  const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, W = d.documentElement.clientWidth, H = d.defaultView.innerHeight;
  const js = [...d.querySelectorAll('dialog[open]')], j = js[0], corpo = [...j.querySelectorAll('.janela-corpo')].find((e) => e.checkVisibility()), r = j.getBoundingClientRect();
  const pe = [...j.querySelectorAll('.pe-janela')].find((e) => e.checkVisibility()), bts = pe ? [...pe.querySelectorAll('button')].filter((e) => e.checkVisibility()) : [];
  const dentro = (e) => { const b = e.getBoundingClientRect(); return b.left >= r.left - 1 && b.right <= r.right + 1 && b.top >= r.top - 1 && b.bottom <= r.bottom + 1; };
  return { abertas: js.length, cabe: r.left >= 0 && r.top >= 0 && r.right <= W + 0.5 && r.bottom <= H + 0.5, centro: Math.abs(r.left + r.right - W) < 3, lado: corpo.scrollWidth > corpo.clientWidth + 1,
    rola: corpo.scrollHeight > corpo.clientHeight + 1, botoes: bts.length, presos: bts.every(dentro), alto: corpo.scrollTop };
}"""
# O material: fundo vivo, cartões com sombra e luz, e o que se move sem parar.
VER_VIDRO = r"""() => [...document.querySelectorAll('.moldura-caixa:not([hidden]) iframe')].map((f) => {
  const d = f.contentDocument, v = d.defaultView, luz = d.querySelector('.fundo-vivo i'), cartoes = [...d.querySelectorAll('.cartao, .lista, .rede-topo, .topo')].filter((e) => e.checkVisibility());
  const raiz = d.scrollingElement;
  return { fundo: !!luz && /radial-gradient/.test(v.getComputedStyle(luz).backgroundImage), laco: d.getAnimations().filter((a) => a.effect.getTiming().iterations === Infinity).length, animacoes: d.getAnimations().length,
    cartoes: cartoes.length, comSombra: cartoes.filter((e) => v.getComputedStyle(e).boxShadow !== 'none').length, rolaPagina: raiz.scrollHeight > raiz.clientHeight + 1 || raiz.scrollWidth > raiz.clientWidth + 1,
    letra: parseFloat(v.getComputedStyle(d.documentElement).fontSize), dentro: [v.innerWidth, v.innerHeight] };
})"""
COM_FILTROS = {3: 'plataforma', 5: 'plataforma', 6: 'plataforma', 9: 'organizacao', 10: 'organizacao', 14: 'coordenacao', 16: 'coordenacao', 27: 'coordenacao', 29: 'coordenacao', 32: 'coordenacao', 15: 'coordenacao', 21: 'coordenacao', 22: 'coordenacao', 23: 'coordenacao', 24: 'coordenacao', 28: 'coordenacao', 30: 'coordenacao'}


def mudancas16(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como ios/filtros/claro. Pedaços: vidro, filtros, acesso, link, nome, sair e textos.
    O aparelho larga abre a página em 1920 e em 3840 px: a moldura cheia, a letra que cresce e "Ampliar a tela".
    O aparelho baixa abre o celular em janela muito baixa: o menu inteiro e miolo para rolar."""
    pv = Prova('mudancas16')
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    temas = [x for x in TEMAS if so_tema in ('', x)]
    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios'), (412, 915, 'android')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        d = pv.dados[plat] = {'casos': 0}
        celular = plat != 'web'

        def caso(nome, cond, detalhe=''):
            d['casos'] += 1
            pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

        def alvo(hash_, tema, perfil='todos', pagina=None):
            con.onde = f'mudancas16 {plat} {hash_} {tema}'
            abrir(pagina or pg, hash_, {'tema': tema, 'plataforma': plat, 'perfil': perfil})
            (pagina or pg).wait_for_timeout(300)

        def janela_boa(nome, com_pe=True):
            pg.wait_for_timeout(500)
            r = pg.evaluate(VER_JANELA)
            caso(f'{nome}: 1 janela no centro, inteira, sem rolar de lado', r['abertas'] == 1 and r['cabe'] and r['centro'] and not r['lado'], r)
            if com_pe:
                caso(f'{nome}: os botões ficam presos no pé, à vista', r['botoes'] >= 1 and r['presos'], r)
            return r
        for tema in temas:
            if pedaco in ('', 'vidro'):
                for n in (20, 21, 25):
                    alvo(f'tela-{n}', tema)
                    r = pg.evaluate(VER_VIDRO)[0]
                    caso('vidro: fundo vivo que se move e toda peça com luz e sombra', r['fundo'] and r['laco'] == 1 and r['cartoes'] > 0 and r['comSombra'] >= 0.5 * r['cartoes'], r)
                    caso('a página do produto não rola; só o miolo', not r['rolaPagina'], r)
                    foto(pg, f'v16-{plat}-{tema}-vidro-{n}')
                quieto, pq = contexto(b, con, w, h, reduced_motion='reduce')
                alvo('tela-20', tema, pagina=pq)
                r = pq.evaluate(VER_VIDRO)[0]
                caso('reduzir movimento: vidro sem nenhuma animação', r['fundo'] and r['animacoes'] == 0, r)
                quieto.close()
            if pedaco in ('', 'filtros'):
                for n, perfil in COM_FILTROS.items():
                    alvo(f'tela-{n}', tema, perfil)
                    botao = q.locator('[data-filtros]')
                    caso('botão Filtros só no celular', botao.is_visible() == celular)
                    if not celular:
                        continue
                    if n == 27:  # Pedidos de exclusão é a Rede com esse filtro já ligado
                        caso('Pedidos: o filtro da própria tela conta no botão', botao.inner_text() == 'Filtros (1)', botao.inner_text())
                        continue
                    caso('nenhum filtro ligado: botão sem número', botao.inner_text() == 'Filtros', botao.inner_text())
                    foto(pg, f'v16-{plat}-{tema}-filtros-{n}')
                    botao.click()
                    janela_boa('Filtros')
                    foto(pg, f'v16-{plat}-{tema}-filtros-{n}-janela')
                    campo = jan.locator('select:not([name=visao])').first  # em Gastos, a visão tem prova própria
                    campo.select_option(index=1)
                    jan.get_by_role('button', name='Aplicar os filtros').click()
                    pg.wait_for_timeout(700)
                    r = pg.evaluate(VER_FILTROS)
                    caso('1 filtro ligado: número no botão e etiqueta à vista', botao.inner_text() == 'Filtros (1)' and r['n'] == 1 and not r['fora'], f'{botao.inner_text()} {r}')
                    if not r['limpar']:
                        botao.click()
                        caso('sem lugar na linha, Limpar filtros fica na janela', jan.locator('[data-limpar-tudo]').is_visible())
                        q.locator('body').press('Escape')
                        pg.wait_for_timeout(300)
                    foto(pg, f'v16-{plat}-{tema}-filtros-{n}-ligado')
                    q.locator('.rede-filtros .ligados button:not([data-limpar])').last.click()
                    pg.wait_for_timeout(500)
                    r = pg.evaluate(VER_FILTROS)
                    caso('o x da etiqueta tira o filtro', r['n'] == 0 and botao.inner_text() == 'Filtros', r)
            if pedaco in ('', 'acesso'):
                for lugar, perfis_do_lugar in (('Frente Exemplo', ['Acesso total', 'Organização (só números)']), ('Renata Lobo', None)):
                    alvo('tela-5', tema, 'plataforma')
                    q.locator('.conteudo tbody tr', has_text=lugar).first.locator('button, a').first.click()
                    q.locator('[data-acao=incluir-acesso]').click()
                    janela_boa('Incluir acesso')
                    nomes = [x for x in jan.locator('#eq-perfil option').all_inner_texts() if x != 'Escolha']
                    caso(f'{lugar}: todos os perfis do lugar', len(nomes) >= 2 and (perfis_do_lugar is None or sorted(nomes) == perfis_do_lugar), nomes)
                    caso(f'{lugar}: a janela diz quais são e como criar outro', all(x in jan.locator('#eq-perfil-d').inner_text() for x in ['Perfis deste lugar', 'Gestão, Perfis', *nomes]), jan.locator('#eq-perfil-d').inner_text())
                    jan.locator('#eq-perfil').scroll_into_view_if_needed()
                    foto(pg, f'v16-{plat}-{tema}-acesso-{lugar.split()[0].lower()}')
            if pedaco in ('', 'link'):
                for nome, tela, botao, campos in (('Frente', 3, 'Criar Frente', {'#og-nome': 'Frente Amostra'}), ('Partido', 3, 'Criar Partido', {'#og-nome': 'Partido Amostra'}), ('candidatura', 7, 'Nova candidatura', {'#nc-nome': 'Olga Amostra', '#nc-urna': 'Olga Amostra'})):
                    alvo(f'tela-{tela}', tema)
                    q.get_by_role('button', name=botao).first.click()
                    for c, v in campos.items():
                        jan.locator(c).fill(v)
                    if nome == 'Partido':
                        jan.locator('#og-partido').press_sequentially('PEX')
                        jan.get_by_role('option').first.click()
                    janela_boa(f'{nome}, passo 1')
                    jan.locator('[data-continuar]').click()
                    if nome == 'candidatura':
                        jan.locator('#nc-cargo').select_option('depest')
                        jan.locator('#nc-uf').select_option('SP')
                    janela_boa(f'{nome}, passo 2')
                    jan.locator('[data-continuar]').click()
                    r = janela_boa(f'{nome}, passo 3')
                    link = jan.locator('.link-endereco').bounding_box()
                    corpo = jan.locator('.janela-corpo').last.bounding_box()
                    pe = jan.locator('.pe-janela').last.bounding_box()
                    caso(f'{nome}: o passo 3 abre no alto, com o link pronto à vista', r['alto'] == 0 and link['y'] >= corpo['y'] and link['y'] + link['height'] <= pe['y'] + 1, f'{r} {link} {corpo} {pe}')
                    foto(pg, f'v16-{plat}-{tema}-link-{nome.lower()}')
                    if nome != 'candidatura':
                        jan.locator('#og-adm-nome').fill('Lia Amostra')
                        jan.locator('#og-adm-email').fill('lia.amostra@multipliqueai.example')
                        jan.get_by_role('button', name=f'Criar {nome}').click()
                        jan.locator('.senha-caixa').wait_for()
                        titulo = jan.locator('h2').first.inner_text()
                        caso(f'{nome}: o título não repete o tipo', titulo == {'Frente': 'Frente Amostra criada', 'Partido': 'Partido Amostra criado'}[nome], titulo)
                        janela_boa(f'{nome}, senha inicial')
            if pedaco in ('', 'nome'):
                alvo('tela-16', tema)
                q.locator('[data-acao]', has_text='Criar perfil').first.click()
                jan.locator('#pf-nome').fill(' coordenacao   REGIONAL ')
                for _ in range(4):
                    if jan.locator('[data-continuar]').is_visible():
                        if not jan.locator('input[type=checkbox]:checked').count() and jan.locator('input[type=checkbox]:visible').count():
                            jan.locator('input[type=checkbox]:visible').first.check()
                        jan.locator('[data-continuar]').click()
                        pg.wait_for_timeout(250)
                if jan.locator('.pe-janela button[type=submit]').is_visible():
                    jan.locator('.pe-janela button[type=submit]').click()
                pg.wait_for_timeout(900)
                caso('nome de perfil repetido: a tela recusa e diz o motivo', 'Já existe um perfil com este nome. Escolha outro nome.' in jan.inner_text(), jan.inner_text()[-300:])
                janela_boa('Criar perfil')
                foto(pg, f'v16-{plat}-{tema}-nome-repetido')
            if pedaco in ('', 'sair'):
                alvo('tela-20', tema)
                q.locator('.topo button').last.click()
                jan.get_by_role('button', name='Sair', exact=True).click()
                aguardar(pg, 'telaDaRota() === 1')
                pg.wait_for_timeout(700)
                t = q.locator('body').inner_text()
                caso('Sair: a tela Entrar abre sem aviso de sessão', q.locator('.form-entrar').is_visible() and 'A sua sessão terminou' not in t, t[:200])
                foto(pg, f'v16-{plat}-{tema}-sair')
            if pedaco in ('', 'textos'):
                for n in [t['numero'] for t in json.loads((RAIZ / 'modelo' / 'telas.json').read_text(encoding='utf-8'))['telas'] if t['numero'] != 30]:
                    com = pg.evaluate(f"telaPorNumero.get({n}).secoes.filter((s) => s.titulo === 'Filtros no celular').length") if n != 1 else None
                    if n == 1:
                        alvo('tela-1', tema)
                        continue
                    caso(f'tela {n}: a ajuda dos filtros só onde o botão existe', com == (1 if n in COM_FILTROS else 0), com)
                alvo('tela-24', tema)
                pg.evaluate("ACOES['passo-sobre']()")
                parado(pg)
                caso('o ? do passo explica o botão Filtros', 'No celular, os filtros ficam no botão Filtros' in pg.inner_text('#janela-corpo'))
                pg.locator('#janela h3', has_text='Filtros no celular').scroll_into_view_if_needed()
                foto(pg, f'v16-{plat}-{tema}-sobre-filtros')
                pg.evaluate("ACOES.tecnica('identidade')")
                parado(pg)
                t = pg.inner_text('#janela-corpo')
                caso('identidade: vidro em 3 alturas, miolo e efeitos', all(x.lower() in t.lower() for x in ('vidro em 3 alturas', 'Superfície', 'Elevada', 'só o miolo rola', 'Fundo vivo', '30 px')))
                pg.locator('#janela h3', has_text='vidro em 3 alturas').scroll_into_view_if_needed()
                foto(pg, f'v16-{plat}-{tema}-identidade')
        ctx.close()
        print('  ', plat, d)
    # janela muito baixa: o menu do produto cabe inteiro na moldura do celular e sobra miolo para rolar
    for (w, h) in [(280, 480), (360, 640), (844, 390)]:
        if aparelho not in ('', 'baixa'):
            continue
        ctx, pg = contexto(b, con, w, h)
        d = pv.dados[f'{w}x{h}'] = {'casos': 0}
        for tema in temas:
            for plat in ('ios', 'android'):
                for n in (21, 15):
                    con.onde = f'mudancas16 baixa {w}x{h} {plat} {n} {tema}'
                    abrir(pg, f'tela-{n}', {'tema': tema, 'plataforma': plat})
                    pg.wait_for_timeout(500)
                    r = pg.evaluate("""() => { const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, H = d.defaultView.innerHeight;
                      const barra = [...d.querySelectorAll('nav')].filter((e) => e.checkVisibility() && !e.closest('.conteudo')).map((e) => e.getBoundingClientRect().bottom), m = d.querySelector('.conteudo');
                      return { alto: H, menu: barra.length ? Math.max(...barra) : null, miolo: m.clientHeight }; }""")
                    d['casos'] += 1
                    d[f'{plat} {n}'] = r
                    pv.conferir(r['menu'] is not None and r['menu'] <= r['alto'] + 1 and r['miolo'] >= 48, f'{con.onde}: menu inteiro e miolo de 48 px (1 linha de toque) ou mais: {r}')
                    foto(pg, f'v16-baixa-{w}-{plat}-{tema}-{n}')
        ctx.close()
        print('  ', f'{w}x{h}', d)
    for (w, h, letra) in [(1920, 1080, 16), (3840, 2160, 24)]:
        if aparelho not in ('', 'larga'):
            continue
        ctx, pg = contexto(b, con, w, h)
        d = pv.dados[str(w)] = {'casos': 0}
        for tema in temas:
            for n in (20, 21, 25):
                con.onde = f'mudancas16 larga {w} {n} {tema}'
                abrir(pg, f'tela-{n}', {'tema': tema})
                for onde in ('palco', 'expansao-palco'):
                    if onde != 'palco':
                        pg.evaluate("ACOES['palco-expandir']()")
                        esperar_tela(pg)
                    pg.wait_for_timeout(700)
                    m = pg.evaluate(f"(() => {{ const p = document.getElementById('{onde}').getBoundingClientRect(), f = document.querySelector('#{onde} .moldura').getBoundingClientRect(); return {{ parte: f.width * f.height / (p.width * p.height), passa: f.left < p.left - 1 || f.right > p.right + 1 || f.top < p.top - 1 || f.bottom > p.bottom + 1 }}; }})()")
                    r = pg.evaluate(VER_VIDRO)[0]
                    d['casos'] += 2
                    pv.conferir(m['parte'] >= 0.97 and not m['passa'], f'{con.onde} {onde}: a moldura enche a mesa: {m}')
                    pv.conferir(r['letra'] >= letra and not r['rolaPagina'], f'{con.onde} {onde}: letra da tela larga: {r}')
                    conferir_tela(pv, pg, f'{con.onde} {onde}')
                    d[f'{n} {onde}'] = [r['dentro'], round(r['letra'], 1), round(m['parte'], 3)]
                    foto(pg, f'v16-larga-{w}-{tema}-{n}-{onde}')
        ctx.close()
        print('  ', w, d)
    return pv


# ---------------------------------------------------------------------- o que mudou no produto na versão 1.7
# O passo do convite à vista: título, botões inteiros na largura, texto sem corte de lado e o que falta rolar.
VER_PASSO = r"""() => {
  const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, v = d.defaultView, W = d.documentElement.clientWidth, H = v.innerHeight, f = d.querySelector('.form-convite.em-passos'), m = d.querySelector('main');
  const vis = (e) => e.checkVisibility({ visibilityProperty: true }) && e.getBoundingClientRect().width > 2;
  const pecas = [...f.querySelectorAll('input, select, button, label, legend, p, h3')].filter(vis).filter((e) => !e.closest('.convite-titulo, .so-leitor, [hidden]'));
  const fora = pecas.filter((e) => { const r = e.getBoundingClientRect(); return r.left < -0.5 || r.right > W + 0.5; }).map((e) => e.textContent.trim().slice(0, 30) || e.name);
  const campos = pecas.filter((e) => e.matches('input:not([type=checkbox]):not([type=radio]), select, button')), cobre = [];
  campos.forEach((a, i) => campos.slice(i + 1).forEach((b) => { const x = a.getBoundingClientRect(), y = b.getBoundingClientRect(); if (!a.contains(b) && x.left < y.right - 1 && y.left < x.right - 1 && x.top < y.bottom - 1 && y.top < x.bottom - 1) cobre.push(a.id + '+' + b.id); }));
  const c = f.getBoundingClientRect(), aut = [...f.querySelectorAll('.consentimentos > .autorizacao')].filter(vis).map((e) => e.getBoundingClientRect());
  return { cartao: [Math.round(c.left), Math.round(c.right)], vaos: aut.slice(1).map((a, i) => Math.round(a.top - aut[i].bottom)), alturas: [...f.querySelectorAll('.passos-fim button')].filter(vis).map((e) => Math.round(e.getBoundingClientRect().top)), titulo: f.querySelector('.passos-topo').innerText.replace(/\s+/g, ' ').trim(), dentro: [W, H], fora, cobre, botoes: [...f.querySelectorAll('.passos-fim button')].filter(vis).map((e) => e.textContent.trim()), rola: Math.max(0, m.scrollHeight - m.clientHeight), ultimo: vis(f.querySelector('[type=submit]')) };
}"""


def mudancas17(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como ios/passos/claro. Pedaços: equipe, gastos, passos, ano, dados, link, acesso, mapa, marca e textos.
    O aparelho baixa anda no convite em passos nas janelas 280x480, 360x640 e 844x390. O aparelho larga mede Hoje e Gestão com 1.366 px ou mais por dentro."""
    pv = Prova('mudancas17')
    exemplo = json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo']
    hoje = exemplo['base']['agora'][:10]
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    temas = [x for x in TEMAS if so_tema in ('', x)]
    site = 'multipliqueai.com.br/'

    def proxima(resto):
        """O ano da próxima eleição, refeito aqui: 1º domingo de outubro, de 4 em 4 anos."""
        from datetime import date, timedelta
        dia = date.fromisoformat(hoje)
        for ano in range(dia.year, dia.year + 9):
            um = date(ano, 10, 1)
            if ano % 4 == resto and dia <= um + timedelta(days=(6 - um.weekday()) % 7):
                return str(ano)

    def andar_nos_passos(pg, q, caso, nome, pasta):
        """Preenche e anda até o fim. Devolve os títulos."""
        titulos = []
        for _ in range(9):
            r = pg.evaluate(VER_PASSO)
            titulos.append(r['titulo'])
            caso(f"{nome}, {r['titulo']}: nada fora da largura, nada sobreposto e os botões existem", not r['fora'] and not r['cobre'] and len(r['botoes']) == (1 if len(titulos) == 1 else 2), r)
            if r['dentro'][1] >= 340:
                caso(f"{nome}, {r['titulo']}: o passo cabe sem rolar", r['rola'] <= 1, r)
            caso(f"{nome}, {r['titulo']}: os 2 botões na mesma linha", len(set(r['alturas'])) == 1, r)
            if r['dentro'][0] >= 700:
                caso(f"{nome}, {r['titulo']}: o cartão no centro", abs(r['cartao'][0] - (r['dentro'][0] - r['cartao'][1])) <= 2, r)
            caso(f"{nome}, {r['titulo']}: as autorizações não se encostam", all(x >= 8 for x in r['vaos']), r)
            q.locator('.form-convite .passos-fim button:visible').last.scroll_into_view_if_needed()
            caso(f"{nome}, {r['titulo']}: o botão se alcança", q.locator('.form-convite .passos-fim button:visible').last.is_visible())
            foto(pg, f'{pasta}-passo-{len(titulos)}')
            f = q.locator('.form-convite')
            for sel, valor in (('input[autocomplete=name]', 'Lívia Moraes'), ('input[type=tel]', '19 99999 0101'), ('input[type=email]', 'livia@multipliqueai.example')):
                c = f.locator(sel).first
                if c.count() and c.is_visible():
                    c.fill(valor)
            cep = f.locator('input[autocomplete=postal-code]')
            if cep.count() and cep.is_visible() and not f.locator('input[role=combobox]').first.input_value():
                cep.fill('13000-000')
                pg.wait_for_timeout(700)
            if r['ultimo']:
                break
            f.locator('[data-continuar]').click()
            pg.wait_for_timeout(120)
        for c in ('cons-cadastro', 'cons-idade'):
            if q.locator(f'[name={c}]').count():
                q.locator(f'[name={c}]').check()
        q.locator('.form-convite [type=submit]').click()
        q.locator('.link-proprio').first.wait_for()
        caso(f'{nome}: o envio entra na rede', site in q.locator('body').inner_text())
        foto(pg, f'{pasta}-pronto')
        return titulos

    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios'), (412, 915, 'android')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        d = pv.dados[plat] = {'casos': 0}
        celular = plat != 'web'

        def caso(nome, cond, detalhe=''):
            d['casos'] += 1
            pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

        def alvo(hash_, tema, perfil='todos'):
            con.onde = f'mudancas17 {plat} {hash_} {tema}'
            abrir(pg, hash_, {'tema': tema, 'plataforma': plat, 'perfil': perfil})
            pg.wait_for_timeout(300)

        def janela_boa(nome):
            pg.wait_for_timeout(400)
            r = pg.evaluate(VER_JANELA)
            caso(f'{nome}: 1 janela inteira, sem rolar de lado, com os botões presos', r['abertas'] == 1 and r['cabe'] and not r['lado'] and r['botoes'] >= 1 and r['presos'], r)

        def no_quadro(pagina, busca, hash_='', conta='', acesso=''):
            pg.evaluate(f"Object.assign(S.quadro, {{ pagina: '{pagina}', busca: '{busca}', hash: '{hash_}', conta: '{conta}', acesso: '{acesso}', roteiro: '', vez: novaVez() }}); renderPalco()")
            esperar_tela(pg)
            pg.wait_for_timeout(500)
        for tema in temas:
            if pedaco in ('', 'equipe'):
                alvo('tela-15', tema, 'coordenacao')
                pedidos, ver = q.locator('.pedidos-caixa'), q.locator('[data-ver-pedidos-acesso]')
                caso('Equipe: o botão Ver dos pedidos só no celular', ver.is_visible() == celular)
                caso('Equipe: os pedidos começam recolhidos no celular e abertos no computador', pedidos.locator('.linhas-simples').first.is_visible() != celular)
                if celular:
                    r = pg.evaluate("() => { const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, m = d.querySelector('.conteudo').getBoundingClientRect(), l = d.querySelector('.conteudo tbody').getBoundingClientRect(); return { linhas: [...d.querySelectorAll('.conteudo tbody tr')].filter((e) => e.getBoundingClientRect().top < m.bottom).length, parte: +((m.bottom - l.top) / m.height).toFixed(2) }; }")
                    d[f'Equipe, lista à vista, {tema}'] = r
                    caso('Equipe: a lista aparece ao abrir', r['linhas'] >= 1, r)
                    caixa, lista = pedidos.bounding_box(), q.locator('.conteudo tbody').bounding_box()
                    caso('Equipe: o aviso do pedido vem antes da lista, em 1 linha', caixa['y'] + caixa['height'] <= lista['y'] + 1 and caixa['height'] <= 80, f'{caixa} {lista}')
                    ver.click()
                    caso('Equipe: Ver abre os pedidos', pedidos.locator('.linhas-simples').first.is_visible() and ver.inner_text() == 'Esconder')
                foto(pg, f'v17-{plat}-{tema}-equipe-pedidos')
            if pedaco in ('', 'gastos'):
                alvo('tela-30', tema, 'coordenacao')
                caso('Gastos: a visão fica no cabeçalho só no computador', q.locator('.visoes [data-ver=pessoa]').is_visible() != celular)
                foto(pg, f'v17-{plat}-{tema}-gastos')
                if celular:
                    q.locator('[data-filtros]').click()
                    janela_boa('Gastos, Filtros')
                    foto(pg, f'v17-{plat}-{tema}-gastos-janela')
                    jan.locator('[name=visao]').select_option('pessoa')
                    caso('Gastos: Por pessoa deixa os outros filtros parados', all(x.is_disabled() for x in jan.locator('select:not([name=visao])').all()))
                    jan.get_by_role('button', name='Aplicar os filtros').click()
                    pg.wait_for_timeout(600)
                    etiqueta = q.locator('[data-visao][aria-pressed=true]').first
                    caso('Gastos: Por pessoa vira etiqueta com x', etiqueta.is_visible() and 'Por pessoa' in etiqueta.inner_text())
                    foto(pg, f'v17-{plat}-{tema}-gastos-pessoa')
                    etiqueta.click()
                    pg.wait_for_timeout(500)
                    caso('Gastos: o x volta para Cada gasto', q.locator('[data-visao][aria-pressed=true]:visible').count() == 0)
            if pedaco in ('', 'passos'):
                for tela, nome in ((17, 'convite'), (26, 'convite-equipe')):
                    alvo(f'tela-{tela}', tema)
                    if pg.evaluate("document.querySelector('.moldura-caixa:not([hidden]) iframe').clientHeight") > 560:
                        caso(f'{nome}: tela alta, 1 página só', q.locator('.em-passos').count() == 0 and q.locator('.form-convite').count() == 1)
                        continue
                    titulos = andar_nos_passos(pg, q, caso, nome, f'v17-{plat}-{tema}-{nome}')
                    caso(f'{nome}: 6 ou 7 passos, como diz a ajuda', len(titulos) in (6, 7) and titulos[1].endswith('Nome e celular') and titulos[-1].endswith('Autorizações'), titulos)
                    d[nome] = titulos
            if pedaco in ('', 'ano'):
                alvo('tela-7', tema)
                q.get_by_role('button', name='Nova candidatura').first.click()
                jan.locator('#nc-nome').fill('Olga Amostra')
                jan.locator('#nc-urna').fill('Olga Amostra')
                jan.locator('[data-continuar]').click()
                caso('Nova candidatura: sem cargo, sem ano', not jan.locator('#nc-ano').is_visible())
                esperado = {'vereador': proxima(0), 'prefeito': proxima(0), 'depest': proxima(2), 'governador': proxima(2), 'presidente': proxima(2), 'conselho': hoje[:4]}
                vistos = {}
                for cargo in esperado:
                    jan.locator('#nc-cargo').select_option(cargo)
                    vistos[cargo] = jan.locator('#nc-ano').input_value()
                caso('Nova candidatura: o ano sai do cargo', vistos == esperado, f'{vistos} {esperado}')
                d['anos'] = vistos
                jan.locator('#nc-cargo').select_option('depest')
                janela_boa('Nova candidatura, passo 2')
                foto(pg, f'v17-{plat}-{tema}-ano')
                jan.locator('#nc-ano').fill('2034')
                jan.locator('#nc-uf').select_option('SP')
                jan.locator('[data-continuar]').click()
                jan.locator('#nc-adm-nome').fill('Ivo Amostra')
                jan.locator('#nc-adm-email').fill('ivo.amostra@multipliqueai.example')
                jan.get_by_role('button', name='Criar candidatura').click()
                jan.locator('.senha-caixa').wait_for()
                q.locator('body').press('Escape')
                pg.wait_for_timeout(500)
                caso('candidatura criada na lista', 'Olga Amostra' in q.locator('.conteudo').inner_text())
                # o estado vazio não mostra o que a pessoa criou, e a tela normal devolve
                pg.evaluate("ACOES['estado-tela']('vazio')")
                esperar_tela(pg)
                pg.wait_for_timeout(400)
                caso('vazio depois de criar: o quadro padrão', pg.evaluate(VER_ESTADO)['vazio'] and 'Olga' not in q.locator('.conteudo').inner_text(), q.locator('.conteudo').inner_text()[:200])
                pg.evaluate("ACOES['estado-tela']('normal')")
                esperar_tela(pg)
                pg.wait_for_timeout(400)
                q.get_by_role('button', name='Abrir candidatura de Olga Amostra').click()
                pg.wait_for_timeout(1500)
                t = q.locator('body').inner_text()
                caso('a candidatura criada abre a Hoje dela', 'O seu perfil não mostra' not in t and 'Olga Amostra' in t and 'deputado estadual · sp' in t.lower(), t[:300])
                foto(pg, f'v17-{plat}-{tema}-criada-hoje')
                pg.evaluate("falarCom(quadros()[0], { tipo: 'hash', hash: '#/ajustes' })")
                pg.wait_for_timeout(800)
                t = q.locator('.conteudo').inner_text()
                caso('o ano trocado à mão foi gravado', re.search(r'ano da eleição\s+2034', t, re.I), t[:400])
                for onde in ('gestao', 'planilhas', 'gastos'):
                    pg.evaluate(f"falarCom(quadros()[0], {{ tipo: 'hash', hash: '#/{onde}' }})")
                    pg.wait_for_timeout(700)
                    t = q.locator('body').inner_text()
                    caso(f'a candidatura criada não mostra gastos, em {onde}', not re.search('gasto|pagamento', t, re.I), t[:200])
            if pedaco in ('', 'dados'):
                alvo('tela-7', tema)
                gravado = {c['nome_urna']: str(c['eleicao_ano']) for c in exemplo['base']['campanhas']}['Renata Lobo']
                linha = q.locator('.conteudo').get_by_role('button', name='Mudar dados de Renata Lobo')
                linha.first.click()
                janela_boa('Mudar dados')
                ano, cargo = jan.locator('input[id$="-ano"]'), jan.locator('select[id$="-cargo"]')
                retorno, de_hoje = jan.locator('[data-ano] .retorno'), cargo.input_value()
                caso('Mudar dados: o ano gravado', ano.input_value() == gravado and not retorno.inner_text(), ano.input_value())
                foto(pg, f'v17-{plat}-{tema}-dados')
                cargo.select_option('prefeito')
                caso('Mudar dados: trocar o cargo sugere o ano e diz o gravado', ano.input_value() == proxima(0) and retorno.inner_text() == f'Ano sugerido para o cargo novo. O gravado é {gravado}.', f'{ano.input_value()} {retorno.inner_text()}')
                ano.scroll_into_view_if_needed()
                foto(pg, f'v17-{plat}-{tema}-dados-sugestao')
                cargo.select_option(de_hoje)
                caso('Mudar dados: voltar ao cargo devolve o ano gravado', ano.input_value() == gravado and not retorno.inner_text())
                ano.fill('1999')
                jan.locator('[type=submit]').click()
                pg.wait_for_timeout(500)
                faixa = f'O ano da eleição vai de {hoje[:4]} a {int(hoje[:4]) + 8}.'
                caso('Mudar dados: ano fora da faixa é recusado', faixa in jan.inner_text(), jan.inner_text()[-300:])
                janela_boa('Mudar dados, recusa')
                foto(pg, f'v17-{plat}-{tema}-dados-recusa')
                ano.fill('2030')
                jan.locator('[type=submit]').click()
                pg.wait_for_timeout(900)
                caso('Mudar dados: a janela fecha', jan.count() == 0)
                linha.first.click()
                caso('Mudar dados: o ano novo fica gravado', ano.input_value() == '2030', ano.input_value())
            if pedaco in ('', 'mapa'):
                alvo('tela-23', tema)
                pg.wait_for_timeout(400)
                r = pg.evaluate("""() => { const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, ul = d.querySelector('.mapa-cidades .linhas-simples'), c = ul.getBoundingClientRect(), n = d.querySelector('[data-a-vista]');
                  return { rola: ul.scrollHeight > ul.clientHeight + 1, total: ul.children.length, vista: [...ul.children].filter((e) => { const x = e.getBoundingClientRect(); return x.top >= c.top - 1 && x.bottom <= c.bottom + 1; }).length, nota: n.checkVisibility() ? n.textContent : '' }; }""")
                d[f'mapa, {tema}'] = r
                caso('Mapa: a lista que rola diz quantos municípios estão à vista', r['nota'] == (f"{r['vista']} de {r['total']} à vista. Role a lista para ver mais." if r['rola'] else ''), r)
                q.locator('.mapa-cidades').scroll_into_view_if_needed()
                foto(pg, f'v17-{plat}-{tema}-mapa')
                q.locator('.mapa-cidades .linhas-simples').evaluate('(e) => { e.scrollTop = e.scrollHeight; }')
                pg.wait_for_timeout(250)
                caso('Mapa: no fim da lista, a nota diz', not r['rola'] or 'Fim da lista.' in q.locator('[data-a-vista]').inner_text())
            if pedaco in ('', 'marca'):
                alvo('tela-8', tema)
                frase = [x for x in q.locator('.conteudo .t-legenda').all_inner_texts() if x.startswith('Pede nome')]
                alvo('tela-12', tema, 'coordenacao')
                outra = [x for x in q.locator('.conteudo .t-legenda').all_inner_texts() if x.startswith('Pede nome')]
                caso('a prévia de Marca e a de Ajustes dizem a mesma frase', len(frase) == 1 and frase == outra, f'{frase} {outra}')
            if pedaco in ('', 'link'):
                antes = next(c['slug'] for c in exemplo['base']['campanhas'] if c['id'] == 'c-renata')
                org = {o['tipo']: o['slug'] for o in exemplo['base']['organizacoes'] + exemplo['gestao'].get('organizacoes_extra', [])}
                alvo('tela-12', tema, 'coordenacao')
                q.locator('[data-mudar-final]').scroll_into_view_if_needed()
                foto(pg, f'v17-{plat}-{tema}-ajustes')
                q.locator('[data-mudar-final]').click()
                janela_boa('Mudar o final do link')
                caso('a janela traz o final de hoje e diz que o antigo abre', jan.locator('#ml-slug').input_value() == antes and 'continuam a abrir este convite' in jan.inner_text())
                jan.locator('[type=submit]').click()
                caso('o mesmo final é recusado', 'O final do link é o mesmo' in jan.inner_text(), jan.inner_text())
                jan.locator('#ml-slug').fill('bairro-cambui')
                jan.locator('[type=submit]').click()
                pg.wait_for_timeout(500)
                caso('final de outro convite é recusado', 'já é ou já foi de outro convite' in jan.inner_text(), jan.inner_text())
                janela_boa('recusa')
                foto(pg, f'v17-{plat}-{tema}-link-recusa')
                jan.locator('#ml-slug').fill('amostra-nova')
                caso('o erro some quando a pessoa digita outro final', 'já é ou já foi de outro convite' not in jan.inner_text(), jan.inner_text())
                foto(pg, f'v17-{plat}-{tema}-link-janela')
                jan.locator('[type=submit]').click()
                pg.wait_for_timeout(700)
                caso('Ajustes mostra o link novo', q.locator('.ficha-dados .link-endereco').inner_text() == site + 'amostra-nova')
                foto(pg, f'v17-{plat}-{tema}-link-mudado')
                pg.evaluate("falarCom(quadros()[0], { tipo: 'hash', hash: '#/historico' })")
                pg.wait_for_timeout(800)
                caso('Histórico diz a troca', f'de {antes} para amostra-nova' in q.locator('.conteudo').inner_text(), q.locator('.conteudo').inner_text()[:300])
                for final in (antes, 'amostra-nova'):
                    no_quadro('convite', f'?c={final}')
                    caso(f'{final}: o convite abre', q.locator('.form-convite').count() == 1 and 'Renata Lobo' in q.locator('body').inner_text(), q.locator('body').inner_text()[:200])
                for tipo, conta, acesso in (('frente', 'frente@multipliqueai.example', 'm-frente'), ('partido', 'partido@multipliqueai.example', '')):
                    alvo('tela-10', tema)
                    acesso = acesso or next(m['id'] for m in exemplo['base']['membros'] + exemplo['gestao']['membros'] if m['conta'] == conta)
                    no_quadro('app', '', '#/convites', conta, acesso)
                    velho = q.locator('.link-endereco').first.inner_text().replace(site, '')
                    q.locator('[data-mudar-final]').first.scroll_into_view_if_needed()
                    foto(pg, f'v17-{plat}-{tema}-convites-{tipo}')
                    q.locator('[data-mudar-final]').first.click()
                    janela_boa(f'{tipo}: Mudar o final do link')
                    jan.locator('#ml-slug').fill(f'{tipo}-amostra-nova')
                    jan.locator('[type=submit]').click()
                    pg.wait_for_timeout(800)
                    caso(f'{tipo}: Convites mostra o link novo', q.locator('.link-endereco').first.inner_text() == f'{site}{tipo}-amostra-nova', q.locator('.link-endereco').first.inner_text())
                    no_quadro('convite', f'?c={velho}')
                    caso(f'{tipo}: o link antigo abre', velho and 'não existe' not in q.locator('body').inner_text() and velho != f'{tipo}-amostra-nova', q.locator('body').inner_text()[:200])
            if pedaco in ('', 'acesso'):
                alvo('tela-15', tema)
                q.get_by_role('button', name='Incluir pessoa').first.click()
                jan.locator('#eq-nome').fill('Conta Amostra')
                jan.locator('#eq-email').fill('frente@multipliqueai.example')
                jan.locator('[type=submit], .bt.cheio').last.click()
                jan.locator('[data-aviso]').wait_for()
                t = jan.inner_text().replace('\u2011', '-')
                caso('quem já tem conta: sem senha nova, e a janela diz que o e-mail saiu', 'Não há senha nova para repassar' in t and 'mandou um e-mail à pessoa sobre o acesso novo' in t, t)
                foto(pg, f'v17-{plat}-{tema}-acesso-novo')
                alvo('passo-aviso-acesso', tema)
                t = pg.locator('#palco .cartao-passo').inner_text().replace('\u2011', '-')
                caso('passo sozinho: o que o e-mail diz', 'o perfil, o lugar e o endereço' in t and 'ganha outro acesso recebe 1 e-mail' in t, t)
                caso('passo sozinho: a camada Avisos acende', pg.locator('#portras .camada-avisos button').count() == 1)
                foto(pg, f'v17-{plat}-{tema}-passo-acesso-novo')
            if pedaco in ('', 'textos'):
                alvo('tela-17', tema)
                pg.evaluate("ACOES['passo-sobre']()")
                parado(pg)
                caso('o ? do convite explica os passos', 'o convite vira 6 ou 7 passos' in pg.inner_text('#janela-corpo'))
                foto(pg, f'v17-{plat}-{tema}-sobre-convite')
                alvo('tela-7', tema)
                pg.evaluate("ACOES.portras('regras')")
                parado(pg)
                caso('Por trás de Candidaturas: o ano sai do cargo', 'O ano da eleição sai do cargo' in pg.inner_text('#janela-corpo'))
                for aba, frase in (('usos', 'Constituição, art. 28, 29 e 77'), ('integracao', '2 por hora e 3 por dia, por origem'), ('tabelas', '2 pedidos ao mesmo tempo não passam do limite'), ('falta', 'conselho e de eleição interna'), ('identidade', 'De 1.366 px em diante')):
                    pg.evaluate(f"ACOES.tecnica('{aba}')")
                    parado(pg)
                    fora = pg.eval_on_selector_all('#janela-corpo, #janela-corpo .tec-corpo', "(l) => l.filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => [e.className, e.scrollWidth, e.clientWidth])")
                    caso(f'{aba}: traz o que mudou, sem corte de lado', frase in pg.inner_text('#janela-corpo') and not fora, fora or pg.inner_text('#janela-corpo')[:200])
                    foto(pg, f'v17-{plat}-{tema}-tecnica-{aba}')
        ctx.close()
        print('  ', plat, d)
    for (w, h) in [(280, 480), (360, 640), (844, 390)]:
        if aparelho not in ('', 'baixa') or pedaco not in ('', f'{w}x{h}'):
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        d = pv.dados[f'{w}x{h}'] = {'casos': 0}

        def caso_baixo(nome, cond, detalhe=''):
            d['casos'] += 1
            pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')
        for tema in temas:
            for plat in ('web', 'ios', 'android'):
                con.onde = f'mudancas17 baixa {w}x{h} {plat} {tema}'
                abrir(pg, 'tela-17', {'tema': tema, 'plataforma': plat})
                pg.wait_for_timeout(300)
                d[plat] = len(andar_nos_passos(pg, q, caso_baixo, 'convite', f'v17-baixa-{w}-{plat}-{tema}'))
        ctx.close()
        print('  ', f'{w}x{h}', d)
    for (w, h) in [(1366, 768), (1720, 960), (1920, 1080), (2560, 1440)]:
        if aparelho not in ('', 'larga') or pedaco not in ('', str(w)):
            continue
        ctx, pg = contexto(b, con, w, h)
        d = pv.dados[str(w)] = {'casos': 0}
        for tema in temas:
            for n in (20, 25, 15, 14, 31):
                con.onde = f'mudancas17 larga {w} {n} {tema}'
                abrir(pg, f'tela-{n}', {'tema': tema})
                for onde in ('palco', 'expansao-palco'):
                    if onde != 'palco':
                        pg.evaluate("ACOES['palco-expandir']()")
                        esperar_tela(pg)
                    pg.wait_for_timeout(900)
                    # a faixa só de fundo: do fim do último bloco ao fim do miolo
                    r = pg.evaluate("""() => { const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, v = d.defaultView, m = d.querySelector('.conteudo'), c = m.getBoundingClientRect();
                      const fim = Math.max(...[...m.querySelectorAll('.cartao, .lista, .numero, table, .estado')].filter((e) => e.checkVisibility()).map((e) => Math.min(c.bottom, e.getBoundingClientRect().bottom)));
                      return { dentro: [v.innerWidth, v.innerHeight], vazio: +((c.bottom - fim) / c.height).toFixed(3), rola: m.scrollHeight - m.clientHeight, lado: m.scrollWidth - m.clientWidth }; }""")
                    d['casos'] += 1
                    d[f'{n} {onde}'] = r
                    if r['dentro'][0] < 1366:  # na janela de 1366 px, só "Ampliar a tela" chega à largura do computador comum
                        continue
                    pv.conferir(r['vazio'] <= 0.25 and r['lado'] <= 0, f'{con.onde} {onde}: sem faixa vazia acima de 25% e sem rolar de lado: {r}')
                    if n == 20 and r['dentro'][1] >= 768:  # o produto promete a Hoje inteira de 768 px de altura em diante
                        pv.conferir(r['rola'] <= 1, f'{con.onde} {onde}: a Hoje cabe sem rolar: {r}')
                    conferir_tela(pv, pg, f'{con.onde} {onde}')
                    foto(pg, f'v17-larga-{w}-{tema}-{n}-{onde}')
        ctx.close()
        print('  ', w, d)
    return pv


# ---------------------------------------------------------------------- o que mudou no produto na versão 1.8
# Os 3 totais e a soma da lista, coluna por coluna, lidos do que está escrito na tela.
VER_TOTAIS = r"""() => {
  const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, n = (t) => Number(t.replace(/[^\d,]/g, '').replace(',', '.')), linhas = [...d.querySelectorAll('.conteudo tbody tr')];
  const soma = (i) => +linhas.reduce((s, l) => s + n([...l.querySelectorAll('td.num')].slice(-3)[i].textContent), 0).toFixed(2);
  return { totais: [...d.querySelectorAll('.totais .numero .valor')].map((e) => n(e.textContent)), lista: [0, 1, 2].map(soma), linhas: linhas.length, voz: d.querySelector('.totais .numero')?.getAttribute('aria-label') || '' };
}"""
# As linhas do cabeçalho de uma tela com filtro, contadas pelo meio de cada peça.
VER_CABECALHO = r"""() => {
  const d = document.querySelector('.moldura-caixa:not([hidden]) iframe')?.contentDocument || document, t = d.querySelector('.rede-topo');
  const ys = [...t.querySelectorAll('h1, button, input')].filter((e) => e.checkVisibility() && !e.parentElement.closest('button')).map((e) => { const r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2; }).sort((a, b) => a - b);
  const e = d.querySelector('.ligados .toque-duplo .toque');
  return { linhas: ys.filter((y, i) => !i || y - ys[i - 1] > 14).length, altura: Math.round(t.getBoundingClientRect().height), etiqueta: e ? e.innerText : '', voz: e ? e.getAttribute('aria-label') : '', dentro: [d.defaultView.innerWidth, d.defaultView.innerHeight] };
}"""
# A Hoje: o que rola, o botão "Mais abaixo", os cartões partidos pela dobra e a menor letra. d é o documento da tela.
VER_HOJE = r"""(d) => {
  const c = d.querySelector('.conteudo'), q = c.getBoundingClientRect(), b = (e) => e.getBoundingClientRect(), v = d.defaultView, mais = c.querySelector('.hoje-mais');
  const cartoes = [...c.querySelectorAll('.hoje-topo > *, .faixa-numeros > *, .hoje-base > *, .tela > .secao')].filter((e) => e.checkVisibility());
  const textos = [...c.querySelectorAll('*')].filter((e) => e.checkVisibility() && !e.closest('svg, .so-leitor') && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
  return { dentro: [v.innerWidth, v.innerHeight], rola: c.scrollHeight - c.clientHeight, mais: mais?.checkVisibility() && b(mais).top >= q.top && b(mais).bottom <= q.bottom + 1 ? mais.innerText.trim() : '',
    partidos: cartoes.filter((e) => (b(e).top < q.bottom - 1 && b(e).bottom > q.bottom + 1) || (b(e).top < q.top - 1 && b(e).bottom > q.top + 1)).map((e) => e.className),
    base: c.querySelectorAll('.hoje-base > *').length, baseVista: [...c.querySelectorAll('.hoje-base > *')].filter((e) => b(e).top >= q.top - 1 && b(e).bottom <= q.bottom + 1).length,
    foco: d.activeElement === c.querySelector('.hoje-base > *'), letra: Math.min(...textos.map((e) => parseFloat(v.getComputedStyle(e).fontSize))), lado: d.documentElement.scrollWidth > v.innerWidth };
}"""
NA_MOLDURA = f"() => ({VER_HOJE})(document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument)"


def mudancas18(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como ios/gastos/claro. Pedaços: gastos, ano, cenarios e textos. O aparelho hoje mede a Hoje em janela baixa,
    na moldura do Computador e fora dela, com o tamanho exato: hoje/moldura/claro ou hoje/direta/claro. O aparelho celular mede Cenários fora da moldura,
    e o aparelho grande mede Gastos na moldura em janela de 1920 x 1080 px, com os totais e a lista à vista."""
    pv = Prova('mudancas18')
    exemplo = json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo']
    de = int(exemplo['base']['agora'][:4])
    recusa = f'O ano da eleição vai de {de} a {de + 8}.'
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    temas = [x for x in TEMAS if so_tema in ('', x)]
    d = {}

    def caso(nome, cond, detalhe=''):
        d['casos'] += 1
        pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

    def somar(quais):
        """Combinado, pago e a pagar, refeitos aqui a partir do dado de exemplo."""
        gastos = [g for g in exemplo['gestao']['gastos'] if g['campanha_id'] == 'c-renata' and quais(g)]
        combinado, pago = sum(g['valor_combinado'] for g in gastos), sum(x['valor'] for g in gastos for x in g['pagamentos'])
        return [round(combinado, 2), round(pago, 2), round(combinado - pago, 2)], len(gastos)

    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios'), (412, 915, 'android')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        d = pv.dados[plat] = {'casos': 0}
        celular = plat != 'web'

        def alvo(hash_, tema, perfil='todos'):
            con.onde = f'mudancas18 {plat} {hash_} {tema}'
            abrir(pg, hash_, {'tema': tema, 'plataforma': plat, 'perfil': perfil})
            pg.wait_for_timeout(300)

        def rota(r):
            pg.evaluate(f"falarCom(quadros()[0], {{ tipo: 'hash', hash: '#/{r}' }})")
            pg.wait_for_timeout(700)
        for tema in temas:
            if pedaco in ('', 'gastos'):
                alvo('tela-30', tema, 'coordenacao')
                pessoa = next(g['pessoa_id'] for g in exemplo['gestao']['gastos'] if g['id'] == 'g-1')
                for r, nome, quais in (('gastos', 'todos', lambda g: True), ('gastos?situacao=a_aprovar', 'a-aprovar', lambda g: not g['aprovado_em']), ('gastos?situacao=aprovado', 'aprovados', lambda g: g['aprovado_em']),
                                       ('gastos?tipo=coordenacao', 'tipo', lambda g: g['tipo_gasto'] == 'coordenacao'), ('gastos?situacao=aprovado&tipo=transporte', '2-filtros', lambda g: g['aprovado_em'] and g['tipo_gasto'] == 'transporte'),
                                       ('gastos?busca=zzz', 'nenhum', lambda g: False)):
                    rota(r)
                    x = pg.evaluate(VER_TOTAIS)
                    espera, n = somar(quais)
                    d[f'gastos {nome}'] = x['totais']
                    caso(f'Gastos, {nome}: os 3 totais são a soma da lista e a do dado', x['totais'] == x['lista'] == espera and x['linhas'] == n, f'{x} {espera} {n}')
                    caso(f'Gastos, {nome}: o leitor de tela ouve quando são só os gastos à vista', ('à vista' in x['voz']) == (nome != 'todos'), x['voz'])
                    foto(pg, f'v18-{plat}-{tema}-gastos-{nome}')
                rota('gastos?por=pessoa')
                nomes = q.locator('.conteudo tbody .linha-abrir').all_inner_texts()
                caso('Gastos por pessoa, sem busca: os totais são de todos', pg.evaluate(VER_TOTAIS)['totais'] == somar(lambda g: True)[0])
                for nome in nomes:
                    rota(f'gastos?por=pessoa&busca={nome}')
                    x = pg.evaluate(VER_TOTAIS)
                    caso('Gastos por pessoa, com busca: os totais são os da pessoa', x['linhas'] == 1 and x['totais'] == x['lista'] and x['totais'][0] < somar(lambda g: True)[0][0], x)
                caso('Gastos por pessoa: a soma da 1ª pessoa bate com o dado', somar(lambda g: g['pessoa_id'] == pessoa)[0] in [pg.evaluate(VER_TOTAIS)['totais'], *[(rota(f'gastos?por=pessoa&busca={n}'), pg.evaluate(VER_TOTAIS)['totais'])[1] for n in nomes]])
                # ligar na tela e abrir o total
                rota('gastos')
                if celular:
                    q.locator('[data-filtros]').click()
                    jan.locator('select:not([name=visao])').first.select_option(index=1)
                    jan.get_by_role('button', name='Aplicar os filtros').click()
                else:
                    q.locator('.rede-filtros .toque', has_text='A aprovar').first.click()
                pg.wait_for_timeout(600)
                x = pg.evaluate(VER_TOTAIS)
                caso('Gastos: ligar o filtro na tela refaz os 3', x['totais'] == x['lista'] and x['linhas'] < 4, x)
                q.locator('.totais .numero').first.click()
                soma = jan.locator('[data-soma]').first
                soma.wait_for()
                caso('Gastos: o total abre a lista que o soma', float(soma.get_attribute('data-soma')) == x['totais'][0], soma.get_attribute('data-soma'))
            if pedaco in ('', 'ano'):
                alvo('tela-7', tema)
                q.locator('.conteudo').get_by_role('button', name='Mudar dados de Renata Lobo').first.click()
                ano = jan.locator('input[id$="-ano"]')
                ajuda = jan.locator('[data-ano] .dica')
                caso('Mudar dados: a ajuda diz que é o ano gravado', ajuda.inner_text() == 'O campo abre com o ano gravado da eleição desta candidatura. Você pode trocar.' and 'próxima eleição' not in jan.inner_text(), ajuda.inner_text())
                ajuda.scroll_into_view_if_needed()
                foto(pg, f'v18-{plat}-{tema}-dados-ajuda')
                for fora in (de - 1, de + 9, 2100):
                    ano.fill(str(fora))
                    jan.locator('[type=submit]').click()
                    pg.wait_for_timeout(300)
                    caso(f'Mudar dados: {fora} é recusado', recusa in jan.inner_text(), jan.inner_text()[-200:])
                alvo('tela-7', tema)
                q.get_by_role('button', name='Nova candidatura').first.click()
                jan.locator('#nc-nome').fill('Olga Amostra')
                jan.locator('#nc-urna').fill('Olga Amostra')
                jan.locator('[data-continuar]').click()
                jan.locator('#nc-cargo').select_option('depest')
                jan.locator('#nc-uf').select_option('SP')
                caso('Nova candidatura: a ajuda dela não mudou', 'É o ano da próxima eleição do cargo. Mude se for outro.' in jan.inner_text())
                for fora in (de - 1, de + 9, 2100):
                    jan.locator('#nc-ano').fill(str(fora))
                    jan.locator('[data-continuar]').click()
                    pg.wait_for_timeout(300)
                    caso(f'Nova candidatura: {fora} é recusado com a mesma frase', recusa in jan.inner_text() and jan.locator('#nc-ano').is_visible(), jan.inner_text()[-200:])
                foto(pg, f'v18-{plat}-{tema}-ano-recusa')
                jan.locator('#nc-ano').fill(str(de + 8))
                jan.locator('[data-continuar]').click()
                caso(f'Nova candidatura: {de + 8} passa', jan.locator('#nc-adm-nome').is_visible())
            if pedaco in ('', 'cenarios'):
                alvo('tela-29', tema, 'coordenacao')
                for r, n in [('simular', 0), ('simular?busca=a', 0), *[(f'simular?tipo={t}{x}', 1) for t in ('quociente', 'aliancas', 'dobradinha', 'meta') for x in ('', '&busca=a')]]:
                    rota(r)
                    x, f = pg.evaluate(VER_CABECALHO), pg.evaluate(VER_FILTROS)
                    d[r] = [x['linhas'], x['altura'], x['etiqueta']]
                    # a conta de 3 linhas é a do celular de 390 px ou mais por dentro
                    caso(f'Cenários, {r}: até 3 linhas de cabeçalho, com a etiqueta inteira', (not celular or x['dentro'][0] < 390 or x['linhas'] <= 3) and f['n'] == n and not f['fora'], f'{x} {f}')
                    if n:
                        caso(f'Cenários, {r}: o leitor de tela ouve o campo', x['voz'].startswith('Tipo: ') and x['voz'].endswith(x['etiqueta'].replace('Tipo: ', '')), x)
                    if r in ('simular', 'simular?tipo=quociente'):
                        foto(pg, f"v18-{plat}-{tema}-cenarios-{n}")
            if pedaco in ('', 'textos'):
                alvo('tela-7', tema)
                pg.evaluate("ACOES.portras('regras')")
                parado(pg)
                caso('Por trás de Candidaturas: 1 faixa só', 'segue 1 faixa só' in pg.inner_text('#janela-corpo'))
                pg.evaluate("ACOES.tecnica('usos')")
                parado(pg)
                caso('Campos e cálculos: a faixa do ano, escrita 1 vez', pg.inner_text('#janela-corpo').count('8 anos à frente') == 1)
                for tela, perfil, frase in ((20, 'todos', 'Mais abaixo'), (30, 'coordenacao', 'só dos gastos à vista')):
                    alvo(f'tela-{tela}', tema, perfil)
                    pg.evaluate("ACOES['passo-sobre']()")
                    parado(pg)
                    caso(f'o ? da tela {tela} diz o que mudou', frase in pg.inner_text('#janela-corpo'))
                    foto(pg, f'v18-{plat}-{tema}-sobre-{tela}')
        ctx.close()
        print('  ', plat, d)

    def hoje(medir, clicar, foto_de):
        """De 759 px de altura em diante, tudo à vista, em qualquer largura; de 490 a 758 px, cartões inteiros e o botão que leva ao resto. Vale de 1.366 px de largura em diante."""
        r = medir()
        d[con.onde] = r
        w, h = r['dentro']
        foto_de('')
        # os 12 px são a promessa do desenho de 1.366 px em diante; abaixo dele vale o mínimo da página
        caso('nenhuma letra pequena e nada de lado', r['letra'] >= (12 if w >= 1366 else 10.95) and not r['lado'], r)
        if w < 1366 or h < 490:
            caso('fora da faixa da janela baixa: sem o botão', not r['mais'], r)
        elif h >= 759:
            caso('cabe sem rolar, sem o botão', r['rola'] <= 1 and not r['mais'] and not r['partidos'], r)
        else:
            caso('nenhum cartão partido, e o botão diz o que há abaixo', not r['partidos'] and r['mais'].startswith('Mais abaixo: entradas por dia'), r)
            clicar()
            x = medir()
            caso('o botão leva aos cartões de baixo, inteiros, com o foco no 1º', x['baseVista'] == x['base'] > 0 and not x['partidos'] and x['foco'], x)
            foto_de('-abaixo')

    if aparelho in ('', 'celular'):
        # até 3 linhas em 390, 360 e 320 px, pelo endereço e pelo botão Filtros, com efeitos ligados e com "reduzir movimento"
        d = pv.dados['Cenários fora da moldura'] = {'casos': 0}
        FINAIS.mkdir(parents=True, exist_ok=True)
        for movimento in ('reduce', 'no-preference'):
            ctx, pg = contexto(b, con, 390, 844, reduced_motion=movimento)
            for tema in temas:
                pg.set_viewport_size({'width': 390, 'height': 844})
                abrir(pg, 'tela-29', {'tema': tema, 'perfil': 'coordenacao', 'plataforma': 'ios'})
                pg.goto(pg.evaluate('quadros()[0].contentWindow.location.href'))
                pg.locator('.rede-topo').wait_for()

                def medir(r, w, como):
                    con.onde = f'mudancas18 {r} em {w}x844, {como}, {movimento} {tema}'
                    x = pg.evaluate(VER_CABECALHO)
                    d[f'{w} {r} {como} {movimento} {tema}'] = [x['linhas'], x['altura'], x['etiqueta']]
                    pg.screenshot(path=str(FINAIS / f"v18-cenarios-{w}-{tema}-{re.sub('[^a-z]+', '-', r)}-{como}-{movimento}.png"))
                    return x
                for w in (390, 360, 320):
                    pg.set_viewport_size({'width': w, 'height': 844})
                    for r in ('simular', *[f'simular?tipo={x}' for x in ('quociente', 'aliancas', 'dobradinha', 'meta')], 'simular?tipo=quociente&busca=a'):
                        pg.evaluate(f"location.hash = '#/{r}'")
                        pg.wait_for_timeout(600)
                        x = medir(r, w, 'endereco')
                        caso('Cenários: até 3 linhas de cabeçalho', x['linhas'] <= 3, x)
                pg.set_viewport_size({'width': 390, 'height': 844})
                for tipo in ('quociente', 'aliancas', 'dobradinha', 'meta'):
                    pg.evaluate("location.hash = '#/simular'")
                    pg.wait_for_timeout(600)
                    pg.locator('[data-filtros]').click()
                    pg.locator('dialog.janela[open] select').first.select_option(tipo)
                    pg.get_by_role('button', name='Aplicar os filtros').click()
                    pg.wait_for_timeout(600)
                    x = medir(f'simular?tipo={tipo}', 390, 'toque')
                    caso('Cenários, pelo botão Filtros: até 3 linhas de cabeçalho', x['linhas'] <= 3 and x['etiqueta'], x)
            ctx.close()
        print('   cenários', d)
    if aparelho in ('', 'grande'):
        d = pv.dados['Gastos em 1920'] = {'casos': 0}
        ctx, pg = contexto(b, con, 1920, 1080)
        for tema in temas:
            con.onde = f'mudancas18 gastos 1920 {tema}'
            abrir(pg, 'tela-30', {'tema': tema, 'perfil': 'coordenacao'})
            for r, quais in (('gastos?situacao=aprovado', lambda g: g['aprovado_em']), ('gastos?situacao=aprovado&tipo=coordenacao', lambda g: g['tipo_gasto'] == 'coordenacao')):
                pg.evaluate(f"falarCom(quadros()[0], {{ tipo: 'hash', hash: '#/{r}' }})")
                pg.wait_for_timeout(700)
                x = pg.evaluate(VER_TOTAIS)
                caso(f'{r}: os 3 totais são a soma da lista', x['totais'] == x['lista'] == somar(quais)[0], x)
                foto(pg, f"v18-grande-{tema}-gastos-{r.count('=')}")
        ctx.close()
        print('   gastos em 1920', d)
    if aparelho in ('', 'hoje') and pedaco in ('', 'moldura'):
        d = pv.dados['hoje na moldura'] = {'casos': 0}
        for (w, h) in [(1366, 768), (1680, 1050), (1720, 960), (1920, 1080), (2560, 1440)]:
            ctx, pg = contexto(b, con, w, h, reduced_motion='reduce')
            for tema in temas:
                for onde in ('palco', 'expansao-palco'):
                    con.onde = f'mudancas18 hoje {w}x{h} {onde} {tema}'
                    abrir(pg, 'tela-20', {'tema': tema, 'perfil': 'coordenacao'})
                    if onde != 'palco':
                        pg.evaluate("ACOES['palco-expandir']()")
                        esperar_tela(pg)
                    pg.wait_for_timeout(900)
                    q = pg.frame_locator(f'#{onde} .moldura-caixa:not([hidden]) iframe')
                    hoje(lambda: pg.evaluate(NA_MOLDURA), lambda: (q.locator('.hoje-mais').click(), pg.wait_for_timeout(400)), lambda s: foto(pg, f'v18-hoje-{w}-{onde}-{tema}{s}'))
            ctx.close()
        print('   hoje na moldura', d)
    if aparelho in ('', 'hoje') and pedaco in ('', 'direta'):
        d = pv.dados['hoje direta'] = {'casos': 0}
        longo = 'Movimento Regional Exemplo de Nome Comprido para Medir a Faixa do Topo do Painel'
        for tema in temas:
            for quem in ('candidatura', 'organização'):
                ctx, pg = contexto(b, con, 1366, 768, reduced_motion='reduce')
                abrir(pg, 'tela-20' if quem == 'candidatura' else 'tela-7', {'tema': tema, 'perfil': 'coordenacao' if quem == 'candidatura' else 'todos'})
                pg.goto(pg.evaluate('quadros()[0].contentWindow.location.href'))
                if quem == 'organização':
                    pg.get_by_role('button', name=re.compile('^Abrir candidatura')).first.click()
                    pg.locator('.faixa-via').wait_for()
                pg.locator('.hoje-base').wait_for()
                for (w, h) in [(1366, 600), (1366, 650), (1370, 646), (1366, 759), (1366, 760), (1366, 768), (1600, 800), (1600, 900), (1920, 650), (1920, 768), (1920, 900), (1920, 950), (1920, 1000), (1920, 1080), (2560, 1000)]:
                    con.onde = f'mudancas18 hoje direta {w}x{h} {quem} {tema}'
                    pg.set_viewport_size({'width': w, 'height': h})
                    pg.evaluate("document.querySelector('.conteudo').scrollTo(0, 0)")
                    pg.wait_for_timeout(600)
                    FINAIS.mkdir(parents=True, exist_ok=True)
                    hoje(lambda: pg.evaluate(f'() => ({VER_HOJE})(document)'), lambda: (pg.locator('.hoje-mais').click(), pg.wait_for_timeout(300)),
                         lambda s: pg.screenshot(path=str(FINAIS / f"v18-direta-{w}x{h}-{quem[:4]}-{tema}{s}.png")))
                if quem == 'organização':
                    pg.evaluate("(t) => document.querySelectorAll('.faixa-via b').forEach((e) => { e.textContent = t; })", longo)
                    con.onde = f'mudancas18 hoje direta, nomes de 80 letras {tema}'
                    pg.set_viewport_size({'width': 1366, 'height': 768})
                    pg.wait_for_timeout(700)
                    r = pg.evaluate("() => { const p = document.querySelector('.faixa-via p'), c = document.querySelector('.conteudo'); return { linhas: Math.round(p.offsetHeight / parseFloat(getComputedStyle(p).lineHeight)), rola: c.scrollHeight - c.clientHeight, titulo: p.title === p.textContent }; }")
                    d[con.onde] = r
                    caso('1 linha, com o nome inteiro no título, e a Hoje não rola', r == {'linhas': 1, 'rola': 0, 'titulo': True}, r)
                    pg.screenshot(path=str(FINAIS / f'v18-direta-nome-longo-{tema}.png'))
                ctx.close()
        print('   hoje direta', d)
    return pv


def repartir(p, regra=(10, 80, 20)):
    """As cadeiras do cenário, refeitas aqui pela Resolução TSE 23.677/2021 (arts. 8º, 11 e 12-A): [lista, fase, média, votos do candidato]."""
    from fractions import Fraction
    from math import ceil
    listas, vagas = p['listas'], p['vagas']
    bruto = Fraction(sum(x['votos'] for x in listas), vagas)
    qe = max(1, ceil(bruto) if bruto % 1 > Fraction(1, 2) else int(bruto))
    no_quociente, da_lista, nas_sobras = (ceil(Fraction(qe * x, 100)) for x in regra)
    saida, divisor, usados = [], [], []
    filas = [sorted(x['candidatos'], reverse=True) if x.get('candidatos') else None for x in listas]

    def da_vez(i):
        return None if filas[i] is None else filas[i][usados[i]] if usados[i] < len(filas[i]) else 0
    for i, x in enumerate(listas):
        qp = x['votos'] // qe
        n = qp if filas[i] is None else min(qp, sum(v >= no_quociente for v in filas[i]))
        saida += [[x['nome'], 'Quociente partidário', None, None if filas[i] is None else filas[i][k]] for k in range(n)]
        divisor.append(qp + 1)
        usados.append(n)
    while len(saida) < vagas:
        aptas = [i for i, x in enumerate(listas) if x['votos'] >= da_lista and (da_vez(i) is None or da_vez(i) >= nas_sobras)]
        i = max(aptas or range(len(listas)), key=lambda k: (Fraction(listas[k]['votos'], divisor[k]), listas[k]['votos'], da_vez(k) or 0, -k))
        saida.append([listas[i]['nome'], 'Sobras, com exigências' if aptas else 'Sobras, fase final', int(Fraction(listas[i]['votos'], divisor[i]) + Fraction(1, 2)), da_vez(i)])
        divisor[i] += 1
        usados[i] += 1
    return saida


# As linhas de "Fase de cada cadeira" do cartão pedido, 1 por cadeira: "1 a 15" vira 15 linhas.
VER_FASES = r"""(t) => { const n = (x) => Number(x.replace(/[^\d]/g, ''));
  return [...t.querySelectorAll('tbody tr')].flatMap((l) => { const c = [...l.children].map((e) => e.textContent.trim()), [de, ate] = c[0].split(' a ').map(n);
    return Array.from({ length: (ate || de) - de + 1 }, (_, i) => ({ cadeira: de + i, lista: c[1], fase: c[2], media: c[3] === '-' ? null : n(c[3]), votos: c[4] === undefined ? null : c[4].split(' a ').map(n) })); }); }"""


def mudancas20(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como ios/emails/claro. Pedaços na moldura: fases, emails e gastos. O aparelho direta mede fora da moldura,
    no tamanho exato: a Hoje em 1366 x 520 px e Cenários em 280 x 480 px."""
    pv = Prova('mudancas20')
    exemplo = json.loads((RAIZ / 'produto' / 'dados.json').read_text(encoding='utf-8'))['exemplo']
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    temas = [x for x in TEMAS if so_tema in ('', x)]
    d = {}

    def caso(nome, cond, detalhe=''):
        d['casos'] += 1
        pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios'), (412, 915, 'android')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        d = pv.dados[plat] = {'casos': 0}

        def alvo(hash_, tema, perfil):
            con.onde = f'mudancas20 {plat} {hash_} {tema}'
            abrir(pg, hash_, {'tema': tema, 'plataforma': plat, 'perfil': perfil})
            pg.wait_for_timeout(300)

        def de_lado(onde):
            return onde.evaluate("(e) => { const W = e.ownerDocument.documentElement.clientWidth; return [...e.querySelectorAll('td, th, p, h2, select, button')].filter((x) => x.checkVisibility() && (x.getBoundingClientRect().right > W + 0.5 || x.getBoundingClientRect().left < -0.5)).map((x) => x.textContent.trim().slice(0, 40)); }")
        for tema in temas:
            if pedaco in ('', 'fases'):
                alvo('tela-29', tema, 'coordenacao')
                quocientes = [c for c in exemplo['gestao']['cenarios'] if c['tipo'] == 'quociente']
                tabelas = q.locator('details', has=q.locator('summary', has_text='Fase de cada cadeira'))
                caso('a tabela da fase aparece em cada cenário de quociente', tabelas.count() == len(quocientes) == 2, tabelas.count())
                fases = set()
                for i in range(tabelas.count()):
                    t = tabelas.nth(i)
                    t.locator('summary').click()
                    cartao = t.locator('xpath=ancestor::*[.//h2 or .//h3][1]').inner_text()
                    c = next(x for x in quocientes if x['nome'] in cartao)
                    lido, certo = t.evaluate(VER_FASES), repartir(c['parametros'])
                    d[c['nome']] = {f: sum(x['fase'] == f for x in lido) for f in ('Quociente partidário', 'Sobras, com exigências', 'Sobras, fase final')}
                    fases |= {x['fase'] for x in lido}
                    caso(f"{c['nome']}: 1 linha por cadeira, na ordem", [x['cadeira'] for x in lido] == list(range(1, c['parametros']['vagas'] + 1)), len(lido))
                    caso(f"{c['nome']}: a lista, a fase e a média de cada cadeira são as da conta refeita", [[x['lista'], x['fase'], x['media']] for x in lido] == [x[:3] for x in certo], [(a, z) for a, z in zip(lido, certo) if [a['lista'], a['fase'], a['media']] != z[:3]][:3])
                    caso(f"{c['nome']}: os votos do candidato são os da conta refeita", all(x['votos'] is None or z[3] is None or min(x['votos']) <= z[3] <= max(x['votos']) for x, z in zip(lido, certo)))
                    caso(f"{c['nome']}: nada sai de lado", not de_lado(t), de_lado(t))
                    t.scroll_into_view_if_needed()
                    foto(pg, f'v20-{plat}-{tema}-fases-{i}')
                caso('o exemplo mostra o quociente e as sobras', {'Quociente partidário', 'Sobras, com exigências'} <= fases, fases)
            if pedaco in ('', 'emails'):
                for caminho_ in ('cartao', 'busca'):
                    alvo('tela-25', tema, 'plataforma')
                    if caminho_ == 'cartao':
                        cartao = q.locator('[data-cartao=emails]')
                        no_dia = cartao.locator('.valor').inner_text()
                        cartao.click()
                    else:
                        alvo('tela-3', tema, 'plataforma')
                        q.locator('[data-buscar]').click()
                        jan.locator('input').first.fill('e-mails enviados')
                        achado = jan.locator('.busca-item', has_text='E-mails enviados')
                        achado.first.wait_for()
                        caso('a busca oferece E-mails enviados 1 vez', achado.count() == 1, achado.count())
                        achado.first.click()
                    linhas = jan.locator('tbody tr')
                    linhas.first.wait_for()
                    pg.wait_for_timeout(400)
                    texto = jan.inner_text()
                    caso(f'pelo caminho {caminho_}: abre a janela, com 50 linhas', jan.locator('h2').first.inner_text() == 'E-mails enviados' and linhas.count() == 50, linhas.count())
                    caso('endereço escondido, sem código de 6 números e sem ação de mudar', '***@multipliqueai.example' in texto and not re.search(r'[a-z]{2,}@|\b\d{6}\b', texto) and jan.locator('tbody button, tbody a').count() == 0)
                    caso('nada sai de lado', not de_lado(jan), de_lado(jan))
                    if caminho_ == 'cartao':
                        caso('o cartão e a janela dizem o mesmo número de 24 horas', jan.locator('[data-dia]').inner_text().startswith(f'Em 24 horas: {no_dia} de 80'), jan.locator('[data-dia]').inner_text())
                    foto(pg, f'v20-{plat}-{tema}-emails-{caminho_}')
                alvo('tela-25', tema, 'coordenacao')
                caso('a Gestão da candidatura não tem o cartão', q.locator('[data-cartao]').count() > 0 and q.locator('[data-cartao=emails]').count() == 0)
            if pedaco in ('', 'gastos'):
                alvo('tela-30', tema, 'coordenacao')
                caso('Gastos abre com os 3 totais e a lista', q.locator('.conteudo h1').first.inner_text().startswith('Gastos') and q.locator('.totais .numero').count() == 3 and q.locator('.conteudo tbody tr').count() == 4, q.locator('.conteudo').inner_text()[:200])
                foto(pg, f'v20-{plat}-{tema}-gastos')
                alvo('tela-25', tema, 'coordenacao')
                q.locator('.conteudo').get_by_text('Gastos', exact=True).first.click()
                q.locator('.totais .numero').first.wait_for()
                caso('Gastos abre também pelo cartão da Gestão', q.locator('.totais .numero').count() == 3)
        ctx.close()
        print('  ', plat, d)

    if aparelho in ('', 'direta'):
        d = pv.dados['direta'] = {'casos': 0}
        FINAIS.mkdir(parents=True, exist_ok=True)
        for tema in temas:
            ctx, pg = contexto(b, con, 1366, 768, reduced_motion='reduce')
            abrir(pg, 'tela-20', {'tema': tema, 'perfil': 'coordenacao'})
            pg.goto(pg.evaluate('quadros()[0].contentWindow.location.href'))
            pg.locator('.hoje-base').wait_for()
            for alto in (520, 490):
                con.onde = f'mudancas20 hoje direta 1366x{alto} {tema}'
                pg.set_viewport_size({'width': 1366, 'height': alto})
                pg.evaluate("document.querySelector('.conteudo').scrollTo(0, 0)")
                pg.wait_for_timeout(600)
                x = d[con.onde] = pg.evaluate(f'() => ({VER_HOJE})(document)')
                caso('cartões inteiros, letra de 12 px e o botão Mais abaixo', not x['partidos'] and x['mais'].startswith('Mais abaixo: ') and x['letra'] >= 12 and not x['lado'], x)
                pg.screenshot(path=str(FINAIS / f'v20-direta-hoje-{alto}-{tema}.png'))
                pg.locator('.hoje-mais').click()
                pg.wait_for_timeout(400)
                x = pg.evaluate(f'() => ({VER_HOJE})(document)')
                caso('o botão leva aos cartões de baixo, inteiros, com o foco no 1º', x['baseVista'] == x['base'] > 0 and not x['partidos'] and x['foco'], x)
            ctx.close()
            ctx, pg = contexto(b, con, 390, 844)
            abrir(pg, 'tela-29', {'tema': tema, 'perfil': 'coordenacao', 'plataforma': 'ios'})
            pg.goto(pg.evaluate('quadros()[0].contentWindow.location.href'))
            pg.locator('.rede-topo').wait_for()
            pg.set_viewport_size({'width': 280, 'height': 480})
            for r in ('simular', *[f'simular?tipo={x}' for x in ('quociente', 'aliancas', 'dobradinha', 'meta')]):
                con.onde = f'mudancas20 {r} em 280x480 {tema}'
                pg.evaluate(f"location.hash = '#/{r}'")
                pg.wait_for_timeout(600)
                x = d[con.onde] = pg.evaluate(VER_CABECALHO)
                caso('Cenários: até 3 linhas de cabeçalho, sem rolar de lado', x['linhas'] <= 3 and x['dentro'] == [280, 480] and not pg.evaluate('document.documentElement.scrollWidth > innerWidth'), x)
                pg.screenshot(path=str(FINAIS / f"v20-cenarios-280-{tema}-{re.sub('[^a-z]+', '-', r)}.png"))
            ctx.close()
        print('   direta', d)
    return pv


# 2 Ctrl K no mesmo instante e, se pedida, mais 1 tecla no campo da busca: a ordem que deixava 1 busca por cima da tela.
TECLAS = """(corpo, depois) => { const d = corpo.ownerDocument, k = (alvo, key, ctrlKey) => alvo.dispatchEvent(new d.defaultView.KeyboardEvent('keydown', { key, ctrlKey, bubbles: true, cancelable: true }));
  k(d.activeElement, 'k', true); k(d.activeElement, 'k', true); if (depois) k(d.getElementById('busca-tudo'), depois, false); }"""


def mudancas21(b, con, filtro):
    """Filtro: aparelho, pedaço e tema, como ios/emails/claro. Pedaços: emails, setas, busca e lista."""
    pv = Prova('mudancas21')
    aparelho, pedaco, so_tema = (filtro.split('/') + ['', ''])[:3]
    d = {}

    def caso(nome, cond, detalhe=''):
        d['casos'] += 1
        pv.conferir(cond, f'{con.onde}: {nome}: {detalhe}')

    for (w, h, plat) in [(1366, 768, 'web'), (390, 844, 'ios'), (412, 915, 'android')]:
        if aparelho and plat != aparelho:
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        jan = q.locator('dialog.janela[open]')
        d = pv.dados[plat] = {'casos': 0}

        def alvo(n, tema, perfil):
            con.onde = f'mudancas21 {plat} tela-{n} {tema}'
            abrir(pg, f'tela-{n}', {'tema': tema, 'plataforma': plat, 'perfil': perfil})
            pg.wait_for_timeout(300)

        def seta(titulo):
            """O título fechado, aberto e fechado de novo: o estado dito ao leitor de tela e o giro da seta."""
            det = q.locator('details', has=q.locator('summary', has_text=titulo)).first
            s = det.locator('summary')
            ler = "(s) => { const i = s.querySelector('svg.icone, .icone'); return [s.getAttribute('aria-expanded'), s.parentElement.open, !!i && i.getBoundingClientRect().width >= 12, i ? getComputedStyle(i).transform : '']; }"
            vistos = [s.evaluate(ler)]
            for vez in range(2):
                s.click()
                pg.wait_for_timeout(350)
                vistos.append(s.evaluate(ler))
                if not vez:
                    s.scroll_into_view_if_needed()
                    foto(pg, f"v21-{plat}-{tema}-{'dias' if 'dias' in titulo else 'fases'}")
            deitada, em_pe = 'none', 'matrix(0, 1, -1, 0, 0, 0)'
            caso(f'{titulo}: seta e estado fechado, aberto e fechado', vistos == [['false', False, True, deitada], ['true', True, True, em_pe], ['false', False, True, deitada]], vistos)

        for tema in [x for x in TEMAS if so_tema in ('', x)]:
            if pedaco in ('', 'emails'):
                alvo(25, tema, 'plataforma')
                q.locator('[data-cartao=emails]').click()
                jan.locator('tbody tr').first.wait_for()
                pg.wait_for_timeout(300)
                celular = jan.locator('.bt-filtros').is_visible()
                caso('o botão Filtros é o do celular', celular == (plat != 'web'))
                caso('o e-mail mais novo é do dia do exemplo, não de hoje', '06/12' in jan.locator('tbody tr').first.inner_text(), jan.locator('tbody tr').first.inner_text())
                caso('sem o nome antigo, Mais filtros', 'Mais filtros' not in jan.inner_text())
                if celular:
                    caso('sem filtro, o botão diz Filtros', jan.locator('.bt-filtros').inner_text() == 'Filtros', jan.locator('.bt-filtros').inner_text())
                    jan.locator('.bt-filtros').click()
                    jan.locator('#mf-tipo').select_option('senha_nova')
                    jan.get_by_role('button', name='Aplicar os filtros').click()
                else:
                    jan.locator('[data-escolha=tipo]').click()
                    jan.get_by_role('option', name='Senha nova', exact=True).click()
                etiqueta = jan.get_by_role('button', name=re.compile('^Tirar o filtro .*: Senha nova$'))
                etiqueta.wait_for()
                pg.wait_for_timeout(500)
                linhas = [x for x in jan.locator('tbody tr').all_inner_texts() if x.strip()]
                caso('o filtro vale na lista', 0 < len(linhas) < 50 and all('Senha nova' in x for x in linhas), len(linhas))
                caso('a contagem diz N de 64', ' '.join(jan.locator('.contagem').inner_text().split()) == f'{len(linhas)} de 64 e-mails', jan.locator('.contagem').inner_text())
                if celular:
                    caso('com 1 filtro, o botão diz Filtros (1)', jan.locator('.bt-filtros').inner_text() == 'Filtros (1)', jan.locator('.bt-filtros').inner_text())
                foto(pg, f'v21-{plat}-{tema}-emails-filtro')
                etiqueta.click()
                aguardar(pg, "quadros()[0].contentDocument.querySelectorAll('dialog[open] tbody tr').length === 50")
                caso('o x da etiqueta tira o filtro', jan.locator('[data-tirar]').count() == 0 and jan.locator('.bt-filtros').text_content() == 'Filtros')
            if pedaco in ('', 'setas'):
                alvo(20, tema, 'coordenacao')
                seta('Ver os dias')
                alvo(29, tema, 'coordenacao')
                seta('Fase de cada cadeira')
            if pedaco in ('', 'busca'):
                alvo(20, tema, 'coordenacao')
                corpo = q.locator('body')
                corpo.evaluate(TECLAS, None)
                q.locator('#busca-tudo').wait_for()
                pg.wait_for_timeout(500)
                caso('2 Ctrl K seguidos deixam 1 janela, com o foco no campo', jan.count() == 1 and jan.locator('.janela-pagina').count() == 1 and corpo.evaluate("(c) => c.ownerDocument.activeElement.id") == 'busca-tudo', [jan.count(), jan.locator('.janela-pagina').count()])
                foto(pg, f'v21-{plat}-{tema}-busca')
                q.locator('#busca-tudo').fill('cenários')
                pg.wait_for_timeout(400)
                corpo.evaluate(TECLAS, 'Enter')
                aguardar(pg, 'telaDaRota() === 29')
                pg.wait_for_timeout(500)
                caso('Ctrl K e Enter abrem a tela, sem busca por cima', jan.count() == 0, jan.count())
            if pedaco in ('', 'lista') and plat == 'ios':
                alvo(20, tema, 'coordenacao')
                q.locator('.conteudo button.numero:visible').first.click()
                lista = jan.locator('.lista')
                lista.locator('tbody tr').first.wait_for()
                pg.wait_for_timeout(400)
                bt = lista.locator('.mais-filtros-bt')
                caso('lista de pessoas em janela: o botão diz Filtros', bt.is_visible() and bt.inner_text() == 'Filtros', bt.text_content())
                bt.click()
                lista.get_by_label('Papel', exact=True).select_option(index=1)
                pg.wait_for_timeout(500)
                caso('com 1 filtro, o botão diz Filtros (1)', bt.inner_text() == 'Filtros (1)' and lista.locator('.chip').count() == 1, [bt.inner_text(), lista.locator('.chip').count()])
                foto(pg, f'v21-{plat}-{tema}-lista-filtros')
        ctx.close()
        print('  ', plat, d)
    return pv


# Hoje, dentro da moldura: a altura dos 4 cartões, as pessoas inteiras à vista, quanto a tela rola e os dias inteiros à vista.
VER_DIAS = """(corpo) => { const d = corpo.ownerDocument, v = d.defaultView, q = (s) => d.querySelector(s), r = (e) => e.getBoundingClientRect(), c = q('.conteudo'), lista = q('.crescimento details ul');
  const dentro = (e, ...fora) => fora.every((f) => r(e).top >= r(f).top - 1 && r(e).bottom <= r(f).bottom + 1), pessoas = [...d.querySelectorAll('.recentes li')];
  return { dentro: v.innerWidth + 'x' + v.innerHeight, alturas: ['.cartao-rede', '.larga', '.de-quem', '.das-fontes'].map((s) => Math.round(r(q(s)).height)), pessoas: pessoas.length, a_vista: pessoas.filter((li) => [...li.querySelectorAll('b, .quem-l > span')].every((e) => dentro(e, c, q('.de-quem')))).length,
    rola: Math.max(d.documentElement.scrollHeight - v.innerHeight, c.scrollHeight - c.clientHeight), dias: [...lista.children].filter((li) => li.checkVisibility() && dentro(li, c, lista, q('.larga'))).length }; }"""


def mudancas22(b, con, filtro):
    """Hoje no Computador, com "Ver os dias" aberto. Filtro: tamanho da janela e tema, como 1920x1080/claro."""
    pv = Prova('mudancas22')
    tamanho, _, so_tema = filtro.partition('/')
    for (w, h) in [(1920, 1080), (2560, 1440)]:
        if tamanho and tamanho != f'{w}x{h}':
            continue
        ctx, pg = contexto(b, con, w, h)
        q = pg.frame_locator('#palco .moldura-caixa:not([hidden]) iframe')
        for tema in [x for x in TEMAS if so_tema in ('', x)]:
            con.onde = f'mudancas22 {w}x{h} {tema}'
            abrir(pg, 'tela-20', {'tema': tema, 'perfil': 'coordenacao'})
            foto(pg, f'v22-{w}-{tema}-fechado')
            corpo, abre = q.locator('body'), q.locator('summary', has_text='Ver os dias')
            fechado = corpo.evaluate(VER_DIAS)
            abre.click()
            foto(pg, f'v22-{w}-{tema}-aberto')
            aberto = corpo.evaluate(VER_DIAS)
            pv.dados[f'{w}x{h} {tema}'] = [fechado, aberto]
            print('  ', con.onde, 'fechado', fechado, 'aberto', aberto)
            pv.conferir(aberto['pessoas'] == aberto['a_vista'] == 5, f'{con.onde}: as 5 pessoas de "Quem entrou agora" à vista: {aberto}')
            pv.conferir(aberto['rola'] <= 1, f'{con.onde}: a tela do produto não rola: {aberto}')
            pv.conferir(aberto['alturas'] == fechado['alturas'], f'{con.onde}: abrir não muda a altura de nenhum cartão: {fechado} {aberto}')
            pv.conferir(fechado['dias'] == 0 and aberto['dias'] >= 3, f'{con.onde}: a lista abre e mostra 3 dias inteiros ou mais: {aberto}')
        ctx.close()
    return pv


# ---------------------------------------------------------------------- Entrar e Esqueci a senha: nada cobre nada dentro da moldura
# Compara a caixa de cada texto e de cada controle com a de todos os outros. Quem está dentro do outro não conta. Diz também o que sai da largura.
VER_CAIXAS = r"""() => {
  const d = document.querySelector('.moldura-caixa:not([hidden]) iframe').contentDocument, v = d.defaultView, W = d.documentElement.clientWidth;
  const vis = (e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && e.checkVisibility({ opacityProperty: true, visibilityProperty: true }); };
  const pecas = [...d.querySelectorAll('main :is(button, a, input, select, summary, label, legend, p, h1, h2, h3, li, img, svg, .cartao)')].filter((e) => vis(e) && !e.parentElement.closest('svg, button') && (e.matches('button, a, input, select, img, svg, .cartao') || e.textContent.trim()));
  const nome = (e) => (e.innerText || e.getAttribute('aria-label') || e.id || e.className.baseVal || e.className || e.tagName).toString().trim().replace(/\s+/g, ' ').slice(0, 28) + ' <' + e.tagName.toLowerCase() + '>';
  const cobre = [], fora = pecas.filter((e) => { const r = e.getBoundingClientRect(); return r.left < -0.5 || r.right > W + 0.5; }).map(nome);
  pecas.forEach((a, i) => { const x = a.getBoundingClientRect(); pecas.slice(i + 1).forEach((b) => { if (a.contains(b) || b.contains(a)) return; const y = b.getBoundingClientRect(), l = Math.min(x.right, y.right) - Math.max(x.left, y.left), h = Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top); if (l > 1 && h > 1) cobre.push(`${nome(a)} e ${nome(b)}: ${Math.round(l)} x ${Math.round(h)} px`); }); });
  return { dentro: v.innerWidth + 'x' + v.innerHeight, pecas: pecas.length, cobre, fora };
}"""


def entrada(b, con, filtro):
    """Filtro: tamanhos da janela, como entrada:390x844,1366x768. Telas 1 e 35 (e-mail e código), nos 3 aparelhos e nos 2 temas."""
    pv = Prova('entrada')
    medidas = pv.dados['medidas'] = {}
    for (w, h) in tamanhos(filtro):
        ctx, pg = contexto(b, con, w, h)
        for tema in TEMAS:
            for plat in ('web', 'ios', 'android'):
                for tela, passo in ((1, ''), (35, ''), (35, 'codigo')):
                    con.onde = f'entrada {w}x{h} {plat} {tela}{" código" if passo else ""} {tema}'
                    abrir(pg, f'tela-{tela}', {'tema': tema, 'plataforma': plat})
                    if passo:
                        pg.evaluate("Object.assign(S.quadro, { roteiro: 'codigo', vez: novaVez() }); renderPalco()")
                        esperar_tela(pg)
                    parado(pg)
                    pg.wait_for_timeout(200)
                    r = pg.evaluate(VER_CAIXAS)
                    medidas[con.onde] = [r['dentro'], r['pecas'], len(r['cobre'])]
                    pv.conferir(r['pecas'] >= 6 and not r['cobre'] and not r['fora'], f'{con.onde}: nada cobre nada: {r}')
                    foto(pg, f"entrada-{w}-{plat}-{tema}-{tela}{passo}")
        ctx.close()
    print('   medidas:', len(medidas), 'pares comparados com', sum(x[2] for x in medidas.values()), 'interseções; por dentro:', sorted({x[0] for x in medidas.values()}))
    return pv


PARTES = {'pagina': pagina, 'telas': telas, 'perfis': perfis, 'estados': estados, 'janelas': janelas, 'homologar': homologar,
          'comentarios': comentarios, 'navegacao': navegacao, 'caminho': caminho, 'aplicativo': aplicativo, 'novidades': novidades, 'mudancas': mudancas, 'mudancas14': mudancas14, 'mudancas15': mudancas15, 'mudancas16': mudancas16, 'mudancas17': mudancas17, 'mudancas18': mudancas18, 'mudancas20': mudancas20, 'mudancas21': mudancas21, 'mudancas22': mudancas22, 'entrada': entrada}


def main():
    pedidas = sys.argv[1:] or list(PARTES)
    CAPTURAS.mkdir(exist_ok=True)
    arq = CAPTURAS / 'conferencia.json'
    saida = json.loads(arq.read_text(encoding='utf-8')) if arq.exists() else {}
    con = Console()
    falhas = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        cdp = b.new_browser_cdp_session()  # diz o motivo quando uma página cai
        cdp.on('Target.targetCrashed', lambda e: print(f"QUEDA: {e.get('status')} código {e.get('errorCode')} em {con.onde}", flush=True))
        cdp.send('Target.setDiscoverTargets', {'discover': True})
        try:
            for pedida in pedidas:
                k, _, filtro = pedida.partition(':')
                t0 = time.time()
                pv = PARTES[k](b, con, filtro)
                saida[pedida] = {'falhas': pv.falhas, 'dados': pv.dados}
                falhas += len(pv.falhas)
                print(f'{pedida}: {len(pv.falhas)} falhas em {time.time() - t0:.0f} s', flush=True)
                for f in pv.falhas[:12]:
                    print('   FALHA', f[:500])
        except Exception:
            print(f'PAROU em: {con.onde}', flush=True)
            raise
        finally:
            b.close()
            arq.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'console: {len(con.itens)} erros')
    for c in con.itens[:12]:
        print('   ', c[:400])
    return 1 if falhas or con.itens else 0


if __name__ == '__main__':
    sys.exit(main())
