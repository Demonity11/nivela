# Sincronização (PC ⇄ celular)

O Nivela continua funcionando **offline**. A sincronização é opcional e funciona como a do Anki: cada aparelho tem os dados completos, e um botão (**⟳ Sincronizar**) troca as novidades com um servidor. No PC, ela também acontece **ao abrir e ao fechar** o app.

O servidor é **seu e gratuito**: um Worker da Cloudflare com um banco D1. O código está em [`servidor/`](../servidor/), e o GitHub publica sozinho na sua conta. Nada de mensalidade e nenhum servidor para manter.

## Montar o servidor (uma vez, uns 10 minutos)

### 1. Crie a conta na Cloudflare
1. Abra **dash.cloudflare.com/sign-up** e crie uma conta grátis com seu e-mail. Confirme o e-mail.
2. No menu da esquerda, abra **Workers & Pages** (às vezes aparece como **Compute (Workers)**). Na primeira visita, a Cloudflare pede para escolher um **subdomínio** `algo.workers.dev`. Escolha um, por exemplo o seu usuário. O endereço do servidor vai ser `https://nivela-sync.algo.workers.dev`.

### 2. Pegue o Account ID
Na página inicial da conta (**Account home**), clique nos três pontinhos ao lado do nome da conta e em **Copy account ID**. Também dá para copiar na barra lateral de **Workers & Pages**. Guarde esse valor: ele é o **CLOUDFLARE_ACCOUNT_ID**.

### 3. Crie o token de API
1. Clique no ícone de perfil no canto superior direito e vá em **My Profile → API Tokens → Create Token**.
2. No modelo **Edit Cloudflare Workers**, clique em **Use template**.
3. Em **Permissions**, clique em **+ Add more** e acrescente **Account → D1 → Edit**.
4. Em **Account Resources**, escolha a sua conta. Em **Zone Resources**, pode deixar **All zones**.
5. Clique em **Continue to summary → Create Token** e copie o token. Ele só aparece uma vez. Esse valor é o **CLOUDFLARE_API_TOKEN**.

> Não cole o token em chats nem em arquivos. Ele vai só no GitHub, como segredo.

### 4. Guarde os dois valores como segredos no GitHub
No repositório (**github.com/Demonity11/nivela**), vá em **Settings → Secrets and variables → Actions → New repository secret** e crie os dois:

| Nome | Valor |
|---|---|
| `CLOUDFLARE_API_TOKEN` | o token do passo 3 |
| `CLOUDFLARE_ACCOUNT_ID` | o ID do passo 2 |
| `NIVELA_CONVITE` (opcional) | um código que você inventa, como `estudos-2027`. Só com ele os amigos conseguem criar conta (veja "Amigos no mesmo servidor"). |

### 5. Publique
Vá em **Actions → Publicar servidor → Run workflow**. Em cerca de 1 minuto, o resumo da execução mostra o **endereço do servidor**. O workflow cria o banco na primeira vez e, depois, se publica sozinho sempre que a pasta `servidor/` mudar.

### 6. Conecte o app
No Nivela, vá em **Configurações → Sincronização**:

1. cole o endereço do servidor;
2. informe o seu e-mail e uma senha de pelo menos 8 caracteres;
3. clique em **Criar conta**. Se você configurou o `NIVELA_CONVITE`, preencha também o campo **Convite**.

O app sincroniza na hora. Nos outros aparelhos, e se trocar de PC, use **Entrar** com o mesmo e-mail e senha.

## Amigos no mesmo servidor

Seus amigos podem usar o **mesmo servidor**, cada um com a sua conta e os seus dados, separados dos seus. Ninguém vê os dados de ninguém.

1. Crie o segredo `NIVELA_CONVITE` no GitHub, como no passo 4, com um código que você inventa.
2. Rode de novo **Actions → Publicar servidor → Run workflow**.
3. Passe para cada amigo o **endereço do servidor** e o **código de convite**. No Nivela dele, em **Configurações → Sincronização**, ele preenche e-mail, senha e convite e clica em **Criar conta**.

- **Sem convite configurado:** o servidor aceita só **1 conta** (a sua). Isso impede que qualquer pessoa que descubra o endereço crie contas.
- **Com convite:** o servidor aceita até **30 contas**. Dá para mudar esse limite em `MAX_CONTAS`, no `servidor/wrangler.toml`.
- **Trocar o código:** se ele vazar, troque o segredo e publique de novo. Quem já tem conta continua entrando normalmente.
- **Plano grátis:** dezenas de pessoas cabem com folga no limite gratuito da Cloudflare.

## Como funciona

- **O PC é a fonte principal.** Edital, sessões, níveis e cartões entram pelo PC. A cada sincronização, ele envia um **retrato** completo dos dados, compactado. O celular baixa esse retrato.
- **Avaliações de cartão são eventos.** Cada "Errei / Difícil / Bom / Fácil", no PC ou no celular, vira um evento com horário, que vai para o servidor. Cada aparelho recebe os eventos dos outros e **refaz o estado do cartão na ordem dos horários**. Por isso, estudar nos dois aparelhos sem internet não gera conflito nem perde nada.
- **O que fica só no aparelho:** o login (token), o identificador do aparelho e as preferências de sincronização. Nada disso vai no retrato.
- **Segurança:** a senha é guardada com PBKDF2 e sal, os tokens são guardados só como hash, e a conexão é sempre HTTPS. Cada conta só enxerga os próprios dados.
- **Limites do plano grátis:** o banco D1 grátis tem até 500 MB e um limite diário de leituras e escritas. Uma pessoa estudando fica muito abaixo disso. Se um dia o limite estourar, a sincronização falha só até a meia-noite UTC, e os dados locais continuam intactos.

## Use um PC só como principal

O retrato tem uma única versão. Se dois PCs enviarem retratos diferentes, vale o último, e o app avisa quando isso acontece. As avaliações de cartão nunca se perdem, porque são eventos e não fazem parte do retrato.

## Protocolo (para quem for mexer no código)

| Rota | Corpo / resposta |
|---|---|
| `GET /v1/saude` | `{ok, app: "Nivela", versao}` |
| `POST /v1/conta` | `{email, senha, convite}` → 201. Com o segredo `CONVITE`, exige o código e aceita até `MAX_CONTAS` contas; sem ele, aceita 1. |
| `POST /v1/entrar` | `{email, senha, dispositivo}` → `{token}` |
| `POST /v1/sair` | invalida o token |
| `GET /v1/retrato` | `{versao, conteudo, atualizado_em, dispositivo}` ou `{versao: 0}` |
| `PUT /v1/retrato` | `{versao_base, conteudo, dispositivo}` → `{versao}`, ou **409** `{versao_atual}` se outro aparelho enviou antes |
| `GET /v1/eventos?desde=ID&limite=N` | `{eventos: [{id, uid, dispositivo, tipo, dados, momento}], ultimo, mais}` |
| `POST /v1/eventos` | `{dispositivo, eventos: [{uid, tipo, dados, momento}]}` → `{aceitos, ultimo}`. Um `uid` repetido é ignorado. |

- **Autenticação:** `Authorization: Bearer <token>`.
- **Retrato:** é o backup JSON do app sem as chaves `sync_*` da configuração, em gzip e base64.
- **Evento `revisao_cartao`:** `dados = {cartao: "<hash da nota>:<número da lacuna>", avaliacao: 1-4}`.
- **Testes:** `node --test servidor/teste.mjs`, para o servidor com um D1 simulado, e `tests/test_sincronizacao.py`, para o cliente.
