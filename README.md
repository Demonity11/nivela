# Nivela

**Painel de estudos para concursos públicos.** App desktop para Windows que transforma as sessões de estudo com um tutor de IA em níveis por assunto, fila de revisão espaçada e prioridade do que estudar. Funciona offline e não precisa de instalação.

[![Testes](https://github.com/Demonity11/nivela/actions/workflows/testes.yml/badge.svg)](https://github.com/Demonity11/nivela/actions/workflows/testes.yml)
[![Release](https://img.shields.io/github/v/release/Demonity11/nivela)](https://github.com/Demonity11/nivela/releases/latest)

## Baixar

Pegue a versão mais recente em **[Releases](https://github.com/Demonity11/nivela/releases/latest)**:

- `Nivela-vX.Y.Z-windows.zip`: extraia numa pasta sua (ex.: Documentos) e abra o `Nivela.exe`. É a versão recomendada, porque abre rápido.
- `Nivela-vX.Y.Z-portatil.exe`: um arquivo só, que abre mais devagar.

Depois de instalado, o app avisa quando sai uma versão nova e se atualiza sozinho. Os dados ficam em `%APPDATA%\Nivela` e não são tocados pela atualização.

> O Windows SmartScreen pode avisar na primeira vez, porque o executável não tem assinatura digital. Clique em **Mais informações → Executar assim mesmo**.

## Como funciona

O Nivela não fala com a IA. A ponte é feita por arquivos de texto:

| Direção | Arquivo | Quando |
|---|---|---|
| tutor → app | `=== SESSAO TUTOR v1 ===` (JSON) | ao fim de cada dia (`parar`) |
| tutor → app | `=== ESTADO TUTOR … ===` | uma vez, para trazer o progresso que já existe |
| app → tutor | `=== ESTADO TUTOR … ===` | ao abrir um chat novo (`retomar:`) |

Exemplos em [`exemplos/`](exemplos/). Uso detalhado e regras de nível, revisão e prioridade em [LEIAME.md](LEIAME.md).

## Desenvolvimento

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
python -m pytest
python -m nivela
```

O código é organizado em camadas, e as regras ficam fora das telas:

```
src/nivela/
  domain/     regras puras (níveis, revisão, prioridade, progresso)
  formats/    leitura e escrita dos arquivos (sessão, estado, backup)
  repo/       SQL (sqlite3, sem ORM)
  services/   casos de uso (importar, painel, backup, atualização)
  ui/         telas PySide6
  db/         conexão e migrações numeradas
```

## Publicar uma versão

1. Escreva a seção da versão nova no `CHANGELOG.md` (ex.: `## v0.3.0 — 2026-12-20`).
2. Mude `__version__` em `src/nivela/__init__.py` e envie para a `main`.
3. O workflow **Release** percebe a versão nova, roda os testes, gera o ícone e os executáveis no Windows e publica a release com a tag `v0.3.0`. Os apps instalados recebem a atualização na próxima vez que abrirem.

Também dá para disparar o workflow manualmente, na aba **Actions → Release → Run workflow**.
