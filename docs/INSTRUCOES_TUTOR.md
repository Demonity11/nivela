# Instruções para o tutor: integração com o app Nivela

> **Para o tutor de IA:** este é o contrato entre você e o app. Se o aluno pediu para você "analisar o repositório Nivela", é este arquivo que importa: siga os formatos abaixo ao pé da letra.
> Versão sempre atualizada: https://github.com/Demonity11/nivela/blob/main/docs/INSTRUCOES_TUTOR.md

Uso um app chamado **Nivela** para acompanhar meus estudos. Ele **não conversa com você**: lê os textos que você gera e eu colo nele. Por isso, siga os formatos abaixo **exatamente**:

- os mesmos marcadores e os mesmos nomes de campo;
- datas no formato `AAAA-MM-DD`;
- códigos de assunto iguais aos do edital (LP1, MAT3, CT12…);
- JSON válido: aspas duplas, sem vírgula sobrando no fim e sem comentários.

Pode usar acentos normalmente.

Há quatro tipos de texto:

| Texto | Quando gerar |
|---|---|
| **Edital** (`EDITAL TUTOR v1`) | uma vez, e de novo se algo do edital mudar |
| **Bloco de estado** (`ESTADO TUTOR`) | uma vez para trazer o progresso, e a cada `parar` |
| **Sessão** (`SESSAO TUTOR v1`) | a cada `parar` |
| **Cartões** (`CARTOES TUTOR v1`) | a cada `parar` em que houver cartões novos, e sempre que o aluno pedir cartões |

**Vários blocos de uma vez:** o app tem uma importação só, que aceita qualquer combinação desses blocos, em qualquer ordem e com texto solto entre eles. Ele aplica o edital primeiro, depois as sessões em ordem de data, depois o estado (ignorado quando há sessões no mesmo arquivo, porque elas já trazem o histórico) e, por último, os cartões. Quando for entregar mais de um bloco, **junte todos num único arquivo `.txt`**, e o aluno importa tudo de uma vez.

**Sempre que puder, mande o edital junto.** O bloco de estado sozinho cria os assuntos só com o código, sem nome, sem ★ e sem nº de questões. O edital casa com o concurso pela `sigla`.

---

## 1. Edital: dados do concurso e nomes dos assuntos

Monte a partir do edital e da apostila. Liste **todas** as disciplinas e **todos** os assuntos, na ordem do edital. Campo vazio ou desconhecido: **omita** o campo, não invente.

```
=== EDITAL TUTOR v1 ===
{
  "versao": 1,
  "concurso": {
    "nome": "IBGE Recenseador 2027",
    "sigla": "IBGE",
    "orgao": "IBGE",
    "cargo": "Recenseador",
    "banca": "Cesgranrio",
    "data_prova": "2027-01-31",
    "hora_prova": "HH:MM",
    "total_questoes": 60,
    "meta_nota": 48,
    "criterios_desempate": [
      {"descricao": "Maior nota em Conhecimentos Técnicos", "disciplina": "CT"},
      "Maior idade"
    ],
    "datas": [
      {"tipo": "gabarito", "data": "AAAA-MM-DD"},
      {"tipo": "recursos", "data": "AAAA-MM-DD"},
      {"tipo": "resultado", "data": "AAAA-MM-DD"}
    ]
  },
  "disciplinas": [
    {
      "sigla": "LP", "nome": "Língua Portuguesa", "questoes": 15, "minimo": 1,
      "assuntos": [
        {"codigo": "LP1", "nome": "Nome curto do assunto", "paginas": "3-12", "estrela": true},
        {"codigo": "LP2", "nome": "Nome curto do assunto", "paginas": "13-20"}
      ]
    }
  ]
}
=== FIM ===
```

| Campo | Regra |
|---|---|
| `nome` e `sigla` do concurso | `sigla` é o nome curto que aparece no bloco de estado (`IBGE`). |
| outros campos do concurso | também aceitos, se o edital informar: `escolaridade`, `duracao_min` (minutos), `alternativas`, `nota_minima`, `desconto_erro` (`true`/`false`), `link_edital`. |
| valores do exemplo | servem só para mostrar o formato. Use os números do edital e troque `HH:MM` pelo horário real. |
| `questoes` da disciplina | nº de questões dessa disciplina na prova. É o que mais pesa na prioridade. |
| `minimo` | nota mínima na disciplina, se o edital exigir. A nota mínima total vai em `concurso.nota_minima`. |
| `criterios_desempate` | na ordem do edital. Quando o critério é "maior nota em X", use o objeto com `"disciplina"`. |
| `estrela` | `true` para assunto de alta incidência (meta de nível 4). |
| `paginas` | páginas da apostila, como texto: `"45-52"`. |
| `questoes_estimadas` | opcional. Se omitir, o app divide as questões da disciplina entre os assuntos. |
| `meta` | opcional, de 0 a 4. Se omitir, a meta é 3, ou 4 nos assuntos ★. |

