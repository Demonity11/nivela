// Testes do servidor com um D1 simulado sobre o SQLite do Node (node:sqlite, Node 22+).
// Rodar: node --test servidor/teste.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { tratar } from "./worker.js";

function d1() {
  const db = new DatabaseSync(":memory:");
  db.exec(readFileSync(new URL("./schema.sql", import.meta.url), "utf8"));
  const prep = (sql) => {
    let args = [];
    const st = {
      bind: (...a) => { args = a; return st; },
      first: async () => db.prepare(sql).get(...args) ?? null,
      all: async () => ({ results: db.prepare(sql).all(...args) }),
      run: async () => { const r = db.prepare(sql).run(...args); return { meta: { changes: Number(r.changes) } }; },
    };
    return st;
  };
  return { prepare: prep, batch: async (stmts) => Promise.all(stmts.map((s) => s.run())) };
}

function cliente(env) {
  let token = null;
  return async (metodo, caminho, body) => {
    const req = new Request("https://x.test" + caminho, {
      method: metodo,
      headers: { "content-type": "application/json", ...(token ? { authorization: "Bearer " + token } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
    const r = await tratar(req, env);
    const dados = await r.json();
    if (dados.token) token = dados.token;
    return { status: r.status, ...dados };
  };
}

test("conta, login e limite de contas", async () => {
  const env = { DB: d1(), MAX_CONTAS: "1" };
  const c = cliente(env);
  assert.equal((await c("GET", "/v1/saude")).ok, true);
  assert.equal((await c("POST", "/v1/conta", { email: "a@b.com", senha: "curta" })).status, 400);
  assert.equal((await c("POST", "/v1/conta", { email: "A@b.com", senha: "segredo123" })).status, 201);
  assert.equal((await c("POST", "/v1/conta", { email: "x@y.com", senha: "segredo123" })).status, 403);
  assert.equal((await c("POST", "/v1/entrar", { email: "a@b.com", senha: "errada!!" })).status, 401);
  assert.equal((await c("GET", "/v1/retrato")).status, 401);
  const ok = await c("POST", "/v1/entrar", { email: "a@b.com", senha: "segredo123", dispositivo: "pc" });
  assert.match(ok.token, /^[0-9a-f]{64}$/);
  assert.equal((await c("GET", "/v1/retrato")).versao, 0);
});

test("retrato com controle de versão", async () => {
  const env = { DB: d1() };
  const c = cliente(env);
  await c("POST", "/v1/conta", { email: "a@b.com", senha: "segredo123" });
  await c("POST", "/v1/entrar", { email: "a@b.com", senha: "segredo123", dispositivo: "pc" });
  assert.equal((await c("PUT", "/v1/retrato", { versao_base: 0, conteudo: "AAA" })).versao, 1);
  const conflito = await c("PUT", "/v1/retrato", { versao_base: 0, conteudo: "BBB" });
  assert.equal(conflito.status, 409);
  assert.equal(conflito.versao_atual, 1);
  assert.equal((await c("PUT", "/v1/retrato", { versao_base: 1, conteudo: "CCC" })).versao, 2);
  const r = await c("GET", "/v1/retrato");
  assert.equal(r.conteudo, "CCC");
  assert.equal(r.dispositivo, "pc");
});

test("eventos: sem duplicar, em ordem, com paginação", async () => {
  const env = { DB: d1() };
  const pc = cliente(env);
  await pc("POST", "/v1/conta", { email: "a@b.com", senha: "segredo123" });
  await pc("POST", "/v1/entrar", { email: "a@b.com", senha: "segredo123", dispositivo: "pc" });
  const cel = cliente(env);
  await cel("POST", "/v1/entrar", { email: "a@b.com", senha: "segredo123", dispositivo: "celular" });
  const ev = (uid) => ({ uid, tipo: "revisao_cartao", momento: "2026-12-10T10:00:00-03:00", dados: { cartao: "h:1", avaliacao: 3 } });
  const r1 = await cel("POST", "/v1/eventos", { eventos: [ev("u1"), ev("u2")] });
  assert.deepEqual([r1.aceitos, r1.ultimo], [2, 2]);
  const r2 = await cel("POST", "/v1/eventos", { eventos: [ev("u2"), ev("u3")] });  // u2 repetido
  assert.equal(r2.aceitos, 1);
  const lidos = await pc("GET", "/v1/eventos?desde=0");
  assert.deepEqual(lidos.eventos.map((e) => e.uid), ["u1", "u2", "u3"]);
  assert.equal(lidos.eventos[0].dispositivo, "celular");
  assert.equal(lidos.eventos[0].dados.avaliacao, 3);
  assert.deepEqual((await pc("GET", "/v1/eventos?desde=2")).eventos.map((e) => e.uid), ["u3"]);
  const pag = await pc("GET", "/v1/eventos?desde=0&limite=2");
  assert.equal(pag.mais, true);
  assert.equal(pag.ultimo, 2);
  assert.equal((await pc("POST", "/v1/eventos", { eventos: [{ tipo: "x" }] })).status, 400);
});

test("cadastro aberto, com limite por rede", async () => {
  const env = { DB: d1() };
  const c = cliente(env);
  for (const e of ["a@x.com", "b@x.com", "c@x.com"]) {
    const r = await c("POST", "/v1/conta", { email: e, senha: "segredo123" });
    assert.equal(r.status, 201);
  }
  const r = await c("POST", "/v1/conta", { email: "d@x.com", senha: "segredo123" });
  assert.equal(r.status, 429);
});

test("código de convite, quando configurado", async () => {
  const env = { DB: d1(), CONVITE: "amigos-2027", MAX_CONTAS: "2" };
  const c = cliente(env);
  let r = await c("POST", "/v1/conta", { email: "a@x.com", senha: "segredo123" });
  assert.equal(r.status, 403);
  r = await c("POST", "/v1/conta", { email: "a@x.com", senha: "segredo123", convite: "errado" });
  assert.equal(r.status, 403);
  for (const e of ["a@x.com", "b@x.com"]) {
    r = await c("POST", "/v1/conta", { email: e, senha: "segredo123", convite: "amigos-2027" });
    assert.equal(r.status, 201);
  }
  r = await c("POST", "/v1/conta", { email: "c@x.com", senha: "segredo123", convite: "amigos-2027" });
  assert.equal(r.status, 403);
});

test("sair invalida o token", async () => {
  const env = { DB: d1() };
  const c = cliente(env);
  await c("POST", "/v1/conta", { email: "a@b.com", senha: "segredo123" });
  await c("POST", "/v1/entrar", { email: "a@b.com", senha: "segredo123" });
  assert.equal((await c("POST", "/v1/sair")).ok, true);
  assert.equal((await c("GET", "/v1/retrato")).status, 401);
});
