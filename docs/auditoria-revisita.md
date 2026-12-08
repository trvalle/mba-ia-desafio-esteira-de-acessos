# Revisita independente do enunciado integral

## Conclusão

Releitura integral de `docs/enunciado-original.txt`, incluindo objetivo, restrições, oito requisitos, contrato, exclusões, 12 passos, 27 critérios, entregável e dicas finais. Os módulos de produção foram relidos diretamente, sem tomar o relatório anterior como prova de correção. **Veredito final desta auditoria: 27/27 critérios PASS, no escopo do enunciado e da evidência examinada do commit `8ab9edc66be30db2c99e3ec30ddb5e3435a2b3fc`.** A rodada real Gemini completou os 12 passos na porta oficial 8000. Esse veredito sucede o retrato offline inicial e os defeitos reais posteriormente encontrados e corrigidos, preservados abaixo; não significa que os resultados anteriores já fossem aprovação ponta a ponta.

Foram identificados e verificados pontos além dos checkboxes, adicionados nove testes offline específicos e comunicado imediatamente um risco no roteiro de validação. Nenhuma pasta protegida ou módulo de produção foi alterado nesta revisão. Nenhuma rota administrativa ou chamada Gemini foi executada pelo auditor.

## Atualização: defeito real de schema e revisão da correção

`evidencias/gemini-diagnostico.json` registra resposta real **400 INVALID_ARGUMENT**, rejeitando `additional_properties` em `generation_config.response_schema`. A origem é `ConfigDict(extra="forbid")`, que também exportava `additionalProperties: false` no JSON Schema. Os testes anteriores com BaseLlm controlado não serializavam a configuração pelo SDK para HTTP; por isso não detectaram a incompatibilidade. O registro anterior de ausência de defeito reproduzido deve ser lido somente como resultado daquele escopo offline, não como declaração de ausência de defeitos.

A correção entrou em `6821337` e está presente no estado `8ab9edc66be30db2c99e3ec30ddb5e3435a2b3fc` revisado: `PedidoExtraido` mantém `extra="forbid"` e acrescenta `json_schema_extra=lambda schema: schema.pop("additionalProperties", None)`. A leitura independente confirma que somente a representação JSON Schema enviada perde essa palavra-chave. Os cinco campos, a validação local estrita e a política determinística permanecem intactos. Como esse schema contém apenas propriedades escalares opcionais, não há objetos aninhados cujo `additionalProperties` também precise ser removido nesta correção.

Regressões acrescentadas em `tests/test_interpretacao.py` capturam o corpo HTTP produzido pelo SDK Google GenAI público com `httpx.MockTransport`, depois de `LlmRequest.set_output_schema(PedidoExtraido)`. Verificam ausência de `additional_properties` e `additionalProperties`, presença dos cinco campos e rejeição local de campo extra com `extra_forbidden`. Os 10 testes desse arquivo passaram e Ruff passou. Recriar a configuração antiga somente em memória fez o teste de serialização falhar, comprovando que ele detecta o defeito encontrado. Isso valida o contorno do schema sem consumir rede; a aprovação ponta a ponta depende da rodada real completa.

Após a correção, `evidencias/gemini-diagnostico-2.json` registra **404 NOT_FOUND**: a API informou que `gemini-2.5-flash-lite` não está disponível para novos usuários e recomendou `gemini-3.5-flash-lite`. O commit `8ab9edc` atualiza o padrão de produção e `.env.example` para esse modelo. A revisão confirma esses valores no código. A verificação de faixa gratuita foi realizada pelo responsável pela execução; o auditor não realizou nova consulta de preços nem presumiu que uma assinatura do aplicativo Gemini fornece cota da API. Essa troca é configuração explícita, não fallback silencioso durante falha.

O roteiro também passou a comparar o pedido estruturado esperado em cada cenário, exigir pendências completas, comparar a trilha antes/depois do restart e conferir decisão verdadeira vinculada ao UUID da aprovação. As 12 regressões do roteiro passaram antes da rodada real. A aprovação Gemini integral somente foi atribuída depois da conferência independente da evidência final, descrita a seguir.

## Conferência independente da rodada final real

Fonte: `docs/evidencias/fluxo-real.json`, início `2026-12-08T00:53:07.873730+00:00`, fim `2026-12-08T00:55:14.213500+00:00`, commit `8ab9edc66be30db2c99e3ec30ddb5e3435a2b3fc`, modelo `gemini-3.5-flash-lite`, porta 8000, `configuracao_oficial=true`, `api_externa=false`, resultado `aprovado`. O ambiente registrado é clone público em contêiner próprio, sem publicar portas no host. A cota gratuita foi confirmada pelo usuário; o intervalo de 15 segundos entre pedidos ao modelo é controle do harness, não substituição da produção ou das asserções. O estado Git registrado contém somente arquivos de evidência alterados/adicionados, sem alteração de código de produção no clone.

Não se aceitou apenas a classificação `aprovado`: o auditor leu os corpos e recalculou verificações diretamente do JSON, sem chamar Gemini ou tocar serviços. Resultado da rechecagem independente:

