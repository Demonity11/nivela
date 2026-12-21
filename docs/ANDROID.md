# Nivela no Android

O app do celular serve para **estudar os cartões** e **ver as estatísticas**, **mesmo sem internet**. Os dados vêm do Nivela do PC pela [sincronização](SINCRONIZACAO.md).

<p align="center">
  <img src="img/android/celular-inicio.png" width="23%" alt="Início no celular">
  <img src="img/android/celular-edital.png" width="23%" alt="Edital no celular">
  <img src="img/android/celular-desempenho.png" width="23%" alt="Desempenho no celular">
  <img src="img/android/celular-estudo.png" width="23%" alt="Estudo de cartões no celular">
</p>

## Instalar

1. No celular, abra **github.com/Demonity11/nivela/releases** e toque no arquivo **`Nivela-X.Y.Z.apk`** da versão mais nova.
2. Abra o arquivo baixado. O Android vai pedir para **permitir instalar apps desta fonte** (do navegador ou do gerenciador de arquivos). Permita e toque em **Instalar**.
   - O Play Protect pode avisar que o app é desconhecido, porque ele não vem da Play Store. Toque em **Mais detalhes → Instalar assim mesmo**.
3. Abra o Nivela e **entre com a mesma conta do PC**. O endereço do servidor já vem preenchido.

## Atualizações

As atualizações funcionam como no Windows. Ao abrir, o app procura uma versão nova; dá para desligar isso em **Ajustes**. O botão **Ajustes → Procurar atualizações** faz a busca na hora. Quando há versão nova, aparecem três opções: **Atualizar**, **Depois** e **Pular esta versão**.

Ao tocar em **Atualizar**:

1. O app baixa o APK e confere o SHA-256 dele.
2. O Android mostra a tela de instalação, e você toca em **Atualizar**.
3. Na primeira vez, o Android pede que você permita que o Nivela **instale apps**. O app abre essa tela; ative a opção, volte e toque em Atualizar de novo.

Seus dados continuam no aparelho. Se o instalador não abrir, o app abre o download no navegador.

> Quem está na 0.9.0 precisa instalar a 0.10.0 à mão uma última vez, porque a 0.9.0 ainda não tinha o atualizador.

## As abas

| Aba | O que mostra |
|---|---|
| **Início** | Como no PC: prova em X dias, fase e meta; progresso, revisões, horas na semana e sequência. Também mostra o **mapa de níveis** (toque num assunto para ver os detalhes), a fila de revisão, os cartões de hoje, o próximo assunto a estudar e as divergências. Também traz o **próximo simulado** e um alerta quando há **simulado atrasado** (a agenda é feita no PC). |
| **Edital** | Disciplinas e assuntos com nível (no quadradinho colorido), meta, prioridade (* amarelo), questões estimadas, páginas e leitura. Tem filtro por código ou nome; toque na disciplina para abrir. |
| **Desempenho** | Questões, acerto e acerto firme, por período (tudo, 7 ou 30 dias). Tem as mesmas visões do PC: por disciplina (com volume × peso na prova e erros A–D), por assunto (com filtro por disciplina), por semana e revisão/origem. |
| **Cartões** | Estudo offline, com o mesmo FSRS do PC, e as estatísticas dos cartões. |
| **Ajustes** | Conta, sincronização e atualizações. |

**Início**, **Edital** e **Desempenho** são **somente leitura**: as edições são feitas no PC. O app reabre na última aba usada. No celular, as abas ficam numa barra embaixo. No tablet deitado, ou em telas largas, viram uma barra lateral, e o conteúdo fica centralizado.

## Desenho no cartão (S-Pen ou dedo)

Como no AnkiDroid, dá para rabiscar por cima do cartão enquanto estuda.

- **Desenhar**, no topo da tela de estudo, liga o quadro. Ele **continua ligado** nos próximos cartões e nas próximas aberturas do app, até você tocar de novo para desligar.
- **Limpar** apaga o que você desenhou.
- Cada cartão novo começa limpo. O desenho continua ao tocar em **Mostrar resposta**.
- Com o desenho ligado, o cartão não rola. Desligue para ler um texto longo.
- **Rejeição da palma:** quem cuida disso é o próprio Android, como no Galaxy Tab com a S-Pen. Se a palma riscar, use **Limpar**.

