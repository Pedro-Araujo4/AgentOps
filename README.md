# AgentOps

AgentOps é uma aplicação CLI em Python para investigar problemas em aplicações Python a partir de arquivos `.log` e `.txt`.

O projeto pretende identificar erros explícitos, investigar causas possíveis, consultar localmente a documentação oficial do Python por RAG e gerar relatórios técnicos com evidências, hipóteses e recomendações. A investigação será somente de leitura: o AgentOps não deve alterar os arquivos analisados nem executar correções.

## Arquitetura prevista

O código será organizado em camadas, com um agente investigador e ferramentas especializadas. A stack aprovada inclui LlamaIndex, Gemini API, Rich, SQLite e um índice vetorial local para RAG.

## Estado do projeto

A interface de terminal permite investigar arquivos, consultar informações e acessar o histórico local.

## Interface de terminal

Após instalar o pacote com `python -m pip install -e .`, execute na raiz do projeto:

```powershell
agentops
agentops arquivo .\app.log
agentops investigar .\app.log
agentops investigar .\app.log --python-version 3.14
agentops historico
agentops pesquisar app
```

Também é possível usar `python -m agentops` no lugar de `agentops`.
O menu solicita a confirmação da versão Python detectada no log. A opção
`--python-version` informa a versão já confirmada. Sem terminal interativo,
informe essa opção para usar a documentação. Apenas a versão 3.14 possui índice
local previsto. Se o índice estiver indisponível, a investigação continua com
um aviso. Para preparar o índice, consulte a seção de indexação abaixo.

O histórico é gravado em `data/agentops.db`. Use
`agentops --database caminho.db historico` para selecionar outro banco. Os relatórios ficam em `reports/`.
Uma execução concluída registra o resultado e o caminho do relatório no histórico.
Se o fluxo falhar, o serviço tenta salvar um relatório com o motivo e um registro
com status `failed`. Se o relatório não puder ser salvo, o registro pode ficar
sem caminho. Se o histórico falhar após salvar o relatório, a CLI informa seu
caminho e exibe um aviso. Cancelamentos não são registrados como falhas.
Consultar arquivos, histórico e pesquisa não exige a chave Gemini. A investigação
usa a API e pode consumir cota. O arquivo de origem é somente lido.

## Banco local e evolução do esquema

O histórico usa SQLite, sem serviço externo. A inicialização é feita por
`agentops.infrastructure.database.initialize_database(caminho)`; o diretório
pai é criado quando necessário. A função pode ser chamada repetidamente e
cria as tabelas `investigations` e `schema_version` caso ainda não existam.

`investigations` armazena os campos básicos do histórico: identificador,
caminho do arquivo de origem, data de criação, status, resultado estruturado
em JSON e caminho opcional do relatório. `InvestigationRepository` permite
recuperar um registro pelo identificador, listar o histórico do mais recente
para o mais antigo e pesquisar por trecho do identificador ou caminho do
arquivo, sem diferenciar maiúsculas de minúsculas. Cada consulta abre uma
conexão ao arquivo SQLite, então o histórico permanece disponível entre
execuções da aplicação.

A tabela `schema_version` registra a versão inteira do esquema. Alterações
futuras devem ser implementadas como migrações incrementais, cada uma
executada em transação e registrada nessa tabela; não se deve recriar nem
apagar o banco para atualizar o esquema. A versão inicial é 1.

## Ambiente de desenvolvimento

Use Python 3.14. A configuração foi verificada com Python 3.14.3. As dependências estão declaradas no `pyproject.toml`.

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

## Instalação das dependências

Com o ambiente virtual ativo na raiz do repositório, instale o AgentOps e suas dependências:

```sh
python -m pip install -e .
```

O modo editável instala o pacote a partir do código em `src/agentops` e disponibiliza o comando `agentops`.

## Chave da API Gemini

Copie `.env.example` para `.env` e preencha `GOOGLE_API_KEY` com uma chave criada no Google AI Studio. No PowerShell:

```powershell
Copy-Item .env.example .env
```

No Linux ou macOS:

```sh
cp .env.example .env
```

O `.env` é ignorado pelo Git. Nunca coloque a chave real em `.env.example`, no README ou em arquivos versionados. A aplicação carrega e valida essa configuração por `agentops.application.config.load_settings`. Uma variável `GOOGLE_API_KEY` definida no ambiente do processo tem precedência sobre o valor de `.env`. Se a chave estiver ausente ou vazia, o carregamento falha com uma mensagem que identifica a configuração sem revelar seu conteúdo.