- Todos os 12 passos estão presentes e aprovados; os 12 objetos de pedido registrados têm exatamente os cinco campos do contrato e listas de acessos nos dois campos exigidos. Pendências têm UUID/mensagem, e as de aprovação identificam Sofia Arantes e os dois recursos sensíveis corretos.
- Os pedidos estruturados apresentados correspondem aos cenários Carla, Rodrigo, Beatriz, Tiago, Renata, Marcos e Priscila. Rodrigo inicia com time nulo, preserva Jurídico como inválido e conclui com Dados; os verificadores intermediários confirmam ausência de acessos.
- Os 10 comandos do verificador original retornam código 0, incluindo Beatriz sem sensíveis, Tiago completo, cenário de falhas de Renata e ambos os desligamentos.
- Recalculada sobreposição das escritas de Carla: os quatro sistemas participam de intervalos sobrepostos.
- Antes/depois do reinício real, as duas trilhas de Tiago têm 32 itens idênticos. Os processos de API têm PIDs distintos 1437 e 1520. A trilha posterior tem 41 itens, preserva os 32 anteriores, está ordenada e contém aprovação `true` ligada ao UUID correto.
- O replay retorna 409 e os dois registros dos sistemas ao redor dele são idênticos. Os dois consolidados de Tiago também são iguais.
- O registro do passo 8 contém três respostas 503 do chat e uma escrita da nuvem com status 504 e efeito `criado`; nenhuma chamada apresenta efeito `duplicado`. A consulta consolidada e o verificador confirmam as cardinalidades finais.
- O estado completo de Priscila antes e depois do desligamento de Marcos é idêntico. O desligamento de Priscila após configurar duas indisponibilidades do e-mail conclui e passa no verificador.
- Há log de consultas MCP reais e trilha com estrutura, decisão e resultados HTTP. As três rotas para ID inexistente retornam 404.
- O passo 12 registra comparação das pastas protegidas sem diferenças, `.env` não versionado, busca de segredo sem ocorrência e inspeção estática aprovada. A sincronização/porta oficial em clone e o README foram examinados nas provas complementares já citadas.

Assim, C01–C27 recebem **PASS** neste parecer final. Não há objeção funcional aberta encontrada nesta auditoria. A reexecução final da suíte ampliada está sob responsabilidade de outro agente; seu resultado não foi presumido para inflar contagens neste documento. Antes de entregar o link, o responsável ainda deve publicar os documentos/evidências finais e conferir a referência remota de `main`; isso não altera a prova funcional do código identificado acima.

## Achado no roteiro e tratamento

O passo 7 de `scripts/validar_fluxo.py` encerrava o processo próprio da API e tentava reiniciar imediatamente. A evidência anterior `reinicio-http-primeira-execucao.json` mostrou que, no Windows, a porta pode continuar detectável por um curto intervalo depois de `wait()`. O roteiro poderia interpretar isso como API externa e interromper a validação após já consumir cota.

O achado foi enviado ao responsável. Na releitura subsequente, ele acrescentou `aguardar_porta_livre` entre `parar` e `iniciar` no passo 7. Essa correção foi conferida no código; o responsável executará os testes do roteiro na suíte final. O auditor não encerrou serviços para reproduzir novamente uma condição já documentada.

O roteiro continua distinguindo porta alternativa/API externa como resultado parcial, preserva os comandos do verificador externo, compara estado do terceiro no desligamento, verifica sobreposição dos quatro sistemas, ausência de duplicados, replay sem chamadas novas, trilha, MCP e restrições de repositório. Não há substituição silenciosa do Gemini por extrator controlado no roteiro real. O timeout de 1800 segundos do cliente avaliador é um limite operacional do roteiro, não da API; se um ambiente exceder isso, sua execução deverá ser registrada como falha/incompleta, nunca como aprovada.

## Verificações além dos 27 checkboxes

