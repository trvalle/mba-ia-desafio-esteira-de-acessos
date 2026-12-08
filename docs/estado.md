# Estado da entrega — 07/12/2026 (America/Sao_Paulo)

**BLOCKED — EXTERNAL ACTION REQUIRED** para aprovação acadêmica integral.
Implementação concluída; validações independentes do Gemini executadas. A chave
Gemini ainda está ausente: compreensão linguística real permanece não comprovada.

- Fork: https://github.com/trvalle/mba-ia-desafio-esteira-de-acessos, branch `main`.
- Base preservada: `9acdff9c08c2ad96c88c8c4a427e42e9c7823b4e`.
- Código validado: `d61eb781fb17299bf596bb3de73f9c66393a878`.
- Integração do núcleo: `195071190c3cfac82eaddb4c0f2779532b6c9b6e`; workflow,
  interpretação, política, sistemas e persistência permaneceram idênticos depois.
- Stack: Python 3.12.16, uv 0.13.13, ADK **2.16.0**, Gemini configurável,
  MCP, FastAPI/HTTPX, SQLite e RequestInput/FunctionResponse.
- [README](../README.md), [enunciado original](enunciado-original.txt).

## Evidências e cobertura

**19/27 critérios integralmente comprovados: 70,37%.** Há 7 parciais, 1 bloqueado
 e nenhum critério com falha funcional confirmada. Isso mede critérios comprovados,
não código implementado nem nota acadêmica.

- 31 testes padrão aprovados. As 2 integrações opt-in, ignoradas nessa invocação,
  foram executadas separadamente: **33 testes distintos aprovados**. Dois avisos
  de depreciação Starlette/httpx/anyio, sem falhas.
- Nimbus/MCP reais com BaseLlm controlado exclusivamente no teste: **10 verificadores
  código 0; 143 chamadas; zero efeitos duplicados**; quatro sistemas sobrepostos.
- Reinício de **processo HTTP real** em 8088: novo PID recupera pedido/trilha,
  aprovação passa no verificador, replay 409 sem novas chamadas.
- Smoke MCP adicional: **9 cenários, 18 consultas**.
- Clone independente `F:/MBA/validacao-esteira-limpa`: `uv sync --locked`, suíte e
  Ruff aprovados; integração ADK 2.16.0 também executada nesse clone.
- Pastas protegidas intactas; sem import Nimbus nem leitura direta do diretório;
  `.env` ignorado e varredura de segredos sem achados.
- `pip-audit`: nenhuma vulnerabilidade conhecida no lock final. Alertas de
  certifi/PyJWT/OpenTelemetry corrigidos; ADK 2.2.0 impedia OpenTelemetry corrigido,
  então foi atualizado para 2.16.0 e revalidado.
- HTML verificado no Edge/Playwright: desktop/mobile/tablet, filtros, modos, tema,
  copiar e impressão; nenhum erro JavaScript.

Resultados brutos e falhas anteriores dos próprios testes foram preservados em
[evidencias/](evidencias/). Revisões: [inicial](auditoria-01.md) e
[final independente](auditoria-final.md). O auditor final não escreveu produção.
Material pessoal de estudo: [relatório HTML](relatorio-final.html).

## Impedimentos e retomada

1. Preencher `GOOGLE_API_KEY` no `.env` e confirmar modelo/cota **gratuita** no Google
   AI Studio. Usuário autorizou somente cota gratuita, não gastos. Não enviar a chave
   pelo chat nem versioná-la. `GEMINI_MODEL` é configurável.
2. Usuário solicitou **8088** porque 8000 pertence a outro projeto Docker, mantido
   intacto. `.env` local usa 8088; padrão versionado permanece 8000 para o professor.
3. Com a chave pronta, executar `uv run python scripts/validar_fluxo.py --porta 8088`.
   O roteiro testa 12 passos e reinício real. Porta alternativa recebe resultado
   parcial em relação à configuração oficial, mesmo se as funções passarem.
   O preflight registrou chave ausente em `evidencias/fluxo-real.json`, sem Gemini.
4. Executar também na configuração oficial em ambiente com 8000 livre; não interromper
   o outro projeto. Atualizar matriz, resumo, auditoria, HTML e commits com provas reais.

Não há implementação conhecida faltante. Serviços próprios encerrados; nenhuma
entrega foi enviada ao professor. Para submissão, entregar link do fork público na
`main`, com README e código. HTML é complementar. A referência remota confirmada
está registrada em `evidencias/publicacao.json`, confirmada por Git e API GitHub.

## Decisões e limites

Política determinística; modelo extrai cinco campos. GET antes das repetições,
chave estável de chat, escrita sem timeout de leitura para evitar repetir operação
lenta ainda em andamento. Retentativas transitórias sem limite total, backoff até
5 segundos. SQLite guarda sessões e trilha. API consome todos eventos para esperar
ramos irmãos antes de devolver pendência. Não promete exatamente-uma-vez universal
sob partição arbitrária, múltiplos workers ou crash no provisionamento, fora de escopo.
