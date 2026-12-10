"""Esquema inicial (Fase 1). Tabelas de cartões entram numa migração futura."""

SQL = r"""
CREATE TABLE concurso (
    id              INTEGER PRIMARY KEY,
    nome            TEXT NOT NULL UNIQUE COLLATE NOCASE,
    sigla           TEXT,                -- nome curto usado no bloco de estado (ex.: IBGE)
    orgao           TEXT,
    cargo           TEXT,
    banca           TEXT,
    escolaridade    TEXT,
    data_prova      TEXT,
    hora_prova      TEXT,
    duracao_min     INTEGER,
    total_questoes  INTEGER,
    alternativas    INTEGER,
    nota_minima     REAL,
    meta_nota       REAL,
    desconto_erro   INTEGER NOT NULL DEFAULT 0,
    link_edital     TEXT,
    status          TEXT NOT NULL DEFAULT 'estudando'
                    CHECK (status IN ('estudando','inscrito','prova_feita','resultado','arquivado')),
    observacoes     TEXT,
    ativo           INTEGER NOT NULL DEFAULT 0,
    criado_em       TEXT NOT NULL DEFAULT (datetime('now')),
    arquivado_em    TEXT
);

CREATE TABLE concurso_data (
    id          INTEGER PRIMARY KEY,
    concurso_id INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    tipo        TEXT NOT NULL,           -- gabarito, recursos, resultado, outro
    data        TEXT NOT NULL,
    descricao   TEXT
);

CREATE TABLE disciplina (
    id          INTEGER PRIMARY KEY,
    concurso_id INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    sigla       TEXT NOT NULL COLLATE NOCASE,
    nome        TEXT NOT NULL,
    n_questoes  INTEGER NOT NULL DEFAULT 0,
    peso        REAL NOT NULL DEFAULT 1,
    minimo      REAL,
    cor         TEXT,
    ordem       INTEGER NOT NULL DEFAULT 0,
    UNIQUE (concurso_id, sigla)
);

CREATE TABLE criterio_desempate (
    id            INTEGER PRIMARY KEY,
    concurso_id   INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    ordem         INTEGER NOT NULL,
    descricao     TEXT NOT NULL,
    disciplina_id INTEGER REFERENCES disciplina(id) ON DELETE SET NULL
);

CREATE TABLE assunto (
    id                  INTEGER PRIMARY KEY,
    concurso_id         INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    disciplina_id       INTEGER NOT NULL REFERENCES disciplina(id) ON DELETE CASCADE,
    codigo              TEXT NOT NULL COLLATE NOCASE,
    nome                TEXT NOT NULL DEFAULT '',
    paginas             TEXT,
    estrela             INTEGER NOT NULL DEFAULT 0,
    meta_nivel          INTEGER,          -- NULL = padrão (3; ★ = 4)
    questoes_estimadas  REAL,             -- NULL = distribuído automaticamente
    lido                INTEGER NOT NULL DEFAULT 0,
    lido_em             TEXT,
    ordem               INTEGER NOT NULL DEFAULT 0,
    revisao_importada   TEXT,             -- última revisão vinda do bloco de estado
    -- cache recalculado pelos serviços:
    nivel_atual         INTEGER NOT NULL DEFAULT 0,
    ultima_revisao      TEXT,
    proxima_revisao     TEXT,
    UNIQUE (concurso_id, codigo)
);
CREATE INDEX ix_assunto_disc ON assunto(disciplina_id);

CREATE TABLE material (
    id          INTEGER PRIMARY KEY,
    concurso_id INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    assunto_id  INTEGER REFERENCES assunto(id) ON DELETE CASCADE,
    titulo      TEXT NOT NULL,
    tipo        TEXT,
    local       TEXT
);

CREATE TABLE sessao (
    id                INTEGER PRIMARY KEY,
    concurso_id       INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    id_externo        TEXT UNIQUE,
    data              TEXT NOT NULL,
    tipo_dia          TEXT NOT NULL DEFAULT 'normal' CHECK (tipo_dia IN ('normal','leve')),
    horas_planejadas  REAL,
    horas_estudadas   REAL,
    pomodoros         INTEGER,
    origem            TEXT NOT NULL DEFAULT 'arquivo' CHECK (origem IN ('arquivo','manual')),
    observacoes       TEXT,
    json_bruto        TEXT,
    importado_em      TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX ix_sessao_conc_data ON sessao(concurso_id, data);

CREATE TABLE lote (
    id              INTEGER PRIMARY KEY,
    sessao_id       INTEGER NOT NULL REFERENCES sessao(id) ON DELETE CASCADE,
    ordem           INTEGER NOT NULL DEFAULT 0,
    tipo            TEXT NOT NULL CHECK (tipo IN ('lote','revisao','misto','simulado','diagnostico')),
    questoes        INTEGER NOT NULL,
    acertos         INTEGER NOT NULL,
    acertos_duvida  INTEGER NOT NULL DEFAULT 0,
    acertos_chute   INTEGER NOT NULL DEFAULT 0,
    reais           INTEGER NOT NULL DEFAULT 0,
    geradas         INTEGER NOT NULL DEFAULT 0,
    pegadinhas      INTEGER,              -- NULL = não informado
    provas          TEXT                  -- JSON com a lista de provas de origem
);
CREATE INDEX ix_lote_sessao ON lote(sessao_id);

CREATE TABLE lote_assunto (
    lote_id    INTEGER NOT NULL REFERENCES lote(id) ON DELETE CASCADE,
    assunto_id INTEGER NOT NULL REFERENCES assunto(id) ON DELETE CASCADE,
    PRIMARY KEY (lote_id, assunto_id)
);
CREATE INDEX ix_lote_assunto_ass ON lote_assunto(assunto_id);

CREATE TABLE resposta (
    id          INTEGER PRIMARY KEY,
    lote_id     INTEGER NOT NULL REFERENCES lote(id) ON DELETE CASCADE,
    n           INTEGER,
    assunto_id  INTEGER REFERENCES assunto(id) ON DELETE SET NULL,
    resposta    TEXT,
    gabarito    TEXT,
    confianca   TEXT CHECK (confianca IN ('certo','duvida','chute','branco')),
    acertou     INTEGER,
    tipo_erro   TEXT CHECK (tipo_erro IN ('A','B','C','D'))
);

CREATE TABLE historico_nivel (
    id          INTEGER PRIMARY KEY,
    assunto_id  INTEGER NOT NULL REFERENCES assunto(id) ON DELETE CASCADE,
    sessao_id   INTEGER REFERENCES sessao(id) ON DELETE CASCADE,
    data        TEXT NOT NULL,
    antes       INTEGER NOT NULL,
    depois      INTEGER NOT NULL CHECK (depois BETWEEN 0 AND 4),
    motivo      TEXT,
    origem      TEXT NOT NULL CHECK (origem IN ('sessao','estado','manual')),
    divergencia TEXT,
    criado_em   TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX ix_hist_assunto ON historico_nivel(assunto_id, data, id);

CREATE TABLE revisao_agendada (
    id          INTEGER PRIMARY KEY,
    assunto_id  INTEGER NOT NULL REFERENCES assunto(id) ON DELETE CASCADE,
    sessao_id   INTEGER REFERENCES sessao(id) ON DELETE CASCADE,
    data        TEXT NOT NULL,
    origem      TEXT NOT NULL DEFAULT 'tutor'
);
CREATE INDEX ix_rev_assunto ON revisao_agendada(assunto_id);

CREATE TABLE erro (
    id            INTEGER PRIMARY KEY,
    concurso_id   INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    assunto_id    INTEGER REFERENCES assunto(id) ON DELETE SET NULL,
    sessao_id     INTEGER REFERENCES sessao(id) ON DELETE CASCADE,
    data          TEXT NOT NULL,
    tipo          TEXT CHECK (tipo IN ('A','B','C','D')),
    regra         TEXT NOT NULL,
    fonte         TEXT,
    recorrente    INTEGER NOT NULL DEFAULT 0,
    origem        TEXT NOT NULL DEFAULT 'sessao',   -- sessao, estado, manual
    resolvido_em  TEXT,
    excluido_em   TEXT
);
CREATE INDEX ix_erro_conc ON erro(concurso_id);

CREATE TABLE simulado (
    id              INTEGER PRIMARY KEY,
    concurso_id     INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    sessao_id       INTEGER REFERENCES sessao(id) ON DELETE CASCADE,
    data            TEXT NOT NULL,
    tipo            TEXT NOT NULL DEFAULT 'completo',
    nota_total      REAL,
    passou_minimos  INTEGER,
    origem          TEXT NOT NULL DEFAULT 'sessao',
    observacoes     TEXT
);

CREATE TABLE simulado_disciplina (
    simulado_id   INTEGER NOT NULL REFERENCES simulado(id) ON DELETE CASCADE,
    disciplina_id INTEGER NOT NULL REFERENCES disciplina(id) ON DELETE CASCADE,
    acertos       REAL,
    questoes      INTEGER,
    tempo_min     REAL,
    PRIMARY KEY (simulado_id, disciplina_id)
);

CREATE TABLE prova (
    id              INTEGER PRIMARY KEY,
    concurso_id     INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    descricao       TEXT NOT NULL COLLATE NOCASE,   -- "Cesgranrio 2010 Branca"
    banca           TEXT,
    ano             INTEGER,
    caderno         TEXT,
    total_questoes  INTEGER,
    UNIQUE (concurso_id, descricao)
);

CREATE TABLE prova_questao (
    prova_id    INTEGER NOT NULL REFERENCES prova(id) ON DELETE CASCADE,
    numero      INTEGER NOT NULL,
    assunto_id  INTEGER REFERENCES assunto(id) ON DELETE SET NULL,
    PRIMARY KEY (prova_id, numero)
);

CREATE TABLE questao_usada (
    id          INTEGER PRIMARY KEY,
    prova_id    INTEGER NOT NULL REFERENCES prova(id) ON DELETE CASCADE,
    numero      INTEGER NOT NULL,
    assunto_id  INTEGER REFERENCES assunto(id) ON DELETE SET NULL,
    sessao_id   INTEGER REFERENCES sessao(id) ON DELETE CASCADE,
    data        TEXT NOT NULL,
    UNIQUE (prova_id, numero)
);

CREATE TABLE config (
    chave TEXT PRIMARY KEY,
    valor TEXT
);
"""
