/**
 * Servidor de sincronização do Nivela (Cloudflare Workers + D1).
 *
 * Modelo (igual ao Anki, sem conflitos):
 *  - o PC envia um RETRATO completo dos dados (só ele escreve o retrato);
 *  - cada aparelho envia EVENTOS que só se acumulam (ex.: avaliação de cartão) e recebe
 *    os dos outros. O estado final é recalculado no aparelho, na ordem dos horários.
 *
 * Rotas (JSON):
 *   GET  /v1/saude                         → {ok, versao}
 *   POST /v1/conta    {email, senha, convite} → cria a conta. Cadastro aberto, até MAX_CONTAS contas
 *                     e no máximo 3 por IP a cada 24 h. Com o segredo CONVITE, exige o código.
 *   POST /v1/entrar   {email, senha, dispositivo} → {token}
 *   POST /v1/sair                          → invalida o token usado
 *   GET  /v1/retrato                       → {versao, conteudo, atualizado_em, dispositivo} | {versao: 0}
 *   PUT  /v1/retrato  {versao_base, conteudo, dispositivo} → {versao} | 409 {versao_atual}
 *   GET  /v1/eventos?desde=ID&limite=N     → {eventos: [...], ultimo}
 *   POST /v1/eventos  {dispositivo, eventos: [{uid, tipo, dados, momento}]} → {aceitos, ultimo}
 * Autenticação: cabeçalho "Authorization: Bearer <token>".
 */

const VERSAO_API = 1;
const ITERACOES = 20000;             // PBKDF2; o plano grátis limita o tempo de CPU por requisição
const MAX_RETRATO = 1_900_000;       // bytes (limite de linha do D1 ≈ 2 MB)
const MAX_EVENTOS_POR_ENVIO = 500;

const enc = new TextEncoder();

function json(dados, status = 200) {
  return new Response(JSON.stringify(dados), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*" },
  });
}
const erro = (status, mensagem) => json({ erro: mensagem }, status);
const agora = () => new Date().toISOString();

