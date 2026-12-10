# Nivela

**Painel de estudos para concursos públicos.** App para Windows que acompanha a sua preparação com um tutor de IA (ChatGPT, Claude ou outro). Ele transforma cada dia de estudo em **níveis por assunto**, **fila de revisão espaçada** e **prioridade do que estudar**. Funciona offline, não precisa de instalação nem de conta, e os dados ficam no seu computador.

[![Testes](https://github.com/Demonity11/nivela/actions/workflows/testes.yml/badge.svg)](https://github.com/Demonity11/nivela/actions/workflows/testes.yml)
[![Release](https://img.shields.io/github/v/release/Demonity11/nivela)](https://github.com/Demonity11/nivela/releases/latest)

> 🤖 **É um tutor de IA analisando este repositório?** Leia [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md). Lá estão os três formatos que você deve gerar (edital, bloco de estado e sessão do dia) e as regras de nível que o app confere.

---

## Como funciona

Você estuda **por questões** com um tutor de IA num chat. Ao fim do dia, o tutor gera um texto com tudo o que foi feito, e você cola esse texto no Nivela. O app atualiza os níveis, as revisões e os erros, e gera um **bloco de estado** para você colar num chat novo e o tutor continuar de onde parou.

```
 tutor de IA ──(sessão do dia)──▶ Nivela ──(bloco de estado)──▶ chat novo do tutor
```

O Nivela não se conecta à IA: a ponte são esses textos. Por isso ele funciona com qualquer tutor que siga os formatos de [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md).

## Instalar

1. Abra a página de **[Releases](https://github.com/Demonity11/nivela/releases/latest)** e baixe o `Nivela-vX.Y.Z-windows.zip`.
2. Extraia numa pasta sua, por exemplo `Documentos\Nivela`. Evite `C:\Arquivos de Programas`, porque lá o app não consegue se atualizar.
3. Abra o `Nivela.exe`.

> **O Windows avisou "O Windows protegeu o computador"?** Isso acontece porque o executável não tem assinatura digital paga. Clique em **Mais informações → Executar assim mesmo**. O aviso só aparece na primeira vez.

Se preferir um arquivo só, use o `Nivela-vX.Y.Z-portatil.exe`. Ele abre mais devagar, porque se descompacta a cada abertura.

## Primeiros passos (uns 10 minutos)

### 1. Ensine o formato ao tutor
Anexe ou cole o arquivo [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md) no chat do seu tutor e peça:

> *Leia estas instruções. Gere agora o edital (seção 1) e o bloco de estado (seção 2). Daqui em diante, a cada `parar`, gere o bloco de estado e a sessão do dia.*

### 2. Importe o que o tutor gerou

Vá em **Importar** (Ctrl+I). Clique em **Abrir arquivo(s)** e selecione o arquivo do tutor, ou vários de uma vez, ou cole o texto no campo, ou arraste os arquivos para a tela. Não importa a combinação: **edital, sessões, cartões e bloco de estado** podem vir juntos, em qualquer ordem e com texto solto entre eles. Um `.txt` de cartões no formato do Anki também é aceito.

A prévia mostra primeiro um resumo de cada bloco ("Edital: 35 nomes, 3 disciplinas, 32 assuntos"; "Sessão 08/12: 8 lotes, 52 questões…") e, embaixo, os detalhes. Clique em **Importar tudo**. O app aplica:

1. o **edital**, que cria ou completa o concurso: banca, data e horário, nota mínima, **nome de cada assunto**, nº de questões por disciplina, ★ e critérios de desempate;
2. as **sessões**, em ordem de data. Reimportar uma sessão substitui a anterior;
3. o **bloco de estado**, mas só se não houver sessões no mesmo arquivo. Com sessões, ele é ignorado, porque elas já reconstroem o histórico com mais detalhe;
4. os **cartões**, cada um no assunto indicado pelo baralho (`…::CT12`). Reimportar não duplica: atualiza o verso e as tags e mantém o histórico de revisão.

Tudo é gravado de uma vez: se um bloco tiver erro, nada é gravado e a prévia mostra o problema.

> Importou só o bloco de estado? Os assuntos ficam só com o código, e o Início mostra um aviso. Importe o edital depois: ele casa com o concurso pela sigla (ex.: `IBGE`), renomeia, preenche os nomes e não mexe nos níveis.

### 3. Confira
- **Início:** dias para a prova, progresso, mapa de níveis (com código e nome de cada assunto), revisões de hoje e o próximo assunto a estudar.
- **Desempenho:** quantas questões você fez, com acerto bruto e "firme" (sem dúvida e sem chute), por disciplina e por assunto. Mostra também a evolução por semana, se a revisão está fixando o conteúdo (primeiro contato × revisão), questões reais × geradas, erros por tipo e quanto do seu volume foi para cada disciplina comparado com o peso dela na prova.
- **Edital e conteúdo:** a árvore de disciplinas e assuntos. Dois cliques num item para editar.

## Dia a dia

| Quando | O que fazer |
|---|---|
| Ao começar | Veja no **Início** a fila de revisão e o "Próximo a estudar". |
| Ao terminar | Mande `parar 5h 9p` ao tutor (horas e pomodoros do dia). |
| Depois | Copie a sessão gerada e, no Nivela, use **Ctrl+I** (Importar sessão): cole, analise e importe. |
| No dia seguinte | Use **Ctrl+E** (Exportar), clique em **Copiar bloco** e cole num chat novo com `retomar:`. |

A prévia da importação mostra os níveis que sobem ou descem, os erros novos e as revisões agendadas. Se o nível que o tutor deu não bater com as regras, aparece um aviso ⚠. O app **não corrige sozinho**: você decide e pode ajustar em **Edital e conteúdo**.

Importar o mesmo dia de novo pergunta se deve substituir. Nada fica duplicado.

## Telas

| Tela | Atalho | Para quê |
|---|---|---|
| Início | Ctrl+1 | Painel do concurso ativo |
| Concursos | Ctrl+2 | Vários concursos ao mesmo tempo: criar, editar, arquivar e escolher o ativo |
| Edital e conteúdo | Ctrl+3 | Disciplinas e assuntos: nome, ★, meta, páginas, lido, nível manual |
| Desempenho | Ctrl+4 | Questões feitas, acerto e acerto firme: geral, por disciplina (com volume × peso na prova e erros A–D), por assunto, por semana, primeiro contato × revisão e reais × geradas |
| Cartões | Ctrl+5 | Cartões cloze por assunto com revisão espaçada (FSRS): estudar, lista, estatísticas, exportar para o Anki |
| Importar | Ctrl+I | Qualquer combinação de edital, sessões e bloco de estado, de um ou vários arquivos |
| Exportar | Ctrl+E | Bloco de estado para o chat, backups |
| Configurações | Ctrl+, | Tema claro/escuro, backups, atualizações, pasta de dados |

## Cartões

Na tela **Cartões** (Ctrl+5):

- **Estudar:** a fila do dia, do concurso inteiro, de uma disciplina ou de um assunto. Aparece a frente com a lacuna escondida. **Espaço** revela a resposta e o verso extra. Depois você avalia com **1 Errei · 2 Difícil · 3 Bom · 4 Fácil**, e cada botão mostra quando o cartão volta.
- **Lista:** buscar, criar (Ctrl+N), editar, suspender e excluir. Ao criar, selecione um trecho e use **Ctrl+Shift+C** para transformá-lo em lacuna. Cada `{{cN::…}}` vira um cartão. Daqui também sai a exportação para o Anki, do concurso inteiro, de uma disciplina ou de um assunto.
- **Estatísticas:** cartões novos, em aprendizado, jovens e maduros, retenção dos últimos 30 dias, revisões por dia e previsão dos próximos 7 dias.

O agendamento usa o **FSRS-4.5** com os parâmetros padrão e retenção desejada de 90%. Cartões novos e errados passam por passos curtos, de minutos, e depois os intervalos crescem conforme a estabilidade de cada cartão. O limite de cartões novos por dia fica em Configurações (padrão: 20). O Início mostra quantos cartões vencem hoje.

## Regras usadas

- **Níveis de 0 a 4 por assunto:** 0 não visto, 1 erra, 2 acerta com dúvida, 3 domina, 4 domina com pegadinhas.
- **Primeira classificação:** o primeiro lote de um assunto pode posicioná-lo direto em 1 ou 2. Depois disso, o nível sobe um degrau por vez.
- **Nível 3:** exige ≥ 80% em 2 sessões, sendo uma delas de revisão.
- **Nível 4:** exige 2 lotes com pegadinhas e ≥ 85%.
- **Falha em revisão** baixa 1 nível.
- **Revisão espaçada:** 5 dias nos níveis 1 e 2, e 7 dias nos níveis 3 e 4. A data que o tutor agendou tem prioridade.
- **Prioridade:** `(meta − nível) × questões estimadas do assunto`. Nos empates, vence a disciplina do critério de desempate do edital e, depois, o assunto há mais tempo sem revisão.
- **Progresso geral:** média de nível ÷ meta, ponderada pelas questões estimadas.

Detalhes completos em [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md). A pasta [`exemplos/`](exemplos/) tem um edital, um bloco de estado e uma sessão para testar.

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
  domain/     regras puras: níveis, revisão, prioridade, progresso
  formats/    leitura e escrita: sessão, estado, edital, backup
  repo/       SQL (sqlite3, sem ORM)
  services/   casos de uso: importar, painel, backup, atualização
  ui/         telas PySide6
  db/         conexão e migrações numeradas
```

### Publicar uma versão

1. Escreva a seção da versão no `CHANGELOG.md` (ex.: `## v0.4.0 — 2026-12-20`).
2. Mude `__version__` em `src/nivela/__init__.py` e envie para a `main`.
3. O workflow **Release** percebe a versão nova, roda os testes, gera o ícone e os executáveis no Windows e publica a release com a tag. Os apps instalados recebem a atualização na próxima vez que abrirem.

Também dá para disparar o workflow manualmente, em **Actions → Release → Run workflow**.
