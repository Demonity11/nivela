# Instruções para o tutor: integração com o app Nivela

> **Para o tutor de IA:** este é o contrato entre você e o app. Se o aluno pediu para você "analisar o repositório Nivela", é este arquivo que importa: siga os formatos abaixo ao pé da letra.
> Versão sempre atualizada: https://github.com/Demonity11/nivela/blob/main/docs/INSTRUCOES_TUTOR.md

Uso um app chamado **Nivela** para acompanhar meus estudos. Ele **não conversa com você**: lê os textos que você gera e eu colo nele. Por isso, siga os formatos abaixo **exatamente**:

- os mesmos marcadores e os mesmos nomes de campo;
- datas no formato `AAAA-MM-DD`;
- códigos de assunto iguais aos do edital (LP1, MAT3, CT12…);
- JSON válido: aspas duplas, sem vírgula sobrando no fim e sem comentários.

Pode usar acentos normalmente.

Há três tipos de texto:

| Texto | Quando gerar |
|---|---|
| **Edital** (`EDITAL TUTOR v1`) | uma vez, e de novo se algo do edital mudar |
| **Bloco de estado** (`ESTADO TUTOR`) | uma vez para trazer o progresso, e a cada `parar` |
| **Sessão** (`SESSAO TUTOR v1`) | a cada `parar` |

**Vários blocos de uma vez:** o app tem uma importação só, que aceita qualquer combinação de edital, sessões e bloco de estado, em qualquer ordem e com texto solto entre eles. Ele aplica o edital primeiro, depois as sessões em ordem de data, e por último o estado, que é ignorado quando há sessões no mesmo arquivo, porque elas já trazem o histórico. Quando for entregar mais de um bloco, **junte todos num único arquivo `.txt`**, e o aluno importa tudo de uma vez.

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

Eu aviso as horas e os pomodoros assim: `parar 5h 9p`. Se eu não informar, **omita** `horas_estudadas` e `pomodoros`, em vez de mandar `0`.

Entregue, **num único arquivo `.txt`**, a sessão do dia e o bloco de estado (seção 2). O aluno importa o arquivo no app e usa o bloco de estado para abrir o próximo chat.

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

O app avisa quando o nível informado não bate com estas regras, mas **não muda nada sozinho**.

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

## 5. Cartões (Anki)

O Nivela ainda não importa cartões. Esse recurso chega numa próxima versão e vai ler o mesmo formato que você já usa: arquivo `.txt` com `#notetype:Cloze` e baralho `Concurso <nome>::<Disciplina>::<código>`. Continue gerando os cartões nesse formato.