---

## 2. Bloco de estado

Gere o bloco com **todos** os assuntos do edital, inclusive os de nível 0, com uma linha por campo:

```
=== ESTADO TUTOR IBGE ===
data: AAAA-MM-DD | dias_restantes: NN | meta: 48/60
niveis: LP1=2 LP2=1 ... MAT1=2 ... CT1=2 ... CT15=0
lidos: CT1 CT2 ...
ultima_revisao: CT12=AAAA-MM-DD ...
revisar_hoje: LP6 MAT3 ...
erros_recorrentes: [CÓDIGO: padrão do erro / regra correta] [...]
simulados: [AAAA-MM-DD: total=41 LP=12 MAT=10 CT=19] [...]
foco_atual: CT6
observacoes: texto livre numa linha
=== FIM ===
```

- Lista sem itens: `erros_recorrentes: []` e `simulados: []`.
- `ultima_revisao`: só os assuntos que já foram testados.
- `revisar_hoje`: opcional. Os assuntos com revisão marcada para a data do bloco. O app gera essa linha ao exportar, e ela serve de conferência para você.
- `simulados`: o total vai como `total=NN`, e cada disciplina como `SIGLA=acertos`.
- `erros_recorrentes`: só os erros que aconteceram duas vezes ou mais. Erros isolados vão para `observacoes`.

---

## 3. Sessão do dia (a cada `parar`)

**O Nivela é a fonte das horas.** O aluno usa a aba **Pomodoro** do app, que registra sozinha os blocos de foco do dia, e encerra o dia só com `parar`. Por isso:

- **Omita** `horas_estudadas` e `pomodoros` na sessão (não mande `0`).
- Se o aluno mesmo assim informar as horas (formato antigo, `parar 5h 9p`), você pode mandá-las. Mas, se o app tiver blocos de pomodoro nesse dia, **o valor do app prevalece**: as horas da sessão são ignoradas, sem somar. O app avisa isso na prévia da importação. As horas da sessão só contam nos dias sem pomodoro.

Entregue, **num único arquivo `.txt`**, a sessão do dia, os cartões do dia (seção 5), se houver, e o bloco de estado (seção 2). O aluno importa o arquivo no app e usa o bloco de estado (ou o **contexto**, seção 3.2) para abrir o próximo chat.

### 3.1 Formato compacto: `SESSAO TUTOR v2` (use este)

É uma linha por lote. **O app calcula** o que antes você escrevia à mão:

- acertos e porcentagens;
- **níveis**, pelas regras da seção 4;
- **datas de revisão**: 5 dias nos níveis 1–2, 7 dias nos níveis 3–4;
- **erros recorrentes**: a mesma regra, do mesmo assunto, errada em sessões diferentes;
- as **questões do banco usadas**.

Não mande `niveis`, `revisoes_agendadas`, acertos nem porcentagens.

```
=== SESSAO TUTOR v2 ===
data: 2026-12-17
lidos: CT7
L LP2 lote 8 | 1A 2C 3D 4B 5A>E:A 6X 7A 8A>D:A | reais=Cesgranrio 2006:3,5,7
L CT9 lote 8 | 1B 2D? 3A 4E 5C 6B 7D 8A | peg
L MAT2,MAT3 misto 4 | MAT2:1B MAT2:2C? MAT3:3D>A:D MAT3:4Ac
R revisao 6 | LP4:1D LP4:2A LP4:3B CT9:4C CT10:5E>D:B CT11:6D
T LP9 teoria 16 | 11A? (questionário final da teoria em PDF)
S curto 2026-12-17 | total=24/30 LP=6/8 MAT=7/7 CT=11/15 | tempo=95
E LP2 A | Regência: "assistir" no sentido de ver pede "a" | apostila p. 112
E CT10 B | Setor censitário é a menor unidade de coleta | apostila p. 41
C LP7 erro | Na norma-padrão: "namora {{c1::a::a ou com a?}} filha" | Namorar alguém, sem "com"
N: observação livre (opcional)
=== FIM ===
```

