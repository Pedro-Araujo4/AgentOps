# AgentOps

AgentOps é uma aplicação CLI em Python para investigar problemas em aplicações Python a partir de arquivos `.log` e `.txt`.

O projeto pretende identificar erros explícitos, investigar causas possíveis, consultar localmente a documentação oficial do Python por RAG e gerar relatórios técnicos com evidências, hipóteses e recomendações. A investigação será somente de leitura: o AgentOps não deve alterar os arquivos analisados nem executar correções.

## Arquitetura prevista

O código será organizado em camadas, com um agente investigador e ferramentas especializadas. A stack aprovada inclui LlamaIndex, Gemini API, Rich, SQLite e um índice vetorial local para RAG.

## Estado do projeto

O projeto está em fase inicial. Configuração do ambiente, dependências e funcionalidades serão adicionadas em etapas próprias, conforme os requisitos aprovados.

## Ambiente de desenvolvimento

Use Python 3.14. A configuração foi verificada com Python 3.14.3. O projeto ainda não possui dependências de aplicação nem um comando executável; esses itens serão definidos nas tarefas correspondentes.

### Windows (PowerShell)

Confirme que Python 3.14 está disponível pelo Python Launcher e crie o ambiente virtual:

```powershell
py -3.14 --version
py -3.14 -m venv .venv
```

Ative e confira o ambiente:

```powershell
.\.venv\Scripts\Activate.ps1
python --version
python -m pip --version
```

Para sair do ambiente, execute `deactivate`. Se a política do PowerShell impedir a ativação, use diretamente `& .\.venv\Scripts\python.exe --version` para conferir o Python do ambiente; não é necessário alterar a política de execução.

### Linux e macOS

Confirme que Python 3.14 está disponível e crie o ambiente virtual:

```sh
python3.14 --version
python3.14 -m venv .venv
```

Ative e confira o ambiente:

```sh
source .venv/bin/activate
python --version
python -m pip --version
```

Para sair do ambiente, execute `deactivate`.
