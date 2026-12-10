# Nivela no Android

O app do celular serve para **estudar os cartões** e **ver as estatísticas**, **mesmo sem internet**. Os dados vêm do Nivela do PC pela [sincronização](SINCRONIZACAO.md).

## Instalar

1. No celular, abra **github.com/Demonity11/nivela/releases** e toque no arquivo **`Nivela-X.Y.Z.apk`** da versão mais nova.
2. Abra o arquivo baixado. O Android vai pedir para **permitir instalar apps desta fonte** (do navegador ou do gerenciador de arquivos). Permita e toque em **Instalar**.
   - O Play Protect pode avisar que o app é desconhecido, porque ele não vem da Play Store. Toque em **Mais detalhes → Instalar assim mesmo**.
3. Abra o Nivela e **entre com a mesma conta do PC**. O endereço do servidor já vem preenchido.

**Para atualizar:** baixe o APK novo da página de releases e instale por cima. Seus dados continuam no celular.

## O que dá para fazer no celular

- **Estudar cartões:**
  - funciona como no PC, com Mostrar resposta e Errei / Difícil / Bom / Fácil;
  - usa o mesmo algoritmo (FSRS) e o mesmo limite de cartões novos por dia;
  - funciona offline. As avaliações ficam guardadas e vão para o PC na próxima sincronização.
- **Ver o resumo e as estatísticas:**
  - cartões de hoje;
  - questões feitas e porcentagem de acerto;
  - níveis por disciplina;
  - revisões de assunto do dia;
  - retenção dos cartões e previsão para os próximos dias.
- **Sincronizar:**
  - pelo botão **Sincronizar**;
  - sozinho, ao abrir o app e ao sair de uma sessão de cartões.
- **Trocar de concurso:** se você tiver mais de um, escolha no topo da tela inicial.
- **Celular ou tablet:** o app funciona em pé e deitado. Em telas largas, como as de tablet, o conteúdo fica centralizado numa coluna de leitura confortável.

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
