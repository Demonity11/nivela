# Histórico de versões

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e as versões seguem o [SemVer](https://semver.org/lang/pt-BR/).

## v0.5.1 — 2026-12-10

### Novidades
- **Desempenho** ganhou:
  - por disciplina: **% do volume** (quanto das suas questões foi para ela) × **% da prova**, e os erros do caderno por tipo (A–D);
  - aba **Por semana**, com uma evolução mais estável que a diária;
  - aba **Revisão e origem**: acerto no primeiro contato × na revisão (mostra se está fixando) e em questões reais × geradas.
- **Código + nome** na prévia da importação (níveis, erros e revisões) e nas divergências do Início.

## v0.5.0 — 2026-12-10

### Novidades
- **Tela Desempenho (Ctrl+4):** questões feitas, acerto e acerto firme (sem dúvida e sem chute) no geral, por disciplina e por assunto, com filtro de período (tudo, 7 ou 30 dias), filtro por disciplina e ordenação por coluna. Lotes com vários assuntos são divididos pelas respostas. Quando faltam respostas, a divisão é em partes iguais, marcada com ≈.
- **Mapa de níveis** mostra o nome do assunto embaixo do código.

## v0.4.1 — 2026-12-10

### Correções
- **Atualização automática travava** numa janela preta ("find …") e não concluía. A troca de arquivos agora usa um script PowerShell que roda sem janela, registra cada passo e, se algo falhar, mostra uma mensagem e reabre a versão instalada.
- Ao abrir depois de atualizar, o app confirma: "Atualização concluída: versão X → Y".

## v0.4.0 — 2026-12-10

### Novidades
- **Importar vários arquivos de uma vez:** em Importar → Sessões, selecione vários arquivos (ou cole vários blocos juntos, até com texto entre eles). O app importa o edital primeiro e as sessões em ordem de data, numa prévia única, e grava tudo ou nada. Sessões já importadas são substituídas, e um bloco de estado no meio é ignorado.
- Abrir arquivo e arrastar e soltar agora aceitam vários arquivos.

## v0.3.1 — 2026-12-10

### Correções
- **Atualização:** o app agora lê um manifesto (`latest.json`) direto do site do GitHub, sem a API e sem o limite de consultas por hora que causava o erro 403. Se a API for usada e estiver limitada, a mensagem explica o motivo.
- **Lote `misto` não conta mais como revisão.** Só `revisao` confirma o nível 3 ou aplica a "falha em revisão".
- **Assunto lido sem lote** pode ir para o nível 1 sem gerar aviso de divergência.

## v0.3.0 — 2026-12-10

### Novidades
- **Importar edital** (Importar → Edital): traz nome do concurso, banca, data e horário da prova, nº de questões por disciplina, **nomes dos assuntos**, ★, páginas, critérios de desempate e cronograma. Completa o que já existe sem mexer em níveis nem histórico.
- O README virou um guia de uso completo, e as instruções para o tutor estão em `docs/INSTRUCOES_TUTOR.md`.

### Regras
- **Primeira classificação:** um assunto que sai do nível 0 pode ir direto para 1 ou 2 no primeiro lote, sem gerar aviso de divergência. Daí em diante vale "um degrau por vez".
- Simulados no bloco de estado agora usam `total=NN` (ex.: `[2027-01-10: total=41 LP=12 MAT=10 CT=19]`). O formato antigo continua sendo lido.

## v0.2.0 — 2026-12-10

Primeira versão publicada.

### Novidades
- Atualização automática pelo GitHub Releases. O app procura versão nova ao abrir (dá para desligar em Configurações), faz backup, baixa, confere o SHA-256 e reinicia já atualizado.
- Novo nome: **Nivela**.
- Cadastro de concursos, disciplinas e assuntos, com códigos, ★, meta, páginas e lido.
- Importação do arquivo de sessão do tutor, com prévia, aviso de divergência de nível e reimportação que substitui a anterior.
- Importação do bloco de estado (estado inicial).
- Início com contagem regressiva, fase do plano, progresso, mapa de níveis, fila de revisão e próximo a estudar.
- Exportação do bloco de estado com botão de copiar.
- Backup automático (ao abrir e antes de importar) e backup/restauração em JSON.
- Tema claro, escuro ou seguindo o Windows.

### Regras
- Assuntos de nível 1 também entram na revisão após 5 dias, como o tutor faz.
