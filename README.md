# Nivela

**Painel de estudos para concursos públicos.** App para Windows que acompanha a sua preparação com um **tutor de IA** (Claude, ChatGPT ou outro). Ele transforma cada dia de estudo em **níveis por assunto**, **fila de revisão espaçada**, **prioridade do que estudar**, **estatísticas de questões** e **cartões cloze**. Funciona offline, não precisa de instalação nem de conta, e os dados ficam no seu computador.

[![Testes](https://github.com/Demonity11/nivela/actions/workflows/testes.yml/badge.svg)](https://github.com/Demonity11/nivela/actions/workflows/testes.yml)
[![Release](https://img.shields.io/github/v/release/Demonity11/nivela)](https://github.com/Demonity11/nivela/releases/latest)

![Início do Nivela: mapa de níveis, fila de revisão e próximo a estudar](docs/img/inicio.png)

<p align="center"><sub>Telas com dados reais de um estudo para o PSS Recenseador do IBGE. Todas as imagens são geradas pelo próprio app (workflow <i>Capturas de tela</i>).</sub></p>

> 🤖 **É um tutor de IA analisando este repositório?** Leia [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md). Lá estão os formatos que você deve gerar (edital, sessão do dia, cartões e bloco de estado) e as regras de nível que o app confere.

---

## Primeiro, entenda a ideia

O Nivela **não tem questões nem conteúdo**, e **não se conecta a nenhuma IA**. Quem dá as questões, corrige e explica é um **tutor de IA** num chat comum. O Nivela guarda e organiza o que acontece nesse chat.

A ponte entre os dois são **textos**:

```
                 ┌─────────── você estuda no chat ───────────┐
                 │  lote de questões → respostas → correção   │
                 └────────────────────────────────────────────┘
                                     │  ao fim do dia: "parar"
                                     ▼
 tutor de IA ──(arquivo .txt do dia)──▶ Nivela ──(bloco de estado)──▶ chat novo do tutor
```

- O **tutor** segue um arquivo de instruções que você anexa no chat: o **instrutor**. Ele diz como montar os lotes, corrigir, classificar erros e subir os níveis, e quais textos entregar ao Nivela.
- Ao fim do dia, você manda `parar` e o tutor entrega um `.txt`. Você **importa** esse arquivo no Nivela.
- No dia seguinte, o Nivela gera um **bloco de estado** com o seu progresso. Você cola esse bloco num chat novo, e o tutor continua de onde parou, mesmo sem lembrar da conversa anterior.

Você precisa de **duas coisas**: o app (abaixo) e um chat de IA que aceite **anexar arquivos**. Funciona melhor com modelos de contexto longo e que leiam PDF, porque você vai anexar o edital, a apostila e as provas anteriores.

---

## Para quem está começando (uns 20 minutos)

### 1. Instale o app

1. Abra a página de **[Releases](https://github.com/Demonity11/nivela/releases/latest)** e baixe o `Nivela-vX.Y.Z-windows.zip`.
2. Extraia numa pasta sua, por exemplo `Documentos\Nivela`. Evite `C:\Arquivos de Programas`, porque lá o app não consegue se atualizar.
3. Abra o `Nivela.exe`.

> **O Windows avisou "O Windows protegeu o computador"?** Isso acontece porque o executável não tem assinatura digital paga. Clique em **Mais informações → Executar assim mesmo**. O aviso só aparece na primeira vez.

Se preferir um arquivo só, use o `Nivela-vX.Y.Z-portatil.exe`. Ele abre mais devagar, porque se descompacta a cada abertura.

### 2. Junte o material do seu concurso

Separe numa pasta:
- o **edital** (PDF);
- o **material oficial** das matérias específicas, se houver (apostila, manual, leis);
- **provas anteriores com gabarito** do mesmo cargo ou da mesma banca, se achar. Elas são o melhor banco de questões que o tutor pode usar.

### 3. Monte o seu instrutor a partir do modelo

O repositório traz um **instrutor base**: [`docs/TUTOR_BASE.md`](docs/TUTOR_BASE.md). Ele já tem o método completo (níveis, revisão, correção, comandos, cartões, integração com o Nivela). Falta só o que muda de concurso para concurso, marcado com `⟦…⟧`: dados da prova, disciplinas, códigos dos assuntos, carga diária e plano.

Você pode preencher à mão ou pedir à IA. Abra um chat, anexe o `TUTOR_BASE.md` e o edital, e mande:

> *Anexei um modelo de tutor de estudos (TUTOR_BASE.md) e o edital do meu concurso. Preencha todos os trechos marcados com ⟦…⟧ usando só o que está no edital, sem inventar nada; o que o edital não disser, escreva "não informado". Na seção 3, crie um código para cada assunto do conteúdo programático, na ordem do edital (sigla da disciplina + número, como LP1, MAT3, CT12), e marque com ★ os assuntos que costumam ter mais questões. Minha carga de estudo é de X horas por dia, e a prova é em DD/MM/AAAA. Me devolva o arquivo completo, pronto para baixar, com o nome `tutor-[concurso].md`.*

Leia o resultado com calma, principalmente a seção 2 (dados da prova) e a seção 3 (assuntos e códigos), e corrija o que estiver errado. Esse arquivo é o seu instrutor daqui em diante.

**O que costuma valer personalizar:**
- **Seção 7 (teoria):** formato (PDF ou texto), profundidade, um estilo de aula de que você goste.
- **Seção 8 (cartões):** o limite diário e os critérios.
- **Seção 12 (plano):** as fases e o dia leve da semana.
- **Seção 2:** a meta de nota, se você souber as notas de corte anteriores.

### 4. Comece a estudar

Abra um **chat novo** e anexe:
1. o seu instrutor (`tutor-[concurso].md`);
2. o [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md), que ensina o tutor a gerar os textos do Nivela;
3. o material oficial e as provas anteriores com gabarito.

Mande:

> *iniciar*

Na primeira vez, o tutor gera o **edital estruturado** para o Nivela e roda um **diagnóstico** curto. Importe esse edital no app (passo 5) para cadastrar o concurso com todas as matérias e assuntos.

Daí em diante, o ciclo é sempre o mesmo: `plano hoje` → `li CT1` (quando ler uma seção do material) → `lote CT1` → responda → correção → próximo lote. A lista completa de comandos está na seção 9 do instrutor.

**Como responder um lote:** tudo numa mensagem, com a sua confiança em cada questão:

```
1B  2D?  3Ac  4E
```

`B` = respondi B com segurança · `D?` = respondi D com dúvida · `Ac` = chutei A. Isso importa: acerto no chute não sobe o nível.

### 5. Ao fim do dia: `parar` e importar

Mande ao tutor só `parar`. As horas e os pomodoros do dia ficam com o Nivela, que mede tudo pela aba **Pomodoro**. Ele entrega **um `.txt`** com a sessão do dia no formato compacto **`SESSAO TUTOR v2`**: uma linha por lote, com as respostas no estilo `5A>E:A`. O Nivela **calcula** acertos, níveis, datas de revisão e erros recorrentes. O tutor escreve e lê bem menos, e as respostas por extenso ficam no app.

**Chat novo sem histórico:** o botão **Para o tutor** (Ctrl+T), na barra de cima, abre duas abas.

- **Contexto:** copia um bloco curto, de até ~40 linhas, com tudo o que o tutor precisa:
  - níveis e revisões;
  - erros recorrentes e as últimas sessões;
  - questões do banco já usadas e teorias entregues;
  - as **Preferências do tutor**, que você escreve uma vez em Configurações → Tutor.
- **Plano de hoje:** sugere o plano do dia pelas regras (revisões vencidas, depois as maiores prioridades, até o piso de horas) para o tutor só confirmar ou ajustar.

Se o tutor discordar do cálculo e mandar `niveis:`, a prévia da importação mostra os dois valores, e você marca qual vale.

No Nivela, vá em **Importar** (Ctrl+I), clique em **Abrir arquivo(s)** e escolha o `.txt`. Também dá para colar o texto ou arrastar o arquivo. Confira a prévia e clique em **Importar tudo**.

### 6. No dia seguinte: `retomar`

Conversas muito longas deixam a IA mais lenta e esquecida. Por isso, o ideal é **um chat por dia** (ou por semana, se o chat aguentar).

1. No Nivela, vá em **Exportar** (Ctrl+E) e clique em **Copiar bloco**.
2. Abra um chat novo, anexe de novo o instrutor, o `INSTRUCOES_TUTOR.md` e o material, e mande `retomar:` seguido do bloco colado.

O tutor volta a saber seus níveis, as revisões vencidas e os erros recorrentes, e propõe o plano do dia.

---

## Importar: como funciona

Em **Importar** (Ctrl+I), não importa a combinação: **edital, sessões, cartões e bloco de estado** podem vir juntos, em qualquer ordem, de um ou vários arquivos, e com texto solto entre eles. Um `.txt` de cartões no formato do Anki também é aceito.

A prévia mostra primeiro um resumo de cada bloco ("Edital: 35 nomes, 3 disciplinas, 32 assuntos"; "Sessão 08/12: 8 lotes, 52 questões…") e, embaixo, os detalhes. Clique em **Importar tudo**. O app aplica:

1. o **edital**, que cria ou completa o concurso: banca, data e horário, nota mínima, **nome de cada assunto**, nº de questões por disciplina, ★ e critérios de desempate;
2. as **sessões**, em ordem de data. Reimportar uma sessão substitui a anterior;
3. o **bloco de estado**, mas só se não houver sessões no mesmo arquivo. Com sessões, ele é ignorado, porque elas já reconstroem o histórico com mais detalhe;
4. os **cartões**, cada um no assunto indicado pelo baralho (`…::CT12`). Reimportar não duplica: atualiza o verso e as tags e mantém o histórico de revisão.

Tudo é gravado de uma vez: se um bloco tiver erro, nada é gravado e a prévia mostra o problema.

![Prévia da importação: edital, três sessões e cartões num arquivo só](docs/img/importar.png)

A prévia também mostra os níveis que sobem ou descem, os erros novos e as revisões agendadas. Se o nível que o tutor deu não bater com as regras, aparece um aviso ⚠. O app **não corrige sozinho**: você decide e pode ajustar em **Edital e conteúdo**.

> Importou só o bloco de estado? Os assuntos ficam só com o código, e o Início mostra um aviso. Importe o edital depois: ele casa com o concurso pela sigla (ex.: `IBGE`), renomeia, preenche os nomes e não mexe nos níveis.

> Já estudava antes de usar o Nivela? Peça ao tutor o edital e as sessões dos dias anteriores num único `.txt`, e importe tudo de uma vez. Se ele não tiver os dias anteriores, o edital + o bloco de estado já bastam para começar.

## Dia a dia

| Quando | O que fazer |
|---|---|
| Ao começar | Veja no **Início** a fila de revisão, os cartões do dia e o "Próximo a estudar". Mande `plano hoje` ao tutor. |
| Ao estudar | Ligue o **Pomodoro** (Ctrl+6, ou Ctrl+Espaço de qualquer tela). Ao tutor, mande `li [código]` depois de ler uma seção, `lote [código]` para questões e `revisão` para os itens vencidos. |
| Ao terminar | Mande só `parar` ao tutor. As horas do dia já estão no Nivela. |
| Depois | No Nivela, **Ctrl+I**: abra o `.txt` do tutor e clique em **Importar tudo**. Estude os cartões do dia em **Cartões**. |
| No dia seguinte | **Ctrl+E → Copiar bloco** e cole num chat novo com `retomar:`, anexando de novo o instrutor. |

## Telas

| Tela | Atalho | Para quê |
|---|---|---|
| Início | Ctrl+1 | Painel do concurso ativo: dias para a prova, progresso, mapa de níveis (código e nome de cada assunto), revisões e cartões de hoje, próximo a estudar |
| Concursos | Ctrl+2 | Vários concursos ao mesmo tempo: criar, editar, arquivar e escolher o ativo |
| Edital e conteúdo | Ctrl+3 | Disciplinas e assuntos: nome, ★, meta, páginas, lido, nível manual. Dois cliques para editar |
| Desempenho | Ctrl+4 | Questões feitas, acerto e acerto firme: geral, por disciplina (com volume × peso na prova e erros A–D), por assunto, por semana, primeiro contato × revisão e reais × geradas |
| Cartões | Ctrl+5 | Cartões cloze por assunto com revisão espaçada (FSRS): estudar, lista, estatísticas, exportar para o Anki |
| Pomodoro | Ctrl+6 | Cronômetro de foco que registra o tempo de estudo do dia (Ctrl+Espaço inicia/pausa de qualquer tela) |
| Importar | Ctrl+I | Qualquer combinação de edital, sessões, cartões e bloco de estado, de um ou vários arquivos |
| Simulados | Ctrl+7 | Agenda de simulados (curto, completo ou personalizado), sugestão pelas fases e resultados |
| Para o tutor | Ctrl+T | Contexto para abrir uma conversa nova e plano de hoje, prontos para copiar |
| Exportar | Ctrl+E | Bloco de estado para o chat, backups |
| Configurações | Ctrl+, | Tema claro/escuro, backups, atualizações, pasta de dados, limite de cartões novos, sincronização |

<table>
<tr>
<td width="50%"><img src="docs/img/edital_conteudo.png" alt="Edital e conteúdo"><br><sub><b>Edital e conteúdo:</b> disciplinas e assuntos com nível, meta, ★, páginas e leitura.</sub></td>
<td width="50%"><img src="docs/img/desempenho_disciplina.png" alt="Desempenho por disciplina"><br><sub><b>Desempenho:</b> acerto bruto e firme, volume estudado × peso na prova, erros por tipo.</sub></td>
</tr>
<tr>
<td><img src="docs/img/desempenho_assunto.png" alt="Desempenho por assunto"><br><sub><b>Desempenho por assunto:</b> ordenável e filtrável por disciplina.</sub></td>
<td><img src="docs/img/exportar.png" alt="Exportar bloco de estado"><br><sub><b>Exportar:</b> o bloco de estado pronto para colar num chat novo com <code>retomar:</code>.</sub></td>
</tr>
<tr>
<td colspan="2"><img src="docs/img/inicio_escuro.png" alt="Início no tema escuro"><br><sub><b>Tema escuro</b>, ou "seguir o Windows". A troca vale na hora.</sub></td>
</tr>
</table>

## Cartões

Na tela **Cartões** (Ctrl+5):

- **Estudar:** a fila do dia, do concurso inteiro, de uma disciplina ou de um assunto. Aparece a frente com a lacuna escondida. **Espaço** revela a resposta e o verso extra. Depois você avalia com **1 Errei · 2 Difícil · 3 Bom · 4 Fácil**, e cada botão mostra quando o cartão volta.
- **Lista:** buscar, criar (Ctrl+N), editar, suspender e excluir. **Excluir em lote:** escolha várias notas com Ctrl ou Shift + clique, ou filtre e use **Selecionar todos do filtro** (Ctrl+A), depois **Excluir N**. O app confirma e faz um backup antes. Ao criar, selecione um trecho e use **Ctrl+Shift+C** para transformá-lo em lacuna. Cada `{{cN::…}}` vira um cartão. Daqui também sai a exportação para o Anki, do concurso inteiro, de uma disciplina ou de um assunto.
- **Estatísticas:** cartões novos, em aprendizado, jovens e maduros, retenção dos últimos 30 dias, revisões por dia e previsão dos próximos 7 dias.

<table>
<tr>
<td width="50%"><img src="docs/img/cartoes_frente.png" alt="Cartão: frente"><br><sub>Frente: a lacuna fica escondida. <b>Espaço</b> revela.</sub></td>
<td width="50%"><img src="docs/img/cartoes_resposta.png" alt="Cartão: resposta"><br><sub>Resposta e verso extra. Cada botão mostra quando o cartão volta.</sub></td>
</tr>
<tr>
<td colspan="2"><img src="docs/img/cartoes_estatisticas.png" alt="Estatísticas dos cartões"><br><sub>Estatísticas: novos, jovens, maduros, retenção, revisões por dia e previsão.</sub></td>
</tr>
</table>

O agendamento usa o **FSRS-4.5** com os parâmetros padrão e retenção desejada de 90%. Cartões novos e errados passam por passos curtos, de minutos, e depois os intervalos crescem conforme a estabilidade de cada cartão. O limite de cartões novos por dia fica em Configurações (padrão: 20).

**Trocar cartões antigos pela importação:** se o bloco `CARTOES TUTOR v1` vier com o cabeçalho **`#substituir:assuntos`**, as notas antigas dos assuntos presentes no arquivo são excluídas antes de importar. Com **`#substituir:tudo`**, saem as notas do concurso inteiro. A prévia mostra quantas serão excluídas, e o app faz um backup antes. Notas idênticas às do arquivo ficam, com o histórico de revisão. Detalhes na seção 5 de [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md).

O instrutor base orienta o tutor a ser **seletivo**: no máximo 5 cartões por dia, só para erros que se repetem, números e nomes que não se deduzem e distinções que confundem. Ajuste isso na seção 8 do seu instrutor.

## Simulados

A agenda de simulados **mora no app**: assim ela não se perde quando você troca de chat. Fica na aba **Simulados** (Ctrl+7).

- **Cadastro:**
  - cada simulado tem data, hora (opcional), tipo e uma observação;
  - os tipos são **curto** (30 questões, 2 h), **completo** (60 questões, 4 h) ou **personalizado** (você escolhe o nº de questões e a duração);
  - dá para criar, editar ou remarcar, cancelar ou reativar, marcar como feito sem o resultado, e excluir.
- **Situação** (calculada pelo app):
  - **agendado**;
  - **feito**, com o resultado importado ou marcado à mão;
  - **atrasado**: a data passou e não veio resultado;
  - **cancelado**.
- **Sugerir agenda:** preenche os simulados pelas fases do plano até a data da prova. Você ajusta datas e dias, desmarca o que não quiser e só então salva. Dias que já têm simulado são pulados, e o dia da prova nunca recebe um.

  | Fase | Período | Simulados |
  |---|---|---|
  | 2 | até 2 semanas antes da prova | 1 **curto** por semana, sábado 13:00 |
  | 3 | da prova − 13 dias até a prova − 2 | 1 **completo** no sábado 13:00 + 1 **curto** na quarta |
- **Onde aparece:**
  - **Início:** card **Próximo simulado**, com dias que faltam, e um **alerta vermelho** quando há simulado atrasado;
  - **Plano de hoje:** no dia do simulado, ele vira o bloco principal, com a duração do tipo;
  - **Contexto do tutor:** as linhas *Simulados agendados*, *Simulados atrasados* e *Últimos simulados*;
  - **celular:** o Início mostra o próximo simulado e os atrasados, só para leitura.
- **Resultado:** o tutor manda o resultado na sessão do dia, na linha `S curto | total=24/30 LP=6/8 MAT=7/7 CT=11/15 | tempo=95`. O app marca como feito o agendado do **mesmo tipo** com a data **mais próxima**, até 7 dias de diferença. Sem nenhum agendado parecido, o simulado fica registrado como **avulso**. A prévia da importação diz qual dos dois aconteceu.

## Pomodoro

A aba **Pomodoro** (Ctrl+6) é um cronômetro de foco que **registra sozinho o seu tempo de estudo**. O Nivela é a fonte das horas, e o tutor não precisa mais delas.

<img src="docs/img/pomodoro.png" alt="Aba Pomodoro" width="800">

- **Ciclo:** foco de 25 min, pausa de 5 min e pausa longa de 15 min a cada 4 focos. Tudo isso é ajustável na própria aba.
  - A pausa começa sozinha. Se preferir terminar o que estava fazendo, desmarque **Iniciar a pausa automaticamente**: a pausa fica pronta e espera você clicar em **Iniciar pausa**.
  - O próximo foco espera você clicar em **Iniciar**.
  - **Ctrl+Espaço** inicia ou pausa de qualquer tela.
- **Avisos:** no fim do foco e da pausa, o app toca um som e mostra uma notificação do Windows, mesmo minimizado. A barra de título mostra o tempo restante.
- **O que conta:** só o tempo de foco rodando.
  - Um foco **concluído** vira um bloco.
  - Se você clicar em **Parar** no meio, o app pergunta se guarda o tempo parcial.
  - Se o app fechar no meio de um foco, ele pergunta na próxima abertura: continuar, guardar o parcial ou descartar.
- **Estudando:** escolha, se quiser, a disciplina ou o assunto do bloco. O Desempenho → Por disciplina passa a mostrar o **tempo de foco** e o **% do tempo** de cada disciplina, ao lado do peso dela na prova.
- **Blocos:** veja os blocos de qualquer dia. Dá para **lançar à mão**, por exemplo um estudo sem o cronômetro, e **editar ou apagar**, por exemplo quando esqueceu o cronômetro ligado.
- **Horas no resto do app:** as "Horas na semana" do Início, a sequência de dias e o Desempenho usam esses blocos. Num dia **com** pomodoro, vale o tempo do app, e as horas que o tutor mandar na sessão são ignoradas, sem somar (a prévia da importação avisa). Num dia **sem** pomodoro, valem as horas da sessão.
- **No celular:** não há aba Pomodoro, mas as horas chegam pela sincronização e aparecem no Início e no Desempenho.

## Regras usadas

- **Níveis de 0 a 4 por assunto:** 0 não visto, 1 erra (ou só leu), 2 acerta com dúvida, 3 domina, 4 domina com pegadinhas.
- **Primeira classificação:** o primeiro lote de um assunto pode posicioná-lo direto em 1 ou 2. Depois disso, o nível sobe um degrau por vez.
- **Nível 3:** exige ≥ 80% em 2 sessões, sendo uma delas de revisão.
- **Nível 4:** exige 2 lotes com pegadinhas e ≥ 85%.
- **Falha em revisão** baixa 1 nível.
- **Revisão espaçada:** 5 dias nos níveis 1 e 2, e 7 dias nos níveis 3 e 4. A data que o tutor agendou tem prioridade.
- **Prioridade:** `(meta − nível) × questões estimadas do assunto`. Nos empates, vence a disciplina do critério de desempate do edital e, depois, o assunto há mais tempo sem revisão.
- **Progresso geral:** média de nível ÷ meta, ponderada pelas questões estimadas.

Detalhes completos em [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md). A pasta [`exemplos/`](exemplos/) tem arquivos válidos para testar a importação.

## Perguntas frequentes

**Qual IA usar?** Qualquer uma que aceite anexar arquivos (PDF e `.md`) num chat. Quanto maior o contexto, melhor: o tutor precisa ler o edital, o material e as provas.

**Preciso usar o `TUTOR_BASE.md`?** Não, mas é o caminho mais fácil. Qualquer instrutor funciona, desde que o tutor siga o [`INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md) na hora de entregar os textos.

**O tutor errou um formato e o app reclamou.** A prévia mostra o campo com problema. Copie a mensagem para o tutor e peça para gerar de novo seguindo o `INSTRUCOES_TUTOR.md`.

**Estudo para mais de um concurso.** Monte um instrutor para cada um e use um chat para cada. No Nivela, cada concurso fica separado; troque o ativo no topo da janela.

**O tutor deu um nível que eu acho errado.** O app avisa quando o nível não bate com as regras, mas o que vale é o do tutor. Você pode ajustar à mão em **Edital e conteúdo**.

## Sincronização (PC ⇄ celular)

Opcional, no estilo do Anki. Cada aparelho tem todos os dados e funciona offline. O botão **⟳ Sincronizar** (Ctrl+Shift+S) troca as novidades com um servidor **seu e gratuito** na Cloudflare, e o PC também sincroniza **ao abrir e ao fechar**. Estudar cartões no PC e no celular, mesmo sem internet, não gera conflito: as avaliações se juntam na ordem dos horários.

Para começar, abra **Configurações → Sincronização**, informe e-mail e senha e clique em **Criar conta**. O endereço do servidor já vem preenchido. Cada pessoa cria a sua conta, e cada conta tem os seus próprios dados. Quem quiser um servidor próprio pode seguir [`docs/SINCRONIZACAO.md`](docs/SINCRONIZACAO.md). 
### No celular (Android)

Baixe o **`Nivela-X.Y.Z.apk`** na [página de releases](https://github.com/Demonity11/nivela/releases), instale e entre com a mesma conta do PC. O passo a passo, as telas e as limitações estão em [`docs/ANDROID.md`](docs/ANDROID.md).

<p align="center">
  <img src="docs/img/android/celular-inicio.png" width="23%" alt="Início">
  <img src="docs/img/android/celular-edital.png" width="23%" alt="Edital">
  <img src="docs/img/android/celular-desempenho.png" width="23%" alt="Desempenho">
  <img src="docs/img/android/celular-estudo.png" width="23%" alt="Cartões">
</p>

- **Abas Início, Edital e Desempenho:** iguais às do PC, mas **somente leitura**.
- **Aba Cartões:** estudo **offline**, com o mesmo FSRS do PC.
- **Sincronização:** ao abrir, ao sair do estudo e pelo botão.
- **Atualização sozinha**, como no Windows.
- **Celular e tablet:** no tablet deitado, as abas viram uma barra lateral.

**Limitações, em resumo:** tudo é cadastrado e editado no PC (o celular só estuda cartões), é preciso sincronizar o PC primeiro, o app é só para Android de 64 bits e fica fora da Play Store, só tem tema escuro e não manda notificações.

## Seus dados

- Tudo fica em `%APPDATA%\Nivela`: o banco `nivela.db`, a pasta `backups\` e o log em `logs\`.
- **Backup automático** ao abrir o app, antes de cada importação e antes de cada atualização. Os mais recentes ficam guardados, e a quantidade se ajusta em Configurações.
- **Exportar → Exportar backup JSON** leva tudo, todos os concursos, para outro computador. Lá, use **Restaurar backup**.
- Para sincronizar pela nuvem, vá em **Configurações → Mudar pasta** e aponte para uma pasta do OneDrive ou do Google Drive.

## Atualizações

Ao abrir, o Nivela procura uma versão nova aqui no GitHub, em segundo plano. Se houver, ele mostra as novidades e oferece **Atualizar agora**. Ao atualizar, ele faz backup, baixa, confere a assinatura SHA-256, **fecha e abre sozinho em alguns segundos**, já atualizado, e confirma com "Atualização concluída". Nenhuma janela aparece durante a troca. Se algo der errado, surge uma mensagem e a versão anterior reabre. Os seus dados não são tocados.

> Quem está na **v0.4.0 ou anterior** precisa baixar a v0.4.1 manualmente uma vez, porque o atualizador dessas versões trava numa janela preta. Da v0.4.1 em diante, a atualização funciona pelo próprio app.

Para desligar a busca automática, ou para procurar na hora, vá em **Configurações → Atualizações**.

## Problemas comuns

| Problema | Solução |
|---|---|
| "Arquivo com problemas" ao importar | A prévia lista cada erro com o campo. Peça ao tutor para gerar de novo seguindo o `docs/INSTRUCOES_TUTOR.md`. |
| Os assuntos aparecem só como código (LP1, CT12) | Falta importar o edital. Peça ao tutor o `EDITAL TUTOR v1` e importe. |
| O tutor "esqueceu" o progresso | Num chat novo, anexe o instrutor e mande `retomar:` com o bloco de **Exportar → Copiar bloco**. |
| A atualização diz "sem permissão para escrever" | Mova a pasta do app para Documentos ou para outra pasta sua. |
| O app fechou com erro | Mande o arquivo `%APPDATA%\Nivela\logs\nivela.log` numa [issue](https://github.com/Demonity11/nivela/issues). |

---

## Desenvolvimento

Requer Python 3.12 ou mais novo.

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
python -m pytest
python scripts\gerar_assets.py
python -m nivela
```

Para gerar o `.exe` localmente, rode `gerar_exe.bat`, que cria o ambiente, testa e monta tudo em `dist\`.

O código é organizado em camadas, e as regras de negócio ficam fora das telas:

```
src/nivela/
  domain/     regras puras: níveis, revisão, prioridade, progresso, cloze, FSRS
  formats/    leitura e escrita: sessão, estado, edital, cartões (Anki), backup
  repo/       SQL (sqlite3, sem ORM)
  services/   casos de uso: importar, painel, cartões, backup, atualização
  ui/         telas PySide6
  db/         conexão e migrações numeradas
servidor/     servidor de sincronização (Cloudflare Worker + D1), com testes em Node
android/      app Android (Kivy); a lógica fica em src/nivela/services/celular.py
```

Documentos para tutores de IA ficam em `docs/`: o contrato de formatos ([`INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md)) e o instrutor base ([`TUTOR_BASE.md`](docs/TUTOR_BASE.md)).

### Capturas de tela

As imagens deste README ficam em `docs/img/` e são geradas pelo app de verdade, no Windows, com os arquivos de `exemplos/`, a data fixada em 12/12/2026 e uma semana de cartões simulada (`scripts/capturas.py`). Para refazê-las depois de mudar uma tela, dispare **Actions → Capturas de tela → Run workflow**. O workflow grava as imagens novas na `main`.

### Publicar uma versão

1. Escreva a seção da versão no `CHANGELOG.md` (ex.: `## v0.4.0 — 2026-12-20`).
2. Mude `__version__` em `src/nivela/__init__.py` e envie para a `main`.
3. O workflow **Release** percebe a versão nova, roda os testes, gera o ícone e os executáveis no Windows e publica a release com a tag. Os apps instalados recebem a atualização na próxima vez que abrirem.

Também dá para disparar o workflow manualmente, em **Actions → Release → Run workflow**.