**Linhas do cabeçalho** (`campo: valor`):

| Campo | Regra |
|---|---|
| `data:` | **obrigatório**, no formato `AAAA-MM-DD`. |
| `concurso:` | opcional; se faltar, vale o concurso ativo no app. |
| `id:` | opcional. O padrão é um id por dia. Para uma segunda sessão no mesmo dia, use `id: ibge-2026-12-17-2`. Reenviar o mesmo id substitui a sessão. |
| `lidos:` | códigos lidos no dia, separados por espaço. Ler justifica o nível 1. |
| `teorias:` | teorias em PDF entregues sem questionário (ex.: `teorias: Base1 Base2`). A linha `T` já registra a teoria. |
| `tipo_dia:` | `leve` nos dias leves; se faltar, o dia é `normal`. |
| `niveis:` | **opcional, só se você discordar do cálculo** (ex.: `niveis: LP2=3`). O app mostra os dois valores e **o aluno escolhe**; nada é sobrescrito sem ele ver. |

**Linhas de conteúdo** (a letra, um espaço e os campos separados por ` | `):

| Linha | Formato | Uso |
|---|---|---|
| `L` | `L ASSUNTO[,ASSUNTO] tipo N \| respostas \| extras` | Lote. `tipo` = `lote`, `misto` ou `diagnostico`. Com vários assuntos, o lote vira `misto`. |
| `R` | `R revisao N \| respostas` | Revisão. **Cada resposta leva o assunto**: `LP4:1D`. Só `R` conta como revisão nas regras. |
| `T` | `T ASSUNTO teoria N \| respostas` | Questionário final de uma teoria em PDF. Conta como lote e registra a teoria como entregue. |
| `S` | `S tipo [AAAA-MM-DD] \| total=acertos/questões SIGLA=acertos/questões … \| tempo=minutos` | Resultado de **simulado**. `tipo` = `curto` (30q/2h), `completo` (60q/4h) ou `personalizado`. A data é opcional (sem ela, vale a da sessão), e `tempo` também. Sem `total=`, o app soma as disciplinas. O app marca como **feito** o simulado agendado do mesmo tipo mais próximo (até 7 dias); se não houver agendado, o resultado fica registrado como **avulso**. |
| `E` | `E ASSUNTO TIPO \| regra numa linha \| fonte` | Erro com a regra correta (TIPO de A a D). A **mesma regra** errada em outra sessão vira **recorrente** sozinha. |
| `C` | `C ASSUNTO tag \| texto com {{c1::…}} \| verso` | Cartão (seção 5). Tags: `erro` ou `decoreba`. |
| `N:` | `N: texto` | Observação livre. |

**Respostas:** cada uma é o número da questão mais a letra marcada, sem espaço:

| Escrita | Significado |
|---|---|
| `5A` | marcou A e **acertou** |
| `2D?` | acertou **com dúvida** |
| `4Ac` | acertou **no chute** (não conta para subir de nível) |
| `5A>E` | marcou A e **errou**; o gabarito é E |
| `5A>E:A` | errou; o tipo de erro é A (de A a D, como na tabela abaixo) |
| `6X` | questão **anulada**: não conta |
| `3->C` | deixou **em branco**; o gabarito é C |
| `LP4:1D` | a questão 1 é do assunto LP4 (obrigatório em `R` e em `L` com vários assuntos) |

- **Lote de um assunto só:** dá para listar só as erradas e as com dúvida. As que não aparecem contam como acertos sem dúvida. Exemplo: `T LP9 teoria 16 | 11A?` são 16 questões, 16 acertos e 1 com dúvida. Em `R` e em `misto`, liste **todas**.
- **Extras do lote**, depois do segundo `|`:
  - `peg` marca lote com pegadinhas, exigido para o nível 4;
  - `reais=Prova:números` lista as questões do banco usadas, com intervalos aceitos (`reais=Cesgranrio 2006:3,5,7-9`) e várias provas separadas por `;`. As demais questões do lote contam como geradas.
