# Estado da entrega — 07/12/2026 (America/Sao_Paulo)

**PASS — PRONTO PARA SUBMISSÃO.** Os 27 critérios do enunciado estão comprovados nos cenários executados, com parecer independente e nenhuma objeção funcional aberta. A avaliação acadêmica é responsabilidade do professor; não se promete nota ou ausência universal de defeitos.

- Fork público: https://github.com/trvalle/mba-ia-desafio-esteira-de-acessos, branch `main`.
- Código validado: `8ab9edc66be30db2c99e3ec30ddb5e3435a2b3fc`; commits posteriores consolidam documentação e evidências.
- Base protegida: `9acdff9c08c2ad96c88c8c4a427e42e9c7823b4e`. `dados/`, `nimbus/` e `testes/` intactos.
- Python 3.12+, uv, Google ADK **2.16.0**, Gemini **3.5 Flash-Lite**, MCP, FastAPI e SQLite.

## Resultado da revisão integral

- **27/27 PASS**, sem critérios parciais ou bloqueados: [matriz](requisitos.md) e [auditoria independente](auditoria-revisita.md).
- **12/12 passos do avaliador com Gemini real**, em clone público isolado, API 8000/MCP 8765/Nimbus 8100. Rodada aprovada com 9 chamadas ao modelo e 10 verificadores retornando 0: [evidência HTTP integral](evidencias/fluxo-real.json).
- **85 testes distintos aprovados**, incluindo 75 padrão e 10 opt-in. As integrações aparecem ignoradas na execução padrão, mas foram todas executadas separadamente após a correção final: [suíte final](evidencias/revisita-suite-final.json). Dois avisos de depreciação de dependências, sem falhas.
- Dados ausentes/inválidos, correção do RH, recusa/aprovação, reinício com pedido e trilha íntegros, replay 409 sem efeitos, sobreposição dos quatro sistemas, falhas 503/504, criação e remoção sem duplicados e terceiros preservados.
- `uv sync --frozen`, Ruff e formatação aprovados. [Auditoria de dependências](evidencias/revisita-dependencias.json): 54 pacotes auditados, nenhuma vulnerabilidade conhecida.
- [Inspeção estática](evidencias/revisita-estatico.json): fronteiras de produção respeitadas, três seções do README, `.env` ignorado e chave real ausente dos artefatos.
- Material complementar: [relatório HTML](relatorio-final.html), com matriz, arquitetura, explicações e roteiro de apresentação. Evidência visual final em [relatorio-ui-revisita.json](evidencias/relatorio-ui-revisita.json).

## Problemas encontrados e corrigidos

A execução real revelou erro 400 no schema enviado pelo SDK: `additionalProperties` não era aceito no `response_schema` dessa API. A correção omite essa keyword somente na representação transmitida e mantém Pydantic `extra="forbid"` localmente. A regressão captura o corpo HTTP do SDK e confirma rejeição de campos extras. O modelo 2.5 Flash-Lite retornou 404 para novos usuários; foi substituído explicitamente pelo 3.5 Flash-Lite, recomendado pela API e com faixa gratuita. Não há fallback automático de produção.

O roteiro também passou a aguardar liberação do listener após encerramento no Windows, conferir os campos estruturados, comparar a trilha integral antes/depois do reinício e validar o conteúdo da aprovação. Falhas e evidências anteriores foram preservadas como histórico em `evidencias/`; não representam o estado final.

## Execução e entrega

O README contém instalação, três comandos de serviços, variáveis, contrato e verificações. O professor deve fornecer sua própria `GOOGLE_API_KEY`. O projeto usado nesta validação foi confirmado pelo usuário como Free Tier; nenhuma configuração de cobrança foi alterada.

A preferência local permanece **8088** no `.env`. A porta oficial 8000 foi validada em contêiner próprio sem publicar portas, preservando o outro projeto no host. O servidor de outro chat em 8765 também não foi interrompido. Docker foi somente infraestrutura da auditoria; não é exigido pela solução. Serviços próprios, credencial temporária e contêiner foram encerrados/removidos: [limpeza](evidencias/limpeza-validacao.json).

Entregar a URL do fork público na branch `main`. Nenhuma entrega foi enviada ao professor por esta automação. A publicação final está registrada em [publicacao.json](evidencias/publicacao.json).

## Limites do escopo

Persistência é garantida para espera humana, conforme o enunciado. Crash durante provisionamento, múltiplos workers, dois pedidos simultâneos, autenticação, mudança de perfil e readmissão estão fora do escopo. Retentativas transitórias dos sistemas têm backoff até 5 segundos e não declaram sucesso enquanto houver indisponibilidade. O comportamento do serviço Gemini e sua cota podem mudar; futuras execuções dependem de disponibilidade externa.
