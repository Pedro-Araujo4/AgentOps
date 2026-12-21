# Documentação Python local

O corpus usa a distribuição oficial em texto simples da série Python 3.14.
O endereço de origem consta no manifesto de cada série.

- [Documentação oficial](https://docs.python.org/3.14/)
- [Página de downloads](https://docs.python.org/3.14/download.html)

O projeto preserva o ZIP original e o arquivo `manifest.json` em
`docs/python/3.14/`. O manifesto registra a série, os endereços, o nome do
diretório interno e o SHA-256 do arquivo. A série identifica a compatibilidade
documental. O hash identifica a cópia exata, pois o endereço da série pode mudar
quando a documentação recebe revisões.

Na raiz do projeto, execute

```sh
python scripts/prepare_python_docs.py
```

O comando confere o hash e extrai os textos para `docs/python/3.14/extracted/`.
A pasta gerada é ignorada pelo Git. Uma nova execução verifica a extração
existente. Se ela tiver sido alterada, remova apenas a pasta gerada e execute
novamente. O ZIP e o manifesto devem ser preservados.

Se o ZIP estiver ausente, tente recuperá-lo do endereço registrado com

```sh
python scripts/prepare_python_docs.py --download
```

O download só é aceito quando o hash coincide. Se a origem já tiver mudado,
recupere o ZIP correspondente pelo histórico do Git.

## Atualização

A atualização é manual. Baixe a distribuição oficial da série desejada,
confira sua origem e licença e revise os textos alterados. Para uma revisão da
série 3.14, substitua o ZIP e atualize o hash no manifesto na mesma alteração.
Remova a pasta `extracted` gerada e execute a preparação e os testes.
Uma mudança de série exige revisar a compatibilidade e adaptar o preparador.

Os arquivos `copyright.txt` e `license.txt` são preservados na distribuição.
## Índice vetorial

O índice lê os textos diretamente do ZIP após verificar seu SHA-256. Os arquivos
de licença e copyright não entram no índice. Cada trecho preserva o caminho,
a versão e a URL da documentação. A extração não é necessária para indexar.

O índice é salvo em `data/indexes/python/3.14/` e pode ser reconstruído a partir
do ZIP e da configuração. Ele é ignorado pelo Git. O manifesto do índice registra
o hash do corpus, o modelo e os parâmetros de divisão.

A atualização da documentação exige reconstruir o índice. A consulta dos trechos
é feita por `PythonDocumentationQuery`, que carrega o índice existente e
recupera até quatro trechos por padrão. Cada resultado inclui texto, caminho,
URL oficial e versão. A consulta usa o mesmo modelo de embeddings da indexação
e pode acessar o Gemini para representar a pergunta. Consulte o README da raiz
para um exemplo de uso com o agente.
