"""Sincronização: identidade das revisões de cartão e fila de eventos a enviar."""

SQL = r"""
ALTER TABLE revisao_cartao ADD COLUMN uid TEXT;
ALTER TABLE revisao_cartao ADD COLUMN dispositivo TEXT;
CREATE UNIQUE INDEX ux_revisao_cartao_uid ON revisao_cartao(uid);

CREATE TABLE evento_local (
    id       INTEGER PRIMARY KEY,
    uid      TEXT NOT NULL UNIQUE,
    tipo     TEXT NOT NULL,
    dados    TEXT NOT NULL,     -- JSON
    momento  TEXT NOT NULL,
    enviado  INTEGER NOT NULL DEFAULT 0
);
"""