| Obrigação do texto integral | Constatação independente |
| --- | --- |
| Tipo e pessoa também obrigatórios; cargo e nível inexistentes exigem RH | Schema permite ausência; `Diretorio.validar` produz erros e o grafo os encaminha a `perguntar`. Novos testes exercitam esses campos através da API e ADK, sem efeitos. |
| Desligamento confirma pessoa no diretório | `consultar_colaborador` retorna identidade e e-mail autoritativos; resultado não encontrado produz pergunta. Não se usa o e-mail inventado pelo modelo para revogar. |
| Diretório por MCP, não obrigatoriamente ferramenta direta do agente | O enunciado permite validação pelo agente ou por código. A implementação consulta MCP por código; isso é compatível, não uma ausência de MCP. |
| Nome e endereço corporativo | `email_da_pessoa` aplica NFKD, remove marcas de acento, usa primeiro e último termos em minúsculas. Nome único exige correção antes do cálculo. |
| Nenhuma criação antes de completar dados | O roteamento da validação antecede `planejar` e todos os ramos. Os novos testes observam zero chamadas de provisionar/revogar nos casos incompletos. |
| Espera humana sobrevivente não se limita ao gestor | Novo teste reconstrói a aplicação durante espera por nível, preserva estrutura anterior e trilha, completa somente o nível e conclui. A espera do gestor já possui evidência independente de processo HTTP real. |
| Resposta inválida não pode autorizar sensíveis | Booleano é conferido por tipo exato; `"true"`, `1` e `null` recebem 422 e mantêm pendência. `false` válido posteriormente conclui. |
| Recusa não é falha | Nó `sensiveis` devolve vazio e a junção permite conclusão com os comuns. Não depende de decisão textual do modelo. |
| Pedido concluído não executa de novo | UUID da pendência é comparado antes da execução. Novo teste também comprova replay 409 de resposta RH consumida, além da aprovação já testada. |
| Sistemas lentos e falhas após remoção | Cliente configura leitura sem timeout; não dispara escrita concorrente do mesmo recurso. Reconsulta estado após retorno transitório, também nos DELETEs. Os testes existentes incluem remoção que aplicou efeito e retornou 504; lentidão real prolongada continua uma cobertura adicional a executar pelo responsável. |
| Desligar todos os acessos, incluindo sensíveis | União de todos os blocos da política para times/canais; nuvem lista todas atribuições do e-mail, mesmo papéis além da política. DELETE cloud usa ID da atribuição selecionada. |
| Trilha com perguntas e respostas RH | Registro explícito existe, e o novo teste verifica `pergunta_rh` e `resposta_rh` após reconstrução e conclusão. Não se restringe à decisão do gestor. |
| Hooks/plugins e saída do agente | `AuditoriaPlugin` registra eventos de nós; extração é auditada explicitamente pelo interpretador/workflow. Novo teste observa etapa `workflow` além das etapas de negócio, evitando depender somente da existência da classe plugin. |
| Runner/App, sessões, grafo paralelo e junção | Estão efetivamente instanciados e exercitados, não apenas citados no README. API drena execução até fim/pausa, enquanto junções controlam conclusão. |
| JSON e cinco campos em todas respostas de pedido | A API retorna a projeção uniforme. Erros 404/409 e validação 422 usam respostas JSON de FastAPI. Itens de acesso identificam sistema e recurso. Campos extras em `pedido`, como e-mail, não violam o contrato exemplificativo. |
| Python/uv/ADK exato e entradas originais | `requires-python >=3.12`, ADK `==2.16.0`, lock e entrypoints Nimbus preservados; pacote da solução acrescentado no backend uv. |
| README com três seções e explicação das escolhas | Mantém Arquitetura, Garantias e Como rodar; descreve funções reais, RequestInput/FunctionResponse, particularidades de plugin, retentativas e limites. |
| Fork público e tudo em main | São condições de entrega externa, distintas de testes locais. O responsável deve confirmar referência publicada após os novos testes/documentos, evitando entregar somente o commit anterior. |
| Consulta de limites ativos, escolha e latência de modelo | Ainda depende do projeto Google AI Studio e da execução real. Nome configurado e instrução do agente não comprovam cota, latência ou compreensão. |

## Testes acrescentados e resultado

Arquivo `tests/test_auditoria_extra.py`, executado isoladamente nesta revisão:

```text
python -m pytest tests/test_auditoria_extra.py -q
9 passed, 2 warnings in 3.92s
python -m ruff check tests/test_auditoria_extra.py
All checks passed!
```

Sete parametrizações cobrem tipo ausente, pessoa ausente ou incompleta, cargo ausente/inexistente e nível ausente/inexistente. Um teste cobre reconstrução durável da espera RH, contexto, trilha, plugin, correção e replay. Outro cobre aprovação inválida sem consumo da pendência e recusa posterior válida. Os avisos são de depreciação do TestClient/AnyIO, não falhas.

Os testes usam ADK e validação de produção, com modelo e diretório externos controlados e observação das chamadas aos sistemas substituídas. Não são apresentados como MCP real ou Gemini real. Esses nove casos se somam à suíte; a contagem final global deve ser recalculada pelo responsável que executará tudo. A suíte anterior e as integrações não foram repetidas por este auditor.

## Limites e exclusões respeitados

A comparação Git contra a base `9acdff9c08c2ad96c88c8c4a427e42e9c7823b4e` continuou sem diferença em `dados/`, `nimbus/` e `testes/`. `.env` continuou ignorado e não versionado. Não foi aberta a chave.

Não foram promovidos a bugs requisitos inexistentes: autenticação do gestor, notificação real, interface visual, admissão de pessoa já ativa, readmissão, alteração de perfil, dois pedidos simultâneos, múltiplos workers ou recuperação de crash no provisionamento. Datas do texto não exigem agendamento. A aplicação não promete exatamente uma vez em sistemas distribuídos arbitrários; a avaliação é feita contra os simuladores definidos.

A ausência de chave era o bloqueio do retrato inicial. A execução real revelou os problemas de schema/modelo e, após suas correções, a rodada completa foi conferida independentemente. **Os bloqueios técnicos desta auditoria foram resolvidos e a conclusão passou a 27/27 PASS**, apoiada no fluxo real e nas provas complementares, não somente nos testes controlados. A avaliação vale para o código e os cenários identificados; não é promessa de comportamento para entradas arbitrárias, mudanças futuras de API/modelo ou situações expressamente fora do escopo.
