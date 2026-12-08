# Auditoria independente final

## Veredito condicionado

**A camada determinística está validada no escopo exercitado; a entrega completa permanece bloqueada pela execução real com Gemini.** Não há aprovação acadêmica ou ponta a ponta integral nesta auditoria. A API real foi verificada na porta alternativa 8088, autorizada pelo usuário; a configuração oficial 8000 permanece sem execução neste computador porque pertence a outro projeto, que não foi interrompido.

Revisão independente de quem não escreveu a produção `esteira/`. Foram examinados o enunciado, todos os módulos da solução, `pyproject.toml`, README, `.env.example`, roteiro `scripts/validar_fluxo.py` e evidências abaixo. Não foi repetida a integração já aprovada nem feita chamada ao Gemini. As credenciais não foram abertas ou registradas.

## Evidências consideradas

- `docs/evidencias/integracao-adk-2.16.0.json`: clone limpo `F:/MBA/validacao-esteira-limpa`, commit `195071190c3cfac82eaddb4c0f2779532b6c9b6e`, ADK 2.16.0, pytest código 0. Foram 10 verificações do verificador externo com código 0, 143 chamadas aos sistemas, nenhum efeito `duplicado` e sobreposição de escritas envolvendo os quatro sistemas. O ADK, o MCP e os sistemas eram reais; somente BaseLlm estava controlado pelo teste. Não prova compreensão de português pelo Gemini.
- A integração inicial recriou a aplicação e o serviço de sessões, carregando os mesmos SQLite para retomar Tiago. A trilha preservada tem 41 itens. A validação adicional `docs/evidencias/reinicio-http.json` agora comprova encerramento e novo processo da API em HTTP real 8088: PIDs distintos, mesmos bancos, GET e trilha idênticos após restart, aprovação concluída, verificador 0, replay 409 sem chamadas adicionais e nenhum efeito duplicado. O teste `tests/test_reinicio_http.py` passou em 27,21 s, sem Gemini, e encerrou todos os processos próprios. A primeira tentativa falhou na checagem instantânea de liberação da porta no Windows; espera curta limitada corrigiu o teste, e a evidência inicial foi preservada separadamente.
- `docs/evidencias/api-local.json`: HTTP real na porta 8088, OpenAPI 200, quatro rotas esperadas e três respostas 404. Gemini `NOT RUN`. Esse smoke não executa admissão e não valida a porta oficial.
- `docs/evidencias/mcp.json`: smoke independente de consultas ao diretório real, sem Gemini.
- `docs/evidencias/dependencias-final.json`: 54 dependências reportadas, zero entradas de vulnerabilidade nas listas `vulns`. Isso descreve o resultado e o universo consultado, não uma prova de ausência de qualquer vulnerabilidade.
- Comparação Git com o commit raiz da base: nenhuma diferença em `dados/`, `nimbus/` e `testes/`. `.env` não aparece em `git ls-files` e aparece em `git check-ignore`. `.env.example` contém chave vazia e nomes de configuração. Busca de padrão conhecido de chave Google em arquivos versionados não encontrou ocorrência; não equivale a detector universal de segredos.
- Após o commit integrado, a alteração de produção examinada foi `api.main`: carregar `.env` e aceitar `ESTEIRA_PORT`, mantendo padrão 8000. Os demais módulos de produção não diferiam do commit integrado durante esta revisão.

## Achados

1. **Bloqueio de evidência, não defeito confirmado: Gemini não executado.** Não se pode afirmar que pedidos em português e correções como “Jurídico” e “É do time de Dados” são interpretados corretamente no modelo configurado e na cota real. A implementação usa LlmAgent, output schema e validação MCP corretamente estruturados; a prova externa ainda falta. Executar os 12 passos reais quando a chave e a cota gratuita estiverem disponíveis.
2. **Validação oficial da porta pendente.** `ESTEIRA_PORT` é compatível com o enunciado porque o padrão continua 8000. O smoke 8088 deve continuar explicitamente identificado como configuração alternativa. Não interromper o serviço alheio em 8000 para obter essa evidência.
3. **Achado no roteiro corrigido durante a revisão.** A versão inicial de `Avaliacao.executar` selecionava `parcial` apenas por `--api-externa`; uma execução bem-sucedida em 8088 poderia terminar como `aprovado`, código 0, embora `configuracao_oficial` fosse falso. O responsável corrigiu o resultado para `parcial` e código 3 também quando `porta != 8000`; a correção foi conferida por leitura. Foram acrescentados testes do roteiro, com execução aprovada informada pelo responsável. Não resta esse achado aberto.
4. **Documento de continuidade desatualizado.** Na revisão, `docs/estado.md` ainda citava ADK 2.2.0 e integração da API como próxima ação, apesar das evidências ADK 2.16.0. Atualização solicitada ao agente responsável; este relatório não altera a matriz de requisitos.

