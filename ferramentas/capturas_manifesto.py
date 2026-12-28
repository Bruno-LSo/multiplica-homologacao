# ferramentas/capturas_manifesto.py
# Tira as 2 capturas que o manifesto mostra na instalação: 1 de computador e 1 de celular. Rodar a cada versão, depois de
# montar.py, porque a captura mostra a versão. Depois dela, montar de novo não muda nada: o manifesto só cita os arquivos.
# Uso: powershell -File ferramentas/na_vez.ps1 py -3.12 ferramentas/capturas_manifesto.py
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / 'ferramentas')]
import montar  # noqa: E402
from olhar import CHAVE, ORIGEM, esperar_tela, servir  # noqa: E402

with sync_playwright() as p:
    nav = p.chromium.launch()
    try:
        for c in montar.CAPTURAS:
            w, h = c['tela']
            ctx = servir(nav.new_context(viewport={'width': w, 'height': h}, device_scale_factor=c['escala']))
            pg = ctx.new_page()
            estado = {'guiaVisto': True, 'tema': 'claro', 'plataforma': c['aparelho']}
            pg.add_init_script(f"localStorage.setItem('{CHAVE}', {json.dumps(json.dumps(estado))})")
            pg.goto(f'{ORIGEM}/index.html#tela-20', wait_until='domcontentloaded')
            pg.wait_for_selector('html[data-pronto="1"]')
            esperar_tela(pg)
            pg.wait_for_timeout(2500)  # a contagem animada dos números termina
            destino = RAIZ / 'icones' / c['arquivo']
            pg.screenshot(path=str(destino), type='jpeg', quality=82)
            print(c['arquivo'], w * c['escala'], h * c['escala'], destino.stat().st_size)
            ctx.close()
    finally:
        nav.close()
