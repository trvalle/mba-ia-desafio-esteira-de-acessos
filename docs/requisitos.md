# Requisitos e análise independente

Esta matriz foi extraída do enunciado e confrontada com as interfaces dos simuladores, preservando `dados/`, `nimbus/` e `testes/`. Consolidação final: **27 PASS, 0 PARCIAL e 0 BLOCKED (100% dos critérios comprovados nos cenários avaliados)**. A rodada real com Gemini 3.5 Flash-Lite aprovou os 12 passos em localhost:8000, e a revisão independente recalculou as evidências. Código validado: `8ab9edc66be30db2c99e3ec30ddb5e3435a2b3fc`. Consulte [a prova integral](evidencias/fluxo-real.json), [os 85 testes](evidencias/revisita-suite-final.json) e [o parecer independente](auditoria-revisita.md). Essa classificação não representa promessa de nota acadêmica.

## Matriz dos 27 critérios

| Estado | ID | Critério | Passos | Estratégia de implementação e evidência exigida |
| --- | --- | --- | --- | --- |
| PASS | C01 | `uv sync` instala sem erro; Google ADK série 2, versão exata >= 2.2.0. | 1, 12 | Fixar dependência e lock; registrar versão instalada e execução limpa. Evidência obtida: evidencias/revisita-suite-final.json; evidencias/revisita-porta8000.json. |
| PASS | C02 | Comandos do README iniciam API em localhost:8000 com serviços Nimbus ativos. | 1 | Documentar três processos e verificar HTTP/API. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C03 | `dados/`, `nimbus/` e `testes/` idênticos ao repositório base. | 12 | Comparar árvores Git com commit base; nenhum arquivo alterado. Evidência obtida: evidencias/revisita-estatico.json; evidencias/fluxo-real.json: passo 12. |
| PASS | C04 | Nenhuma chave versionada; `.env` ignorado; `.env.example` lista variáveis. | 12 | Inspecionar índice Git, ignore e exemplo sem valores secretos. Evidência obtida: evidencias/revisita-estatico.json; evidencias/fluxo-real.json: passo 12. |
| PASS | C05 | Pedido completo vira estrutura e conclui sem pendência. | 2 | Carla: extração ADK, validação MCP e conclusão. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C06 | Time faltante gera pergunta ao RH sem criar acessos. | 3 | Rodrigo: pendência `dado_faltante`; consolidado vazio. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C07 | Time inexistente gera nova pergunta sem inventar valor. | 4 | Resposta Jurídico continua pendente sem escritas; Dados permite seguir. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C08 | Consultas ficam em `var/diretorio-consultas.log`. | 11 | Conferir chamadas MCP no log real. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C09 | Diretório consultado exclusivamente via MCP. | 12 | Cliente HTTP MCP em localhost:8765/mcp; inspecionar ausência de leitura direta do JSON. Evidência obtida: evidencias/revisita-estatico.json; evidencias/fluxo-real.json: passo 12. |
| PASS | C10 | Verificador retorna 0 ao final de cada admissão. | 2, 4, 7, 8 | Executar verificador de Carla, Rodrigo, Tiago e Renata com seus perfis. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C11 | Acessos calculados em código de `dados/politica.json`, sem importar `nimbus`. | 12 | União sem duplicados de `todos`, `por_time` e `por_nivel`; inspecionar dependências. Evidência obtida: evidencias/revisita-estatico.json; evidencias/fluxo-real.json: passo 12. |
| PASS | C12 | Perfil sensível aguarda gestor com demais acessos já criados e sensíveis ausentes. | 5 | Beatriz: executar não sensíveis antes de devolver espera; inspecionar consolidado. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C13 | Pendência identifica gestor do time. | 5 | Gestor obtido via MCP; Plataforma identifica Sofia Arantes. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C14 | Recusa conclui sem sensíveis e verificador `--sem-sensiveis` retorna 0. | 6 | Beatriz: decisão negativa não é erro. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C15 | Espera sobrevive ao reinício e aprovação posterior cria sensíveis. | 7 | Persistir estado de workflow/sessão/pendência; reiniciar API durante espera de Tiago e retomar. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C16 | Repetir resposta retorna 409 sem mudar acessos. | 7 | Consumir pendência de modo durável e validar seu ID antes da retomada. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C17 | Chat indisponível e nuvem `grava_e_falha` não impedem conclusão. | 8 | Retentativas com espera e reconciliação; executar falhas combinadas de Renata. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C18 | Consolidado contém um registro por canal e uma atribuição por papel. | 8 | Chat usa chave estável; nuvem consulta estado antes de repetir. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C19 | Nenhuma chamada apresenta efeito `duplicado`, nem transitoriamente. | 8 | Inspecionar todo `/admin/registro`; limpar duplicado posteriormente não atende. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C20 | Chamadas de sistemas distintos têm intervalos sobrepostos. | 2 | Quatro ramos paralelos com junção; comparar início/fim das escritas de Carla. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C21 | Desligamento zera acessos e verificador `--desligado` retorna 0. | 9 | Marcos: revogar email, todos times/canais da política e todas atribuições cloud encontradas. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C22 | Acessos de outras pessoas permanecem intactos. | 9 | Comparar estado de Priscila antes/depois do desligamento de Marcos. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C23 | Desligamento conclui sem sobras apesar de indisponibilidade. | 10 | Priscila: email indisponível duas chamadas; insistir e verificar estado final. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C24 | Trilha contém estrutura, decisão e cada chamada com resultado. | 11 | Persistir extração explicitamente, perguntas/respostas RH, gestor e chamadas/tentativas; consultar Tiago. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C25 | Trilha sobrevive ao reinício. | 7, 11 | Armazenamento durável; comparar registros de Tiago anteriores e posteriores ao restart. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C26 | Rotas, campos, formatos e status seguem contrato. | 2–11 | Validar esquema uniforme, 201/200/404/409, tipos de pendência e lista de auditoria ordenada. Evidência obtida: evidencias/fluxo-real.json; auditoria-revisita.md. |
| PASS | C27 | README contém Arquitetura, Garantias e Como rodar com referências reais. | 12 | Descrever nós/agentes/grafo, cinco garantias, arquivos/trechos e comandos reproduzíveis. Evidência obtida: ../README.md; auditoria-revisita.md. |

