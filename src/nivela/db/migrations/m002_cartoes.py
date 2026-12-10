"""Cartões cloze com revisão espaçada (FSRS)."""

SQL = r"""
CREATE TABLE nota_cartao (
    id            INTEGER PRIMARY KEY,
    concurso_id   INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    assunto_id    INTEGER REFERENCES assunto(id) ON DELETE SET NULL,
    texto         TEXT NOT NULL,              -- com {{c1::...}}
    verso         TEXT NOT NULL DEFAULT '',   -- "Back Extra"
    tags          TEXT NOT NULL DEFAULT '',
    origem        TEXT NOT NULL DEFAULT 'manual' CHECK (origem IN ('manual','erro','decoreba','importado')),
    hash          TEXT NOT NULL,              -- texto normalizado + assunto: evita duplicar na reimportação
    suspensa      INTEGER NOT NULL DEFAULT 0,
    criado_em     TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    UNIQUE (concurso_id, hash)
);
CREATE INDEX ix_nota_assunto ON nota_cartao(assunto_id);

CREATE TABLE cartao (
    id            INTEGER PRIMARY KEY,
    nota_id       INTEGER NOT NULL REFERENCES nota_cartao(id) ON DELETE CASCADE,
    cloze_n       INTEGER NOT NULL,
    estado        TEXT NOT NULL DEFAULT 'novo'
                  CHECK (estado IN ('novo','aprendendo','revisao','reaprendendo')),
    vence_em      TEXT,                      -- data e hora local ISO; NULL para novos
    estabilidade  REAL,
    dificuldade   REAL,
    reps          INTEGER NOT NULL DEFAULT 0,
    lapsos        INTEGER NOT NULL DEFAULT 0,
    ultima_rev    TEXT,
    UNIQUE (nota_id, cloze_n)
);
CREATE INDEX ix_cartao_vence ON cartao(estado, vence_em);

CREATE TABLE revisao_cartao (
    id             INTEGER PRIMARY KEY,
    cartao_id      INTEGER NOT NULL REFERENCES cartao(id) ON DELETE CASCADE,
    momento        TEXT NOT NULL,
    avaliacao      INTEGER NOT NULL CHECK (avaliacao BETWEEN 1 AND 4),
    estado_antes   TEXT NOT NULL,
    intervalo_dias REAL,
    estabilidade   REAL,
    dificuldade    REAL
);
CREATE INDEX ix_revcartao_momento ON revisao_cartao(momento);
"""
