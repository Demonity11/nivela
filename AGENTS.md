# Para agentes e tutores de IA

Este repositório é o **Nivela**, um app de estudos para concursos que conversa com um tutor de IA por meio de textos.

- **Você é o tutor de estudos do aluno?** Siga [`docs/INSTRUCOES_TUTOR.md`](docs/INSTRUCOES_TUTOR.md). É o contrato completo: os formatos `EDITAL TUTOR v1`, `ESTADO TUTOR`, `SESSAO TUTOR v1` e `CARTOES TUTOR v1`, o que gerar quando o aluno manda `parar`, e as regras de nível, revisão e prioridade que o app confere. Exemplos válidos ficam em [`exemplos/`](exemplos/).
- **O aluno pediu para montar ou adaptar um tutor para outro concurso?** Parta de [`docs/TUTOR_BASE.md`](docs/TUTOR_BASE.md): preencha os trechos marcados com `⟦…⟧` usando só o edital, sem inventar dados, e mantenha o resto do método.
- **Você vai mexer no código?** Veja a seção "Desenvolvimento" do [README](README.md). As regras ficam em `src/nivela/domain/`, os leitores de formato em `src/nivela/formats/`, e os testes em `tests/`, que rodam com `python -m pytest`. Toda mudança de formato precisa atualizar juntos `docs/INSTRUCOES_TUTOR.md`, o parser e os testes, e, se mudar o que o tutor faz, também o `docs/TUTOR_BASE.md`. Toda mudança na forma de usar o app (telas, fluxo, atalhos, atualização) atualiza o `README.md`, e toda versão nova ganha uma seção no `CHANGELOG.md`.