## Telas

As capturas são geradas pelo workflow **Capturas de tela**, que roda o app de verdade com os dados de `exemplos/`.

| Início | Mapa de níveis | Edital | Desempenho |
|---|---|---|---|
| <img src="img/android/celular-inicio.png" width="200"> | <img src="img/android/celular-inicio-mapa.png" width="200"> | <img src="img/android/celular-edital.png" width="200"> | <img src="img/android/celular-desempenho.png" width="200"> |

| Cartões | Estudando | Ajustes |
|---|---|---|
| <img src="img/android/celular-cartoes.png" width="200"> | <img src="img/android/celular-estudo.png" width="200"> | <img src="img/android/celular-ajustes.png" width="200"> |

**No tablet**, deitado, as abas viram uma barra lateral:

<img src="img/android/tablet-inicio.png" width="49%"> <img src="img/android/tablet-desempenho.png" width="49%">

## Limitações

O app do celular **acompanha o PC**: ele não substitui o PC.

- **Muda pouca coisa no celular.** Não dá para:
  - cadastrar concurso ou edital;
  - importar sessões do tutor;
  - editar níveis, assuntos ou cartões;
  - gerar o bloco de estado.

  Tudo isso é feito no PC. No celular, só **estudar cartões** grava algo.
- **Depende da sincronização.** Os dados chegam pelo servidor: sem conta e sem sincronizar o PC primeiro, o celular fica vazio. O que você muda no PC só aparece no celular depois de sincronizar **os dois**.
- **Um PC principal.** Se dois PCs enviarem dados diferentes, vale o último. As avaliações de cartão nunca se perdem.
- **Versões compatíveis.** Se uma versão nova do PC mudar o formato do banco, o celular precisa ser atualizado também. Até lá, ele avisa e não aplica os dados novos.
- **Só Android.** Não há versão para iPhone/iPad. O APK roda em aparelhos de 64 bits (arm64), ou seja, praticamente todos os lançados desde 2017; aparelhos de 32 bits muito antigos não instalam.
- **Fora da Play Store.** A instalação é manual, o Play Protect pode avisar que o app é desconhecido, e o Android pede permissão para o Nivela instalar as próprias atualizações.
- **Visual mais simples que o do PC:**
  - só tema escuro;
  - sem gráficos;
  - as tabelas viram listas.

  A fonte do Android não tem alguns símbolos, então eles são trocados: ★ vira um * amarelo e → vira "para".
- **Sem notificações.** O app não avisa das revisões do dia: é preciso abri-lo.
- **Sem Pomodoro.** O cronômetro fica só no PC. As horas medidas lá chegam ao celular pela sincronização.
- **Testes em aparelho real:** são feitos aos poucos (Galaxy Tab S9 FE+ e celular Android). Se algo der errado, o app mostra o erro na tela em vez de fechar; mande um print.

## O que fica só no PC

Cadastrar concursos e editais, importar sessões do tutor, editar o conteúdo e criar ou editar cartões. O celular **recebe** essas coisas do PC: sincronize o PC primeiro, depois o celular.

## Como o APK é gerado (para quem mexe no código)

- **Código:** o app fica em [`android/main.py`](../android/main.py) (Kivy), e a lógica testável em `src/nivela/services/celular.py` (`tests/test_celular.py`). O workflow **Android** (`.github/workflows/android.yml`) faz o seguinte:
  1. copia `src/nivela` para `android/`;
  2. gera o ícone;
  3. compila com Buildozer;
  4. anexa o `.apk` à release da versão.
- **Quando roda:** sempre que a versão muda, ou pela aba Actions. O primeiro build demora uns 30–40 minutos; os seguintes, menos, por causa do cache.
- **Assinatura:** o segredo `ANDROID_KEYSTORE` do repositório guarda a keystore em base64, com alias `nivela` e senha `nivela-android`. A segurança está em manter o arquivo em segredo. **Guarde uma cópia da keystore:** sem ela, as próximas versões não instalam por cima da anterior, e seria preciso desinstalar o app, o que apaga os dados locais (o que já foi sincronizado volta ao entrar de novo). Sem esse segredo, o workflow gera um APK de teste.
- **Build à mão, no Linux:** `cp -r src/nivela android/ && cd android && buildozer android debug` (veja os pacotes no workflow).
