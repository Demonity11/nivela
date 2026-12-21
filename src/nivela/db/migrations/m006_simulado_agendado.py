"""Simulados agendados (a agenda mora no app, não no chat) e total de questões/tempo do resultado."""

SQL = r"""
CREATE TABLE simulado_agendado (
    id           INTEGER PRIMARY KEY,
    concurso_id  INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    data         TEXT NOT NULL,
    hora         TEXT,                                  -- "13:00" (opcional)
    tipo         TEXT NOT NULL DEFAULT 'curto' CHECK (tipo IN ('completo','curto','personalizado')),
    questoes     INTEGER NOT NULL,
    duracao_min  INTEGER NOT NULL,
    observacao   TEXT,
    situacao     TEXT NOT NULL DEFAULT 'ativo' CHECK (situacao IN ('ativo','cancelado','feito')),
    simulado_id  INTEGER REFERENCES simulado(id) ON DELETE SET NULL,   -- resultado ligado
    criado_em    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX ix_simulado_agendado ON simulado_agendado(concurso_id, data);
ALTER TABLE simulado ADD COLUMN questoes INTEGER;
ALTER TABLE simulado ADD COLUMN tempo_min REAL;
"""