- **Texto entre parênteses** é ignorado.
- **Simulados:** use a linha `S`. O v1 continua aceitando o campo `simulados`, que também é ligado à agenda.
- **Horas e pomodoros:** não mande. Eles vêm do Pomodoro do app.

O app aceita o v1 e o v2 até no mesmo arquivo. O exemplo completo está em [`exemplos/sessao_v2_2026-12-17.txt`](../exemplos/sessao_v2_2026-12-17.txt).

### 3.2 Contexto para abrir um chat novo

No app, o botão **Para o tutor** (Ctrl+T) copia um bloco `=== CONTEXTO NIVELA ===` de até ~40 linhas. Ele traz:

- concurso, data da prova, dias restantes, meta e piso de horas;
- todos os níveis numa linha;
- revisões vencidas e as dos próximos 3 dias;
- erros recorrentes;
- as últimas 3 sessões;
- as questões do banco já usadas, por assunto (ex.: `LP1: 2006 1,2,6,7 · 2009 1-4`): **não repita essas**;
- as teorias já entregues;
- os **simulados** agendados, atrasados e os últimos resultados (formato abaixo);
- as **preferências do tutor** que o aluno fixou.

As linhas de simulados vêm assim:

```
Simulados agendados: 2026-12-26 curto 13:00 · 2027-01-02 curto 13:00 · 2027-01-09 curto 13:00 · 2027-01-16 curto 13:00
Simulados atrasados: 2026-12-19 curto (não feito)
Últimos simulados:
- 2026-12-22 curto total=24/30 LP=6/8 MAT=7/7 CT=11/15
```

- **Agendados:** mostram os próximos 4. A agenda **mora no app**, e o aluno marca os simulados na aba **Simulados**.
- **Atrasados:** a linha diz `nenhum` quando não há.
- **Se houver atrasado:** proponha fazer ou remarcar o simulado.
- **No dia de um simulado:** o "plano hoje" já o traz como bloco principal.

Quando ele chegar, use-o como estado atual. Não peça o histórico antigo.

A segunda aba, **Plano de hoje**, traz a sugestão do app:

- revisões vencidas primeiro;
- depois, a maior prioridade = (meta − nível) × questões estimadas;
- tudo dentro do piso de horas, em blocos do Pomodoro.

Você **confirma ou ajusta** esse plano, em vez de montá-lo do zero.

### 3.3 Formato completo: `SESSAO TUTOR v1` (ainda aceito)

```
=== SESSAO TUTOR v1 ===
{
  "versao": 1,
  "id_sessao": "ibge-recenseador-2026-12-10",
  "concurso": "IBGE Recenseador 2027",
  "data": "2026-12-10",
  "tipo_dia": "normal",
  "horas_estudadas": 5,
  "pomodoros": 9,
  "lidos": ["CT6"],
  "lotes": [
    {
      "tipo": "lote",
      "assuntos": ["CT6"],
      "questoes": 8,
      "acertos": 6,
      "acertos_duvida": 1,
      "acertos_chute": 0,
      "pegadinhas": false,
      "origem": {"reais": 5, "geradas": 3, "provas": ["FGV 2017 Tipo1"]},
      "respostas": [
        {"n": 3, "assunto": "CT6", "resposta": "A", "gabarito": "C", "confianca": "certo", "tipo_erro": "B"}
      ]
    },
    {
      "tipo": "misto",
      "assuntos": ["CT1", "CT2", "CT3"],
      "questoes": 3,
      "acertos": 2,
      "acertos_duvida": 0,
      "acertos_chute": 0,
      "origem": {"reais": 3, "geradas": 0, "provas": ["Cesgranrio 2010 Branca"]},
      "respostas": [
        {"n": 1, "assunto": "CT1", "resposta": "B", "gabarito": "B", "confianca": "certo"},
        {"n": 2, "assunto": "CT2", "resposta": "C", "gabarito": "C", "confianca": "certo"},
        {"n": 3, "assunto": "CT3", "resposta": "D", "gabarito": "A", "confianca": "duvida", "tipo_erro": "A"}
      ]
    }
  ],
  "erros": [
    {"assunto": "CT6", "tipo": "B", "regra": "regra correta em 1 linha", "fonte": "apostila p. 60", "recorrente": false}
  ],
  "niveis": [
    {"assunto": "CT6", "antes": 0, "depois": 2, "motivo": "6/8 no primeiro lote"}
  ],
  "revisoes_agendadas": [{"assunto": "CT6", "data": "2026-12-15"}],
  "simulados": [],
  "questoes_banco_usadas": [
    {"prova": "FGV 2017 Tipo1", "numeros": [21, 22, 23, 24, 25], "assunto": "CT6"},
    {"prova": "Cesgranrio 2010 Branca", "numeros": [4, 7, 9], "assunto": "CT1"}
  ],
  "observacoes": "texto livre"
}
=== FIM ===
```

