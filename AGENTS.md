# Instruções de desenvolvimento do AgentOps

## Contexto do projeto

AgentOps é uma aplicação CLI em Python para investigar problemas em aplicações Python a partir de arquivos `.log` e `.txt`. O sistema usa inteligência artificial para identificar erros explícitos, investigar causas possíveis, consultar a documentação oficial do Python por RAG e produzir relatórios técnicos com evidências, hipóteses e recomendações.

## Stack aprovada

- Python.
- LlamaIndex como framework de agentes.
- Gemini API como modelo de linguagem.
- Rich para apresentação no terminal.
- SQLite para histórico persistente.
- Índice vetorial local do LlamaIndex para RAG.

Não adicione tecnologias ou dependências sem justificativa. Explique a necessidade e considere o impacto antes de propor qualquer adição.

## Arquitetura aprovada

- Arquitetura modular em camadas.
- Um único agente investigador, equipado com ferramentas especializadas.
- Operações exclusivamente de leitura durante a investigação.
- Documentação oficial do Python armazenada localmente.
- Detecção automática da versão Python, sujeita à confirmação do usuário.
- Relatórios Markdown armazenados em `reports/`.
- Histórico persistente em SQLite.

Não altere decisões arquiteturais importantes sem apresentar alternativas e obter aprovação do usuário.

## Regras de desenvolvimento

1. Implemente somente requisitos definidos ou itens do backlog aprovados. Não invente escopo.
2. Mantenha o código modular, tipado, legível e testável.
3. Crie testes pertinentes para as funcionalidades implementadas e execute-os antes de considerar a tarefa concluída. Informe claramente testes não executados e limitações.
4. O agente nunca pode modificar arquivos investigados nem executar correções. Preserve o caráter somente de leitura.
5. Separe erros comprovados, causas prováveis e hipóteses; relacione conclusões às evidências disponíveis.
6. Explique decisões técnicas e conceitos relevantes de forma compreensível ao usuário.

## Processo de trabalho: Spec-Driven Development

Trabalhe em ciclos incrementais:

1. Consulte o cartão da tarefa no Trello, quando o MCP estiver disponível.
2. Analise requisitos, entregáveis, dependências e critérios de conclusão.
3. Elabore a especificação técnica.
4. Apresente dúvidas e decisões importantes ao usuário e aguarde aprovação quando necessária.
5. Implemente o escopo aprovado.
6. Execute os testes pertinentes.
7. Revise a implementação.
8. Atualize a documentação e o status da tarefa conforme o progresso real e as autorizações recebidas.

## Trello

O quadro do projeto se chama **AgentOps**. As tarefas seguem os identificadores `BO-01`, `BO-02`, `BO-03` e assim por diante.

Quando o MCP do Trello estiver disponível, consulte o cartão correspondente antes de iniciar uma tarefa. Confira sua descrição, entregáveis, dependências e critérios de conclusão; não preencha lacunas com requisitos inventados. Atualize o status somente quando autorizado e de acordo com o progresso real.
