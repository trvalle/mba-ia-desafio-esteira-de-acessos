# Esteira de acessos da Nimbus

## Arquitetura

API Python com Google ADK **2.16.0**, FastAPI, Gemini e persistência SQLite. O texto do RH vira um pedido estruturado; o diretório confirma sua validade; a política em código determina os acessos. Os serviços externos são tratados como sistemas independentes, sem importar o pacote `nimbus` na solução ou ler diretamente seu diretório.

```mermaid
flowchart TD
    Inicio --> Interpretar
    Interpretar -->|dado ausente ou inválido| PerguntarRH
    PerguntarRH -->|RequestInput / resposta| Interpretar
    Interpretar -->|admissão válida| Planejar
    Planejar --> Email
    Planejar --> GitHub
    Planejar --> Chat
    Planejar --> Nuvem
    Planejar --> Aprovar
    Aprovar -->|RequestInput / decisão| Sensiveis
    Email --> JuntarAdmissao
    GitHub --> JuntarAdmissao
    Chat --> JuntarAdmissao
    Nuvem --> JuntarAdmissao
    Sensiveis --> JuntarAdmissao
    JuntarAdmissao --> Concluir
    Interpretar -->|desligamento válido| RevogarEmQuatroRamos
    RevogarEmQuatroRamos --> JuntarDesligamento
    JuntarDesligamento --> Concluir
```

O grafo está em [`construir_workflow`](esteira/workflow.py). `interpretar` usa [`Interpretador.extrair`](esteira/interpretacao.py): um `LlmAgent`, executado com `App` e `Runner`, produz `PedidoExtraido` por `output_schema` Pydantic. O contexto contém os valores anteriores e o catálogo obtido por MCP. A instrução normaliza equivalências como “engenheira de software plena”, preserva valores ausentes como `null` e não escolhe permissões. Não há extrator regex nem modelo simulado como fallback de produção.

[`Diretorio`](esteira/interpretacao.py) chama `listar_times`, `listar_cargos`, `consultar_time` e, em desligamentos, `consultar_colaborador`, por `ClientSession` e transporte Streamable HTTP. `validar` confere time, cargo e nível em código; o desligamento usa o nome e e-mail retornados pelo diretório. A admissão calcula o e-mail a partir do primeiro nome e último sobrenome, sem acentos. Erros levam ao nó `perguntar`, antes de qualquer acesso.

`planejar` aplica a política. Os quatro nós `criar_*` provisionam acessos comuns em paralelo com o nó `aprovar`. A aprovação usa o gestor retornado por MCP. Sem sensíveis, esse ramo segue automaticamente; com sensíveis, devolve `RequestInput`. A recusa segue para a junção sem criar esses recursos. A aprovação cria os sensíveis com `asyncio.gather`. `JoinNode` só libera `concluir` quando todos os ramos terminam. O desligamento possui quatro nós `revogar_*` e sua própria junção.

[`criar_app`](esteira/api.py) mantém os eventos e checkpoints do ADK em `sessoes.sqlite3`, por `SqliteSessionService`. [`Repositorio`](esteira/persistencia.py) mantém a representação pública do pedido e a trilha em `pedidos.sqlite3`. Ambos ficam em `ESTEIRA_DATA_DIR`. Cada pendência possui UUID; a resposta deve apontar esse UUID. Depois de consumida, nova resposta recebe 409.

