# AgentOps

AgentOps é uma aplicação CLI em Python para investigar problemas em aplicações Python a partir de arquivos `.log` e `.txt`.

O projeto pretende identificar erros explícitos, investigar causas possíveis, consultar localmente a documentação oficial do Python por RAG e gerar relatórios técnicos com evidências, hipóteses e recomendações. A investigação será somente de leitura: o AgentOps não deve alterar os arquivos analisados nem executar correções.

## Arquitetura prevista

O código será organizado em camadas, com um agente investigador e ferramentas especializadas. A stack aprovada inclui LlamaIndex, Gemini API, Rich, SQLite e um índice vetorial local para RAG.

## Estado do projeto

O projeto está em fase inicial. Configuração do ambiente, dependências e funcionalidades serão adicionadas em etapas próprias, conforme os requisitos aprovados.
