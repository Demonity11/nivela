# Nivela

App desktop para Windows que organiza os estudos para concursos. Ele funciona junto com o tutor de IA, trocando arquivos: o app importa o arquivo de sessão de cada dia e gera o bloco de estado para colar num chat novo. Funciona 100% offline e não precisa de instalação.

## Instalar

Baixe a versão mais recente em https://github.com/Demonity11/nivela/releases/latest, extraia o `.zip` numa pasta sua (ex.: Documentos) e abra o `Nivela.exe`. Não precisa ter Python instalado.

Se o Windows SmartScreen avisar, clique em "Mais informações" e depois em "Executar assim mesmo". Isso acontece porque o .exe não tem assinatura digital.

## Atualizações

Ao abrir, o app procura versão nova no GitHub. Se houver, ele mostra as novidades e oferece "Atualizar agora". Nesse caso, ele faz backup dos dados, baixa e confere o arquivo, fecha e abre de novo já atualizado. Para desligar a busca, ou para procurar na hora, vá em Configurações → Atualizações.

Evite deixar o app em `C:\Arquivos de Programas`, porque lá ele não tem permissão para se atualizar.

## Gerar o executável na sua máquina (opcional)

Precisa do Python 3.12 ou mais novo. Dê dois cliques em `gerar_exe.bat`: ele cria o ambiente, instala as dependências, roda os testes e gera `dist\Nivela\Nivela.exe`.

## Onde ficam os dados

`%APPDATA%\Nivela\`

- `nivela.db`: o banco (SQLite)
- `backups\`: cópias automáticas, feitas ao abrir o app e antes de cada importação
- `logs\nivela.log`: registro de erros

A pasta de dados pode ser mudada em Configurações, por exemplo para uma pasta sincronizada com a nuvem.

## Primeiro uso

1. **Importar → Bloco de estado:** cole o bloco que o tutor gerou. O app cria o concurso, as disciplinas e os assuntos a partir dos códigos (LP1 vai para a disciplina LP).
2. **Concursos → Editar:** complete a data da prova, a meta e os critérios de desempate.
3. **Edital e conteúdo:** dê nome às disciplinas e informe o nº de questões de cada uma. Isso deixa a prioridade mais precisa.

## Dia a dia

- **Ctrl+I:** importar a sessão do dia (o .txt que o tutor gera ao `parar`). Antes de gravar, o app mostra a prévia e avisa quando o nível que o tutor deu não bate com as regras. Esses avisos não mudam nada sozinhos.
- **Ctrl+E:** bloco de estado. Clique em "Copiar bloco" e cole no chat novo com `retomar:`.
- **Ctrl+1 a Ctrl+3:** Início, Concursos, Edital e conteúdo.

## Arquivos de exemplo

A pasta `exemplos\` tem blocos de estado (`estado_ibge_real.txt` é um bloco real do tutor) e uma sessão para testar.

## Regras usadas

- **Níveis 0 a 4:** sobem um degrau por vez. O nível 3 exige ≥ 80% em lotes de 5 ou mais questões, em 2 sessões, sendo uma delas de revisão. O nível 4 exige 2 lotes com `"pegadinhas": true` e ≥ 85%. Acerto no chute não conta.
- **Falha em revisão:** acerto abaixo de 80% no nível 3 ou 4, ou abaixo de 50% no nível 2. Baixa 1 nível.
- **Revisão espaçada:** 5 dias nos níveis 1 e 2 e 7 dias nos níveis 3 e 4. Se o tutor agendou uma data, vale a data dele.
- **Prioridade:** (meta − nível) × questões estimadas. Nos empates, a disciplina de desempate do concurso vem primeiro, depois o assunto há mais tempo sem revisão.
- **Questões estimadas:** quando não são informadas, as questões da disciplina são divididas entre os assuntos, e os ★ contam em dobro.
