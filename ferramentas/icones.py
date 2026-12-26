# ferramentas/icones.py
# Desenha os ícones PNG do aplicativo a partir de marca/simbolo-claro.svg. Rodar só quando o símbolo mudar.
# Uso: py -3.12 ferramentas/icones.py
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
simbolo = (RAIZ / 'marca' / 'simbolo-claro.svg').read_text(encoding='utf-8')
fundo = next(c['claro'] for c in json.loads((RAIZ / 'modelo' / 'identidade.json').read_text(encoding='utf-8'))['cores'] if c['var'] == '--superficie')
# (nome, lado, parte do lado que o símbolo ocupa). No adaptável, o sistema corta a borda: o símbolo fica no miolo de 80%.
ICONES = [('icone-180', 180, .72), ('icone-192', 192, .72), ('icone-512', 512, .72), ('icone-adaptavel-512', 512, .54)]
with sync_playwright() as p:
    nav = p.chromium.launch()
    for nome, lado, parte in ICONES:
        pg = nav.new_page(viewport={'width': lado, 'height': lado})
        pg.set_content(f'<style>body{{margin:0;height:100vh;display:grid;place-items:center;background:{fundo}}}svg{{width:{parte * 100}vw;height:{parte * 100}vw}}</style>{simbolo}')
        pg.screenshot(path=str(RAIZ / 'icones' / f'{nome}.png'))
        pg.close()
        print(nome, lado)
    nav.close()