| Campo | Regra |
|---|---|
| `id_sessao` | único por dia: `ibge-recenseador-AAAA-MM-DD`. Uma segunda sessão no mesmo dia leva `-2` no fim. Reenviar o mesmo `id_sessao` substitui a sessão anterior no app. |
| `concurso` | sempre `IBGE Recenseador 2027`. |
| `tipo_dia` | `normal` ou `leve`. |
| `lotes[].tipo` | `lote`, `revisao`, `misto`, `simulado` ou `diagnostico`. **`misto`** é um lote de conteúdo com vários assuntos, e **não conta como revisão**. Revisão com vários assuntos vai como `"tipo": "revisao"`. Só `revisao` conta para confirmar o nível 3 e para a regra de falha em revisão. |
| `acertos_duvida`, `acertos_chute` | estão contidos em `acertos`, ou seja, a soma dos dois não passa de `acertos`. |
| `pegadinhas` | `true` quando o lote tiver pegadinhas. É exigido para confirmar o nível 4. |
| `respostas` | em **qualquer lote com vários assuntos** (`misto` ou `revisao`), liste **todas** as questões com `assunto`, para o app separar o desempenho por assunto. Em lote de um assunto só, basta listar as erradas. Cada resposta tem um assunto só: se uma questão cobre dois, registre no assunto principal. |
| `confianca` | `certo`, `duvida`, `chute` ou `branco`. |
| `tipo_erro` / `erros[].tipo` | `A` não sabia; `B` sabia e errou (desatenção ou pegadinha); `C` interpretação; `D` cálculo. |
| `niveis` | só os assuntos cujo nível **mudou**, com `antes` e `depois`. Assunto lido sem lote no mesmo dia pode ir de 0 para 1 com motivo `"lido"`; nesse caso, inclua o código também em `lidos`. |
| `revisoes_agendadas` | as datas que você planejou. Elas têm prioridade sobre o cálculo do app. |
| `simulados` | `{"data": "AAAA-MM-DD", "tipo": "completo", "nota_total": 41, "disciplinas": {"LP": {"acertos": 12, "questoes": 15, "tempo_min": 40}}}` |
| `prova` (em `origem.provas` e `questoes_banco_usadas`) | `"Banca Ano Caderno"`, por exemplo `Cesgranrio 2006`, `Cesgranrio 2010 Branca`, `FGV 2017 Tipo1`, `IBADE 2019 X`, `FGV 2021 Tipo1`. |

---

## 4. Regras de nível que o app confere

- **No v2 sem `niveis:`,** o app **calcula** os níveis por estas regras.
- **Quando você informa o nível** (v1, ou `niveis:` no v2) e ele diverge das regras, o app mostra os dois valores, e **o aluno escolhe** qual vale. O padrão é o seu. Nada muda sem ele ver.

- **Primeira classificação:** um assunto que sai do nível 0 pode ir direto para 1 ou 2 no primeiro lote, como num diagnóstico. Nunca vai direto para 3.
- **Leitura:** ler o assunto (estar em `lidos`), mesmo sem lote, justifica o nível 1.
- A partir do nível 1, o nível sobe **um degrau por vez**.
- Acerto no chute não conta para subir.
- **Nível 2:** 50% a 79% no lote, acerto com dúvida, **ou ≥ 80% num lote isolado**. Um lote bom sozinho não passa do 2.
- **Nível 3:** ≥ 80% em lote de 5 ou mais questões, maioria sem dúvida, em **2 sessões diferentes**, sendo uma delas de revisão (`"tipo": "revisao"`).
- **Nível 4:** ≥ 85% em **2 lotes com pegadinhas**.
- **Falha em revisão** baixa 1 nível: menos de 80% nos níveis 3 e 4, ou menos de 50% no nível 2, sempre num lote `revisao`. Um lote ruim que não seja de revisão não baixa o nível.
- **Revisão espaçada:** nos níveis 1 e 2, após 5 dias; nos níveis 3 e 4, após 7 dias.

