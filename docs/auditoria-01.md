# Auditoria 01 — revisão de aceite

Data: 7 de dezembro de 2026. Referência Git observada: `9acdff9c08c2ad96c88c8c4a427e42e9c7823b4e`, com implementação ainda no diretório de trabalho. O projeto estava sendo modificado por outros agentes durante esta revisão; este documento registra um retrato, não uma certificação do commit final.

## Parecer

A arquitetura e os testes locais examinados dão suporte às cinco garantias dentro do escopo dos simuladores. Não encontrei um defeito funcional reproduzido na API, no workflow ou na persistência que, por si só, reprove os cenários obrigatórios. **Ainda não é possível declarar a entrega integralmente aprovada:** faltam a execução real com Gemini, a confirmação de instalação em clone limpo e a publicação das alterações na `main` do fork público. São pendências de comprovação/entrega, não falhas demonstradas do modelo ou do código.

## Independência e escopo

A revisão concentrou-se em `esteira/api.py`, `workflow.py`, `interpretacao.py` e `persistencia.py`, produzidos por outros agentes. Este auditor escreveu anteriormente `politica.py`, `sistemas.py` e `scripts/validar_fluxo.py`; a revisão desses três arquivos é autorrevisão e não deve ser apresentada como totalmente independente. Foram relidos os critérios do enunciado anexado e confrontados com `docs/requisitos.md`, código, testes, configuração e README disponível.

Não alterei a implementação nesta auditoria. Não chamei endpoints administrativos, não reiniciei os serviços em uso e não consumi Gemini. A ausência de `.env` foi conferida sem ler ou expor credenciais. O teste de integração destrutivo estava a cargo de outra execução e não foi iniciado por este auditor.

## Achados priorizados

| Prioridade | Achado e evidência | Consequência / ação necessária |
| --- | --- | --- |
| P1 — entrega | `git rev-parse HEAD` ainda apontava para o commit base, enquanto `git status --short` mostrava implementação, testes e documentos não commitados. A branch era `main`; o remoto configurado apontava para `trvalle/mba-ia-desafio-esteira-de-acessos`. | Um clone do commit observado não recebe a solução. Concluir revisão, commit/push e confirmar o conteúdo e a visibilidade pública do fork. A configuração do remoto sozinha não prova publicação. |
| P1 — validação pendente | `.env` inexistente; testes examinados usam `ModeloOffline`, `ExtratorTeste` ou `ModeloControlado`. | A compreensão de português e a compatibilidade com o modelo Gemini escolhido não estão comprovadas. Executar os 12 passos reais com chave/cota autorizadas, incluindo interrupção e novo processo de API na espera de Tiago, e arquivar a evidência. Não substituir essa execução pelos testes controlados. |
| P2 — lacuna de evidência | `scripts/validar_fluxo.py`, método `passo2`, aceita qualquer par de sistemas com intervalos sobrepostos. | Um cenário em que somente dois sistemas se sobrepõem também passaria. Exigir que os pares comprovados contemplem os quatro sistemas, como já faz `tests/test_integracao.py`. Trata-se de limitação do verificador; o workflow efetivamente declara quatro ramos paralelos. |
| P2 — execução limpa pendente | A revisão utilizou o ambiente virtual existente, não um clone limpo com instalação nova. | A versão ADK fixada e o empacotamento estão declarados, mas não bastam para afirmar que `uv sync` em clone limpo foi validado por esta auditoria. Registrar essa execução antes de encerrar C01/C02. |
| P3 — descoberta de testes | `pyproject.toml` mantém `testpaths = ["testes"]`. | `pytest` sem caminhos executa apenas a suíte original. Os comandos explícitos do README/AGENTS mitigam isso; considerar incluir também `tests` no padrão para reduzir falsa sensação de cobertura. Não é descumprimento isolado do enunciado. |

Um defeito no teste de integração foi comunicado durante a revisão: ele exigia a etapa `chamada_sistema`, mas a implementação registra `sistema_http`. Em uma leitura posterior, o teste já estava corrigido para `sistema_http`. Portanto, não é um achado aberto contra a aplicação. Ruff também sinalizou `I001` na ordenação dos imports desse teste enquanto ele estava em edição; é necessário repetir o lint após o trabalho concorrente terminar.

## Verificações executadas por este auditor

