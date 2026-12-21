"""Migrações numeradas. Para criar uma nova: m002_xxx.py com SQL e registrar aqui.

Ficam como módulos Python (e não .sql soltos) para o PyInstaller empacotar sem
configuração extra.
"""
from . import m001_inicial, m002_cartoes, m003_sincronizacao, m004_pomodoro, m005_teoria, m006_simulado_agendado

MIGRACOES: list[tuple[int, str]] = [
    (1, m001_inicial.SQL),
    (2, m002_cartoes.SQL),
    (3, m003_sincronizacao.SQL),
    (4, m004_pomodoro.SQL),
    (5, m005_teoria.SQL),
    (6, m006_simulado_agendado.SQL),
]