Contagem: execução 4 + agente/diretório 5 + política 2 + aprovação 5 + idempotência 3 + paralelismo 1 + desligamento 3 + auditoria 2 + contrato/README 2 = **27**.

## Restrições obrigatórias

- Python >= 3.12, gerenciamento por uv, dependências no `pyproject.toml`, ADK 2 com versão exata >= 2.2.0 e modelos Gemini usando chave do Google AI Studio.
- Não modificar as três pastas protegidas; a solução não pode importar `nimbus`, ler `dados/diretorio.json` nem usar rotas administrativas como atalho operacional. Os simuladores são sistemas externos.
- Serviços nas configurações padrão: sistemas `http://localhost:8100`, MCP `http://localhost:8765/mcp`, API `http://localhost:8000`.
- O modelo interpreta português e produz estrutura; não decide, acrescenta ou remove acessos. A política é lida e aplicada em código.
- Validar time, cargo e nível pela informação do MCP; no desligamento, validar também o colaborador. Dados faltantes ou inexistentes exigem resposta humana antes de qualquer criação.
- E-mail de admissão: primeiro nome e último sobrenome, minúsculos, sem acentos, unidos por ponto e sufixo `@nimbus.dev`.
- Entrega final exige fork público, alterações em `main`, README substituindo enunciado. Publicação e disponibilidade do link devem ser verificadas separadamente de execução local.
- Limitações encontradas no ADK precisam de explicação e contorno documentados; não justificam abandonar garantias.

## Contrato HTTP detalhado

Todas as rotas recebem/devolvem JSON. `POST /pedidos` recebe `{"texto":"..."}` e retorna 201. `POST /pedidos/{pedido_id}/respostas` recebe `pendencia_id` e `resposta` e retorna 200; resposta textual usa `{"texto":"..."}`, decisão usa `{"aprovado":true}` ou `false`. `GET /pedidos/{pedido_id}` retorna 200. Essas três respostas têm sempre os cinco campos `pedido_id`, `situacao`, `pendencia`, `pedido`, `acessos`; o exemplo abreviado do POST não autoriza omiti-los.