Não foi confirmado defeito funcional bloqueante na produção para os cenários determinísticos executados. Não foram classificados como defeitos autenticação ausente, múltiplos workers, readmissão ou restart durante escrita: são exclusões expressas. A ausência de timeout de leitura e as retentativas indefinidas estão documentadas; os simuladores finitos exercitados concluem. A garantia não é apresentada como exatamente uma vez em qualquer sistema distribuído arbitrário.

## Avaliação técnica

`politica.calcular` lê somente a política autorizada, une os três blocos, deduplica e classifica sensíveis. O modelo fornece identidade/perfil, não acessos. `Diretorio.validar` confirma time, cargo e nível pelo MCP; desligamento utiliza a identidade retornada por `consultar_colaborador`. As listas e os gestores não são copiados do JSON do diretório na solução.

O grafo usa quatro ramos, `JoinNode`, `RequestInput` e um ramo de sensíveis independente dos comuns. `api.executar` drena os eventos antes de devolver o pedido. A resposta do gestor exige booleano verdadeiro explícito; pendência consumida recebe 409. SQLite armazena projeção, trilha e sessões ADK; a integração exercitou reconstrução e retomada sem repetir acessos comuns.

Os clientes consultam antes de escrever e reconciliam após falhas. Chat mantém chave determinística por pedido/pessoa/recurso; nuvem não repete criação sem antes consultar atribuições. Desligamento enumera times/canais de toda política, atribuições cloud por e-mail e remove somente a identidade selecionada. A trilha inclui resultados HTTP, perguntas, respostas, estrutura extraída, decisão e eventos; falhas SDK são sanitizadas na fronteira da API.

## Recomendação conservadora para os 27 critérios

`PASS` significa evidência suficiente para a propriedade isolada descrita, dentro do escopo determinístico; não torna a entrega global aprovada. `PARCIAL` indica implementação/evidência controlada satisfatórias, faltando exercício real integrado especificado. `BLOCKED` indica ausência da evidência central exigida. A dependência Gemini abaixo é destacada onde a propriedade envolve a interpretação linguística; todo fluxo oficial ainda deve ser executado integralmente.

| ID | Status recomendado | Justificativa e pendência |
| --- | --- | --- |
| C01 | PASS | ADK exato 2.16.0 e sincronização do clone limpo concluída. |
| C02 | PARCIAL | API HTTP real 8088 iniciou; execução oficial 8000 pendente. |
| C03 | PASS | Pastas protegidas sem diferença contra base. |
| C04 | PASS | `.env` ignorado/não versionado, exemplo sem segredo e inspeção de padrão conhecida limpa. |
| C05 | BLOCKED | Pedido completo em português via Gemini ainda não executado. |
| C06 | PARCIAL | Bloqueio por time ausente provado com BaseLlm controlado; extração Gemini pendente. |
| C07 | PARCIAL | Jurídico inválido e correção Dados exercitados em estrutura controlada; conversa Gemini pendente. |
| C08 | PASS | Consultas reais acrescentadas ao log MCP. |
| C09 | PASS | Cliente MCP real; sem leitura direta do diretório na solução. |
| C10 | PARCIAL | Verificadores 0 para admissões com modelo controlado; admissões Gemini pendentes. |
| C11 | PASS | Política calculada em código e ausência de importação de `nimbus` na produção. |
| C12 | PARCIAL | Comuns presentes/sensíveis ausentes comprovados; obtenção do perfil via texto Gemini pendente. |
| C13 | PASS | Sofia Arantes vem do MCP e aparece na pendência. |
| C14 | PARCIAL | Recusa e verificador sem sensíveis aprovados com extração controlada; fluxo Gemini pendente. |
| C15 | PASS | Processo HTTP encerrado e recriado com mesmos SQLite; aprovação posterior e verificador 0 comprovados com modelo controlado. |
| C16 | PASS | Replay 409 sem novas chamadas aos sistemas após retomada persistida. |
| C17 | PASS | Falhas combinadas de chat/nuvem reais toleradas pela camada determinística. |
| C18 | PASS | Verificador confirmou cardinalidades corretas no cenário de falhas. |
| C19 | PASS | Registro completo da integração sem efeito duplicado. |
| C20 | PASS | Intervalos de escritas dos quatro sistemas se sobrepõem. |
| C21 | PASS | Desligamento determinístico deixa Marcos sem acessos; verificador 0. |
| C22 | PASS | Estado de Priscila preservado após desligamento de Marcos. |
| C23 | PASS | Desligamento de Priscila com email indisponível concluiu; verificador 0. |
| C24 | PASS | Trilha real persistida contém estrutura, decisão, chamadas e resultados. |
| C25 | PASS | Trilha idêntica após encerramento e novo processo HTTP, antes de responder aprovação. |
| C26 | PARCIAL | Contrato completo via TestClient e 404 HTTP reais; happy path HTTP/Gemini e porta oficial pendentes. |
| C27 | PASS | README possui três seções obrigatórias, referências a funções existentes e limites explícitos. |

Contagem recomendada: **19 PASS, 7 PARCIAL, 1 BLOCKED = 27**. O fork público e publicação de todas as alterações em `main` são entregáveis adicionais a verificar pelo responsável antes da submissão.