## Integração Gemini

`GEMINI_MODEL` seleciona o modelo usado pelo adaptador `GoogleGenAI` do
LlamaIndex. O padrão é `gemini-3.5-flash-lite`. A variável do processo tem
precedência sobre o arquivo `.env`. A disponibilidade depende da conta e do serviço.

Para verificar a comunicação, com o pacote instalado e a chave configurada, execute
`python scripts/check_gemini.py` na raiz do projeto. O comando consulta os dados
do modelo e envia uma mensagem fixa curta ao Gemini. A chamada pode consumir
cota da conta. O script informa sucesso ou falha sem imprimir a chave ou a resposta.

O cliente limita o tempo de espera e desativa novas tentativas automáticas.
Falhas de acesso, modelo indisponível, limite de uso e indisponibilidade do
serviço recebem mensagens próprias quando identificadas pela API. Os testes locais
podem ser executados com `python -m unittest discover -s tests -v` e usam respostas
simuladas para a integração.

## Agente investigador

`LlamaInvestigator` recebe o texto de um log já carregado e usa um único
`FunctionAgent` do LlamaIndex com o Gemini configurado. A chamada
`await investigator.investigate(contexto)` retorna um `InvestigationResult`
com fatos, causas prováveis e hipóteses. Cada fato inclui o número da linha
(começando em 1) e um trecho literal do log. O código valida essa referência
antes de aceitar o resultado. A correspondência do trecho não comprova que
a interpretação do modelo esteja correta.

O agente recebe ferramentas para consultar até 100 linhas do log carregado,
analisar erros com o analisador determinístico e solicitar trechos da documentação
Python. As linhas começam em 1. As ferramentas não recebem caminhos de arquivos
e não oferecem escrita ou execução de comandos.

`LlamaInvestigator` aceita opcionalmente um provedor que implemente
`DocumentationQuery`. Cada trecho recuperado contém texto, fonte, URL oficial
e versão Python. Sem
provedor, a consulta retorna `unavailable`; falhas comunicadas pelo provedor
retornam `error`. A recuperação pelo índice local está disponível por
`PythonDocumentationQuery`.

## Documentação Python local

A BO-14 preserva a distribuição oficial em texto da série Python 3.14 em
`docs/python/3.14/`. Para verificar e extrair o corpus, execute
`python scripts/prepare_python_docs.py`. A origem, o hash e a política de
atualização estão descritos em [docs/python/README.md](docs/python/README.md).

O contexto é enviado ao Gemini durante a investigação, o que pode consumir
cota da API.
Respostas inválidas ou falhas de execução geram `InvestigationError`.

Exemplo de uso em código Python, com a configuração Gemini disponível
no ambiente ou no arquivo `.env`.

```python
import asyncio

from agentops.application.config import load_settings
from agentops.infrastructure.llama_investigator import LlamaInvestigator

investigator = LlamaInvestigator(load_settings())
result = asyncio.run(investigator.investigate("ERROR: FileNotFoundError: config.json"))
print(result)
```

Os testes do agente usam respostas simuladas e podem ser executados com
`python -m unittest discover -s tests -p "test_investigator.py" -v`.

## Indexação da documentação Python

Com as dependências instaladas e `GOOGLE_API_KEY` configurada, execute na raiz
do projeto

```powershell
python scripts/build_python_index.py
```

O comando verifica o ZIP da BO-14 e grava o índice em
`data/indexes/python/3.14/`. A geração envia os trechos da documentação pública
ao Gemini para produzir embeddings e pode consumir cota da API. O índice fica
em disco e é ignorado pelo Git. Uma execução com a mesma configuração reutiliza
o índice salvo.

Para reconstruir explicitamente, execute

```powershell
python scripts/build_python_index.py --rebuild
```

O índice anterior é preservado enquanto o novo é criado. Se a configuração ou o
corpus mudar, o comando solicita a reconstrução. O modelo de embeddings usado é
`gemini-embedding-001`. A divisão usa aproximadamente 384 palavras por trecho,
com sobreposição de 48 palavras. Esses valores não representam tokens do Gemini.

Os testes locais não acessam a API e usam embeddings simulados

```powershell
python -m unittest discover -s tests -p "test_python_*.py" -v
```

## Consulta à documentação Python

Após criar o índice, forneça o recuperador ao agente em código Python.