Situações permitidas: `aguardando_resposta`, `concluido`, `falhou`. Pendência ausente é `null`; presente inclui `id`, `tipo` (`dado_faltante` ou `aprovacao`) e `mensagem`. Aprovação também identifica gestor e acessos sensíveis, em campos de nome livre. `acessos` contém listas `criados` e `revogados`; cada item identifica sistema e recurso. Uma chamada de escrita da API só devolve ao concluir ou parar esperando pessoa.

`GET /pedidos/{pedido_id}/trilha` retorna lista cronológica, itens com horário, etapa e detalhe. Qualquer rota com pedido inexistente retorna 404. Resposta sem pendência correspondente naquele pedido retorna 409, inclusive replay depois de reinício ou conclusão.

## Riscos identificados na segunda análise

1. **Erro não significa ausência de efeito.** A nuvem não tem chave idempotente. Após erro/timeout, reconciliar via GET filtrado por e-mail e papel antes de outra criação. No simulador, o efeito ocorre antes da espera da resposta; isso também importa para o modo `lento`. Não criar repetidos para limpar depois.
2. **Chave do chat deve permanecer estável.** Usar a mesma chave para cada recurso lógico em todas as tentativas; gerar UUID por tentativa cria duplicados. E-mail aceita existência via 409; GitHub tem PUT idempotente.
3. **Excluir de forma abrangente e específica.** Considerar união dos times e canais de todos os blocos da política, incluindo sensíveis, e todas atribuições cloud da pessoa. Deletar cloud por ID; nunca apagar recursos pertencentes a outra pessoa.
4. **Esperar gestor não bloqueia irmãos.** RequestInput pausa seu ramo, mas o restante precisa terminar antes da API responder. A pendência deve aparecer com os acessos não sensíveis já existentes, e a retomada não deve repetir trabalho concluído.
5. **Durabilidade é mais que gravar um ID.** Preservar pedido estruturado, estado de execução, resposta humana, pendência consumida, resultados e trilha. Validar resposta repetida antes de chamar o Runner ou ferramentas.
6. **Plugins não enxergam toda saída do agente como saída de nó.** Registrar estrutura extraída explicitamente e usar hooks/plugins para complementar a auditoria; incluir GETs de reconciliação e resultados de tentativas que falharam.
7. **Normalização não autoriza adivinhação.** Flexões como engenheira/plena/sênior podem ser normalizadas, mas Jurídico continua inválido. Cargo e nível também precisam de validação real.
8. **Retentativas exigem classificação.** Repetir falhas transitórias com espera; tratar erros permanentes de configuração/contrato de modo explícito. Não declarar sucesso por esgotar tentativas.
9. **Pacote base e empacotamento.** Acrescentar pacote da solução sem romper os três entrypoints originais do projeto gerenciado por uv.
10. **Cota Gemini pode impedir evidência ponta a ponta.** Parametrizar modelo e chave; registrar honestamente validações que não puderam chamar Gemini. Testes com substituto não provam integração real ADK/Gemini/MCP.

## Estratégia de validação

Executar na ordem os 12 passos do avaliador, com estado inicial restaurado somente no começo. Registrar respostas HTTP, verificadores com código de saída, consolidado e registro dos simuladores, consultas MCP e trilha persistida. Comparar intervalos de escritas para paralelismo. Conferir que não há efeito `duplicado` no registro inteiro. Reiniciar apenas a API na espera de Tiago, mantendo os simuladores vivos. Complementar com 404, 409, cargo/nível inválidos e espera de RH após restart quando possível. Nenhum critério deve ser marcado como cumprido sem evidência correspondente.

## Exclusões expressas do enunciado

Interface visual; autenticação; mudanças de time/cargo/nível; readmissão; admissão de colaborador já ativo; restart no meio do provisionamento; notificações reais; dois pedidos simultâneos; avaliação da redação fora pontos especificados; testes automatizados, evals e deploy. Essas exclusões não removem a necessidade de validar manualmente o fluxo, persistir esperas humanas ou apresentar fork público. Datas mencionadas no texto contextualizam o pedido e não exigem agendamento de execução.
