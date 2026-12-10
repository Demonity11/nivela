"""Imprime a seção de uma versão do CHANGELOG.md (usada como notas da release).

Uso: python scripts/notas_da_versao.py v0.2.0
"""
import re
import sys
from pathlib import Path

versao = sys.argv[1].lstrip("v")
texto = Path(__file__).resolve().parent.parent.joinpath("CHANGELOG.md").read_text(encoding="utf-8")
m = re.search(rf"^## \[?v?{re.escape(versao)}\]?.*?$(.*?)(?=^## |\Z)", texto, re.M | re.S)
corpo = m.group(1).strip() if m else "Veja o CHANGELOG.md."
sys.stdout.reconfigure(encoding="utf-8")
print(corpo)
print()
print("**Como instalar:** baixe o `.zip`, extraia numa pasta sua (ex.: Documentos) e abra o `Nivela.exe`. "
      "Se preferir um arquivo só, use o `-portatil.exe` (abre mais devagar). "
      "Quem já usa o Nivela recebe esta versão pelo próprio app.")