```python
from pathlib import Path

from agentops.application.config import load_settings
from agentops.infrastructure.llama_investigator import LlamaInvestigator
from agentops.infrastructure.python_documentation import PythonDocumentationQuery
from agentops.infrastructure.python_index import (
    DEFAULT_EMBEDDING_MODEL,
    create_gemini_embedding,
)

settings = load_settings()
model = create_gemini_embedding(settings.google_api_key)
documentation = PythonDocumentationQuery(
    Path("data/indexes/python/3.14"),
    model,
    model_name=DEFAULT_EMBEDDING_MODEL,
    top_k=4,
)
excerpts = documentation.query("What is FileNotFoundError?")
investigator = LlamaInvestigator(settings, documentation=documentation)
```

O índice deve ter sido criado com o mesmo modelo de embeddings. A consulta
gera uma representação numérica da pergunta pelo Gemini e pode consumir cota.
O recuperador lê o índice existente e retorna até `top_k` trechos ordenados
por similaridade. A similaridade indica proximidade entre textos e não comprova
uma causa da investigação. Um índice ausente ou incompatível gera
`DocumentationQueryError` ao criar o provedor.

Os testes de recuperação usam um índice temporário e embeddings determinísticos
sem acessar o Gemini. Execute
`python -m unittest discover -s tests -p "test_python_documentation.py" -v`.

## Fluxo de investigação

`InvestigationWorkflow` coordena a leitura do arquivo, a análise de erros,
a consulta documental e a investigação pelo agente. O método `run` é assíncrono
e retorna um `WorkflowResult` com o caminho de origem, a análise, a resposta do
agente, os trechos documentais e os avisos. O arquivo de origem é aberto apenas
para leitura.

O chamador fornece um investigador e, opcionalmente, um provedor documental
configurado para a versão de Python escolhida. O fluxo consulta a documentação
usando os tipos de exceção e as mensagens de erro reconhecidos. Se nenhuma
mensagem for reconhecida, o agente ainda investiga o log. Falhas do provedor
geram avisos e a investigação continua. Erros de leitura ou do agente são
propagados ao chamador. Um log vazio é rejeitado.

Com os objetos `investigator` e `documentation` configurados conforme os exemplos
anteriores, a execução pode ser feita assim.

```python
import asyncio
from pathlib import Path

from agentops.application.investigation_workflow import InvestigationWorkflow

workflow = InvestigationWorkflow(investigator, documentation)
result = asyncio.run(workflow.run(Path("application.log")))
print(result.investigation)
print(result.warnings)
```

A recuperação pode consumir cota da API de embeddings e o agente envia o log
ao Gemini. Os testes do fluxo usam componentes simulados e não precisam de
chave ou acesso à rede.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_investigation_workflow.py" -v
```

## Contrato do relatório

`InvestigationReport` representa os dados que serão usados para gerar o
relatório. A versão 1 inclui o caminho de origem, erros confirmados pelo
analisador, observações do agente, causas prováveis, hipóteses, recomendações,
fontes e limitações. Erros e observações exigem trechos do log com linhas
numeradas a partir de 1. As explicações podem incluir referências de linha
quando disponíveis. As referências documentais fornecem contexto e não
comprovam uma causa. As recomendações podem ficar vazias, pois o agente atual
não as produz.

```python
from agentops.application.report_builder import build_report
from agentops.domain.report import InvestigationReport

# workflow_result é o resultado retornado por InvestigationWorkflow.run.
report = build_report(workflow_result)
data = report.to_dict()
restored = InvestigationReport.from_dict(data)
# Quando o texto original estiver disponível, confira os trechos e as linhas.
restored.validate_evidence(log_text)
```

O conversor usa os dados já coletados. Tracebacks incompletos são registrados
como limitações. A validação estrutural verifica os campos e a versão. A
verificação contra o texto confirma a correspondência dos trechos e os limites
das linhas, sem comprovar a interpretação de uma causa.

Para executar os testes do contrato no Windows

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_report.py" -v
```

## Relatórios Markdown

`render_markdown` transforma um `InvestigationReport` em texto. Para salvar o
arquivo, use `save_markdown_report`, que cria `reports/` quando necessário e
retorna o caminho do arquivo. Um diretório alternativo pode ser informado.
Os nomes incluem data UTC e UUID. A gravação usa criação exclusiva para evitar
sobrescrever arquivos existentes. Erros de acesso são propagados ao chamador.

```python
from agentops.application.report_builder import build_report
from agentops.infrastructure.report_writer import save_markdown_report

report = build_report(workflow_result)
path = save_markdown_report(report)
```

O relatório inclui as seções do contrato e os trechos de evidência. Quando
não há recomendações, o documento informa que nenhuma está disponível.