1. `.venv/Scripts/python.exe -m pytest tests/test_politica.py tests/test_sistemas.py tests/test_interpretacao.py tests/test_workflow.py -q`: **18 testes aprovados**, seis avisos de depreciação de dependências. Não houve chamadas aos serviços administrativos nem ao Gemini.
2. Cenário adicional temporário, sem alterar arquivos: aplicação em pasta SQLite temporária; pedido incompleto; confirmação de zero provisionamentos; fechamento e nova aplicação; igualdade do pedido e da trilha; resposta textual vazia retorna 422; correção válida conclui; repetição da mesma resposta retorna 409. **Aprovado**, com quatro chamadas de provisionamento controladas após a resposta. Isso comprova reconstrução da aplicação a partir do disco, não um kill/restart de processo com Gemini.
3. `git diff --exit-code 9acdff9c08c2ad96c88c8c4a427e42e9c7823b4e -- dados nimbus testes`: **sem diferenças**.
4. `git ls-files .env`: **nenhum arquivo listado**; `git check-ignore .env`: **ignorado**; `Test-Path .env`: **False**. Isso não substitui uma varredura de segredos de todo o commit final e de seu histórico.
5. `.venv/Scripts/python.exe -m ruff check esteira tests scripts`: erro `I001` no arquivo de integração em edição, comunicado ao responsável. Nenhum erro de lint foi apontado nos módulos da aplicação nessa execução.
6. Leitura de `pyproject.toml`: Python >= 3.12; `google-adk==2.2.0`; pacotes `nimbus` e `esteira` incluídos; entrypoints originais preservados e `esteira-api` acrescentado.

## Revisão das garantias

**Política e diretório.** `Interpretador` produz apenas os cinco campos do pedido por esquema Pydantic; `Diretorio.validar` verifica os valores por MCP. A aplicação não importa `nimbus` nem lê diretamente o JSON do diretório. O nó `planejar` usa `calcular`; os acessos do modelo não são consumidos. A política soma e deduplica os três blocos. A normalização linguística depende do Gemini e permanece pendente de validação real.

**Aprovação e persistência.** O grafo contém ramo próprio de aprovação e junção com os quatro provisionadores. Só `aprovado is True` habilita sensíveis; gestor vem do MCP. A API valida o ID antes da retomada e rejeita replay. `SqliteSessionService` persiste o workflow, enquanto `Repositorio` persiste pedido e trilha. Testes exercitam nova aplicação sobre os mesmos bancos. A existência de duas bases não fornece transação atômica entre projeção e checkpoint, mas o enunciado só exige reinício durante uma espera já devolvida ao cliente; não exige tolerância a crash arbitrário durante resposta ou criação.

**Idempotência e falhas.** GET precede escritas e repetições; e-mail aceita existência, GitHub usa PUT, chat usa chave estável e nuvem reconcilia por identidade/papel. As exclusões consultam presença e a nuvem enumera todos os IDs por e-mail. Falhas transitórias não têm limite de tentativas e usam backoff limitado. `read=None` evita cancelar a espera de escrita lenta. A garantia é apropriada ao comportamento dos simuladores e à execução de um pedido por vez; não constitui exatamente-uma-vez universal perante partições de rede ou múltiplos workers. O README explicita esse limite.

**Paralelismo.** As tuplas de quatro nós e `JoinNode` estão presentes para admissão e desligamento. Os testes unitários de workflow não provam sobreposição de escritas reais. Essa evidência cabe ao registro dos simuladores; o teste de integração controlado e o roteiro real são complementares.

**Desligamento e isolamento.** A identidade canônica do colaborador é obtida pelo MCP. Os recursos de GitHub/chat abrangem a política inteira, inclusive sensíveis; a nuvem remove todas as atribuições encontradas para o e-mail. Não encontrei remoção ampla de outros usuários no código. A prova com Marcos/Priscila e falhas deve ser anexada pelo QA que executa os serviços reais.

**Auditoria e contrato.** Extração, perguntas, decisões e HTTP são registrados explicitamente, complementados pelo plugin de eventos ADK. O callback usa `event.node_info`. A API retorna os cinco campos exigidos e usa 201/200/404/409; validação de corpo usa 422. A trava de processo evita respostas simultâneas dentro da configuração de um worker. Ausência de autenticação não é achado de segurança neste desafio: foi expressamente excluída.

## README e publicação

O README examinado contém exatamente as três seções principais requeridas, descreve nós e agentes, referencia os arquivos das garantias, explica o protocolo de retomada e fornece variáveis/comandos. Ele distingue testes controlados de validação real com Gemini e reconhece limites de idempotência; essa honestidade deve ser mantida na versão final. Referências a relatórios/evidências futuros precisam ser conferidas depois que os arquivos forem efetivamente gerados.

Para um parecer final de aprovação, reunir evidência executada dos 12 passos reais, instalação limpa, diff dos diretórios protegidos, varredura do commit final sem segredos e confirmação de que esse commit está disponível na `main` do fork público. Esta auditoria não autoriza marcar critérios pendentes como cumpridos.
