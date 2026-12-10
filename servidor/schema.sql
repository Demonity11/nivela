-- Banco do servidor de sincronização (Cloudflare D1). Idempotente: pode rodar várias vezes.
CREATE TABLE IF NOT EXISTS usuario (
    id          INTEGER PRIMARY KEY,
    email       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    senha_hash  TEXT NOT NULL,
    sal         TEXT NOT NULL,
    criado_em   TEXT NOT NULL,
    origem      TEXT                       -- SHA-256 do IP de quem criou (limite de contas por dia)
);

CREATE TABLE IF NOT EXISTS token (
    hash        TEXT PRIMARY KEY,          -- SHA-256 do token; o token em si nunca é guardado
    usuario_id  INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
    dispositivo TEXT NOT NULL,
    criado_em   TEXT NOT NULL,
    usado_em    TEXT NOT NULL
);

-- Retrato completo dos dados, enviado pelo PC (JSON comprimido em gzip, em base64).
CREATE TABLE IF NOT EXISTS retrato (
    usuario_id    INTEGER PRIMARY KEY REFERENCES usuario(id) ON DELETE CASCADE,
    versao        INTEGER NOT NULL,
    conteudo      TEXT NOT NULL,
    tamanho       INTEGER NOT NULL,
    dispositivo   TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

-- Eventos que só se acumulam (ex.: avaliação de cartão). Cada aparelho envia os seus
-- e recebe os dos outros; o uid evita duplicar quando o mesmo evento chega duas vezes.
CREATE TABLE IF NOT EXISTS evento (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id  INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
    uid         TEXT NOT NULL,
    dispositivo TEXT NOT NULL,
    tipo        TEXT NOT NULL,
    dados       TEXT NOT NULL,
    momento     TEXT NOT NULL,
    recebido_em TEXT NOT NULL,
    UNIQUE (usuario_id, uid)
);
CREATE INDEX IF NOT EXISTS ix_evento_usuario ON evento(usuario_id, id);