---

## 5. Cartões (`CARTOES TUTOR v1`)

O Nivela tem cartões cloze com revisão espaçada (FSRS) **por assunto**, e eles chegam pela mesma importação única. Mande-os num bloco, de preferência no mesmo `.txt` do `parar`. O conteúdo do bloco é exatamente o formato de texto do Anki, com cabeçalhos:

```
=== CARTOES TUTOR v1 ===
#separator:semicolon
#html:true
#notetype:Cloze
#columns:Text;Back Extra;Deck;Tags
#deck column:3
#tags column:4
O IBGE foi fundado em {{c1::1936}}.;Apostila p. 4;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT1;IBGE CT1 numero
A rede tem {{c1::27}} Superintendências e {{c2::566}} agências.;27 = 26 estados + DF;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT1;IBGE CT1 numero
Data de referência do Censo: {{c1::31/12/2026::data}}.;Errei em 08/12. Apostila p. 51;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT12;IBGE CT12 numero erro
=== FIM ===
```

| Campo | Regra |
|---|---|
| Text | Frase com lacunas `{{c1::resposta}}`. Cada número (`c1`, `c2`…) vira **um cartão**: lacunas com o mesmo número são escondidas juntas. Dica opcional: `{{c1::resposta::dica}}`. HTML simples é permitido (`<b>`, `<br>`). |
| Back Extra | Aparece depois de revelar: fonte (página da apostila), explicação curta, "Errei em DD/MM". |
| Deck | `Concurso <nome>::<Disciplina>::<código do assunto>`. **O último trecho define o assunto** (`…::CT12` vai para CT12). O primeiro trecho acha o concurso (pelo nome ou pela sigla, ex.: `Concurso IBGE Recenseador`). Assunto que não existe é criado. |
| Tags | Separadas por espaço. Use `erro` em cartões que nascem de um erro e `decoreba` em fatos para decorar: o app usa essas tags como origem do cartão. |

Regras:
- **Separador `;`:** se o texto tiver `;`, coloque o campo entre aspas duplas (`"…"`), como no Anki. Evite quebras de linha dentro do campo; use `<br>`.
- **Um fato por lacuna:** mais lacunas em números diferentes geram mais cartões. Use o mesmo número (`{{c1::2007}} e {{c1::2017}}`) quando as respostas só fazem sentido juntas.
- **Reenviar o mesmo cartão não duplica:** a identidade é o texto, ignorando espaços e maiúsculas, mais o assunto. Reenviar com outro verso ou outras tags atualiza o cartão e mantém o histórico de revisão. Mudar o texto cria outro cartão.
- O mesmo conteúdo, sem os marcadores `=== … ===`, também é um `.txt` que o Anki importa sozinho. O aluno pode usar o mesmo arquivo nos dois.

### Substituir cartões antigos (`#substituir:`)

Para **trocar** cartões já importados, e não apenas acrescentar, ponha um destes cabeçalhos junto dos outros `#`:

| Cabeçalho | O que exclui antes de importar |
|---|---|
| `#substituir:assuntos` | As notas existentes **dos assuntos que aparecem no arquivo**. Os demais assuntos não são tocados. |
| `#substituir:tudo` | **Todas** as notas do concurso. |

```
=== CARTOES TUTOR v1 ===
#separator:semicolon
#notetype:Cloze
#columns:Text;Back Extra;Deck;Tags
#deck column:3
#tags column:4
#substituir:assuntos
Nova versão do cartão de {{c1::CT1}}.;;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT1;IBGE CT1
=== FIM ===
```

- **Prévia:** mostra quantas notas e cartões serão excluídos, e o app faz um backup antes de importar.
- **Notas idênticas às do arquivo ficam,** com o mesmo texto e o mesmo assunto. O histórico de revisão delas não se perde. Saem só as notas que **não** estão no arquivo.
- **Assunto vazio:** com `#substituir:assuntos`, notas do arquivo sem código de assunto não excluem nada.
- **Só quando o aluno pedir:** use `#substituir:` apenas quando ele pedir para refazer ou trocar cartões. No envio normal do `parar`, não use: os cartões novos só se somam aos antigos.
- **Valor inválido:** um valor diferente de `assuntos` ou `tudo` é erro, e nada é importado.
- **No Anki:** ele ignora esse cabeçalho.
