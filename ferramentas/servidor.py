# ferramentas/servidor.py
# Servidor local das provas, no mesmo caminho da página publicada. Usa o Node (ferramentas/servir.mjs) e fecha com a prova.
import atexit
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def abrir(pasta=RAIZ):
    """Devolve o endereço da página servida da pasta."""
    proc = subprocess.Popen(['node', str(RAIZ / 'ferramentas' / 'servir.mjs')], cwd=pasta, stdout=subprocess.PIPE, text=True)
    atexit.register(proc.kill)
    return f'http://127.0.0.1:{int(proc.stdout.readline())}/multiplica-homologacao/'
