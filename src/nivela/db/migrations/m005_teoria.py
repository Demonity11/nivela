"""Teorias (PDFs) entregues pelo tutor: entram pela sessão v2 (linha T ou "teorias:") e vão no contexto."""

SQL = r"""
CREATE TABLE teoria (
    id           INTEGER PRIMARY KEY,
    concurso_id  INTEGER NOT NULL REFERENCES concurso(id) ON DELETE CASCADE,
    codigo       TEXT NOT NULL,                -- código do assunto ou nome livre (ex.: LP9, Base1)
    data         TEXT NOT NULL,
    sessao_id    INTEGER REFERENCES sessao(id) ON DELETE SET NULL,
    UNIQUE (concurso_id, codigo)
);
"""