function hex(buf) {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
function aleatorio(n = 32) {
  const b = new Uint8Array(n);
  crypto.getRandomValues(b);
  return hex(b);
}
async function sha256(texto) {
  return hex(await crypto.subtle.digest("SHA-256", enc.encode(texto)));
}
async function derivar(senha, sal) {
  const chave = await crypto.subtle.importKey("raw", enc.encode(senha), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", hash: "SHA-256", salt: enc.encode(sal), iterations: ITERACOES }, chave, 256);
  return hex(bits);
}
function iguais(a, b) {           // comparação em tempo constante
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

async function corpo(req) {
  try {
    return await req.json();
  } catch {
    return null;
  }
}

async function autenticar(req, db) {
  const m = (req.headers.get("authorization") || "").match(/^Bearer\s+(\S+)$/i);
  if (!m) return null;
  const h = await sha256(m[1]);
  const t = await db.prepare("SELECT usuario_id, dispositivo FROM token WHERE hash = ?").bind(h).first();
  if (!t) return null;
  await db.prepare("UPDATE token SET usado_em = ? WHERE hash = ?").bind(agora(), h).run();
  return { usuario: t.usuario_id, dispositivo: t.dispositivo, hash: h };
}

async function criarConta(req, db, env) {
  const b = await corpo(req);
  const email = (b?.email || "").trim().toLowerCase();
  const senha = b?.senha || "";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return erro(400, "E-mail inválido.");
  if (senha.length < 8) return erro(400, "A senha precisa ter pelo menos 8 caracteres.");
  const convite = (env.CONVITE || "").trim();
  if (convite && (b?.convite || "").trim() !== convite) return erro(403, "Código de convite incorreto.");
  const max = parseInt(env.MAX_CONTAS || "200", 10);
  const { n } = await db.prepare("SELECT COUNT(*) AS n FROM usuario").first();
  if (n >= max) return erro(403, "Este servidor atingiu o limite de contas.");
  const origem = await sha256("nivela:" + (req.headers.get("cf-connecting-ip") || "?"));
  const ontem = new Date(Date.now() - 86400000).toISOString();
  const { m } = await db.prepare("SELECT COUNT(*) AS m FROM usuario WHERE origem = ? AND criado_em > ?")
    .bind(origem, ontem).first();
  if (m >= 3) return erro(429, "Muitas contas criadas desta rede hoje. Tente amanhã.");
  const sal = aleatorio(16);
  try {
    await db.prepare("INSERT INTO usuario (email, senha_hash, sal, criado_em, origem) VALUES (?, ?, ?, ?, ?)")
      .bind(email, await derivar(senha, sal), sal, agora(), origem).run();
  } catch {
    return erro(409, "Já existe uma conta com esse e-mail.");
  }
  return json({ ok: true }, 201);
}

async function entrar(req, db) {
  const b = await corpo(req);
  const email = (b?.email || "").trim().toLowerCase();
  const dispositivo = String(b?.dispositivo || "desconhecido").slice(0, 80);
  const u = await db.prepare("SELECT id, senha_hash, sal FROM usuario WHERE email = ?").bind(email).first();
  if (!u || !iguais(await derivar(b?.senha || "", u.sal), u.senha_hash)) {
    return erro(401, "E-mail ou senha incorretos.");
  }
  const token = aleatorio(32);
  const t = agora();
  await db.prepare("INSERT INTO token (hash, usuario_id, dispositivo, criado_em, usado_em) VALUES (?, ?, ?, ?, ?)")
    .bind(await sha256(token), u.id, dispositivo, t, t).run();
  return json({ token });
}

async function lerRetrato(db, s) {
  const r = await db.prepare(
    "SELECT versao, conteudo, atualizado_em, dispositivo FROM retrato WHERE usuario_id = ?").bind(s.usuario).first();
  return json(r || { versao: 0 });
}

async function gravarRetrato(req, db, s) {
  const b = await corpo(req);
  if (!b || typeof b.conteudo !== "string" || !Number.isInteger(b.versao_base)) {
    return erro(400, "Envie {versao_base, conteudo}.");
  }
  if (b.conteudo.length > MAX_RETRATO) return erro(413, "Retrato grande demais para o plano grátis.");
  const atual = await db.prepare("SELECT versao FROM retrato WHERE usuario_id = ?").bind(s.usuario).first();
  const versaoAtual = atual ? atual.versao : 0;
  if (versaoAtual !== b.versao_base) return json({ erro: "Retrato mudou desde a última sincronização.", versao_atual: versaoAtual }, 409);
  const nova = versaoAtual + 1;
  const disp = String(b.dispositivo || s.dispositivo).slice(0, 80);
  await db.prepare(
    "INSERT INTO retrato (usuario_id, versao, conteudo, tamanho, dispositivo, atualizado_em) VALUES (?, ?, ?, ?, ?, ?) " +
    "ON CONFLICT(usuario_id) DO UPDATE SET versao = excluded.versao, conteudo = excluded.conteudo, " +
    "tamanho = excluded.tamanho, dispositivo = excluded.dispositivo, atualizado_em = excluded.atualizado_em")
    .bind(s.usuario, nova, b.conteudo, b.conteudo.length, disp, agora()).run();
  return json({ versao: nova });
}

async function lerEventos(url, db, s) {
  const desde = parseInt(url.searchParams.get("desde") || "0", 10) || 0;
  const limite = Math.min(parseInt(url.searchParams.get("limite") || "1000", 10) || 1000, 1000);
  const { results } = await db.prepare(
    "SELECT id, uid, dispositivo, tipo, dados, momento FROM evento WHERE usuario_id = ? AND id > ? ORDER BY id LIMIT ?")
    .bind(s.usuario, desde, limite).all();
  const eventos = results.map((e) => ({ ...e, dados: JSON.parse(e.dados) }));
  const ultimo = eventos.length ? eventos[eventos.length - 1].id : desde;
  return json({ eventos, ultimo, mais: eventos.length === limite });
}

async function gravarEventos(req, db, s) {
  const b = await corpo(req);
  const lista = Array.isArray(b?.eventos) ? b.eventos : null;
  if (!lista) return erro(400, "Envie {eventos: [...]}.");
  if (lista.length > MAX_EVENTOS_POR_ENVIO) return erro(413, `No máximo ${MAX_EVENTOS_POR_ENVIO} eventos por envio.`);
  const disp = String(b.dispositivo || s.dispositivo).slice(0, 80);
  const t = agora();
  const stmts = [];
  for (const e of lista) {
    if (typeof e?.uid !== "string" || !e.uid || typeof e?.tipo !== "string" || typeof e?.momento !== "string") {
      return erro(400, "Cada evento precisa de uid, tipo, momento e dados.");
    }
    stmts.push(db.prepare(
      "INSERT OR IGNORE INTO evento (usuario_id, uid, dispositivo, tipo, dados, momento, recebido_em) VALUES (?, ?, ?, ?, ?, ?, ?)")
      .bind(s.usuario, e.uid.slice(0, 80), disp, e.tipo.slice(0, 40), JSON.stringify(e.dados ?? {}), e.momento.slice(0, 40), t));
  }
  let aceitos = 0;
  if (stmts.length) {
    const res = await db.batch(stmts);
    aceitos = res.reduce((n, r) => n + (r.meta?.changes || 0), 0);
  }
  const { ultimo } = await db.prepare("SELECT COALESCE(MAX(id), 0) AS ultimo FROM evento WHERE usuario_id = ?")
    .bind(s.usuario).first();
  return json({ aceitos, ultimo });
}

export async function tratar(req, env) {
  const url = new URL(req.url);
  const db = env.DB;
  if (req.method === "OPTIONS") {
    return new Response(null, { headers: {
      "access-control-allow-origin": "*", "access-control-allow-headers": "authorization, content-type",
      "access-control-allow-methods": "GET, POST, PUT, OPTIONS" } });
  }
  const rota = `${req.method} ${url.pathname.replace(/\/+$/, "")}`;
  if (rota === "GET /v1/saude" || rota === "GET ") return json({ ok: true, app: "Nivela", versao: VERSAO_API });
  if (rota === "POST /v1/conta") return criarConta(req, db, env);
  if (rota === "POST /v1/entrar") return entrar(req, db);

  const s = await autenticar(req, db);
  if (!s) return erro(401, "Sessão expirada ou inválida. Entre de novo.");
  switch (rota) {
    case "POST /v1/sair":
      await db.prepare("DELETE FROM token WHERE hash = ?").bind(s.hash).run();
      return json({ ok: true });
    case "GET /v1/retrato": return lerRetrato(db, s);
    case "PUT /v1/retrato": return gravarRetrato(req, db, s);
    case "GET /v1/eventos": return lerEventos(url, db, s);
    case "POST /v1/eventos": return gravarEventos(req, db, s);
    default: return erro(404, "Rota não encontrada.");
  }
}

export default {
  async fetch(req, env) {
    try {
      return await tratar(req, env);
    } catch (e) {
      console.error(e);
      return erro(500, "Erro interno do servidor.");
    }
  },
};
