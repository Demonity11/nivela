# Histórico de versões

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e as versões seguem o [SemVer](https://semver.org/lang/pt-BR/).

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
