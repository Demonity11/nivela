"""Gera dist/latest.json: o manifesto que o app lê para saber da versão nova.

Uso: python scripts/manifesto.py v0.3.1 dist/NOTAS.md dist/arquivo1 dist/arquivo2 ...
O app baixa este arquivo pelo site do GitHub (releases/latest/download/latest.json),
sem usar a API, que tem limite de 60 consultas por hora por rede.
"""
import hashlib
import json
import sys
from pathlib import Path

tag, notas, *arquivos = sys.argv[1:]
repo = "Demonity11/nivela"
assets = []
for a in map(Path, arquivos):
    h = hashlib.sha256()
    with open(a, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    assets.append({"nome": a.name, "tamanho": a.stat().st_size, "sha256": h.hexdigest()})
dados = {
    "app": "Nivela", "tag": tag, "titulo": f"Nivela {tag}",
    "notas": Path(notas).read_text(encoding="utf-8"),
    "pagina": f"https://github.com/{repo}/releases/tag/{tag}",
    "assets": assets,
}
Path(arquivos[0]).parent.joinpath("latest.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1),
                                                            encoding="utf-8")
print(f"latest.json com {len(assets)} arquivo(s)")
