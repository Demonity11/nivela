"""Migrações numeradas. Para criar uma nova: m002_xxx.py com SQL e registrar aqui.

Ficam como módulos Python (e não .sql soltos) para o PyInstaller empacotar sem
configuração extra.
"""
from . import m001_inicial

MIGRACOES: list[tuple[int, str]] = [
    (1, m001_inicial.SQL),
]
