"""Pomodoro: blocos de foco medidos pelo cronômetro do app (ou lançados à mão)."""

SQL = r"""
CREATE TABLE pomodoro (
    id             INTEGER PRIMARY KEY,
    concurso_id    INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    data           TEXT NOT NULL,                 -- dia local (AAAA-MM-DD) em que o bloco começou
    inicio         TEXT NOT NULL,                 -- data e hora local de início (ISO)
    minutos        REAL NOT NULL CHECK (minutos > 0),
    completo       INTEGER NOT NULL DEFAULT 1,    -- 0 = foco interrompido e guardado como parcial
    disciplina_id  INTEGER REFERENCES disciplina(id) ON DELETE SET NULL,
    assunto_id     INTEGER REFERENCES assunto(id) ON DELETE SET NULL,
    origem         TEXT NOT NULL DEFAULT 'timer' CHECK (origem IN ('timer','manual')),
    criado_em      TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX ix_pomodoro_conc_data ON pomodoro(concurso_id, data);
"""
