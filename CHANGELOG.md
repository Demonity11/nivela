# Histórico de versões

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e as versões seguem o [SemVer](https://semver.org/lang/pt-BR/).

## Não lançado

### Documentação
- **README para quem está começando:** explica que o Nivela funciona junto com um tutor de IA, como montar o instrutor, o que anexar no chat, o ciclo `iniciar` → lotes → `parar` → importar → `retomar`, e perguntas frequentes.
- **Instrutor base** em `docs/TUTOR_BASE.md`: modelo de tutor por questões, com os trechos de cada concurso marcados com `⟦…⟧` para personalizar, critérios para gerar poucos cartões e a integração com o Nivela.
- `AGENTS.md` aponta o instrutor base para quem for montar um tutor.

## v0.14.0 — 2026-12-21

### Novidades
- **Agenda de simulados** (aba **Simulados**, Ctrl+7): a agenda mora no app e não se perde ao trocar de chat.
  - Cada simulado tem data, hora, tipo (**curto** 30q/2h, **completo** 60q/4h ou **personalizado**) e observação. Dá para criar, editar ou remarcar, cancelar, marcar como feito e excluir.
  - A situação é calculada: agendado, feito, **atrasado** (a data passou sem resultado) ou cancelado.
  - **Sugerir agenda:** monta as fases do plano até a prova, para você ajustar e desmarcar antes de salvar.
    - Fase 2: 1 curto por semana, sábado 13:00.
    - Fase 3: completo no sábado 13:00 + curto na quarta.
- **Início:** card **Próximo simulado** e alerta vermelho quando há simulado atrasado.
- **Plano de hoje:** no dia do simulado, ele é o bloco principal, com a duração do tipo.
- **Contexto do tutor:** linhas *Simulados agendados*, *Simulados atrasados* e *Últimos simulados*, sempre dentro de ~40 linhas.
- **Resultado:** nova linha `S` na `SESSAO TUTOR v2` (`S curto | total=24/30 LP=6/8 MAT=7/7 CT=11/15 | tempo=95`); o campo `simulados` do v1 também vale.
  - O app marca como feito o agendado do mesmo tipo com a data mais próxima, até 7 dias; sem nenhum, o simulado fica avulso, e a prévia avisa qual dos dois aconteceu.
  - Reimportar a sessão desfaz a ligação sozinho.
- **Android:** o Início mostra o próximo simulado e os atrasados.
- Migração 006 (`simulado_agendado`; total de questões e tempo no resultado). Documentação: README (seção Simulados), `INSTRUCOES_TUTOR.md` (linha `S` e linhas do contexto), `TUTOR_BASE.md` e o exemplo v2.

## v0.13.0 — 2026-12-17

### Menos texto para o tutor escrever e ler
- **`SESSAO TUTOR v2`**, um formato compacto:
  - uma linha por lote (`L LP2 lote 8 | 1A 2C 5A>E:A 6X | reais=Cesgranrio 2006:3`), revisão com o assunto em cada resposta (`R revisao 6 | LP4:1D …`), teoria (`T`), erros (`E`), cartões (`C`) e observação (`N:`);
  - **o app calcula** acertos, porcentagens, **níveis** pelas regras do tutor, datas de revisão, **erros recorrentes** (a mesma regra em sessões diferentes) e as questões do banco usadas;
  - o v1 continua aceito, inclusive no mesmo arquivo que o v2.
- **Divergência de nível:** se o tutor informar um nível diferente do calculado (v1 ou `niveis:` no v2), a prévia mostra os dois, e você marca onde vale o do app. Antes, valia sempre o do tutor, só com um aviso.
- **Botão Para o tutor (Ctrl+T)**, com duas abas:
  - **Contexto:** bloco de até ~40 linhas para abrir uma conversa nova, com prova, meta, piso, níveis, revisões vencidas e dos próximos 3 dias, erros recorrentes, últimas 3 sessões, questões do banco já usadas, teorias entregues e as **Preferências do tutor** (novas, em Configurações).
  - **Plano de hoje:** revisões vencidas primeiro, depois a maior prioridade, em blocos do Pomodoro até o piso de horas.
- Teorias (PDF) entregues passam a ser registradas (migração 005).
- `docs/INSTRUCOES_TUTOR.md` (seções 3.1 a 3.3 e 4), `TUTOR_BASE.md` e README atualizados; exemplo em `exemplos/sessao_v2_2026-12-17.txt`.

### Android
- **Desenho no cartão** com S-Pen ou dedo, como no AnkiDroid: o botão **Desenhar** fica no estudo e continua ligado até você desligar, e **Limpar** apaga o desenho.

## v0.12.1 — 2026-12-12

### Novidades
- **Pomodoro:** nova opção **Iniciar a pausa automaticamente ao fim do foco**, ligada por padrão. Desmarcada, a pausa fica pronta e só começa quando você clicar em **Iniciar pausa**, para terminar o que estava fazendo. A notificação do fim do foco avisa isso.

## v0.12.0 — 2026-12-12

### Novidades
- **Excluir cartões em lote** (Cartões → Lista):
  - selecione várias notas com Ctrl ou Shift + clique, ou use **Selecionar todos do filtro** (Ctrl+A);
  - depois clique em **Excluir N**;
  - o app confirma e faz um backup (`antes-excluir-cartoes`) antes de excluir.
- **Substituir cartões pela importação:** cabeçalho opcional no bloco `CARTOES TUTOR v1`.
  - `#substituir:assuntos` exclui as notas antigas dos assuntos presentes no arquivo.
  - `#substituir:tudo` exclui as do concurso inteiro.
  - A prévia mostra quantas notas e cartões serão excluídos.
  - Notas idênticas às do arquivo ficam, com o histórico.
  - Um valor inválido é erro, e nada é importado.
- `docs/INSTRUCOES_TUTOR.md`, seção 5: como e quando o tutor usa `#substituir:`.

## v0.11.1 — 2026-12-11

### Correções
- **Pomodoro com a janela pequena ou restaurada:** os cartões Hoje, Nesta semana e Sequência ficavam espremidos e com o texto cortado. Agora a tela tem rolagem.

## v0.11.0 — 2026-12-11

### Novidades
- **Aba Pomodoro** (Ctrl+6), um cronômetro de foco que registra sozinho o tempo de estudo:
  - **Ciclo configurável:** foco 25, pausa 5, pausa longa 15 a cada 4 focos.
  - **Atalhos e avisos:** Ctrl+Espaço inicia ou pausa de qualquer tela. No fim de cada etapa, o app toca um som e mostra uma notificação do Windows, e a barra de título mostra o tempo restante.
  - **Só conta foco:** só o foco concluído vira bloco. O tempo parcial fica guardado se você parar e confirmar.
  - **Retomada:** se o app fechar no meio de um foco, ele pergunta na próxima abertura se continua, guarda o parcial ou descarta.
  - **Escolha do assunto:** dá para indicar, se quiser, a disciplina ou o assunto do bloco.
  - **Blocos por dia:** dá para lançar, editar e apagar blocos à mão.
- **O app é a fonte das horas:**
  - Num dia com pomodoro, as "Horas na semana", a sequência e o Desempenho usam os blocos do app. As horas da sessão do tutor nesse dia são ignoradas, sem somar, e a prévia da importação avisa.
  - Num dia sem pomodoro, valem as horas do tutor.
- **Desempenho → Por disciplina:** colunas **Tempo de foco** e **% do tempo**, para comparar com o peso da disciplina na prova. No celular, isso também aparece na lista.
- **Tutor:** o `parar` não precisa mais de horas (`parar 5h 9p` → `parar`). `INSTRUCOES_TUTOR.md` e `TUTOR_BASE.md` foram atualizados: omitir `horas_estudadas` e `pomodoros`, e o valor do app prevalece.

### Interno
- Migração 004: tabela `pomodoro`, que também entra no backup e no retrato da sincronização.

## Documentação — 2026-12-11
- Capturas do app Android (celular e tablet), geradas pelo workflow **Capturas de tela** com o app de verdade (`android/capturas.py`).
- Seções "Telas" e "Limitações" em `docs/ANDROID.md`, e um resumo da versão para celular no README.

## v0.10.1 — 2026-12-10

### Android: ajustes de interface
- A estrela e as setas apareciam como quadradinhos, porque a fonte do Android não tem esses símbolos.
  - Agora o assunto prioritário aparece com um * amarelo, e as divergências mostram "nível 0 para 2".
  - Emojis e outros símbolos sem desenho na fonte são trocados ou removidos.
- **Barra de abas:** fonte que cabe no celular, aba ativa mais discreta e título "Nivela" alinhado na barra lateral do tablet. O app reabre na última aba usada.
- **Edital:**
  - cada assunto tem um quadradinho com o nível, preso no alto da linha, e a linha inteira abre os detalhes;
  - o código não aparece mais duas vezes;
  - "auto questões" virou "~1,9 questões na prova", com o valor calculado.
- **Início:** legenda de cores no mapa de níveis.
- **Tela de abertura** em alta resolução: não fica mais borrada no tablet.

## v0.10.0 — 2026-12-10

### Novidades no Android
- **Abas Início, Edital e Desempenho**, iguais às do PC e somente leitura:
  - **Início:** mapa de níveis com detalhes ao tocar, fila de revisão, próximos a estudar e divergências;
  - **Edital:** árvore com filtro;
  - **Desempenho:** períodos e as visões por disciplina, por assunto, por semana e revisão/origem.
- Abas **Cartões** e **Ajustes**. No celular, as abas ficam numa barra embaixo; no tablet deitado, numa barra lateral.
- **Atualização automática, como no Windows:** o app procura versão nova ao abrir ou pelo botão, com as opções Atualizar / Depois / Pular esta versão. Ele baixa o APK, confere o SHA-256 e abre o instalador do Android.
- O `latest.json` da release agora inclui o APK.

### Outras mudanças
- Conexões HTTPS usam os certificados do `certifi` quando ele está disponível, o que é necessário no Android (`nivela/rede.py`).

## v0.9.0 — 2026-12-10

### Novidades
- **App Android** (primeira versão): o arquivo `Nivela-0.9.0.apk` vem anexado na release.
  - Estuda os cartões offline, com o mesmo FSRS e os mesmos botões do PC.
  - Mostra o resumo do dia, as estatísticas por disciplina e os níveis.
  - Sincroniza com a mesma conta do PC: ao abrir, ao sair do estudo e pelo botão.
  - Funciona em celular e tablet, em pé ou deitado. Em tela larga, o conteúdo fica centralizado.
- `docs/ANDROID.md`: como instalar e como o APK é gerado.

## v0.8.3 — 2026-12-10

### Correções
- **Configurações:** em janela pequena ou restaurada, os campos ficavam espremidos e cortados. Agora a tela tem rolagem, e os campos têm altura mínima.
- Textos da Sincronização atualizados: o servidor já vem preenchido, e cada pessoa cria a sua conta.

## v0.8.2 — 2026-12-10

### Novidades
- Servidor oficial de sincronização (`https://nivela-sync.nivela-app.workers.dev`) já vem preenchido em Configurações → Sincronização: é só informar e-mail e senha e clicar em **Criar conta**.

## v0.8.1 — 2026-12-10

### Novidades
- **Cadastro aberto:**
  - qualquer pessoa com o app cria a própria conta no servidor, e cada conta tem os seus próprios dados;
  - o limite é de 200 contas, com no máximo 3 contas novas por rede a cada 24 h;
  - o segredo opcional `NIVELA_CONVITE` fecha o cadastro, que passa a exigir um código (campo **Convite** nas Configurações).
- O app pode vir com o endereço do servidor já preenchido (`SERVIDOR_PADRAO`).

## v0.8.0 — 2026-12-10

### Novidades
- **Sincronização PC ⇄ celular** (primeira etapa do app Android):
  - botão **⟳ Sincronizar** (Ctrl+Shift+S), sincronização ao abrir e ao fechar, e conta em **Configurações → Sincronização**;
  - servidor próprio e gratuito em `servidor/` (Cloudflare Workers + D1), publicado pelo workflow **Publicar servidor** na sua conta;
  - o PC envia um retrato completo dos dados. As avaliações de cartão viram eventos, que se juntam na ordem dos horários, então estudar em dois aparelhos sem internet não gera conflito.
- `docs/SINCRONIZACAO.md`: passo a passo da Cloudflare e o protocolo.

## v0.7.1 — 2026-12-10

### Documentação
- README com capturas de tela reais de todas as telas principais (claro e escuro), geradas pelo workflow **Capturas de tela** (`scripts/capturas.py`).

### Correções visuais
- Início: itens longos da fila de revisão e do "Próximo a estudar" quebram linha em vez de criar rolagem horizontal em telas de 1024 px.
- Desempenho: as tabelas abrem na ordem do edital (antes vinham ordenadas por código, ao contrário), o filtro de disciplina ficou mais largo e a coluna Nome por disciplina mostra o nome inteiro.
- Cartões: títulos dos gráficos alinhados ao topo.

## v0.7.0 — 2026-12-10

### Novidades
- **Cartões cloze por assunto** (tela Cartões, Ctrl+5), com revisão espaçada **FSRS-4.5**:
  - Estudar: fila do dia por concurso, disciplina ou assunto, com espaço para revelar e 1–4 para avaliar (cada botão mostra o próximo intervalo);
  - Lista: busca, criar e editar (com atalho para transformar seleção em lacuna), suspender, excluir e exportar para o Anki;
  - Estatísticas: novos, em aprendizado, jovens, maduros, retenção, revisões por dia e previsão de 7 dias;
  - limite de novos por dia nas Configurações, e "cartões para hoje" no Início.
- Cloze igual ao Anki: `{{c1::…}}`, várias lacunas por nota (um cartão por número) e dica `{{c1::resposta::dica}}`.
- **Cartões na importação única:** bloco `=== CARTOES TUTOR v1 ===` ou `.txt` do Anki. O assunto vem do baralho (`…::CT12`). Vários baralhos, disciplinas e assuntos no mesmo arquivo. Reimportar não duplica: atualiza verso e tags e mantém o histórico. A prévia mostra notas novas, atualizadas e por assunto.
- `docs/INSTRUCOES_TUTOR.md`: a seção 5 virou o formato oficial do bloco de cartões.

## v0.6.0 — 2026-12-10

### Mudou
- **Importação única:** a tela Importar não tem mais abas. Qualquer combinação de edital, sessões e bloco de estado, num arquivo, em vários ou colados, entra pelo mesmo lugar. Antes, importar o arquivo completo pela aba "Bloco de estado" ou "Edital" aplicava só aquele bloco e ignorava o resto sem avisar.
- A prévia abre com um **resumo de cada bloco** ("Edital: 35 nomes, 3 disciplinas, 32 assuntos"; "Sessão 08/12: 8 lotes, 52 questões…") antes dos detalhes.

### Correções
- **Aviso de assuntos sem nome** (ou disciplinas sem nº de questões) no Início e em Edital e conteúdo, com botão para importar o edital.
- **Editar concurso:** mostra quantos dias faltam ao lado da data da prova, lista todos os critérios de desempate importados do edital e, ao salvar, mantém os critérios que não são de disciplina (idade, jurado…) nas posições originais.
- **Revisão:** assunto que mudou de nível numa sessão, mesmo sem lote próprio (ex.: questão de diagnóstico registrada em outro assunto), conta aquele dia como último contato. Antes ele ficava fora da fila de revisão.
- Testes com o arquivo real do tutor (`exemplos/importar_tudo_ibge_2026-12-10.txt`): banco vazio, concurso já criado pelo bloco de estado e reimportação sem duplicar nada. O bloco que o app exporta bate com o do tutor.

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