**Integração e particularidades do ADK 2.16.0.** A API retoma a pausa enviando uma `types.FunctionResponse` com `name="adk_request_input"`, `id` igual ao `interrupt_id` e `response` contendo o objeto do RH ou gestor. É o protocolo do [`RequestInput` no código oficial](https://github.com/google/adk-python/blob/v2.16.0/src/google/adk/events/request_input.py), usado sem importar constantes privadas. A API consome o iterador de `runner.run_async` até o fim: uma pausa interrompe apenas seu ramo, e os irmãos precisam terminar antes de devolver a resposta HTTP. O [`AuditoriaPlugin`](esteira/workflow.py) usa `event.node_info` para identificar nós. A saída do `LlmAgent` é capturada e auditada explicitamente em `Interpretador.extrair`, pois não pode ser inferida apenas da saída de nós observada pelo plugin. A documentação oficial de [plugins](https://adk.dev/plugins/) e o [exemplo de RequestInput](https://github.com/google/adk-python/tree/main/contributing/samples/workflows/request_input) complementam a implementação; o código instalado e fixado em 2.16.0 é a referência de compatibilidade.

## Garantias

| Garantia | Onde está implementada | Como é preservada |
| --- | --- | --- |
| 1. A política decide os acessos | [`politica.calcular`](esteira/politica.py), nó `planejar` em [`workflow.py`](esteira/workflow.py) | Soma `todos`, `por_time` e `por_nivel` de `dados/politica.json`, deduplica recursos e classifica os sensíveis. Nenhuma lista de permissões produzida pelo modelo é utilizada. |
| 2. Sensíveis dependem do gestor | Nós `aprovar` e `sensiveis` em [`workflow.py`](esteira/workflow.py); `responder` em [`api.py`](esteira/api.py) | Apenas o booleano `aprovado: true` libera sensíveis. Gestor e recursos estão na pendência. Checkpoints e projeção SQLite permitem reinício durante a espera; recusa termina sem erro e mantém os comuns. |
| 3. Sem efeitos duplicados | [`ClienteSistemas.provisionar`, `_presentes`, `_chamar`](esteira/sistemas.py) | Consulta antes da escrita e de cada repetição. E-mail aceita conflito de existência; GitHub usa PUT; chat tem chave estável por pedido/pessoa/canal; nuvem reconcilia atribuições antes de repetir, inclusive após 504 que gravou. Não cria duplicado para limpar depois. |
| 4. Quatro sistemas em paralelo | Tuplas `criadores`/`revogadores`, arestas paralelas e `JoinNode` em [`workflow.py`](esteira/workflow.py) | Ramos independentes executam concorrentemente, e a conclusão depende da junção. Sensíveis aprovados também usam `asyncio.gather`. |
| 5. Desligamento sem sobras | [`ClienteSistemas.revogar`](esteira/sistemas.py), [`recursos_desligamento`](esteira/politica.py) | Remove a conta e todos os vínculos da pessoa nos times/canais previstos na política; nuvem enumera todas as atribuições daquele e-mail. Reconsulta após falha e revoga apenas a identidade confirmada pelo MCP. |

A trilha de [`Repositorio.auditar`](esteira/persistencia.py) registra horário, etapa e detalhe: texto inicial, extração, consultas MCP, perguntas e respostas, política aplicada, decisão do gestor, chamadas HTTP com resultado, eventos do workflow e conclusão. `GET /pedidos/{id}/trilha` devolve os registros ordenados, inclusive após reinício. O servidor MCP também registra consultas em `var/diretorio-consultas.log`.

As retentativas dos sistemas usam espera exponencial limitada a cinco segundos entre tentativas, sem limite de tentativas para falhas transitórias. Se um sistema permanecer indisponível, a requisição HTTP continuará esperando. Leituras de resposta não têm timeout para evitar repetir uma escrita ainda em andamento no servidor, especialmente na nuvem, que não oferece chave idempotente. Essa escolha atende aos simuladores e não equivale a uma solução universal de exatamente uma vez diante de perda arbitrária de conexão. Erros permanentes e falhas de interpretação terminam como `falhou`, com erro sanitizado na trilha; não há repetição infinita de chamadas ao Gemini nem troca automática para outro modelo.

O escopo de reinício garantido é a espera de resposta humana, conforme o enunciado. Reinício durante provisionamento, múltiplos processos de API, autenticação, mudanças de perfil e readmissões estão fora do escopo. A API usa uma trava por processo para serializar pedidos. Não apague os bancos SQLite ao reiniciar uma pendência.

**Evidência da validação.** A rodada real com **Gemini 3.5 Flash-Lite**, no projeto gratuito, aprovou os **12 passos do avaliador** com API em **localhost:8000**, MCP e Nimbus reais. Os **10 verificadores retornaram 0**; foram conferidos campos extraídos, dados faltantes/inválidos, aprovação e recusa, reinício com pedido e trilha preservados, replay 409, paralelismo, falhas após gravação, ausência de duplicados e desligamento sem afetar terceiros. A evidência completa está em [`docs/evidencias/fluxo-real.json`](docs/evidencias/fluxo-real.json), vinculada ao commit validado. A execução usou um clone público em contêiner isolado, sem publicar portas no computador; Docker é infraestrutura da auditoria, não pré-requisito da aplicação.

Os testes em [`tests/`](tests/) complementam essa rodada com modelos controlados e capturam também o JSON HTTP serializado pelo SDK. Não são apresentados como compreensão linguística real. O [estado da entrega](docs/estado.md), a [matriz de requisitos](docs/requisitos.md) e a [revisão independente](docs/auditoria-revisita.md) detalham resultados e limites. O [relatório didático](docs/relatorio-final.html) é material complementar. Os resultados comprovam os cenários executados; a avaliação acadêmica permanece a cargo do professor.

## Como rodar

Pré-requisitos: Python **3.12+**, [uv](https://docs.astral.sh/uv/), chave do Google AI Studio e portas 8000, 8100 e 8765 livres. Execute os comandos na raiz do repositório. `pyproject.toml` fixa `google-adk==2.16.0`; `uv.lock` registra a resolução das dependências.

```powershell
uv sync
Copy-Item .env.example .env
```

No Linux/macOS, use `cp .env.example .env`. Preencha `GOOGLE_API_KEY` localmente. `.env` não deve ser versionado. Quando uv estiver instalado como módulo Python, `python -m uv` pode substituir `uv` em cada comando.

| Variável | Valor de referência | Finalidade |
| --- | --- | --- |
| `GOOGLE_API_KEY` | preencher apenas no `.env` | Chave do Google AI Studio. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Modelo Gemini para extração. |
| `DIRETORIO_URL` | `http://localhost:8765/mcp` | Diretório MCP somente leitura. |
| `SISTEMAS_URL` | `http://localhost:8100` | Sistemas simulados. |
| `ESTEIRA_PORT` | `8000` | Porta da API; neste ambiente foi solicitado usar `8088`. |
| `ESTEIRA_DATA_DIR` | `var/esteira` | Bancos de pedidos, auditoria e sessões ADK. |

**Uso somente da cota gratuita.** O padrão `gemini-3.5-flash-lite` consta na [tabela oficial com faixa gratuita](https://ai.google.dev/gemini-api/docs/pricing). Antes de testar, confira no Google AI Studio os [limites ativos do projeto](https://ai.google.dev/gemini-api/docs/rate-limits). A disponibilidade e a cota dependem do projeto; selecionar esse nome no código não impõe um teto financeiro a uma conta com cobrança habilitada. Use um projeto na faixa gratuita e não habilite cobrança para este desafio. A aplicação não altera faturamento, não adquire créditos e não faz fallback pago. A rodada registrada usou o projeto gratuito confirmado pelo usuário; o professor deve fornecer sua própria chave e conferir a cota disponível.

Abra três terminais, mantendo os serviços ativos:

```powershell
# Terminal 1: sistemas em http://localhost:8100
uv run nimbus-sistemas
```

```powershell
# Terminal 2: diretório em http://localhost:8765/mcp
uv run nimbus-diretorio
```

```powershell
# Terminal 3: API em http://localhost:8000
uv run esteira-api
```

A documentação interativa da API está em [localhost:8000/docs](http://localhost:8000/docs). Todas as rotas usam JSON; abrir/responder devolve os cinco campos `pedido_id`, `situacao`, `pendencia`, `pedido` e `acessos`.

| Operação | Rota | Corpo / resultado |
| --- | --- | --- |
| Abrir | `POST /pedidos` | `{"texto":"Admissão da Carla Mendes, engenheira de software plena no time de Risco"}` → 201. |
| Consultar | `GET /pedidos/{pedido_id}` | 200, estado atual. |
| Responder RH | `POST /pedidos/{pedido_id}/respostas` | `{"pendencia_id":"UUID","resposta":{"texto":"É do time de Dados"}}` → 200. |
| Responder gestor | Mesma rota de respostas | `{"pendencia_id":"UUID","resposta":{"aprovado":true}}` → 200; `false` recusa. |
| Auditar | `GET /pedidos/{pedido_id}/trilha` | 200, lista cronológica. |

Pedido inexistente retorna 404; pendência inexistente ou já consumida retorna 409. Corpos inválidos recebem 422. `situacao` é `aguardando_resposta`, `concluido` ou `falhou`; `pendencia` é nula quando não há espera. Falhas da execução são consultáveis na trilha.

Para conferir acessos com o verificador original:

```powershell
uv run nimbus-verificar --pessoa carla.mendes@nimbus.dev --time risco --cargo engenheiro-de-software --nivel pleno
uv run nimbus-verificar --pessoa marcos.vieira@nimbus.dev --desligado
```

Para validar a solução sem Gemini:

```powershell
uv run pytest -q
uv run ruff check esteira tests
```

A pasta `testes/` pertence ao repositório base; `tests/` contém os testes adicionados. Os diretórios `dados/`, `nimbus/` e `testes/` devem permanecer idênticos ao upstream. O roteiro de integração real, quando executado, deve separar claramente resultados com extrator controlado dos resultados com Gemini e registrar estado final, sobreposição temporal, duplicados e trilha em `docs/evidencias/`. Não rode cenários que chamem o modelo enquanto a chave e a cota gratuita não estiverem prontas.

O roteiro integral, que consome a cota do modelo configurado, inicia e encerra apenas seus próprios processos e reinicia a API na aprovação do Tiago:

```powershell
uv run python scripts/validar_fluxo.py
```

Para exercitar os serviços reais com respostas de modelo controladas exclusivamente no teste (não comprova Gemini), mantenha Nimbus e MCP ativos e execute:

```powershell
$env:NIMBUS_INTEGRACAO = "1"
uv run pytest tests/test_integracao.py tests/test_falhas_revisita.py -q
Remove-Item Env:NIMBUS_INTEGRACAO
```

No Linux/macOS: `NIMBUS_INTEGRACAO=1 uv run pytest tests/test_integracao.py tests/test_falhas_revisita.py -q`. Os cenários de integração restauram o estado dos simuladores; execute-os somente no ambiente de teste. Encerre os serviços com Ctrl+C em cada terminal. No Windows, encerre os processos antes de mudar dependências ou executar uma sincronização que reinstale o pacote, para evitar executáveis bloqueados.

O ADK foi atualizado de 2.2.0 para **2.16.0** durante a auditoria: a versão inicial limitava OpenTelemetry a versões afetadas por avisos conhecidos. O lock atual também atualiza certifi e PyJWT. As evidências de dependências e dos testes finais estão em `docs/evidencias/`; histórico de falhas anteriores não é apresentado como aprovação.

A validação real identificou duas particularidades adicionais. O `response_schema` enviado pelo ADK/SDK à Developer API rejeitava `additionalProperties`; `PedidoExtraido` omite essa propriedade somente do schema transmitido e mantém `extra="forbid"` na validação local. Um teste captura o JSON HTTP serializado pelo SDK e outro confirma a rejeição de campos extras. O modelo `gemini-2.5-flash-lite` retornou 404 para esta chave de usuário novo; o padrão foi atualizado explicitamente para `gemini-3.5-flash-lite`, recomendado pela resposta da API e disponível na faixa gratuita. Não existe troca automática de modelo na aplicação.

**Porta local solicitada: 8088.** Como a porta 8000 deste computador pertence a outro projeto, configure `ESTEIRA_PORT=8088` no `.env` ou execute `$env:ESTEIRA_PORT="8088"; uv run esteira-api`. A API fica em http://localhost:8088. Para o roteiro local use `uv run python scripts/validar_fluxo.py --porta 8088`. A configuração de entrega mantém 8000 por padrão, conforme o enunciado. A evidência na porta alternativa não é apresentada como execução da configuração padrão do professor.


O teste adicional `tests/test_reinicio_http.py` inicia e encerra seus próprios serviços. Execute-o separadamente, com as portas 8100, 8765 e 8088 livres, usando `NIMBUS_INTEGRACAO=1`. Não rode as integrações em paralelo, pois elas restauram os mesmos simuladores. O smoke de porta padrão em ambiente Linux isolado está em `scripts/validar_porta_padrao.py`; ele exige `.env` sem chave e não chama o Gemini.
